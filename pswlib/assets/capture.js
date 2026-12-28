// 🎬 capture.js: the capture overlay (capture_overlay_html). No motion: every change is written at once.
export const CAPTURE_DETECTION = {waiting: "⏳ 待機中", found: "🎯 要素を検出", missing: "⚠️ 未検出"};
export function captureElapsed(ms) {
  if (!Number.isInteger(ms) || ms < 0) throw new Error("elapsed time is a non-negative integer of milliseconds");
  return `${Math.floor(ms / 60000)}:${String(Math.floor(ms / 1000) % 60).padStart(2, "0")}.${Math.floor(ms / 100) % 10}`;
}
// Focus in a field: an input, a textarea, a select or editable text (isContentEditable: contenteditable on it or an ancestor, not a
// contenteditable="false" island). composedPath()[0] is the focused element itself, inside an open shadow root too (or the document, for a script's event).
const typing = event => { const node = event.composedPath()[0]; return node instanceof Element && (node.matches("input, textarea, select") || node.isContentEditable); };
export function bindCapture(root = document) {
  return [...root.querySelectorAll("[data-ui-capture]")].filter(box => !box.hasAttribute("data-ui-capture-bound")).map(box => {
    box.setAttribute("data-ui-capture-bound", "");
    const $ = name => box.querySelector(`[data-ui-capture-${name}]`), bar = box.querySelector(".ui-progress-bar");
    const texts = box.querySelectorAll(".ui-progress-bar, .ui-progress-text"), dial = box.querySelector("[data-ui-seed]");
    let step = Number(bar.value), steps = Number(bar.max);
    const control = {
      hide() { box.hidden = true; },
      show() { box.hidden = false; },
      toggle() { box.hidden = !box.hidden; },
      remove() { document.removeEventListener("keydown", key); box.remove(); },
      set(state) {
        const next = {step, steps, ...state};
        if (!Number.isInteger(next.steps) || next.steps < 1 || !Number.isInteger(next.step) || next.step < 0 || next.step > next.steps)
          throw new Error("a capture step is an integer from 0 to steps (steps >= 1)");
        if (state.detection !== undefined && !(state.detection in CAPTURE_DETECTION)) throw new Error(`unknown detection state: ${state.detection}`);
        if (state.seed !== undefined && !(dial && Number.isInteger(state.seed) && state.seed >= 0 && state.seed <= Number(dial.max)))
          throw new Error("a seed is an integer on this overlay's dial");
        if (state.elapsed !== undefined) captureElapsed(state.elapsed);
        step = next.step; steps = next.steps;
        $("step").textContent = `${step}/${steps}`;
        bar.max = steps; bar.value = step;
        for (const t of texts) t.textContent = `${step} / ${steps}`;
        if (state.elapsed !== undefined) $("elapsed").textContent = captureElapsed(state.elapsed);
        if (state.detection !== undefined) { $("detect").dataset.state = state.detection; $("detect").textContent = CAPTURE_DETECTION[state.detection]; }
        if (state.live !== undefined) $("live").hidden = !state.live;
        if (state.seed !== undefined) { dial.value = String(state.seed); dial.dispatchEvent(new Event("input", {bubbles: true})); }
      },
    };
    const key = event => {      // the physical H key (event.code: Option+H on a Mac types ˙, so event.key is no use); never while typing or held down
      if (event.repeat || !event.altKey || event.code !== "KeyH" || event.ctrlKey || event.metaKey || typing(event)) return;
      event.preventDefault(); control.toggle();
    };
    document.addEventListener("keydown", key);
    $("hide").addEventListener("click", control.hide);
    box.addEventListener("ui-capture", event => {
      const detail = event.detail;
      if (detail.action === undefined) control.set(detail);
      else if (["hide", "show", "toggle", "remove"].includes(detail.action)) control[detail.action]();
      else throw new Error(`unknown capture action: ${detail.action}`);
    });
    return control;
  });
}
