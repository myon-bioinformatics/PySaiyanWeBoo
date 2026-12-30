"""Tests for pswlib.magsafe_ui interactive display component (#846)."""
from __future__ import annotations

import json
import math
import subprocess
import unittest

from pswlib import magsafe_ui


class MagsafeUIHtmlTests(unittest.TestCase):
    def test_renders_semantic_structure_and_touch_action(self):
        html = magsafe_ui.magsafe_ui_html(
            id="demo-magsafe",
            initial_snapshot={
                "state": "capturing",
                "offset_mm": 6.5,
                "angle_deg": -22.5,
                "potential": -0.742,
                "curves": [],
            },
        )
        self.assertIn('id="demo-magsafe"', html)
        self.assertIn('data-magsafe-ui', html)
        self.assertIn('touch-action:none', html)
        self.assertIn('prefers-reduced-motion:reduce', html)
        self.assertIn('role="alert"', html)
        self.assertIn('data-magsafe-state data-state="capturing"', html)
        self.assertIn('6.50', html)
        self.assertIn('-22.5', html)
        self.assertIn('-0.742', html)
        self.assertIn('setPointerCapture', html)
        self.assertIn('data-magsafe-sound', html)
        self.assertIn('data-magsafe-preset="standard"', html)

    def test_contains_no_physics_or_potential_equations(self):
        source = magsafe_ui._SCRIPT
        for forbidden in ("Math.exp", "Math.sin", "Math.cos", "Math.atan2", "Math.hypot", "sigma_r"):
            self.assertNotIn(forbidden, source)

    def test_rejects_invalid_inputs(self):
        with self.assertRaises(ValueError):
            magsafe_ui.magsafe_ui_html(id="bad id!")
        with self.assertRaises(ValueError):
            magsafe_ui.magsafe_ui_html(title="   ")
        with self.assertRaises(ValueError):
            magsafe_ui.magsafe_ui_html(viewbox_mm=math.nan)
        with self.assertRaises(ValueError):
            magsafe_ui.magsafe_ui_html(presets=[])
        with self.assertRaises(ValueError):
            magsafe_ui.magsafe_ui_html(initial_snapshot={"state": "invalid"})
        with self.assertRaises(ValueError):
            magsafe_ui.magsafe_ui_html(initial_snapshot={"offset_mm": -1.0})


