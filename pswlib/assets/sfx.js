
// Procedural sound-effect primitives: gesture-safe WebAudio lifecycle (iOS
// resume/interrupted recovery, stuck-clock rebuild), idle nap, voice budget,
// generated reverb, tone/noise/clink voices, and a pre-rendered glass break.
// Extracted from balaena01/crunch-code at ace2f05c45c03162a3ccb73d67b9f8a412a8be68
// (web/js/audio.js Sfx core + web/js/ultimate/glass-sound.js); game-specific
// sounds, motif tables and the upstream game couplings are not included.
// Copyright (c) 2026 balaena01. MIT License (see vendor/crunch-code-LICENSE).
const BASE = 261.63; // C4
const hz = (semi) => BASE * Math.pow(2, semi / 12);
const NAP_AFTER = 10;
const jitter = (amt = 0.06) => 1 + (Math.random() - 0.5) * 2 * amt;

export class Sfx {
  constructor() {
    this.ctx = null;
    this.volume = 0.7;
    this.muted = false;
    this.last = new Map();
    this.nap = 'awake'; // 'awake' | 'asleep' (suspended by napCheck) | 'waking' (resume() asked for)
    this.lastSoundAt = 0;
    this.napOk = () => true;
    this.napTimer = 0;
    this.resumeAskedAt = 0; // when a tap first asked a suspended context to resume (init); 0 once it runs
  }

  // every 2 s: suspend the context when nothing has sounded for NAP_AFTER seconds (see NAP_AFTER)
  napCheck() {
    const ctx = this.ctx;
    if (ctx && this.nap === 'asleep' && ctx.state === 'running') this.nap = 'awake'; // resumed by a tap (init) or the sound test
    if (!ctx || this.nap !== 'awake' || ctx.state !== 'running' || typeof ctx.suspend !== 'function') return;
    if (this.held) return; // a held sound (caller-set) keeps the context awake
    if (performance.now() - this.lastSoundAt < NAP_AFTER * 1000 || !this.napOk()) return;
    this.nap = 'asleep';
    this.resumeAskedAt = 0;
    this.clockMark = null; // the clock stops on purpose: not a stuck clock (clockStuck)
    ctx.suspend().catch(() => (this.nap = 'awake'));
  }

  // a sound is being made while the context naps: resume it (the sound waits on the stopped clock)
  wake() {
    const ctx = this.ctx;
    this.nap = 'waking';
    ctx
      .resume()
      .then(() => {
        this.nap = 'awake';
        this.clockMark = { wall: performance.now(), audio: ctx.currentTime };
      })
      .catch(() => (this.nap = 'awake'));
  }

  // Called on every tap / key. iPhone (Safari / home-screen app) needs three things:
  //   - resume() from a gesture iOS counts (touchend / click, not touchstart / pointerdown: main.js listens to both)
  //   - every state other than "running" resumed: iOS leaves a context "interrupted" (not "suspended") after the
  //     app was in the background, a call or another app's sound, and the old check never resumed that one
  //   - a context that says "running" but whose clock stopped (seen on iOS after an audio route change) is
  //     closed and built again
  // A one-sample silent sound is played in the gesture too, the usual way to open iOS audio.
  init() {
    this.lastSoundAt = performance.now(); // a tap or a key: something may sound now, no nap right after it
    if (this.ctx) {
      const st = this.ctx.state;
      if (st === 'closed') {
        this.rebuild();
        return;
      }
      if (st !== 'running') {
        // still "suspended" more than 2 s after an earlier tap asked for resume(): that context does not resume (seen in
        // headless Chrome on a Windows runner after a reload). A new one, inside this tap. ("interrupted" waits: iOS
        // gives it back after a call.)
        const asked = this.resumeAskedAt;
        if (st === 'suspended' && asked && performance.now() - asked > 2000) {
          this.rebuild();
          return;
        }
        if (!asked) this.resumeAskedAt = performance.now();
        if (this.nap === 'asleep') this.wake();
        else this.ctx.resume().catch(() => {});
        this.unlockTick();
      } else if (this.clockStuck()) this.rebuild();
      else this.clockMark = { wall: performance.now(), audio: this.ctx.currentTime };
      return;
    }
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return;
    const ctx = (this.ctx = new AC());
    this.nap = 'awake';
    this.resumeAskedAt = 0;
    // running again: the next suspended state (a nap, the background) starts a new count for init()
    ctx.addEventListener?.('statechange', () => {
      if (ctx.state === 'running' && this.ctx === ctx) this.resumeAskedAt = 0;
    });
    if (!this.napTimer && typeof document !== 'undefined') this.napTimer = setInterval(() => this.napCheck(), 2000);
    this._build();
    if (ctx.state !== 'running') ctx.resume().catch(() => {});
    this.unlockTick();
  }

