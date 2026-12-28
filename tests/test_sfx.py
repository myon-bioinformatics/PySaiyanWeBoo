"""sfx.js primitives: extraction boundaries and the Python composer."""
import pytest

import pysaiyanweboo as u
from pswlib import sources as sourceslib  # #710: split out of pysaiyanweboo.py
from support import node26, node_value


def test_sfx_module_is_primitives_only():
    js = sourceslib._JS["sfx.js"]
    for name in ("export class Sfx", "export function prepareGlass",
                 "export function breakGlass", "dispose()", "napCheck()",
                 "overBudget(", "_impulse(", "_route(", "_clink("):
        assert name in js
    # game-specific sounds, motif tables and upstream couplings stay out
    for absent in ("SwarmSfx", "readingMusic", "MOTIFS", "humStop",
                   "castDrone", "recordPlayer", "shepard"):
        assert absent not in js
    assert "Copyright (c) 2026 balaena01" in js
    assert "ace2f05c45c03162a3ccb73d67b9f8a412a8be68" in js


def test_python_sfx_values_use_shared_module():
    from pswlib import sfx

    markup = sfx.effect_html("glass", id="sfx-one", module_base="./pswb",
                             title="<glass>", volume=0.5)
    assert 'id="sfx-one" data-sfx-effect="glass"' in markup
    assert 'import {Sfx, prepareGlass, breakGlass} from "./pswb/js/sfx.js";' in markup
    assert "sfx.init()" in markup and "sfx.dispose()" in markup
    assert "autoplay" not in markup

    for effect in ("motif", "", None):
        with pytest.raises(ValueError):
            sfx.effect_html(effect, id="sfx-x", module_base="./pswb")
    for volume in (-0.1, 1.1, True, float("nan")):
        with pytest.raises(ValueError):
            sfx.effect_html(id="sfx-x", module_base="./pswb", volume=volume)


def test_sfx_lifecycle_gesture_dispose_reinit():
    """BTK-style lifecycle check in Node with a fake AudioContext:
    gesture init is idempotent, dispose releases, re-init starts clean."""
    node26() or pytest.skip("Node 26+ required")
    result = node_value(
        """
        let made = 0;
        const param = () => ({value: 0, setValueAtTime() {}, setTargetAtTime() {},
                              exponentialRampToValueAtTime() {}});
        const node = () => ({connect(n) { return n || node(); }, gain: param(),
                             frequency: param(), Q: param(), pan: param(),
                             type: "", buffer: null, playbackRate: param(),
                             start() {}, stop() {}});
        globalThis.window = globalThis;
        globalThis.AudioContext = class {
          constructor() { made++; this.state = "suspended"; this.currentTime = 0;
                          this.sampleRate = 48000; this.destination = node(); }
          async resume() { this.state = "running"; }
          async suspend() { this.state = "suspended"; }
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
          const before = sfx.soundState().state;
          sfx.init(); sfx.init();  // duplicate gesture init: one context
          const afterInit = [made, sfx.soundState().state];
          sfx.tone({f: 880, dur: 0.1, vol: 0.1});
          await sfx.dispose();
          const afterDispose = sfx.soundState().state;
          sfx.init();  // re-init after release
          const afterReinit = [made, sfx.soundState().state];
          await sfx.dispose();
          return {before, afterInit, afterDispose, afterReinit};
        })()""",
        None)
    assert result == {"before": "none", "afterInit": [1, "running"],
                      "afterDispose": "none", "afterReinit": [2, "running"]}


def test_composer_blocks_replay_until_stop_completes():
    """A deferred close must not start audio without a new gesture."""
    from pswlib.sfx import effect_html

    node26() or pytest.skip("Node 26+ required")
    markup = effect_html("tone", id="sfx-race", module_base="./pswb")
    script = markup.split('from "./pswb/js/sfx.js";', 1)[1].split("</script>", 1)[0]
    result = node_value(
        """
        const play = {disabled: false}, stop = {disabled: false}, status = {};
        const card = {dataset: {sfxEffect: 'tone', sfxValues: '{"f": 880}', sfxVolume: '0.7'},
          querySelector: key => ({
            '[data-sfx-play]': play, '[data-sfx-stop]': stop, '[data-sfx-status]': status
          })[key]
        };
        globalThis.document = {querySelectorAll: () => [card]};
        let release, opens = 0, closes = 0, sounds = 0;
        class Sfx {
          setVolume() { if (this.closed) throw Error('access to closed context'); }
          init() { opens++; }
          tone() { sounds++; }
          soundState() { return {state: 'running'}; }
          dispose() {
            this.closed = true;
            closes++;
            return new Promise(resolve => { release = resolve; });
          }
        }
        """,
        """await (async () => {
          eval(data);
          play.onclick();
          const pending = stop.onclick();
          const disabled = play.disabled && stop.disabled;
          play.onclick();
          await stop.onclick();
          release();
          await pending;
          const stopped = [opens, closes, sounds, status.textContent, play.disabled, stop.disabled];
          play.onclick();
          return {disabled, stopped, replayed: [opens, closes, sounds, status.textContent]};
        })()""",
        script)
    assert result == {"disabled": True, "stopped": [1, 1, 1, "stopped", False, False],
                      "replayed": [2, 1, 2, "running"]}


