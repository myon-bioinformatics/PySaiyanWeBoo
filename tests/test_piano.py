"""🎹 仮想ピアノ: 鍵盤マークアップ、音名／周波数、操作と持続音の結線。"""
import html
import json
import re

import pytest

from pswlib import piano
from support import node26, node_value


def test_note_name_and_frequency():
    assert [piano.note_name(m) for m in (60, 61, 69, 72, 84)] == ["C4", "C♯4", "A4", "C5", "C6"]
    assert piano.note_frequency(69) == 440.0
    assert abs(piano.note_frequency(60) - 261.6256) < 0.001
    assert abs(piano.note_frequency(72) - 2 * piano.note_frequency(60)) < 1e-9
    for midi in (-1, 128, True, "60"):
        with pytest.raises(ValueError):
            piano.note_name(midi)


def test_piano_markup_two_octaves_and_controls():
    markup = piano.piano_html(id="piano-one", module_base="./pswb")
    # 既定は C4 から 2 オクターブ＋末尾の C6: 白鍵 15・黒鍵 10
    assert markup.count('class="piano-key piano-white"') == 15
    assert markup.count('class="piano-key piano-black"') == 10
    assert 'data-midi="60" data-note="C4" aria-label="C4" aria-pressed="false"' in markup
    assert 'data-midi="84" data-note="C6"' in markup
    assert 'import {Sfx} from "./pswb/js/sfx.js";' in markup
    assert "noteOn" in markup and "autoplay" not in markup
    for hook in ("data-piano-down", "data-piano-up", "data-piano-octave",
                 "data-piano-labels", "data-piano-sustain", "data-piano-volume",
                 "data-piano-status", 'role="group"', 'role="status"'):
        assert hook in markup
    # 音名ラベルは既定で表示、labels=False で最初から隠れる
    assert '<section id="piano-one" class="ui-piano" data-piano="' in markup
    hidden = piano.piano_html(id="piano-two", module_base="./pswb", labels=False, volume=0.25)
    assert 'class="ui-piano piano-labels-off"' in hidden
    assert 'value="25"' in hidden
    high = piano.piano_html(id="piano-high", module_base="./pswb", octaves=3, base_octave=6)
    config = json.loads(html.unescape(re.search(r'data-piano="([^"]+)"', high)[1]))
    assert config["shiftMax"] == 0 and config["baseMidi"] + 36 <= 127
    # 同じページの複数は同じモジュール文を共有する（#689）
    scripts = [piano.piano_html(id=f"piano-{n}", module_base="./pswb").split("<script", 1)[1]
               for n in ("a", "b")]
    assert scripts[0] == scripts[1]


def test_piano_validation():
    for kwargs in ({"octaves": 0}, {"octaves": 4}, {"octaves": True},
                   {"base_octave": 0}, {"base_octave": 7},
                   {"volume": -0.1}, {"volume": 1.1}, {"volume": True},
                   {"volume": float("nan")}, {"labels": "yes"},
                   {"module_base": 1}, {"title": ""}):
        with pytest.raises(ValueError):
            piano.piano_html(id="piano-x", **{"module_base": "./pswb", **kwargs})