class MagsafeUIRuntimeTests(unittest.TestCase):
    def test_lifecycle_reduced_motion_raf_and_error_in_node(self):
        harness = r"""
const script = process.argv[1];
let rafCalls = 0;
let rafCanceled = 0;
let nextRafId = 1;
const rafQueue = new Map();
const listeners = new Set();
let observerDisconnected = 0;
let observerCallback = null;
let reducedMotionMatches = false;

function makeEl(tag, attrs = {}) {
  const el = {
    tagName: tag.toUpperCase(),
    dataset: {},
    attributes: { ...attrs },
    children: [],
    hidden: false,
    checked: false,
    value: "",
    textContent: "",
    style: {},
    firstChild: null,
    setAttribute(k, v) {
      this.attributes[k] = String(v);
      if (k === "data-state") this.dataset.state = String(v);
    },
    getAttribute(k) { return this.attributes[k] ?? null; },
    appendChild(child) {
      this.children.push(child);
      this.firstChild = this.children[0] || null;
      return child;
    },
    removeChild(child) {
      this.children = this.children.filter(c => c !== child);
      this.firstChild = this.children[0] || null;
    },
    addEventListener(type, fn, opts = {}) {
      const rec = { el, type, fn };
      listeners.add(rec);
      if (opts.signal) opts.signal.addEventListener("abort", () => listeners.delete(rec), { once: true });
    },
    dispatchEvent(evt) {
      for (const rec of [...listeners]) {
        if (rec.el === el && rec.type === evt.type) rec.fn(evt);
      }
    },
    querySelector(sel) { return queryMap.get(sel) || null; },
    querySelectorAll(sel) { return queryAllMap.get(sel) || []; },
    getBoundingClientRect() { return { left: 0, top: 0, width: 200, height: 200 }; },
    setPointerCapture() {},
    releasePointerCapture() {},
  };
  return el;
}

const layers = {};
for (const name of ["contours", "rings", "trajectory", "vectors", "ripple"]) {
  layers[name] = makeEl("g");
}
const svg = makeEl("svg");
svg.querySelector = sel => {
  const m = sel.match(/data-magsafe-layer="([^"]+)"/);
  return m ? layers[m[1]] : null;
};

const stage = makeEl("div");
const pill = makeEl("span");
const errorEl = makeEl("p"); errorEl.hidden = true;
const soundEl = makeEl("input"); soundEl.checked = false;
const kpiOff = makeEl("span");
const kpiAng = makeEl("span");
const kpiPot = makeEl("span");
const presetStd = makeEl("button", { "data-magsafe-preset": "standard" });
const resetBtn = makeEl("button");
const pStrength = makeEl("input"); pStrength.value = "1.0";
const pAngle = makeEl("input"); pAngle.value = "35";
const pDamp = makeEl("input"); pDamp.value = "0.45";
const oStrength = makeEl("output");
const oAngle = makeEl("output");
const oDamp = makeEl("output");
const configEl = makeEl("script");
configEl.textContent = JSON.stringify({
  id: "test-sim",
  viewbox_mm: 55,
  presets: [{ id: "standard", label: "標準", strength: 1.0, initial_angle_deg: 35, damping: 0.45 }],
  initial_snapshot: { state: "outside", offset_mm: 24.0, angle_deg: 40.0, potential: -0.01, curves: [] },
  state_labels: { outside: "捕捉ゾーン外", capturing: "引き込み中", snapped: "吸着完了", error: "エラー" },
  sound_default: false,
});

const root = makeEl("section", { "data-magsafe-id": "test-sim" });
const queryMap = new Map([
  ["[data-magsafe-config]", configEl],
  ["[data-magsafe-stage]", stage],
  ["[data-magsafe-svg]", svg],
  ["[data-magsafe-state]", pill],
  ["[data-magsafe-error]", errorEl],
  ["[data-magsafe-sound]", soundEl],
  ['[data-magsafe-kpi="offset_mm"]', kpiOff],
  ['[data-magsafe-kpi="angle_deg"]', kpiAng],
  ['[data-magsafe-kpi="potential"]', kpiPot],
  ['[data-magsafe-param="strength"]', pStrength],
  ['[data-magsafe-param="initial_angle_deg"]', pAngle],
  ['[data-magsafe-param="damping"]', pDamp],
  ['[data-magsafe-out="strength"]', oStrength],
  ['[data-magsafe-out="initial_angle_deg"]', oAngle],
  ['[data-magsafe-out="damping"]', oDamp],
  ["[data-magsafe-reset]", resetBtn],
]);
const queryAllMap = new Map([
  ["[data-magsafe-preset]", [presetStd]],
]);

const docListeners = new Set();
global.document = {
  hidden: false,
  querySelectorAll() { return []; },
  createElementNS(_ns, tag) { return makeEl(tag); },
  addEventListener(type, fn, opts = {}) {
    const rec = { type, fn };
    docListeners.add(rec);
    if (opts.signal) opts.signal.addEventListener("abort", () => docListeners.delete(rec), { once: true });
  },
};
const winListeners = new Set();
global.window = {
  matchMedia() {
    return {
      get matches() { return reducedMotionMatches; },
      addEventListener(type, fn, opts = {}) {
        const rec = { type, fn };
        winListeners.add(rec);
        if (opts.signal) opts.signal.addEventListener("abort", () => winListeners.delete(rec), { once: true });
      },
    };
  },
  addEventListener(type, fn, opts = {}) {
    const rec = { type, fn };
    winListeners.add(rec);
    if (opts.signal) opts.signal.addEventListener("abort", () => winListeners.delete(rec), { once: true });
  },
};
global.CustomEvent = class { constructor(type, init = {}) { this.type = type; this.detail = init.detail; } };
global.IntersectionObserver = class {
  constructor(cb) { observerCallback = cb; }
  observe() {}
  disconnect() { observerDisconnected++; }
};
global.requestAnimationFrame = fn => {
  rafCalls++;
  const id = nextRafId++;
  rafQueue.set(id, fn);
  return id;
};
global.cancelAnimationFrame = id => {
  if (rafQueue.delete(id)) rafCanceled++;
};

eval(script);

// 1. Repeated mount/unmount leaves zero listeners, zero pending rAF, and disconnects observer
for (let i = 0; i < 5; i++) {
  const api = global.window.pswbMountMagsafeUI(root);
  api.update({ state: "capturing", offset_mm: 5.0, angle_deg: 10.0, potential: -0.8, curves: [] });
  api.unmount();
}
if (listeners.size !== 0 || docListeners.size !== 0 || winListeners.size !== 0) {
  throw new Error(`listener leak: el=${listeners.size} doc=${docListeners.size} win=${winListeners.size}`);
}
if (rafQueue.size !== 0 || observerDisconnected !== 5) {
  throw new Error(`resource leak: raf=${rafQueue.size} io=${observerDisconnected}`);
}

// 2. render.curve/1 + snap sound + rAF stops when snapped
let soundCount = 0;
const api = global.window.pswbMountMagsafeUI(root, { onSnapSound: () => { soundCount++; } });
api.setSoundEnabled(true);
api.update({
  state: "snapped",
  offset_mm: 0.1,
  angle_deg: 0.2,
  potential: -1.35,
  curves: [
    { schema: "render.curve/1", id: "snap_trajectory", role: "trajectory", points: [[10, 0], [0, 0]] },
    { schema: "other/1", id: "ignored", points: [[0, 0], [5, 5]] },
  ],
});
if (pill.dataset.state !== "snapped" || kpiOff.textContent !== "0.10" || soundCount !== 1) {
  throw new Error(`snap update failed: state=${pill.dataset.state} kpi=${kpiOff.textContent} sound=${soundCount}`);
}
if (layers.trajectory.children.length !== 1 || rafQueue.size !== 0) {
  throw new Error(`curve/raf check failed: curves=${layers.trajectory.children.length} raf=${rafQueue.size}`);
}

// 3. prefers-reduced-motion applies updates immediately without scheduling rAF
reducedMotionMatches = true;
const beforeRaf = rafCalls;
const apiRM = global.window.pswbMountMagsafeUI(root);
apiRM.update({ state: "capturing", offset_mm: 4.0, angle_deg: 8.0, potential: -0.9, curves: [] });
if (rafCalls !== beforeRaf || pill.dataset.state !== "capturing" || kpiOff.textContent !== "4.00") {
  throw new Error("reduced motion should bypass rAF and apply immediately");
}

// 4. Error banner
apiRM.setError("test failure");
if (errorEl.hidden || errorEl.textContent !== "test failure" || pill.dataset.state !== "error") {
  throw new Error("error banner check failed");
}

// 5. Offscreen stops rAF
reducedMotionMatches = false;
const apiVis = global.window.pswbMountMagsafeUI(root);
apiVis.update({ state: "capturing", offset_mm: 3.0, angle_deg: 5.0, potential: -1.0, curves: [] });
if (rafQueue.size !== 1) throw new Error("expected 1 queued rAF while capturing");
observerCallback([{ target: root, isIntersecting: false }]);
if (rafQueue.size !== 0) throw new Error("expected rAF to stop when offscreen");
apiVis.unmount();

console.log(JSON.stringify({ ok: true, rafCalls, rafCanceled, observerDisconnected }));
"""
        proc = subprocess.run(
            ["node", "-e", harness, magsafe_ui._SCRIPT],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=f"stderr={proc.stderr}\nstdout={proc.stdout}")
        data = json.loads(proc.stdout.strip())
        self.assertTrue(data["ok"])


if __name__ == "__main__":
    unittest.main()