def test_python_sfx_params_edit_and_wav():
    """Declared values reach Play, ``edit`` shows them as fields, ``wav`` adds 💾 (offline render, then WAV)."""
    from pswlib import sfx

    markup = sfx.effect_html("tone", id="sfx-zap", module_base="./pswb", title="⚡",
                             params={"f": 1760, "f2": 220, "type": "sawtooth"}, edit=True, wav="zap.wav")
    assert 'import {Sfx, prepareGlass, breakGlass, renderSfx, wavBlob} from "./pswb/js/sfx.js";' in markup
    assert 'data-sfx-values="{&quot;f&quot;: 1760, &quot;f2&quot;: 220, &quot;type&quot;: &quot;sawtooth&quot;' in markup
    assert 'name="f" value="1760" data-sfx-param' in markup and "<option selected>sawtooth</option>" in markup
    assert "data-sfx-wav" in markup and '"zap.wav"' in markup and "renderSfx(" in markup
    plain = sfx.effect_html("clink", id="sfx-plain", module_base="./pswb")
    assert "data-sfx-param" not in plain.split("<script", 1)[0] and "data-sfx-wav" not in plain.split("<script", 1)[0]
    assert "renderSfx" not in plain

    for params in ({"base": 1}, {"f": float("inf")}, {"f": True}, {"type": "pulse"}, {"vol": "0.1"}, ["f"]):
        with pytest.raises(ValueError):
            sfx.effect_html("tone", id="sfx-x", module_base="./pswb", params=params)
    for wav in ("zap", "zap.mp3", ".wav", "../zap.wav", "ザップ.wav", "a b.wav", 1):
        with pytest.raises(ValueError):
            sfx.effect_html("tone", id="sfx-x", module_base="./pswb", wav=wav)


_FAKE_AUDIO = """
let started = 0;
const param = () => ({value: 0, setValueAtTime() {}, setTargetAtTime() {}, exponentialRampToValueAtTime() {}});
const node = () => ({connect(n) { return n || node(); }, gain: param(), frequency: param(), Q: param(), pan: param(),
                     type: "", buffer: null, playbackRate: param(), start() { started++; }, stop() {}});
globalThis.AudioBuffer = class {
  constructor({numberOfChannels, length}) { this.data = Array.from({length: numberOfChannels}, () => new Float32Array(length)); }
  getChannelData(c) { return this.data[c]; }
};
globalThis.OfflineAudioContext = class {
  constructor(channels, length, sampleRate) { Object.assign(this, {channels, length, sampleRate}); this.state = "suspended";
                                             this.currentTime = 0; this.destination = node(); }
  async startRendering() { return {channels: this.channels, length: this.length, sampleRate: this.sampleRate, started}; }
  createGain() { return node(); }
  createOscillator() { return node(); }
  createBufferSource() { return node(); }
  createBiquadFilter() { return node(); }
  createStereoPanner() { return node(); }
  createConvolver() { return node(); }
  createWaveShaper() { return node(); }
  createDynamicsCompressor() { return Object.assign(node(), {threshold: param(), knee: param(), ratio: param(),
                                                             attack: param(), release: param()}); }
  createBuffer(ch, len) { return {getChannelData: () => new Float32Array(len)}; }
};
const m = await import("./js/sfx.js");
"""


def test_render_sfx_offline_without_gesture_or_speakers():
    """renderSfx schedules on an OfflineAudioContext (still 'suspended' before rendering) and resolves to its buffer."""
    node26() or pytest.skip("Node 26+ required")
    result = node_value(_FAKE_AUDIO, """await (async () => {
          const tone = await m.renderSfx(s => s.tone({f: 880, dur: 0.1, vol: 0.1}), {seconds: 0.5, sampleRate: 8000});
          const glass = await m.renderSfx(s => m.breakGlass(s, 1, 0));
          return {tone, glass};
        })()""")
    assert result["tone"] == {"channels": 2, "length": 4000, "sampleRate": 8000, "started": 1}
    assert result["glass"]["length"] == 3 * 44100 and result["glass"]["started"] > 1


def test_wav_blob_matches_python_pcm():
    """wavBlob writes the 16-bit PCM WAV Python's wave module writes for the same clamped, scaled samples."""
    import io
    import wave

    node26() or pytest.skip("Node 26+ required")
    left, right = [0, 0.25, -0.5, 1.0, -1.0, 2.0], [0.125, -0.25, 0.5, -2.0, 0, 1.0]
    got = node_value("const m = await import('./js/sfx.js');", """await (async () => {
          const buffer = {numberOfChannels: 2, length: 6, sampleRate: 22050,
                          getChannelData: c => Float32Array.from(data[c])};
          const blob = m.wavBlob(buffer);
          return {type: blob.type, bytes: [...new Uint8Array(await blob.arrayBuffer())]};
        })()""", [left, right])
    quantized = lambda v: min(32767, round(max(-1.0, min(1.0, v)) * 32768))
    out = io.BytesIO()
    with wave.open(out, "wb") as handle:
        handle.setnchannels(2)
        handle.setsampwidth(2)
        handle.setframerate(22050)
        handle.writeframes(b"".join(quantized(v).to_bytes(2, "little", signed=True)
                                    for pair in zip(left, right) for v in pair))
    assert got == {"type": "audio/wav", "bytes": list(out.getvalue())}


