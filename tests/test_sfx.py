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


def test_waveform_codec_stores_binary_and_only_transports_base64():
    """One injected provider transport for speech ranges and original imported WAV; this double is deliberately not a codec."""
    node26() or pytest.skip("Node 26+ required")
    result = node_value("const m = await import('./js/sfx.js');", r"""await (async()=>{
        const digest=async bytes=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),n=>n.toString(16).padStart(2,'0')).join('');
        const b64=bytes=>btoa(String.fromCharCode(...bytes));
        const un64=text=>Uint8Array.from(atob(text),c=>c.charCodeAt(0));
        const buffer={numberOfChannels:2,length:64,sampleRate:24000,
          getChannelData:c=>Float32Array.from({length:64},(_,n)=>((n+c)%8-4)/8)};
        const raw=new Uint8Array(await m.wavBlob(buffer).arrayBuffer()),sha=await digest(raw),calls=[];
        let original, badPack=false, badRestore=false;
        const provider=async([module,name],...args)=>{
          if(module!=='talkcompress')throw Error('provider');
          calls.push(name);
          if(name==='pack_waveform_json'){
            if(b64(raw)!==args[0])throw Error('source');
            const storage={schema:'talkcompress-waveform-json/1',receipt_b64:btoa('{}'),parts:{source:sha},
              objects:{[sha]:{encoding:'raw',bytes:raw.length,stored_bytes:raw.length,stored_sha256:sha,b64:b64(raw)}}};
            original=JSON.stringify(storage);const size=new TextEncoder().encode(original).length;
            return {storage,source_bytes:raw.length,source_sha256:badPack?'0'.repeat(64):sha,stored_bytes:size,identity_stored_bytes:size,meta:{format:'wav'},method:'identity'};
          }
          if(name!=='restore_waveform_json'||JSON.stringify(args[0])!==original)throw Error('transport changed');
          const options=args[1];
          if(options.expected_source_sha256!==sha)throw Error('identity');
          if(Object.hasOwn(options,'start')){
            const pcm=raw.slice(44+4*options.start,44+4*options.stop);
            return {pcm_b64:b64(pcm),source_sha256:sha,slice_sha256:badRestore?'0'.repeat(64):await digest(pcm),
              source_sha256_verified:true,encoded_sha256_verified:true,start:options.start,stop:options.stop};
          }
          return {raw_b64:b64(raw),source_sha256:sha,source_sha256_verified:true,encoded_sha256_verified:true};
        };
        const codec=m.waveformCodec(provider),before=calls.length,packed=await codec.pack(raw);
        const bytes=packed.storage.objects[sha].body;
        const storageOnly=bytes instanceof Uint8Array&&packed.storage.receipt instanceof Uint8Array&&
          !Object.hasOwn(packed.storage.objects[sha],'b64')&&!Object.hasOwn(packed.storage,'receipt_b64')&&packed.storedBytes<packed.transportBytes;
        const whole=await codec.restore(packed.storage,{expected_source_sha256:sha});
        const range=await codec.restore(packed.storage,{start:2,stop:5,expected_source_sha256:sha});
        const refused=[];
        badPack=true;try{await codec.pack(raw)}catch(error){refused.push(error.message)}
        badRestore=true;try{await codec.restore(packed.storage,{start:2,stop:5,expected_source_sha256:sha})}catch(error){refused.push(error.message)}
        return {before,storageOnly,whole:packed.sourceSha256Verified&&b64(whole.raw)===b64(raw),range:range.sliceSha256Verified&&b64(range.pcm)===b64(raw.slice(52,64)),
          calls,refused};
    })()""")
    assert result["before"] == 0 and result["storageOnly"] and result["whole"] and result["range"]
    assert result["calls"] == ["pack_waveform_json", "restore_waveform_json", "restore_waveform_json",
                               "pack_waveform_json", "restore_waveform_json"]
    assert result["refused"] == ["waveform source receipt mismatch", "waveform slice receipt mismatch"]