  // the signal chain on this.ctx (a live context from init, or renderSfx's offline one)
  _build() {
    // Signal chain built for weight:
    //   bus ─┬─ dry ────────────────────────────────┐
    //        └─ mids (bandpass) → tanh saturation ──┴→ master → low shelf (body) → presence
    //                                                         → glue compressor → limiter → out
    // Parallel saturation adds harmonics to thin sounds without muddying the low end;
    // the low shelf + sub layers give hits their weight; the limiter keeps big wins clean.
    const ctx = this.ctx;
    this.bus = ctx.createGain();
    this.master = ctx.createGain();
    this.master.gain.value = this.muted ? 0 : this.volume;
    this.bus.connect(this.master);
    const satIn = ctx.createBiquadFilter();
    satIn.type = 'bandpass';
    satIn.frequency.value = 650;
    satIn.Q.value = 0.55;
    const shaper = ctx.createWaveShaper();
    shaper.curve = this._satCurve(3.2);
    shaper.oversample = '2x';
    const satOut = ctx.createGain();
    satOut.gain.value = 0.24;
    this.bus.connect(satIn).connect(shaper).connect(satOut).connect(this.master);
    const body = ctx.createBiquadFilter();
    body.type = 'lowshelf';
    body.frequency.value = 130;
    body.gain.value = 5;
    const presence = ctx.createBiquadFilter();
    presence.type = 'peaking';
    presence.frequency.value = 3200;
    presence.Q.value = 0.8;
    presence.gain.value = 1.5;
    const glue = ctx.createDynamicsCompressor();
    glue.threshold.value = -18;
    glue.knee.value = 8;
    glue.ratio.value = 3;
    glue.attack.value = 0.006;
    glue.release.value = 0.18;
    const limit = ctx.createDynamicsCompressor();
    limit.threshold.value = -2.5;
    limit.knee.value = 0;
    limit.ratio.value = 20;
    limit.attack.value = 0.001;
    limit.release.value = 0.08;
    this.master.connect(body).connect(presence).connect(glue).connect(limit).connect(ctx.destination);
    // darker, longer room so big moments have a tail
    this.verb = ctx.createConvolver();
    this.verb.buffer = this._impulse(2.8, 2.8);
    const verbTone = ctx.createBiquadFilter();
    verbTone.type = 'lowpass';
    verbTone.frequency.value = 5200;
    const verbOut = ctx.createGain();
    verbOut.gain.value = 0.34;
    this.verb.connect(verbTone).connect(verbOut).connect(this.master);
    this.noiseBuf = this._noiseBuffer(2);
  }

  // a silent one-sample sound, played inside the gesture (opens audio on iOS); also notes the clock
  unlockTick() {
    const ctx = this.ctx;
    if (!ctx) return;
    try {
      const src = ctx.createBufferSource();
      src.buffer = ctx.createBuffer(1, 1, ctx.sampleRate);
      src.connect(ctx.destination);
      src.start(0);
    } catch {
      /* not now */
    }
    this.clockMark = { wall: performance.now(), audio: ctx.currentTime };
  }

  // "running" but the audio clock has not moved for more than a second of wall time
  clockStuck() {
    const m = this.clockMark;
    if (!m || !this.ctx) return false;
    const wall = (performance.now() - m.wall) / 1000;
    return wall > 1.2 && this.ctx.currentTime - m.audio < 0.05;
  }

  // a new context and signal chain (the old one closed or stuck)
  rebuild() {
    const old = this.ctx;
    this.ctx = null;
    if (old && old.state !== 'closed' && typeof old.close === 'function') Promise.resolve(old.close()).catch(() => {});
    this.init();
  }

  // OPTIONS → SOUND: what the sound is doing now, read without starting anything.
  // state: 'none' (no tap yet) | 'running' | 'suspended' | 'interrupted' (iOS) | 'closed'
  soundState() {
    // a nap (NAP_AFTER) is this page's own pause, not the browser's: the next sound plays, so it reads as running
    const state = this.ctx ? (this.nap !== 'awake' ? 'running' : this.ctx.state) : 'none';
    return { state, muted: !!this.muted, volume: this.volume };
  }

  // Inside a tap: opens the sound (init), waits up to 0.8 s for the context to run → whether a sound made now plays (live).
  // false with no ctx: this browser has no Web Audio. The one way a page outside Sfx asks for sound (#602).
  async ready() {
    this.init();
    const ctx = this.ctx;
    if (!ctx) return false;
    if (ctx.state !== 'running') await Promise.race([ctx.resume().catch(() => {}), new Promise((r) => setTimeout(r, 800))]);
    return this.live;
  }

  // OPTIONS → SOUND "Play a test sound": opens the sound inside the tap (init), waits up to 0.8 s for the
  // context to run, then plays two short notes at the master volume → soundState() after it
  async testSound() {
    if ((await this.ready()) && this.volume > 0) {
      this.tone({ f: hz(12), type: 'triangle', dur: 0.22, vol: 0.14, wet: 0.15 });
      this.tone({ t: 0.2, f: hz(19), type: 'triangle', dur: 0.35, vol: 0.14, wet: 0.25 });
    }
    return this.soundState();
  }