def test_piano_pointer_keyboard_sustain_and_octave_in_node():
    """偽 DOM で結線を確かめる: マルチタッチ和音、PCキー、ペダル、オクターブ移動。"""
    node26() or pytest.skip("Node 26+ required")
    markup = piano.piano_html(id="piano-node", module_base="./pswb")
    script = markup.split('from "./pswb/js/sfx.js";', 1)[1].split("</script>", 1)[0]
    result = node_value(
        """
        const played = [], released = [], volumes = [];
        class Sfx {
          setVolume(v) { volumes.push(v); }
          init() {}
          noteOn({f}) { played.push(Math.round(f * 100) / 100);
            return {release: () => released.push(Math.round(f * 100) / 100)}; }
        }
        const el = (dataset = {}) => ({
          dataset, listeners: {}, textContent: "", checked: false, value: "70",
          classList: {set: new Set(),
            toggle(name, on) { on ? this.set.add(name) : this.set.delete(name); },
            contains(name) { return this.set.has(name); }},
          attrs: {}, setAttribute(k, v) { this.attrs[k] = v; },
          addEventListener(name, fn) { (this.listeners[name] ||= []).push(fn); },
          fire(name, event = {}) { for (const fn of this.listeners[name] || []) fn({preventDefault() {}, ...event}); },
          matches() { return false; }, contains() { return true; },
        });
        const keys = [];
        for (let midi = 60; midi <= 84; midi++) {
          const b = el({midi: String(midi), note: "N" + midi});
          b.closest = () => b;
          keys.push(b);
        }
        const keysBox = el();
        keysBox.querySelectorAll = () => keys;
        const parts = {"[data-piano-keys]": keysBox};
        for (const name of ["status", "octave", "sustain", "labels", "volume", "down", "up"])
          parts[`[data-piano-${name}]`] = el();
        const root = el({piano: JSON.stringify({baseMidi: 60, baseOctave: 4, volume: 0.7,
          shiftMin: -2, shiftMax: 2, keyMap: {a: 0, w: 1, s: 2, k: 12}})});
        root.querySelector = (key) => parts[key];
        root.dispatchEvent = () => true;
        globalThis.document = {querySelectorAll: () => [root], addEventListener() {},
          elementFromPoint: () => null, hidden: false};
        globalThis.CustomEvent = class { constructor(type, init) { this.type = type; this.detail = init.detail; } };
        """,
        """(() => {
          eval(data);
          const press = (midi, pointerId) =>
            keysBox.fire("pointerdown", {target: keys[midi - 60], pointerId});
          const lift = (pointerId) => keysBox.fire("pointerup", {pointerId});
          press(60, 1); press(64, 2); press(67, 3);          // マルチタッチの和音
          const chord = [...played];
          const pressed = [60, 64, 67].map((m) => keys[m - 60].attrs["aria-pressed"]);
          lift(1); lift(2); lift(3);
          const afterLift = [...released];
          root.fire("keydown", {key: "a", target: root});    // PCキー a = C4
          root.fire("keydown", {key: "a", target: root, repeat: true});
          root.fire("keyup", {key: "a", target: root});
          parts["[data-piano-sustain]"].checked = true;      // ペダル: 離しても残る
          press(62, 4); lift(4);
          const pedalled = released.length;
          parts["[data-piano-sustain]"].checked = false;
          parts["[data-piano-sustain]"].fire("change");
          const pedalUp = released.length;
          parts["[data-piano-up]"].fire("click");            // オクターブ上げて C5
          press(60, 5); lift(5);
          return {chord, pressed, afterLift, played, released, pedalled, pedalUp,
                  octave: parts["[data-piano-octave]"].textContent, volumes: volumes.slice(0, 1)};
        })()""",
        script)
    assert result["chord"] == [261.63, 329.63, 392.0]
    assert result["pressed"] == ["true", "true", "true"]
    assert result["afterLift"] == [261.63, 329.63, 392.0]
    # PCキーで C4 がもう一度だけ鳴り（repeat は無視）、ペダル中は離しても消えず、
    # ペダルを離すと消え、オクターブ上げ後は同じ鍵が C5 になる
    assert result["played"] == [261.63, 329.63, 392.0, 261.63, 293.66, 523.25]
    assert result["pedalled"] == 4 and result["pedalUp"] == 5
    assert result["released"][-1] == 523.25
    assert result["octave"] == "C5"
    assert result["volumes"] == [0.7]


def test_sfx_note_on_holds_until_release():
    """共有 sfx.js の持続音: release() まで止まらず、二度目の release は無効。"""
    node26() or pytest.skip("Node 26+ required")
    result = node_value(
        """
        let started = 0, stopped = 0;
        const param = () => ({value: 0, setValueAtTime() {}, setTargetAtTime() {},
                              exponentialRampToValueAtTime() {}, cancelScheduledValues() {}});
        const node = () => ({connect(n) { return n || node(); }, gain: param(),
                             frequency: param(), Q: param(), pan: param(), type: "",
                             buffer: null, playbackRate: param(),
                             start() { started++; }, stop() { stopped++; }});
        globalThis.window = globalThis;
        globalThis.document = {};
        globalThis.AudioContext = class {
          constructor() { this.state = "running"; this.currentTime = 0;
                          this.sampleRate = 48000; this.destination = node(); }
          async resume() {}
          async close() { this.state = "closed"; }
          createGain() { return node(); }
          createOscillator() { return node(); }
          createBufferSource() { return node(); }
          createBiquadFilter() { return node(); }
          createStereoPanner() { return node(); }
          createConvolver() { return node(); }
          createWaveShaper() { return node(); }
          createDynamicsCompressor() { return Object.assign(node(),
            {threshold: param(), knee: param(), ratio: param(),
             attack: param(), release: param()}); }
          createBuffer(ch, len) { return {getChannelData: () => new Float32Array(len)}; }
        };
        const m = await import("./js/sfx.js");
        """,
        """await (async () => {
          const sfx = new m.Sfx();
          const beforeInit = sfx.noteOn({f: 440});
          sfx.init();
          const voice = sfx.noteOn({f: 440, vol: 0.2});
          const heldWhilePlaying = [started > 0, stopped, sfx.held];
          voice.release(0.3);
          voice.release(0.3);
          const afterRelease = [stopped, sfx.held];
          await sfx.dispose();
          return {beforeInit, heldWhilePlaying, afterRelease, heldAfterDispose: sfx.held};
        })()""",
        None)
    assert result == {"beforeInit": None, "heldWhilePlaying": [True, 0, 1],
                      "afterRelease": [2, 0], "heldAfterDispose": 0}