# Shared by Node and the actual engine lanes; no simulated deflate or speech.
NATIVE_OPAQUE_PROBE = r"""async m=>{
  const codec=m.nativeOpaqueWaveformCodec(),digest=async bytes=>Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",bytes)),
    n=>n.toString(16).padStart(2,"0")).join("");
  const same=(a,b)=>a.length===b.length&&a.every((x,i)=>x===b[i]),utf8=x=>new TextEncoder().encode(JSON.stringify(x)).byteLength;
  let state=0x12345678;const noise=Uint8Array.from({length:68652},()=>{state^=state<<13;state^=state>>>17;state^=state<<5;return state&255});
  const input=Uint8Array.from({length:68652},(_,n)=>n%31),packed=await codec.pack(input),sha=await digest(input);
  const options={expected_source_sha256:sha},storage=packed.storage,row=storage.objects[sha];
  const restored=await codec.restore(storage,options),short=await codec.pack(new Uint8Array([1,2,3])),random=await codec.pack(noise);
  const expectedReceipt={schema:"talkcompress-waveform/1",method:"identity",bytes:input.length,sha256:sha,
    parts:{source:sha},meta:{format:"opaque",sample_width:null,channels:null,sample_rate:null,signed:null,frames:null,period_frames:null},numeric:null};
  const base64=bytes=>{let s="";for(let i=0;i<bytes.length;i+=16384)s+=String.fromCharCode(...bytes.subarray(i,i+16384));return btoa(s)};
  const {body,...meta}=row,transport={schema:storage.schema,receipt_b64:base64(storage.receipt),parts:storage.parts,
    objects:{[sha]:{...meta,b64:base64(body)}}};
  const logical={...storage,receipt:null,objects:{[sha]:{...meta,body:null}}};
  const rejected=[];async function reject(value,opt=options){
    try{await codec.restore(value,opt);rejected.push(false)}catch{rejected.push(true)}
  }
  await reject(storage,{expected_source_sha256:"0".repeat(64)});
  await reject(storage,{expected_source_sha256:sha,start:0,stop:1});
  await reject(storage,{});
  await reject({...storage,receipt:new Uint8Array([...storage.receipt,32])});
  const bad=structuredClone(storage);bad.objects[sha].body[0]^=1;await reject(bad);
  const wrongSize=structuredClone(storage);wrongSize.objects[sha].bytes++;await reject(wrongSize);
  // A rehashed malformed encoded object must still fail; the encoded digest
  // alone cannot prove exactly one valid member with the expected source.
  if(row.encoding==="deflate")for(const wrong of [body.slice(0,-1),new Uint8Array([...body,0]),new Uint8Array([...body,...body]),
    new Uint8Array([...body,0x78,0x9c,3,0,0,0,0,1])]){
    const bad=structuredClone(storage);Object.assign(bad.objects[sha],{body:wrong,stored_bytes:wrong.length,stored_sha256:await digest(wrong)});
    await reject(bad);
  }
  if(row.encoding==="deflate"){
    // Both members decode to the independently expected complete source and
    // fit its declared size. Only strict single-member semantics may refuse.
    const doubleRaw=new Uint8Array([...input,...input]),doubleSha=await digest(doubleRaw),doubleBody=new Uint8Array([...body,...body]);
    const doubleReceipt=new TextEncoder().encode(JSON.stringify({...expectedReceipt,bytes:doubleRaw.length,
      sha256:doubleSha,parts:{source:doubleSha}}));
    await reject({schema:storage.schema,receipt:doubleReceipt,parts:{source:doubleSha},objects:{
      [doubleSha]:{encoding:"deflate",bytes:doubleRaw.length,stored_bytes:doubleBody.length,stored_sha256:await digest(doubleBody),body:doubleBody}
    }},{expected_source_sha256:doubleSha});
  }
  // Direct callers may supply accessors rather than structured-cloned data.
  // A forged short receipt cannot be validated using one size and restored
  // using a different value returned by a subsequent property access.
  const tampered=structuredClone(short.storage),tinySha=short.sourceSha256,tiny=JSON.parse(new TextDecoder().decode(tampered.receipt));
  tiny.bytes=1;tampered.receipt=new TextEncoder().encode(JSON.stringify(tiny));
  let reads=0;Object.defineProperty(tampered.objects[tinySha],"bytes",{enumerable:true,get(){return ++reads<=4?1:3}});
  await reject(tampered,{expected_source_sha256:tinySha});
  class Liar extends Uint8Array {get byteLength(){return 1}}
  const lyingBody=structuredClone(short.storage);lyingBody.objects[tinySha].body=new Liar(lyingBody.objects[tinySha].body);
  lyingBody.objects[tinySha].stored_bytes=1;await reject(lyingBody,{expected_source_sha256:tinySha});
  const lyingReceipt=structuredClone(storage);lyingReceipt.receipt[0]^=1;lyingReceipt.receipt.every=()=>true;
  await reject(lyingReceipt);
  let oversize=false,lyingOversize=false;try{await codec.pack(new Uint8Array(16*1024*1024))}catch{oversize=true}
  try{await codec.pack(new Liar(16*1024*1024))}catch{lyingOversize=true}
  const transportExact=packed.transportBytes===utf8(transport)&&packed.storedBytes===utf8(logical)+body.byteLength+storage.receipt.byteLength;
  return {compressed:row.encoding==="deflate",size:packed.storedBytes,identity:packed.identityStoredBytes,
    exact:same(restored.raw,input)&&restored.source_sha256_verified&&restored.encoded_sha256_verified,
    receipt:new TextDecoder().decode(storage.receipt)===JSON.stringify(expectedReceipt),
    rawFallback:short.storage.objects[short.sourceSha256].encoding==="raw"&&random.storage.objects[random.sourceSha256].encoding==="raw",
    transportExact,oversize,lyingOversize,rejected};
}"""


def test_native_opaque_waveform_uses_same_verified_identity():
    """Native CompressionStream only; exact opaque receipt and complete cost."""
    node26() or pytest.skip("Node 26+ required")
    result=node_value("const m=await import('./js/sfx.js');", f"await ({NATIVE_OPAQUE_PROBE})(m)")
    assert result["compressed"] and result["size"] < result["identity"]
    assert all(result[key] for key in ("exact", "receipt", "rawFallback", "transportExact", "oversize", "lyingOversize"))
    assert result["rejected"] == [True]*14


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