  // Only schedule while the context is actually running; otherwise sounds
  // queued during an autoplay block would all fire at once on resume.
  // A context that naps (NAP_AFTER) counts as running: a sound made then wakes it (_route) and plays from its start.
  get live() {
    return !!this.ctx && !this.muted && (this.offline || this.ctx.state === 'running' || this.nap !== 'awake');
  }

  setVolume(v) {
    this.volume = v;
    if (this.master) this.master.gain.setTargetAtTime(this.muted ? 0 : v, this.ctx.currentTime, 0.03);
  }

  setMuted(m) {
    this.muted = m;
    if (this.master) this.master.gain.setTargetAtTime(m ? 0 : this.volume, this.ctx.currentTime, 0.03);
  }

  // Voice budget: big moments can schedule thousands of nodes. Past a soft cap, quiet layers
  // (texture, ticks) are skipped first; past the hard cap only loud, important sounds play.
  track(node) {
    this.active = (this.active || 0) + 1;
    node.onended = () => {
      this.active--;
    };
  }

  overBudget(vol) {
    const n = this.active || 0;
    return (n > 280 && vol < 0.06) || (n > 420 && vol < 0.15) || n > 600;
  }

  // rate limiter so streams of events stay pleasant
  gate(key, ms) {
    const now = performance.now();
    if (now - (this.last.get(key) || 0) < ms) return false;
    this.last.set(key, now);
    return true;
  }

  _impulse(seconds, decay) {
    const ctx = this.ctx;
    const len = Math.floor(ctx.sampleRate * seconds);
    const buf = ctx.createBuffer(2, len, ctx.sampleRate);
    for (let c = 0; c < 2; c++) {
      const d = buf.getChannelData(c);
      for (let i = 0; i < len; i++) d[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / len, decay);
    }
    return buf;
  }

  _satCurve(k) {
    const n = 1024;
    const curve = new Float32Array(n);
    const norm = Math.tanh(k);
    for (let i = 0; i < n; i++) {
      const x = (i / (n - 1)) * 2 - 1;
      curve[i] = Math.tanh(k * x) / norm;
    }
    return curve;
  }

  _noiseBuffer(seconds) {
    const ctx = this.ctx;
    const len = Math.floor(ctx.sampleRate * seconds);
    const buf = ctx.createBuffer(1, len, ctx.sampleRate);
    const d = buf.getChannelData(0);
    for (let i = 0; i < len; i++) d[i] = Math.random() * 2 - 1;
    return buf;
  }

  _route(node, wet, pan) {
    const ctx = this.ctx;
    // every sound passes here: it counts as sound now (NAP_AFTER), and wakes a napping context
    this.lastSoundAt = performance.now();
    if (this.nap === 'asleep') this.wake();
    let out = node;
    if (pan && ctx.createStereoPanner) {
      const p = ctx.createStereoPanner();
      p.pan.value = Math.max(-1, Math.min(1, pan));
      node.connect(p);
      out = p;
    }
    out.connect(this.bus);
    if (wet > 0) {
      const s = ctx.createGain();
      s.gain.value = wet;
      out.connect(s).connect(this.verb);
    }
  }

  tone({ f = 440, f2 = 0, type = 'sine', t = 0, dur = 0.15, vol = 0.2, a = 0.004, wet = 0.15, pan = 0 }) {
    if (!this.live || this.overBudget(vol)) return;
    const ctx = this.ctx;
    const t0 = ctx.currentTime + t;
    const o = ctx.createOscillator();
    o.type = type;
    o.frequency.setValueAtTime(f, t0);
    if (f2) o.frequency.exponentialRampToValueAtTime(Math.max(20, f2), t0 + dur);
    const g = ctx.createGain();
    g.gain.setValueAtTime(0.0001, t0);
    g.gain.exponentialRampToValueAtTime(Math.max(0.0002, vol), t0 + a);
    g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
    o.connect(g);
    this._route(g, wet, pan);
    o.start(t0);
    o.stop(t0 + dur + 0.05);
    this.track(o);
  }

  // a held note (the virtual piano): attack, decay to a sustain level, and
  // silence only when the returned voice's release() is called (its envelope
  // then falls over `seconds`). Fundamental plus a quiet octave partial, no
  // samples. Returns null when nothing can sound now (not live / over budget).
  // Held voices keep the context awake (napCheck reads this.held).
  noteOn({ f = 440, type = 'triangle', vol = 0.2, wet = 0.15, pan = 0 } = {}) {
    if (!this.live || this.overBudget(vol)) return null;
    const ctx = this.ctx;
    const t0 = ctx.currentTime;
    const g = ctx.createGain();
    g.gain.setValueAtTime(0.0001, t0);
    g.gain.exponentialRampToValueAtTime(Math.max(0.0002, vol), t0 + 0.005);
    g.gain.setTargetAtTime(Math.max(0.0002, vol * 0.55), t0 + 0.005, 0.35);
    const oscillators = [1, 2].map((partial) => {
      const o = ctx.createOscillator();
      o.type = type;
      o.frequency.setValueAtTime(f * partial, t0);
      if (partial === 1) o.connect(g);
      else {
        const quiet = ctx.createGain();
        quiet.gain.value = 0.3;
        o.connect(quiet).connect(g);
      }
      o.start(t0);
      this.track(o);
      return o;
    });
    this._route(g, wet, pan);
    this.held = (this.held || 0) + 1;
    let released = false;
    return {
      release: (seconds = 0.3) => {
        if (released) return;
        released = true;
        this.held = Math.max(0, (this.held || 1) - 1);
        const t = ctx.currentTime;
        try {
          g.gain.cancelScheduledValues(t);
          g.gain.setTargetAtTime(0.0001, t, Math.max(0.01, seconds / 3));
          for (const o of oscillators) o.stop(t + seconds + 0.1);
        } catch {
          /* the context is already gone */
        }
      },
    };
  }