def test_cards_on_one_page_share_one_script_and_keep_their_own_values():
    """🧹 #689: every card of a kind runs the same module text; whichever copy runs first binds each card once, with its own values."""
    from pswlib.sfx import effect_html

    node26() or pytest.skip("Node 26+ required")
    cards = [effect_html("tone", id="c-tone", module_base="./pswb", params={"f": 440}, volume=0.25),
             effect_html("clink", id="c-clink", module_base="./pswb")]
    scripts = [card.split("<script", 1)[1] for card in cards]
    assert scripts[0] == scripts[1] and effect_html("tone", id="c-wav", module_base="./pswb", wav="t.wav").split("<script", 1)[1] != scripts[0]
    script = scripts[0].split('from "./pswb/js/sfx.js";', 1)[1].split("</script>", 1)[0]
    result = node_value(
        """
        const played = [];
        const card = (effect, values, volume) => {
          const parts = {'[data-sfx-play]': {}, '[data-sfx-stop]': {}, '[data-sfx-status]': {}};
          return {dataset: {sfxEffect: effect, sfxValues: JSON.stringify(values), sfxVolume: String(volume)},
                  querySelector: key => parts[key], parts};
        };
        const cards = [card('tone', {f: 440}, 0.25), card('clink', {base: 2600}, 0.7)];
        globalThis.document = {querySelectorAll: () => cards.filter(c => !('sfxBound' in c.dataset))};
        class Sfx {
          setVolume(v) { this.v = v; }
          init() {}
          tone(o) { played.push(['tone', o.f, this.v]); }
          _clink(o) { played.push(['clink', o.base, this.v]); }
          soundState() { return {state: 'running'}; }
        }
        """,
        """(() => { eval(data); eval(data); for (const c of cards) c.parts['[data-sfx-play]'].onclick(); return played; })()""",
        script)
    assert result == [["tone", 440, 0.25], ["clink", 2600, 0.7]]


def test_one_web_audio_implementation():
    """#602: sfx.js is the one place that builds Web Audio nodes; pswlib pages (the sensory face's 🔊) import it."""
    from pathlib import Path

    from support import ROOT

    owners = {name for name, js in sourceslib._JS.items() if "createOscillator" in js or "AudioContext" in js}
    assert owners == {"sfx.js"}
    for path in sorted((ROOT / "pswlib").glob("*.py")):
        text = path.read_text(encoding="utf-8")
        assert "createOscillator" not in text and "AudioContext" not in text, path.name


def test_ready_opens_inside_the_tap_and_reports_live():
    """``Sfx.ready()``: init in the gesture, wait for a suspended context to run → true; no Web Audio → false, no ctx."""
    node26() or pytest.skip("Node 26+ required")
    result = node_value(_FAKE_AUDIO.replace("globalThis.OfflineAudioContext = class {", """
let resumes = 0;
globalThis.window = globalThis;
globalThis.document = {};
globalThis.AudioContext = class {
  constructor() { this.state = "suspended"; this.currentTime = 0; this.sampleRate = 8000; this.destination = node(); }
  resume() { resumes++; return new Promise(r => setTimeout(() => { this.state = "running"; r(); }, 20)); }
  async close() { this.state = "closed"; }
  createGain() { return node(); }
  createOscillator() { return node(); }
  createBufferSource() { return node(); }
  createBiquadFilter() { return node(); }
  createStereoPanner() { return node(); }
  createConvolver() { return node(); }
  createWaveShaper() { return node(); }
  createDynamicsCompressor() { return Object.assign(node(), {threshold: param(), knee: param(), ratio: param(),
                                                             attack: param(), release: param()}); }
  createBuffer(ch, len) { return {getChannelData: () => new Float32Array(len)}; }
};
globalThis.OfflineAudioContext = class {""", 1), """await (async () => {
          const sfx = new m.Sfx();
          const live = await sfx.ready();
          sfx.tone({f: 440, dur: 0.18, vol: 0.08, wet: 0});
          const played = started;
          const state = sfx.soundState().state;
          await sfx.dispose();
          const Saved = globalThis.AudioContext;
          delete globalThis.AudioContext;
          const none = new m.Sfx();
          const absent = [await none.ready(), none.ctx];
          globalThis.AudioContext = Saved;
          return {live, played: played > 0, state, resumed: resumes > 0, absent};
        })()""")
    assert result == {"live": True, "played": True, "state": "running", "resumed": True, "absent": [False, None]}
