/* gif.js — animated GIF from canvas frames, for pages and tools built with pysaiyanweboo. No dependencies.
 * Browser: classic script, sets window.UiGif. Node: require() the file `pysaiyanweboo.py --site DIR` writes (the encoder needs
 * no DOM; Composer and Recorder need a canvas).
 *
 * The browser does what it already does well: decode the PNG (createImageBitmap), resize and crop it (drawImage) and
 * draw caption text (fillText). This module adds only what no browser offers:
 *   bucket keys (6 bits per channel) and a histogram while frames arrive, keeping only the rectangle that changed;
 *   one global palette (exact when distinct RGB colours fit in it, else bucket median cut + refinement), one lookup per pixel;
 *   each frame as its tight changed rectangle, unchanged pixels transparent when that encodes smaller;
 *   GIF LZW (12-bit, clear on full table) into GIF89a: loop forever, delays in centiseconds and at least 2, so no
 *   browser rewrites them; over a byte budget, fewer colours, then fewer frames of a burst.
 */
(function (root) {
  "use strict";

  const MIN_DELAY_CS = 2;                          // browsers raise 0–1 cs to 10 cs
  const KEYS = 1 << 18;                            // 6 bits per channel
  const FONT = "Meiryo, メイリオ, sans-serif";       // UI_FONT

  function fromBase64(text) {
    if (typeof Uint8Array.fromBase64 === "function") return Uint8Array.fromBase64(text);
    if (typeof Buffer === "function") return new Uint8Array(Buffer.from(text, "base64"));
    const bin = atob(text), out = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
    return out;
  }

  function toBase64(bytes) {
    if (typeof bytes.toBase64 === "function") return bytes.toBase64();
    if (typeof Buffer === "function") return Buffer.from(bytes.buffer, bytes.byteOffset, bytes.byteLength).toString("base64");
    let bin = "";
    for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
    return btoa(bin);
  }

  class Bytes {
    constructor(size) { this.buf = new Uint8Array(size || 65536); this.length = 0; }
    room(n) {
      if (this.length + n <= this.buf.length) return;
      let size = this.buf.length * 2;
      while (size < this.length + n) size *= 2;
      const next = new Uint8Array(size); next.set(this.buf.subarray(0, this.length)); this.buf = next;
    }
    byte(b) { this.room(1); this.buf[this.length++] = b; }
    u16(v) { this.room(2); this.buf[this.length++] = v & 255; this.buf[this.length++] = (v >> 8) & 255; }
    put(a) { this.room(a.length); this.buf.set(a, this.length); this.length += a.length; }
    ascii(s) { for (let i = 0; i < s.length; i++) this.byte(s.charCodeAt(i) & 127); }
    done() { return this.buf.slice(0, this.length); }
  }

  // ---- palette --------------------------------------------------------------------------------------------------

  const bucketKey = rgb => ((rgb >> 18) << 12) | (((rgb >> 10) & 63) << 6) | ((rgb >> 2) & 63);
  const WR = 3, WG = 4, WB = 2;                    // "nearest colour" weights: green most, blue least

  /** ≤ maxColors colours for a bucket histogram {count, sum, used} and a lookup table key → index. */
  function palette(hist, maxColors) {
    if (hist.exact && hist.exact.size <= maxColors) {
      const colors = new Uint8Array(hist.exact.size * 3), exact = new Map();
      for (const rgb of hist.exact.keys()) {
        const i = exact.size; exact.set(rgb, i);
        colors.set([rgb >> 16, (rgb >> 8) & 255, rgb & 255], i * 3);
      }
      return {colors, size: exact.size, index: rgb => exact.get(rgb)};
    }
    const n = hist.used, ids = new Uint32Array(n), mean = new Float64Array(n * 3), cnt = new Float64Array(n);
    for (let k = 0, j = 0; k < KEYS; k++) {
      const c = hist.count[k];
      if (!c) continue;
      ids[j] = k; cnt[j] = c;
      for (let ch = 0; ch < 3; ch++) mean[j * 3 + ch] = hist.sum[k * 3 + ch] / c;
      j++;
    }
    const lut = new Uint8Array(KEYS);
    if (n <= maxColors) {
      const colors = new Uint8Array(Math.max(1, n) * 3);
      for (let j = 0; j < n; j++) { lut[ids[j]] = j; for (let ch = 0; ch < 3; ch++) colors[j * 3 + ch] = Math.round(mean[j * 3 + ch]); }
      return {colors, size: Math.max(1, n), index: rgb => lut[bucketKey(rgb)]};
    }
    const order = new Uint32Array(n);
    for (let j = 0; j < n; j++) order[j] = j;
    const measure = box => {
      let total = 0; const lo = [255, 255, 255], hi = [0, 0, 0];
      for (let i = box.a; i < box.b; i++) {
        const j = order[i]; total += cnt[j];
        for (let ch = 0; ch < 3; ch++) { const v = mean[j * 3 + ch]; if (v < lo[ch]) lo[ch] = v; if (v > hi[ch]) hi[ch] = v; }
      }
      const spread = [(hi[0] - lo[0]) * WR, (hi[1] - lo[1]) * WG, (hi[2] - lo[2]) * WB];
      box.axis = spread[0] >= spread[1] && spread[0] >= spread[2] ? 0 : spread[1] >= spread[2] ? 1 : 2;
      box.total = total; box.score = box.b - box.a > 1 ? total * spread[box.axis] : -1;
      return box;
    };
    const boxes = [measure({a: 0, b: n})];
    while (boxes.length < maxColors) {
      let best = -1;
      for (let i = 0; i < boxes.length; i++) if (boxes[i].score > 0 && (best < 0 || boxes[i].score > boxes[best].score)) best = i;
      if (best < 0) break;
      const box = boxes[best], axis = box.axis;
      order.set(Array.from(order.subarray(box.a, box.b)).sort((x, y) => mean[x * 3 + axis] - mean[y * 3 + axis]), box.a);
      let acc = 0, cut = box.b - 1;                 // never past half before the end: the heavy last bucket stands alone
      for (let i = box.a; i < box.b - 1; i++) { acc += cnt[order[i]]; if (acc * 2 >= box.total) { cut = i + 1; break; } }
      boxes.splice(best, 1, measure({a: box.a, b: cut}), measure({a: cut, b: box.b}));
    }
    const size = boxes.length, pal = new Float64Array(size * 3), assign = new Uint16Array(n);
    boxes.forEach((box, p) => {
      let total = 0; const s = [0, 0, 0];
      for (let i = box.a; i < box.b; i++) {
        const j = order[i], w = cnt[j]; assign[j] = p; total += w;
        for (let ch = 0; ch < 3; ch++) s[ch] += mean[j * 3 + ch] * w;
      }
      for (let ch = 0; ch < 3; ch++) pal[p * 3 + ch] = s[ch] / total;
    });
    for (let pass = 0, passes = n * size <= 1.5e7 ? 2 : n * size <= 4e7 ? 1 : 0; pass < passes; pass++) {
      for (let j = 0; j < n; j++) {
        let best = assign[j], bestD = Infinity;
        for (let p = 0; p < size; p++) {
          const dr = mean[j * 3] - pal[p * 3], dg = mean[j * 3 + 1] - pal[p * 3 + 1], db = mean[j * 3 + 2] - pal[p * 3 + 2];
          const d = WR * dr * dr + WG * dg * dg + WB * db * db;
          if (d < bestD) { bestD = d; best = p; }
        }
        assign[j] = best;
      }
      const acc = new Float64Array(size * 4);
      for (let j = 0; j < n; j++) {
        const p = assign[j], w = cnt[j]; acc[p * 4] += w;
        for (let ch = 0; ch < 3; ch++) acc[p * 4 + 1 + ch] += mean[j * 3 + ch] * w;
      }
      for (let p = 0; p < size; p++) if (acc[p * 4] > 0) for (let ch = 0; ch < 3; ch++) pal[p * 3 + ch] = acc[p * 4 + 1 + ch] / acc[p * 4];
    }
    const colors = new Uint8Array(size * 3);
    for (let i = 0; i < size * 3; i++) colors[i] = Math.round(pal[i]);
    for (let j = 0; j < n; j++) lut[ids[j]] = assign[j];
    return {colors, size, index: rgb => lut[bucketKey(rgb)]};
  }

  // ---- LZW ------------------------------------------------------------------------------------------------------

  const codeAt = new Uint16Array(1 << 20), stampAt = new Uint32Array(1 << 20);   // key = prefix << 8 | index
  let generation = 0;
  const fresh = () => { if (++generation === 0xFFFFFFFF) { stampAt.fill(0); generation = 1; } };

  /** GIF LZW of indices (< 2**minCodeSize) as sub-blocks + terminator: widen when the next code reaches 2**width,
   *  clear when the table reaches 4096 — the rules every decoder follows. */
  function lzw(indices, minCodeSize) {
    const clear = 1 << minCodeSize, eoi = clear + 1, stream = new Bytes(Math.max(64, indices.length >> 1));
    let width = minCodeSize + 1, next = eoi + 1, acc = 0, bits = 0;
    const emit = code => { acc |= code << bits; bits += width; while (bits >= 8) { stream.byte(acc & 255); acc >>>= 8; bits -= 8; } };
    fresh(); emit(clear);
    let prefix = indices[0] || 0;
    for (let i = 1; i < indices.length; i++) {
      const k = indices[i], key = (prefix << 8) | k;
      if (stampAt[key] === generation) { prefix = codeAt[key]; continue; }
      emit(prefix);
      if (next === 4096) { emit(clear); width = minCodeSize + 1; next = eoi + 1; fresh(); }
      else { if (next >= 1 << width) width++; stampAt[key] = generation; codeAt[key] = next++; }
      prefix = k;
    }
    emit(prefix); emit(eoi);
    if (bits > 0) stream.byte(acc & 255);
    const data = stream.done(), out = new Bytes(data.length + (data.length / 255 | 0) + 4);
    out.byte(minCodeSize);
    for (let i = 0; i < data.length; i += 255) { const n = Math.min(255, data.length - i); out.byte(n); out.put(data.subarray(i, i + n)); }
    out.byte(0);
    return out.done();
  }

  const bitsFor = entries => { let b = 2; while ((1 << b) < entries) b++; return b; };

  /** GIF89a bytes: global palette (size colours + one transparent slot), loop forever, frames {x,y,w,h,transparent,delayCs,lzw}. */
  function assemble(width, height, pal, frames, comment) {
    const tableBits = bitsFor(pal.size + 1), out = new Bytes(1 << 20);
    out.ascii("GIF89a"); out.u16(width); out.u16(height); out.byte(0x80 | 0x70 | (tableBits - 1)); out.byte(0); out.byte(0);
    const table = new Uint8Array((1 << tableBits) * 3); table.set(pal.colors.subarray(0, pal.size * 3)); out.put(table);
    out.put([0x21, 0xFF, 0x0B]); out.ascii("NETSCAPE2.0"); out.put([3, 1, 0, 0, 0]);
    if (comment) { const text = String(comment).replace(/[^\x20-\x7e]/g, "?").slice(0, 255); out.put([0x21, 0xFE, text.length]); out.ascii(text); out.byte(0); }
    for (const f of frames) {
      out.put([0x21, 0xF9, 4, 4 | (f.transparent ? 1 : 0)]); out.u16(Math.max(MIN_DELAY_CS, Math.min(65535, f.delayCs)));
      out.byte(f.transparent ? pal.size : 0); out.byte(0);
      out.byte(0x2C); out.u16(f.x); out.u16(f.y); out.u16(f.w); out.u16(f.h); out.byte(0); out.put(f.lzw);
    }
    out.byte(0x3B);
    return out.done();
  }

  // ---- encoder --------------------------------------------------------------------------------------------------

  /** Frames in, one GIF out. add() takes RGBA (ImageData or {data}) of width x height; consecutive frames that look
   *  the same merge into one longer frame; only the changed rectangle is kept. group > 0 marks a burst whose inner
   *  frames may be dropped to meet a byte budget. */
  class Encoder {
    constructor(opts) {
      const o = opts || {};
      this.width = o.width; this.height = o.height; this.pixels = o.width * o.height;
      this.count = new Uint32Array(KEYS); this.sum = new Float64Array(KEYS * 3); this.used = 0;
      this.current = null; this.frames = []; this.merged = 0; this.exact = new Map();
    }

    add(image, delayMs, opts) {
      const rgba = image.data || image, W = this.width, H = this.height, keys = new Uint32Array(this.pixels);
      for (let i = 0, p = 0; i < this.pixels; i++, p += 4) keys[i] = (rgba[p] << 16) | (rgba[p + 1] << 8) | rgba[p + 2];
      let x0 = 0, y0 = 0, x1 = W - 1, y1 = H - 1;
      if (this.current) {
        x0 = W; y0 = H; x1 = -1; y1 = -1;
        for (let y = 0, i = 0; y < H; y++) for (let x = 0; x < W; x++, i++) if (keys[i] !== this.current[i]) {
          if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y;
        }
        if (x1 < 0) { this.frames[this.frames.length - 1].delay += delayMs || 0; this.merged++; return false; }
      }
      const w = x1 - x0 + 1, h = y1 - y0 + 1, part = new Uint32Array(w * h);
      for (let y = 0; y < h; y++) {
        const row = (y0 + y) * W + x0;
        part.set(keys.subarray(row, row + w), y * w);
        for (let x = 0; x < w; x++) {
          const rgb = keys[row + x], k = bucketKey(rgb), p = (row + x) * 4;
          if (this.exact) {
            this.exact.set(rgb, true);
            if (this.exact.size > 255) this.exact = null; // bounded exact path; retain the bucket fallback
          }
          if (this.count[k]++ === 0) this.used++;
          this.sum[k * 3] += rgba[p]; this.sum[k * 3 + 1] += rgba[p + 1]; this.sum[k * 3 + 2] += rgba[p + 2];
        }
      }
      this.frames.push({x: x0, y: y0, w, h, keys: part, delay: delayMs || 0, group: (opts && opts.group) || 0});
      this.current = keys;
      return true;
    }

    _once(colors, thin, comment) {
      const W = this.width, H = this.height, N = this.pixels, pal = palette(this, colors), index = pal.index;
      const minCode = bitsFor(pal.size + 1), T = pal.size, state = new Uint32Array(N), shown = new Uint8Array(N), out = [];
      let ux0 = W, uy0 = H, ux1 = -1, uy1 = -1, pos = 0, last = 0, t = 0, shownCs = 0;
      const close = endMs => { if (out.length) { const f = out[out.length - 1]; f.delayCs = Math.max(MIN_DELAY_CS, Math.round(endMs / 10) - shownCs); shownCs += f.delayCs; } };
      for (let j = 0; j < this.frames.length; j++) {
        const f = this.frames[j];
        for (let y = 0; y < f.h; y++) state.set(f.keys.subarray(y * f.w, (y + 1) * f.w), (f.y + y) * W + f.x);
        ux0 = Math.min(ux0, f.x); uy0 = Math.min(uy0, f.y); ux1 = Math.max(ux1, f.x + f.w - 1); uy1 = Math.max(uy1, f.y + f.h - 1);
        pos = f.group && f.group === last ? pos + 1 : 0; last = f.group;
        const end = !f.group || j + 1 === this.frames.length || this.frames[j + 1].group !== f.group;
        const start = t; t += f.delay;
        if (out.length && thin > 0 && f.group && !end && pos % (1 << thin) !== 0) continue;
        if (!out.length) {
          const idx = new Uint8Array(N);
          for (let i = 0; i < N; i++) idx[i] = index(state[i]);
          shown.set(idx);
          out.push({x: 0, y: 0, w: W, h: H, transparent: false, lzw: lzw(idx, minCode)});
        } else {
          let x0 = W, y0 = H, x1 = -1, y1 = -1;
          for (let y = uy0; y <= uy1; y++) for (let x = ux0, i = y * W + ux0; x <= ux1; x++, i++) if (index(state[i]) !== shown[i]) {
            if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y;
          }
          ux0 = W; uy0 = H; ux1 = -1; uy1 = -1;
          if (x1 < 0) continue;                       // the same picture under this palette: the previous frame lasts longer
          close(start);
          const w = x1 - x0 + 1, h = y1 - y0 + 1, solid = new Uint8Array(w * h), holes = new Uint8Array(w * h);
          for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
            const i = (y0 + y) * W + x0 + x, v = index(state[i]);
            solid[y * w + x] = v; holes[y * w + x] = v === shown[i] ? T : v; shown[i] = v;
          }
          const a = lzw(solid, minCode), b = lzw(holes, minCode);
          out.push({x: x0, y: y0, w, h, transparent: b.length < a.length, lzw: b.length < a.length ? b : a});
          continue;
        }
        ux0 = W; uy0 = H; ux1 = -1; uy1 = -1;
      }
      close(t);
      // GIF stores at most 65535 cs per image. Repeating the same disposal-1 rectangle is idempotent,
      // including transparent pixels. Avoid a 1 cs remainder, which browsers would inflate.
      const timed = [];
      for (const f of out) {
        if (!Number.isSafeInteger(f.delayCs)) throw new RangeError("GIF duration must be finite and safely representable in centiseconds");
        let remaining = f.delayCs;
        while (remaining > 65535) {
          const delayCs = remaining === 65536 ? 65534 : 65535;
          timed.push({...f, delayCs}); remaining -= delayCs;
        }
        timed.push({...f, delayCs: remaining});
      }
      return {bytes: assemble(W, H, pal, timed, comment), frames: timed.length, colors: pal.size, thin};
    }

    /** {colors ≤ 255, maxBytes, comment} → {bytes, report}. Over maxBytes: colours halve down to 16, then burst frames
     *  thin (every 2nd, 4th, 8th); the smallest attempt comes back with overBudget when nothing fits. */
    encode(opts) {
      const o = opts || {}, t0 = Date.now(), colors = Math.max(2, Math.min(255, o.colors || 255));
      if (!this.frames.length) throw new Error("no frames");
      const ladder = [];
      for (let c = colors; ; c = Math.max(16, c >> 1)) { ladder.push(c); if (c <= 16) break; }
      const thinMax = this.frames.some(f => f.group) ? 3 : 0;
      let best = null, attempts = 0;
      search: for (let thin = 0; thin <= thinMax; thin++) for (const c of ladder) {
        const r = this._once(c, thin, o.comment); attempts++;
        if (!best || r.bytes.length < best.bytes.length) best = r;
        if (!o.maxBytes || r.bytes.length <= o.maxBytes) { best = r; break search; }
      }
      return {bytes: best.bytes, report: {
        bytes: best.bytes.length, frames: best.frames, colors: best.colors, thin: best.thin, attempts, stored: this.frames.length,
        merged: this.merged, buckets: this.used, overBudget: !!o.maxBytes && best.bytes.length > o.maxBytes, encodeMs: Date.now() - t0,
      }};
    }
  }

  // ---- canvas composition (browser) -------------------------------------------------------------------------------

  function canvas(w, h) {
    if (typeof OffscreenCanvas === "function") return new OffscreenCanvas(w, h);
    const c = document.createElement("canvas"); c.width = w; c.height = h; return c;
  }

  /** Frame indices for a playback order: "forward" 0…n−1, "reverse" n−1…0, "pingpong" 0…n−1 and back n−2…1, so the loop never shows
   *  an end twice in a row. Python's gif_frame_order is the reference. */
  function frameOrder(n, order) {
    if (!Number.isInteger(n) || n < 0) throw new Error("frameOrder needs a frame count");
    const forward = Array.from({length: n}, (_, i) => i);
    if (order === undefined || order === "forward") return forward;
    if (order === "reverse") return forward.reverse();
    if (order === "pingpong") return forward.concat(forward.slice(1, -1).reverse());
    throw new Error(`unknown frame order: ${order}`);
  }

  // ---- pointer overlay: any picture, SVG or text (emoji) drawn over the frames; the presets are only data ------------------------------
  const xml = text => String(text).replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"})[c]);
  const POINTERS = {
    finger: {asset: () => ({text: "👆", hotspot: [0.4, 0]})},
    arrow: {asset: () => ({svg: '<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 48 48"><path d="M3 3 L44 20 L26 26 L20 44 Z"'
      + ' fill="#ff6f00" stroke="#fff" stroke-width="3" stroke-linejoin="round"/></svg>', hotspot: [0.0625, 0.0625]})},
    callout: {asset: label => {
      const text = Array.from(String(label || "")).slice(0, 40).join(""), w = Math.max(64, 24 + 18 * Array.from(text).length);
      return {hotspot: [2 / w, 62 / 64], svg: `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="64" viewBox="0 0 ${w} 64"><path d="M2 2 H${w - 2} V44 H26 L2 62 L12 44 H2 Z"`
        + ` fill="#263238" stroke="#fff" stroke-width="3" stroke-linejoin="round"/><text x="12" y="30" font-size="18" fill="#fff"`
        + ` font-family="${xml(FONT)}">${xml(text)}</text></svg>`};
    }},
  };
  const svgImage = svg => new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => resolve(img); img.onerror = () => reject(new Error("the pointer SVG did not load"));
    img.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svg);
  });

  /** A pointer ready to draw from {preset: "finger"|"arrow"|"callout", label} (or the preset name), {svg: "<svg…>"}, {image: a Blob,
   *  File, ImageBitmap, canvas or <img>} or {text: "👆"}; also hotspot [hx, hy] (0..1 of the asset: the point that touches x, y),
   *  size (its height in px, default 48), x and y (0..1 of the picture, default its centre). An already resolved pointer passes through. */
  async function pointerAsset(spec) {
    const s = typeof spec === "string" ? {preset: spec} : {...spec};
    if (s.preset) {
      const p = POINTERS[s.preset];
      if (!p) throw new Error(`unknown pointer preset: ${s.preset}`);
      const made = p.asset(s.label);
      Object.assign(s, made, {hotspot: s.hotspot || made.hotspot});
    }
    if (s.svg) s.image = await svgImage(s.svg);
    else if (typeof Blob === "function" && s.image instanceof Blob) s.image = await createImageBitmap(s.image);
    if (!s.image && !s.text) throw new Error("a pointer needs an image, an SVG, a text or a preset");
    return {image: s.image || null, text: s.image ? "" : String(s.text), hotspot: s.hotspot || [0, 0], size: s.size || 48,
            x: s.x === undefined ? 0.5 : s.x, y: s.y === undefined ? 0.5 : s.y};
  }

  /** Frames of width x (caption + height): an image (or a rectangle of it) fitted under a caption bar. */
  class Composer {
    constructor(opts) {
      const o = opts || {};
      this.width = o.width || 720; this.height = o.height || 480; this.caption = o.caption === undefined ? 32 : o.caption;
      this.background = o.background || "#eceff1"; this.font = o.font || `14px ${FONT}`;
      this.ok = o.okColor || "#1b5e20"; this.fail = o.failColor || "#b71c1c"; this.outline = o.outlineColor || "#ff6f00";
      this.surface = canvas(this.width, this.height + this.caption);
      this.ctx = this.surface.getContext("2d", {willReadFrequently: true});
    }

    /** A decoded image from PNG bytes or base64 — the browser's own decoder. */
    image(png) { return createImageBitmap(new Blob([typeof png === "string" ? fromBase64(png) : png], {type: "image/png"})); }

    /** base with patch drawn at (x, y) in base pixels — a burst that captured only part of the page. */
    patched(base, patch, x, y) {
      const c = canvas(base.width, base.height), g = c.getContext("2d");
      g.drawImage(base, 0, 0); g.drawImage(patch, x, y);
      return c;
    }

    /** Step-halving before the final draw, so a large reduction stays smooth on engines without high-quality scaling. */
    _source(img, rect, dw, dh) {
      let src = img, r = rect;
      while (r.w / dw > 2.5 && r.h / dh > 2.5) {
        const w = Math.max(1, Math.round(r.w / 2)), h = Math.max(1, Math.round(r.h / 2)), c = canvas(w, h), g = c.getContext("2d");
        g.imageSmoothingEnabled = true; g.imageSmoothingQuality = "high";
        g.drawImage(src, r.x, r.y, r.w, r.h, 0, 0, w, h);
        src = c; r = {x: 0, y: 0, w, h};
      }
      return {src, r};
    }

    /** ImageData of one frame: rect of img (default all of it) fitted into the area — enlarged only up to maxScale —
     *  centred on the background under the caption; outline (image px) drawn as a 2 px frame; pointer (a pointerAsset) on top. */
    frame(img, opts) {
      const o = opts || {}, W = this.width, H = this.height, C = this.caption, g = this.ctx;
      const rect = o.rect || {x: 0, y: 0, w: img.width, h: img.height};
      const scale = Math.min(W / rect.w, H / rect.h, o.maxScale || 1);
      const dw = Math.max(1, Math.min(W, Math.round(rect.w * scale))), dh = Math.max(1, Math.min(H, Math.round(rect.h * scale)));
      const ox = (W - dw) >> 1, oy = C + ((H - dh) >> 1);
      g.fillStyle = this.background; g.fillRect(0, C, W, H);
      if (C) {
        g.fillStyle = o.ok === false ? this.fail : this.ok; g.fillRect(0, 0, W, C);
        g.font = this.font; g.fillStyle = "#fff"; g.textBaseline = "middle";
        let chars = Array.from(String(o.caption || ""));
        if (g.measureText(chars.join("")).width > W - 16) {
          while (chars.length && g.measureText(chars.join("") + "…").width > W - 16) chars.pop();
          chars.push("…");
        }
        g.fillText(chars.join(""), 8, C / 2 + 1);
      }
      const {src, r} = this._source(img, rect, dw, dh);
      g.imageSmoothingEnabled = true; g.imageSmoothingQuality = "high";
      g.drawImage(src, r.x, r.y, r.w, r.h, ox, oy, dw, dh);
      if (o.outline) {
        const k = dw / rect.w, b = o.outline;
        g.save(); g.beginPath(); g.rect(ox, oy, dw, dh); g.clip();
        g.strokeStyle = this.outline; g.lineWidth = 2;
        g.strokeRect(ox + (b.x - rect.x) * k - 1, oy + (b.y - rect.y) * k - 1, b.w * k + 2, b.h * k + 2);
        g.restore();
      }
      if (o.pointer) {   // its hotspot on (x, y) of the picture; it may stick out of the picture but not into the caption
        const p = o.pointer, h = p.size;
        g.save(); g.beginPath(); g.rect(0, C, W, H); g.clip();
        g.font = `${h}px ${FONT}`; g.textBaseline = "top"; g.fillStyle = this.outline;
        const w = p.image ? h * p.image.width / p.image.height : g.measureText(p.text).width;
        const x = ox + p.x * dw - p.hotspot[0] * w, y = oy + p.y * dh - p.hotspot[1] * h;
        if (p.image) g.drawImage(p.image, x, y, w, h); else g.fillText(p.text, x, y);
        g.restore();
      }
      return g.getImageData(0, 0, W, H + C);
    }

    /** Rectangles from the whole image to target (eased), the last one held — a zoom made from one capture. */
    zoomPath(img, target, steps) {
      const aspect = this.width / this.height, out = [];
      let w = target.w, h = target.h;
      if (w / h < aspect) w = h * aspect; else h = w / aspect;
      w = Math.min(w, img.width); h = Math.min(h, img.height);
      const cx = target.x + target.w / 2, cy = target.y + target.h / 2;
      const end = {x: Math.max(0, Math.min(img.width - w, cx - w / 2)), y: Math.max(0, Math.min(img.height - h, cy - h / 2)), w, h};
      for (let s = 1; s <= steps; s++) {
        const t = s / steps, e = t * t * (3 - 2 * t);
        out.push({x: end.x * e, y: end.y * e, w: img.width + (end.w - img.width) * e, h: img.height + (end.h - img.height) * e});
      }
      return out;
    }
  }

  /** Composer + Encoder behind one call per batch: items are
   *   {png?, cssWidth?, patch?: {png, x, y}, caption, ok, delay, group, pointer?}  a frame (no png: the last image again; pointer: pointerAsset's spec)
   *   {zoom: {x, y, w, h} or {x, y, width, height}, png?, cssWidth?, steps, ms, hold, pad, maxScale, caption, ok}   a zoom onto a CSS-px rectangle
   * so a caller that saw an identical screenshot sends no image at all. */
  class Recorder {
    constructor(opts) {
      const o = opts || {};
      this.composer = new Composer(o);
      this.encoder = new Encoder({width: this.composer.width, height: this.composer.height + this.composer.caption});
      this.base = null; this.css = 0;
      this.stats = {images: 0, reused: 0, patches: 0, synthesized: 0};
    }

    async add(items) {
      for (const it of items) {
        if (it.png) { this.base = await this.composer.image(it.png); this.css = it.cssWidth || this.base.width; this.stats.images++; }
        else if (!this.base) throw new Error("the first item needs a png");
        else if (!it.patch) this.stats.reused++;
        const dpr = this.base.width / this.css;
        if (it.zoom) { this._zoom(it, dpr); continue; }
        let img = this.base;
        if (it.patch) {
          img = this.composer.patched(this.base, await this.composer.image(it.patch.png), Math.round(it.patch.x * dpr), Math.round(it.patch.y * dpr));
          this.stats.patches++;
        }
        const pointer = it.pointer ? await pointerAsset(it.pointer) : null;
        this.encoder.add(this.composer.frame(img, {caption: it.caption, ok: it.ok, pointer}), it.delay || 0, {group: it.group || 0});
      }
      return {stored: this.encoder.frames.length, merged: this.encoder.merged, ...this.stats};
    }

    _zoom(it, dpr) {
      const pad = (it.pad === undefined ? 16 : it.pad) * dpr, z = it.zoom, maxScale = it.maxScale || 3;
      const zw = z.w === undefined ? z.width : z.w, zh = z.h === undefined ? z.height : z.h;   // {w, h} or a bounding box {width, height}
      if (![z.x, z.y, zw, zh].every(Number.isFinite)) throw new Error("zoom needs a finite {x, y, w, h}");
      const el = {x: z.x * dpr, y: z.y * dpr, w: Math.max(1, zw * dpr), h: Math.max(1, zh * dpr)};
      const minW = this.composer.width / maxScale, grow = Math.max(0, minW - (el.w + 2 * pad)) / 2;
      const target = {x: el.x - pad - grow, y: el.y - pad, w: el.w + 2 * pad + 2 * grow, h: el.h + 2 * pad};
      const steps = Math.max(1, it.steps || 6), ms = it.ms === undefined ? 900 : it.ms, path = this.composer.zoomPath(this.base, target, steps);
      path.forEach((rect, s) => {
        const delay = s + 1 === steps ? (it.hold === undefined ? 1200 : it.hold) : ms / steps;
        this.encoder.add(this.composer.frame(this.base, {rect, caption: it.caption, ok: it.ok, maxScale, outline: el}), delay, {group: 0});
      });
      this.stats.synthesized += steps - 1;
    }

    encode(opts) { return this.encoder.encode(opts); }
    encodeBase64(opts) { const r = this.encode(opts); return {gif: toBase64(r.bytes), report: {...r.report, ...this.stats}}; }
  }

  function isGifHeader(bytes) {
    return bytes.length >= 6 && ["GIF87a", "GIF89a"].includes(String.fromCharCode(...bytes.subarray(0, 6)));
  }

  /** Visit complete, composited GIF frames using the native decoder. Borrow each VideoFrame only until visit returns. */
  async function readGifFrames(blob, visit, {maxFrames = 256, maxPixels = 64000000, maxBytes = 32 * 1024 * 1024} = {}) {
    if (![maxFrames, maxPixels, maxBytes].every(v => Number.isSafeInteger(v) && v >= 0)) throw new RangeError("invalid GIF input limits");
    if (blob.size > maxBytes) throw new RangeError("GIF input byte limit exceeded");
    const data = await blob.arrayBuffer(), bytes = new Uint8Array(data);
    if (bytes.length < 13 || !isGifHeader(bytes)) throw new Error("invalid GIF header");
    const width = bytes[6] | bytes[7] << 8, height = bytes[8] | bytes[9] << 8;
    if (!width || !height || width * height > maxPixels) throw new RangeError("GIF decoded pixel limit exceeded");
    if (typeof ImageDecoder !== "function" || !await ImageDecoder.isTypeSupported("image/gif"))
      throw new Error("GIF frame decoding is not supported in this browser");
    const decoder = new ImageDecoder({data, type: "image/gif", preferAnimation: true});
    try {
      await Promise.all([decoder.tracks.ready, decoder.completed]);
      const frameCount = decoder.tracks.selectedTrack?.frameCount;
      if (!Number.isSafeInteger(frameCount) || frameCount < 1) throw new Error("GIF has no decoded frames");
      if (frameCount > maxFrames || width * height * frameCount > maxPixels) throw new RangeError("GIF frame or decoded pixel limit exceeded");
      for (let index = 0; index < frameCount; index++) {
        const {image, complete} = await decoder.decode({frameIndex: index, completeFramesOnly: true});
        try {
          if (!complete || image.displayWidth !== width || image.displayHeight !== height) throw new Error("incomplete GIF frame");
          const durationMs = image.duration === null ? null : image.duration / 1000;
          if (frameCount > 1 && (durationMs === null || !Number.isFinite(durationMs) || durationMs < 0)) throw new Error("invalid GIF frame duration");
          await visit({image, index, frameCount, durationMs, width, height});
        } finally { image.close(); }
      }
      return {width, height, frameCount};
    } finally { decoder.close(); }
  }

  function smearRgba(prev, next, width, height) {
    const out = new Uint8ClampedArray(prev.length);
    for (let y = 0; y < height; y++) {
      const row = y * width;
      for (let x = 0; x < width; x++) {
        const i = (row + x) * 4;
        const xl = (row + (x >= 3 ? x - 3 : 0)) * 4;
        const xr = (row + (x + 3 < width ? x + 3 : width - 1)) * 4;
        for (let c = 0; c < 4; c++) {
          out[i + c] = Math.round(prev[xl + c] * 0.2 + prev[i + c] * 0.25 + next[i + c] * 0.3 + next[xr + c] * 0.25);
        }
      }
    }
    return out;
  }

  function encodeMakerFrames(frames, {width, height, order, delay, smeared}) {
    const encoder = new Encoder({width, height});
    const ordered = frameOrder(frames.length, order);
    const preferred = Math.max(40, Math.min(80, Math.round(delay / 5)));
    const minMs = MIN_DELAY_CS * 10;
    for (let k = 0; k < ordered.length; k++) {
      const frame = frames[ordered[k]], next = frames[ordered[k + 1]];
      // Spend part of this frame's delay, keeping the next observation at its original time.
      // Skip stationary composed images and short intervals that cannot fit two GIF frames.
      const transition = Math.min(preferred, frame.delay - minMs);
      if (smeared && next && transition >= minMs) {
        const before = frame.data.data || frame.data, after = next.data.data || next.data;
        if (before.some((value, i) => i % 4 !== 3 && value !== after[i])) {
          encoder.add(frame.data, frame.delay - transition);
          encoder.add(smearRgba(before, after, width, height), transition);
          continue;
        }
      }
      encoder.add(frame.data, frame.delay);
    }
    return encoder.encode();
  }

  /** 🎞 gif_maker_html's [data-ui-gif-maker]: the images the visitor picks become one looping GIF, made and kept in the page
   *  (nothing is sent or stored); the size, the delay, an optional file-name caption, an optional smear transition within the selected delay,
   *  the playback order (forward, reverse, pingpong) and an optional pointer (a preset or the visitor's own picture, at X%, Y%
   *  of every frame) come from its controls. */
  function bindMaker(scope) {
    const doc = scope || (typeof document === "object" ? document : null);
    if (!doc) return [];
    return [...doc.querySelectorAll("[data-ui-gif-maker]")].map(box => {
      const $ = role => box.querySelector(`[data-ui-gif="${role}"]`), files = $("files"), status = $("status"), say = text => { status.textContent = text; };
      let url = null;
      if (typeof window === "object") window.addEventListener("pagehide", () => { if (url) { URL.revokeObjectURL(url); url = null; } });
      files.addEventListener("change", () => say(`🖼 ${files.files.length}${box.dataset.uiGifUnit || ""}`));
      $("make").addEventListener("click", async () => {
        const picked = [...files.files], unit = box.dataset.uiGifUnit || "";
        if (!picked.length) { say(box.dataset.uiGifEmpty || "📂"); return; }
        const [width, height] = $("size").value.split("x").map(Number), delay = Number($("delay").value), named = $("names").checked;
        const smeared = Boolean($("smear") && $("smear").checked);
        const kind = $("pointer").value, own = $("pointer-file").files[0];
        if (kind === "custom" && !own) { say(box.dataset.uiGifPointerEmpty); return; }
        const order = $("order").value, captionHeight = named ? 32 : 0;
        $("make").disabled = true;
        if (url) URL.revokeObjectURL(url);
        url = null;
        $("preview").hidden = true; $("preview").removeAttribute("src");
        $("save").hidden = true; $("save").removeAttribute("href");
        say(`⏳ ${picked.length}${unit}…`);
        try {
          const maxFrames = Math.min(256, Math.floor(32000000 / (width * (height + captionHeight))));
          if (picked.length > maxFrames || picked.reduce((n, file) => n + file.size, 0) > 32 * 1024 * 1024)
            throw new RangeError("image input byte or frame limit exceeded");
          const composer = new Composer({width, height, caption: captionHeight}), frames = [];
          let sourcePixels = 64000000;
          const pointer = kind === "none" ? null : await pointerAsset({...(kind === "custom" ? {image: own} : {preset: kind, label: $("pointer-label").value}),
            size: Math.round(Math.min(width, height) / 6), x: Number($("pointer-x").value) / 100, y: Number($("pointer-y").value) / 100});
          for (const file of picked) {
            const caption = named ? file.name : "";
            const add = (image, duration, rect) => {
              if (frames.length >= maxFrames) throw new RangeError("image frame limit exceeded");
              frames.push({data: composer.frame(image, {caption, pointer, rect}), delay: duration});
            };
            const header = new Uint8Array(await file.slice(0, 6).arrayBuffer());
            if (file.type === "image/gif" || isGifHeader(header)) {
              const info = await readGifFrames(file, ({image, frameCount, durationMs, width, height}) =>
                add(image, frameCount > 1 ? durationMs : delay, {x: 0, y: 0, w: width, h: height}),
                {maxFrames: maxFrames - frames.length, maxPixels: sourcePixels});
              sourcePixels -= info.width * info.height * info.frameCount;
            } else {
              const bitmap = await createImageBitmap(file);
              try {
                sourcePixels -= bitmap.width * bitmap.height;
                if (sourcePixels < 0) throw new RangeError("image decoded pixel limit exceeded");
                add(bitmap, delay);
              } finally { bitmap.close(); }
            }
          }
          const {bytes} = encodeMakerFrames(frames, {width, height: height + captionHeight, order, delay, smeared});
          url = URL.createObjectURL(new Blob([bytes], {type: "image/gif"}));
          $("preview").src = url; $("preview").hidden = false; $("save").href = url; $("save").hidden = false;
          say(`✅ ${picked.length}${unit} · 🎞 ${frames.length} · ${Math.max(1, Math.round(bytes.length / 1024))} KiB`);
        } catch (error) { say("⛔ " + error.message); }
        finally { $("make").disabled = false; }
      });
      return box;
    });
  }

  const api = {MIN_DELAY_CS, FONT, POINTERS, Encoder, Composer, Recorder, palette, lzw, assemble, bitsFor, fromBase64, toBase64, bindMaker, frameOrder, pointerAsset, readGifFrames, smearRgba, encodeMakerFrames};
  if (typeof module === "object" && module.exports) module.exports = api;
  root.UiGif = api;
  if (typeof document === "object" && document.querySelector) {   // a page with a maker binds it once the markup is there
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", () => bindMaker()); else bindMaker();
  }
})(typeof globalThis === "object" ? globalThis : this);