  noise({ t = 0, dur = 0.05, vol = 0.2, type = 'bandpass', f = 2000, f2 = 0, q = 1, a = 0.002, wet = 0.1, pan = 0 }) {
    if (!this.live || this.overBudget(vol)) return;
    const ctx = this.ctx;
    const t0 = ctx.currentTime + t;
    const src = ctx.createBufferSource();
    src.buffer = this.noiseBuf;
    const flt = ctx.createBiquadFilter();
    flt.type = type;
    flt.frequency.setValueAtTime(f, t0);
    if (f2) flt.frequency.exponentialRampToValueAtTime(Math.max(20, f2), t0 + dur);
    flt.Q.value = q;
    const g = ctx.createGain();
    g.gain.setValueAtTime(0.0001, t0);
    g.gain.exponentialRampToValueAtTime(Math.max(0.0002, vol), t0 + a);
    g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
    src.connect(flt).connect(g);
    this._route(g, wet, pan);
    src.start(t0, Math.random() * 1.5);
    this.track(src);
    src.stop(t0 + dur + 0.05);
  }

  _clink({ t = 0, base = 2600, vol = 0.05, decay = 0.22, pan = 0, partials = 5, wet = 0.18 }) {
    const R = [1, 1.071, 2.49, 2.68, 4.4];
    const A = [1, 0.75, 0.5, 0.35, 0.2];
    const D = [1, 0.85, 0.5, 0.45, 0.28];
    for (let i = 0; i < partials; i++) {
      this.tone({ t, f: base * R[i] * jitter(0.006), dur: decay * D[i], vol: vol * A[i], a: 0.0015, wet, pan });
    }
    this.noise({ t, dur: 0.009, vol: vol * 1.4, type: 'bandpass', f: Math.min(9000, base * 1.3), q: 2, wet: 0.03, pan });
  }

  // pitch ladder that climbs while pickups keep coming (Peggle / Balatro style)

  // stop and release: clear the nap timer and close the context; init() can start again
  dispose() {
    if (this.napTimer) { clearInterval(this.napTimer); this.napTimer = 0; }
    const ctx = this.ctx;
    this.ctx = null;
    this.nap = 'awake';
    this.active = 0;
    this.held = 0;
    if (ctx && ctx.state !== 'closed' && typeof ctx.close === 'function')
      return Promise.resolve(ctx.close()).catch(() => {});
    return Promise.resolve();
  }
}

// Bake the fracture and all the rebounds into one stereo voice before play.
// Use a private seed so preparing the sound never advances the game's RNG.
const rate=32000, length=Math.ceil(rate*.68);
let crash;

// A damped oscillator only needs two previous samples.
function ring(left,right,start,hz,life,l,r) {
  const w=2*Math.PI*hz/rate, damp=Math.exp(-1/life);
  const a=2*damp*Math.cos(w), b=damp*damp;
  let last=0, v=Math.sin(w);
  const end=Math.min(length,start+Math.ceil(6*life));
  for (let i=start;i<end;i++) {
    left[i]+=l*v;
    right[i]+=r*v;
    const next=a*v-b*last;
    last=v;
    v=next;
  }
}

function render(buffer) {
  const left=buffer.getChannelData(0), right=buffer.getChannelData(1);
  let seed=73019;
  const random=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296);

  // Each contact excites several damped, non-harmonic modes. The same
  // fragment keeps its resonances as it skips across the hard surface.
  function contact(time,hz,level,decay,pan) {
    const start=Math.floor(time*rate);
    const l=level*Math.sqrt(1-pan), r=level*Math.sqrt(1+pan);
    const detune=1+(random()-.5)*.048;
    for (const ratio of [1,1.39,2.27,3.76]) {
      const f=hz*ratio*detune;
      if (f>12100) break;
      ring(left,right,start,f,rate*decay/Math.sqrt(ratio),l/ratio,r/ratio);
    }
    // Short, rough edges between the ringing fragments.
    const n=Math.min(length-start,Math.floor(rate*(.001+random()*.004)));
    let prev=0;
    for (let j=0;j<n;j++) {
      const noise=random()*2-1;
      const v=(noise-prev*.65)*(1-j/n);
      left[start+j]+=l*v;
      right[start+j]+=r*v;
      prev=noise;
    }
  }

  contact(0,836,1,.009,0);
  contact(.001,1573,.72,.006,-.11);
  // Dense cracks travel through the bowl before the pieces separate.
  for (let i=0;i<64;i++) {
    const t=random()**2;
    contact(.002+.086*t,1100+random()*5000,.41*(1-.72*t),.002+random()*.006,(random()-.5)*.58);
  }
  for (let i=0;i<32;i++) {
    const size=random(), hz=1270+5400*(1-size)**2;
    const side=random()*1.5-.75;
    let t=.035+.18*random()**1.8, gap=.039+.115*random();
    let power=(.065+.22*size)*(.6+.6*random());
    for (let hit=0;hit<4 && t<.54;hit++) {
      contact(t,hz,power,.007+.016*size,side*(.65+.11*hit));
      t+=gap;
      gap*=.48+.24*random();
      power*=.39+.24*random();
    }
  }
  let peak=0;
  for (let i=0;i<length;i++) peak=Math.max(peak,Math.abs(left[i]),Math.abs(right[i]));
  for (let i=0;i<length;i++) {
    left[i]/=peak;
    right[i]/=peak;
  }
}

export function prepareGlass() {
  if (crash || typeof AudioBuffer==='undefined') return;
  crash=new AudioBuffer({numberOfChannels:2,length,sampleRate:rate});
  render(crash);
}

export function breakGlass(sfx,gain,pan) {
  const volume=.065*gain;
  if (!crash || sfx.overBudget(volume)) return;
  const source=sfx.ctx.createBufferSource(), mix=sfx.ctx.createGain();
  source.buffer=crash;
  source.playbackRate.value=.954+Math.random()*.092;
  mix.gain.value=volume;
  source.connect(mix);
  sfx._route(mix,.23,pan);
  sfx.track(source);
  source.start();
}

// Render one sound offline (no speakers, no gesture needed): the same chain and primitives on an OfflineAudioContext.
// play(sfx) schedules the sound as for a live Sfx; resolves to the rendered stereo AudioBuffer (tail included).
export async function renderSfx(play,{seconds=3,sampleRate=44100,volume=.7}={}) {
  const sfx=new Sfx();
  sfx.offline=true;
  sfx.volume=volume;
  sfx.ctx=new OfflineAudioContext(2,Math.ceil(seconds*sampleRate),sampleRate);
  sfx._build();
  prepareGlass();
  play(sfx);
  return sfx.ctx.startRendering();
}

// An AudioBuffer as 16-bit PCM WAV, interleaved, samples clamped to [-1, 1] and scaled by 32768 (1.0 → 32767),
// the same PCM SciSeqInfSuites' ssislib.signal.write_wav writes in Python.
export function wavBlob(buffer) {
  const channels=buffer.numberOfChannels, frames=buffer.length, rate=buffer.sampleRate, size=frames*channels*2;
  const view=new DataView(new ArrayBuffer(44+size)), text=(at,word)=>[...word].forEach((c,i)=>view.setUint8(at+i,c.charCodeAt(0)));
  text(0,'RIFF');view.setUint32(4,36+size,true);text(8,'WAVE');text(12,'fmt ');view.setUint32(16,16,true);
  view.setUint16(20,1,true);view.setUint16(22,channels,true);view.setUint32(24,rate,true);view.setUint32(28,rate*channels*2,true);
  view.setUint16(32,channels*2,true);view.setUint16(34,16,true);text(36,'data');view.setUint32(40,size,true);
  const data=Array.from({length:channels},(_,c)=>buffer.getChannelData(c));
  for (let i=0,at=44;i<frames;i++) for (const channel of data) {
    view.setInt16(at,Math.min(32767,Math.round(Math.max(-1,Math.min(1,channel[i]))*32768)),true);
    at+=2;
  }
  return new Blob([view],{type:'audio/wav'});
}

/** The waveform codec remains TalkCompress. These helpers only preserve its exact binary
 * objects while moving through JSON/base64 at the injected provider boundary. No audio
 * is created, decoded, played, fetched or compressed here. */
const waveformBase64 = bytes => {
  if (!(bytes instanceof Uint8Array)) throw TypeError("waveform bytes");
  let text="";
  for (let at=0;at<bytes.length;at+=0x4000) text+=String.fromCharCode(...bytes.subarray(at,at+0x4000));
  return btoa(text);
};
const waveformBytes = text => {
  if(typeof text!=="string")throw TypeError("waveform transport bytes");
  const bytes=Uint8Array.from(atob(text),c=>c.charCodeAt(0));
  if(waveformBase64(bytes)!==text)throw Error("noncanonical waveform transport bytes");
  return bytes;
};
const waveformJsonBytes=value=>new TextEncoder().encode(JSON.stringify(value)).byteLength;
const waveformDigest=async bytes=>Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",bytes)),
  n=>n.toString(16).padStart(2,"0")).join("");

// Keep the same receipt, roles and verified encoded bodies; only their base64 transfer
// representation is removed. Count compact metadata (typed bodies represented by null)
// plus receipt/body bytes; this is logical payload size, not JavaScript or device RAM.
function holdWaveformStorage(storage) {
  if(storage?.schema!=="talkcompress-waveform-json/1"||typeof storage.receipt_b64!=="string"||!storage.parts||!storage.objects)
    throw Error("waveform storage");
  const receipt=waveformBytes(storage.receipt_b64),objects=Object.create(null);
  for(const [sha,row] of Object.entries(storage.objects)){
    const {b64,...metadata}=row,body=waveformBytes(b64);
    if(body.byteLength!==metadata.stored_bytes)throw Error("waveform stored byte size");
    objects[sha]={...metadata,body};
  }
  return measureWaveformStorage({schema:storage.schema,receipt,parts:storage.parts,objects},waveformJsonBytes(storage));
}
/** Exact logical byte budget of a typed held waveform, without decoding or
 * hashing the source. Validate its bounded transport shape and actual retained
 * body lengths. This is not integrity verification; restore still owns that.
 */
export function waveformStoredBytes(held) {
  if(!waveKeys(held,["schema","receipt","parts","objects"]))throw Error("waveform storage");
  const {schema,receipt,parts,objects}=held;
  if(schema!=="talkcompress-waveform-json/1"||!(receipt instanceof Uint8Array)||
     !parts||typeof parts!=="object"||Array.isArray(parts)||!objects||typeof objects!=="object"||Array.isArray(objects))throw Error("waveform storage");
  const receiptSize=waveLength(receipt),roleNames=Object.keys(parts),objectNames=Object.keys(objects);
  const max=16*1024*1024;
  if(receiptSize<1||receiptSize>8192||!roleNames.length||roleNames.length>8||
     !objectNames.length||objectNames.length>8)throw Error("waveform storage bounds");
  const roleRows=Object.create(null),objectRows=Object.create(null);
  for(const role of roleNames){
    const sha=parts[role];
    if(!role||!waveSha(sha))throw Error("waveform storage role");
    roleRows[role]=sha;
  }
  const referenced=new Set(Object.values(roleRows));
  if(waveformJsonBytes(roleRows)>8192||referenced.size!==objectNames.length||
     objectNames.some(sha=>!referenced.has(sha)))throw Error("waveform storage roles");
  let stored=0,logical=0;
  for(const sha of objectNames){
    const row=objects[sha];
    if(!waveKeys(row,["encoding","bytes","stored_bytes","stored_sha256","body"]))throw Error("waveform storage object");
    const {encoding,bytes,stored_bytes,stored_sha256,body}=row;
    if(!["raw","deflate"].includes(encoding)||!Number.isSafeInteger(bytes)||bytes<0||bytes>max||
       !Number.isSafeInteger(stored_bytes)||stored_bytes<0||stored_bytes>max||
       !waveSha(stored_sha256)||!(body instanceof Uint8Array)||waveLength(body)!==stored_bytes||
       (encoding==="raw"&&bytes!==stored_bytes)||(encoding==="deflate"&&stored_bytes<8))
      throw Error("waveform stored byte size");
    stored+=stored_bytes;logical+=bytes;
    if(stored+receiptSize>max||logical+receiptSize>max)throw Error("waveform storage bounds");
    objectRows[sha]={encoding,bytes,stored_bytes,stored_sha256,body:null};
  }
  // One encoded object may serve several receipt roles, but logical restoration
  // still counts every role's uncompressed bytes as the canonical provider does.
  if(Object.values(roleRows).reduce((n,sha)=>n+objectRows[sha].bytes,0)>max)
    throw Error("waveform logical parts exceed bounds");
  return waveformJsonBytes({schema,receipt:null,parts:roleRows,objects:objectRows})+receiptSize+stored;
}
function measureWaveformStorage(held,transportBytes) {
  return {storage:held,storedBytes:waveformStoredBytes(held),transportBytes};
}
function waveformTransport(storage) {
  return {schema:storage.schema,receipt_b64:waveformBase64(storage.receipt),parts:storage.parts,
    objects:Object.fromEntries(Object.entries(storage.objects).map(([sha,row])=>{
      const {body,...metadata}=row;return [sha,{...metadata,b64:waveformBase64(body)}];
    }))};
}

/** Inject the existing PythonRoom's invoke([module, name], ...args). Both callers
 * retain the same provider-encoded object and decode only on demand. Full restore
 * returns raw original bytes; an explicitly requested range returns integer PCM.
 * The provider owns all format/receipt checks and all compression. */
export function waveformCodec(invoke) {
  if(typeof invoke!=="function")throw TypeError("waveform provider required");
  return {
    async pack(raw,options={}){
      if(!(raw instanceof Uint8Array)||!raw.byteLength)throw TypeError("waveform source bytes");
      const sourceSha256=await waveformDigest(raw);
      const packed=await invoke(["talkcompress","pack_waveform_json"],waveformBase64(raw),options);
      if(packed?.source_bytes!==raw.byteLength||packed.source_sha256!==sourceSha256)
        throw Error("waveform source receipt mismatch");
      const held=holdWaveformStorage(packed.storage);
      if(held.transportBytes!==packed.stored_bytes||!Number.isSafeInteger(packed.identity_stored_bytes)||
         packed.identity_stored_bytes<held.transportBytes)throw Error("waveform transport size mismatch");
      return {...held,identityTransportBytes:packed.identity_stored_bytes,sourceBytes:packed.source_bytes,
        sourceSha256,sourceSha256Verified:true,meta:packed.meta,method:packed.method};
    },
    async restore(storage,options={}){
      const decoded=await invoke(["talkcompress","restore_waveform_json"],waveformTransport(storage),options);
      if(!decoded||decoded.encoded_sha256_verified!==true||
         typeof decoded.source_sha256_verified!=="boolean"||
         (options.expected_source_sha256!=null&&decoded.source_sha256!==options.expected_source_sha256))
        throw Error("waveform restore receipt mismatch");
      const {raw_b64,pcm_b64,...receipt}=decoded;
      const ranged=Object.hasOwn(options,"start")||Object.hasOwn(options,"stop");
      if(ranged){
        if(typeof pcm_b64!=="string"||raw_b64!==undefined)throw Error("waveform PCM range mismatch");
        const pcm=waveformBytes(pcm_b64);
        const {start,stop,frames,channels,sample_width}=decoded;
        // Bind the provider receipt to the requested interval, verification and byte count.
        if(![start,stop,frames,channels,sample_width].every(Number.isSafeInteger)||
           start<0||start>stop||stop>frames||channels<1||sample_width<1||
           start!==(Object.hasOwn(options,"start")?options.start:0)||stop!==(options.stop??frames)||
           ((options.verify_source===true||(start===0&&stop===frames))&&!decoded.source_sha256_verified)||
           pcm.byteLength!==(stop-start)*channels*sample_width)
          throw Error("waveform PCM range receipt mismatch");
        if(await waveformDigest(pcm)!==decoded.slice_sha256)throw Error("waveform slice receipt mismatch");
        return {...receipt,pcm,sliceSha256Verified:true};
      }
      if(typeof raw_b64!=="string"||pcm_b64!==undefined||!decoded.source_sha256_verified)
        throw Error("waveform original receipt mismatch");
      const raw=waveformBytes(raw_b64);
      if(await waveformDigest(raw)!==decoded.source_sha256)throw Error("waveform original digest mismatch");
      return {...receipt,raw};
    }
  };
}

// TalkCompress waveform/1 opaque identity only, using the existing typed transport
// shape. A generated voice already supplies original bytes; no WAV/PCM recognition,
// predictor, range decoding or second clock belongs here.
// Load the records stream primitive only when a voice byte pack/restore asks
// for it. Standalone sound effects keep their existing load and gesture path.
const nativeThrough=async (bytes,stream,limit)=>(await import("./records.js")).through(bytes,stream,limit);
const RAW_WAVE_MAX=16*1024*1024-8192;
const rawWaveMeta=()=>({format:"opaque",sample_width:null,channels:null,sample_rate:null,signed:null,frames:null,period_frames:null});
const typedByteLength=Object.getOwnPropertyDescriptor(Object.getPrototypeOf(Uint8Array.prototype),"byteLength").get;
const waveLength=value=>typedByteLength.call(value);
const waveSha=value=>typeof value==="string"&&/^[0-9a-f]{64}$/.test(value);
const waveKeys=(value,keys)=>value&&typeof value==="object"&&!Array.isArray(value)&&Object.keys(value).length===keys.length&&keys.every(key=>Object.hasOwn(value,key));
function rawWaveReceipt(size,sha) {
  // This exact compact field order is the existing Python packet_json receipt.
  return new TextEncoder().encode(JSON.stringify({schema:"talkcompress-waveform/1",method:"identity",bytes:size,
    sha256:sha,parts:{source:sha},meta:rawWaveMeta(),numeric:null}));
}
function nativeTransportBytes(held) {
  const b64size=n=>4*Math.ceil(n/3);
  const objects=Object.fromEntries(Object.entries(held.objects).map(([sha,row])=>{
    const {body,...metadata}=row;return [sha,{...metadata,b64:""}];
  }));
  return waveformJsonBytes({schema:held.schema,receipt_b64:"",parts:held.parts,objects})
    +b64size(held.receipt.byteLength)+Object.values(held.objects).reduce((n,row)=>n+b64size(row.body.byteLength),0);
}
let nativeDeflateCheck;
// A platform lacking strict single-zlib-member handling must use the existing
// provider. Test truncation, trailing bytes and a second member once per module.
// Never try to implement or parse the deflate bitstream ourselves.
function strictNativeDeflate() {
  return nativeDeflateCheck??=(async()=>{
    if(typeof CompressionStream!=="function"||typeof DecompressionStream!=="function")return false;
    try {
      const source=new Uint8Array([41,42,43]),valid=await nativeThrough(source,new CompressionStream("deflate"),64);
      const empty=await nativeThrough(new Uint8Array(),new CompressionStream("deflate"),64);
      const decode=(body,limit=source.length)=>nativeThrough(body,new DecompressionStream("deflate"),limit);
      if(await waveformDigest(await decode(valid))!==await waveformDigest(source))return false;
      for(const [bad,limit] of [[valid.slice(0,-1),source.length],[new Uint8Array([...valid,1]),source.length],
        [new Uint8Array([...valid,...empty]),source.length],[new Uint8Array([...valid,...valid]),2*source.length]]) {
        try{await decode(bad,limit);return false}catch{}
      }
      return true;
    } catch {return false}
  })();
}
/** Native full opaque restoration of the existing TalkCompress identity object.
 * This opt-in lane is for generated voice bytes with caller-owned playback metadata.
 * It is not a replacement for waveformCodec's provider/range or PCM parsing path.
 * A caller can skip retention when storedBytes is not below sourceBytes.
 */
export function nativeOpaqueWaveformCodec() {
  return {
    async pack(raw) {
      if(!(raw instanceof Uint8Array))throw TypeError("waveform source bytes");
      const length=waveLength(raw);
      if(!length||length>RAW_WAVE_MAX)throw TypeError("waveform source bytes");
      const source=new Uint8Array(raw),sourceSha256=await waveformDigest(source),receipt=rawWaveReceipt(source.byteLength,sourceSha256);
      function candidate(body,encoding,storedSha256) {
        const storage={schema:"talkcompress-waveform-json/1",receipt,parts:{source:sourceSha256},objects:{
          [sourceSha256]:{encoding,bytes:source.byteLength,stored_bytes:body.byteLength,stored_sha256:storedSha256,body}
        }};
        return measureWaveformStorage(storage,nativeTransportBytes(storage));
      }
      let selected=candidate(source,"raw",sourceSha256);
      const identityTransportBytes=selected.transportBytes,identityStoredBytes=selected.storedBytes;
      if(await strictNativeDeflate()) {
        const packed=await nativeThrough(source,new CompressionStream("deflate"),16*1024*1024);
        const compressed=candidate(packed,"deflate",await waveformDigest(packed));
        // Complete logical binary-at-rest cost, not just the compressed body.
        if(compressed.storedBytes<selected.storedBytes){
          const restored=await nativeThrough(packed,new DecompressionStream("deflate"),source.byteLength);
          if(restored.byteLength!==source.byteLength||await waveformDigest(restored)!==sourceSha256)
            throw Error("native waveform compression roundtrip mismatch");
          selected=compressed;
        }
      }
      return {...selected,identityTransportBytes,identityStoredBytes,sourceBytes:source.byteLength,
        sourceSha256,sourceSha256Verified:true,meta:rawWaveMeta(),method:"identity"};
    },
    async restore(storage,options={}) {
      if(!waveKeys(options,["expected_source_sha256"]))throw Error("opaque waveform needs expected source SHA");
      const sha=options.expected_source_sha256;
      if(!waveSha(sha))throw Error("opaque waveform needs expected source SHA");
      if(!waveKeys(storage,["schema","receipt","parts","objects"]))throw Error("opaque waveform storage");
      const {schema,receipt,parts,objects}=storage;
      if(schema!=="talkcompress-waveform-json/1"||!(receipt instanceof Uint8Array)||
         !waveKeys(parts,["source"])||parts.source!==sha||!waveKeys(objects,[sha]))throw Error("opaque waveform storage");
      const row=objects[sha];
      if(!waveKeys(row,["encoding","bytes","stored_bytes","stored_sha256","body"]))throw Error("opaque waveform object");
      // Capture metadata once before validating it. Accessors and later
      // mutations must not change the verified receipt or restoration bounds.
      const {encoding,bytes:size,stored_bytes:storedSize,stored_sha256:digest,body:rawBody}=row;
      if(!["raw","deflate"].includes(encoding)||!Number.isSafeInteger(size)||size<1||size>RAW_WAVE_MAX||
         !Number.isSafeInteger(storedSize)||storedSize<1||storedSize>16*1024*1024||
         !waveSha(digest)||!(rawBody instanceof Uint8Array)||waveLength(rawBody)!==storedSize)
        throw Error("opaque waveform object");
      const expectedReceipt=rawWaveReceipt(size,sha);
      if(waveLength(receipt)!==expectedReceipt.byteLength||
         !new Uint8Array(receipt).every((value,n)=>value===expectedReceipt[n]))throw Error("opaque waveform receipt mismatch");
      // Snapshot input before await: verified bytes cannot be mutated while a
      // digest or native stream is in progress.
      const body=new Uint8Array(rawBody);
      if(await waveformDigest(body)!==digest)throw Error("opaque waveform encoded digest mismatch");
      let raw;
      if(encoding==="raw")raw=body;
      else {
        if(!await strictNativeDeflate())throw Error("strict native deflate unavailable");
        raw=await nativeThrough(body,new DecompressionStream("deflate"),size);
      }
      if(raw.byteLength!==size||await waveformDigest(raw)!==sha)throw Error("opaque waveform source digest mismatch");
      return {raw,source_sha256:sha,source_sha256_verified:true,encoded_sha256_verified:true,meta:rawWaveMeta()};
    }
  };
}
