"""Public Python lab controls retain the shared worker client's failure and disposal contract."""
from support import node26, node_js, pytest


@pytest.mark.parametrize("fault", ["boot", "boot-timeout", "boot-pagehide", "load", "renderer", "renderer-pagehide", "renderer-missing", "render", "render-pagehide", "render-view",
                                    "pagehide", "messageerror", "idle-messageerror", "idle-error", "timeout"])
def test_pylab_recovers_only_after_explicit_load(fault):
    if not node26():
        pytest.skip("Node 26+ not available")
    node_js(r'''
import assert from "node:assert/strict";
import {pythonRoom, startTask} from "./js/async-task.js";
import {bindPylab} from "./js/pylab.js";
const fault = process.argv[2], events = new Map(), workers = [], urls = new Set(), intervals = new Set();
const nativeTimeout = globalThis.setTimeout;
globalThis.setTimeout = (fn, delay) => nativeTimeout(fn,
  (fault === "timeout" && delay === 60000) || (fault === "boot-timeout" && delay === 180000) ? 5 : delay);
globalThis.setInterval = fn => { intervals.add(fn); return fn; };
globalThis.clearInterval = fn => intervals.delete(fn);
globalThis.addEventListener = (name, callback) => events.set(name, callback);
URL.createObjectURL = () => { const url = "blob:" + workers.length; urls.add(url); return url; };
URL.revokeObjectURL = url => urls.delete(url);
let hold = false;
class Worker extends EventTarget {
  messages = []; terminated = 0; definition = null; dims = 2; ticks = 0;
  constructor() { super(); workers.push(this); }
  postMessage(data) {
    this.messages.push(data);
    const [id, name, args] = data;
    if ((hold && name === "tick") || (name === "boot" && workers.length === 1 && ["boot-timeout", "boot-pagehide"].includes(fault))) return;
    const error = name === "boot" && fault === "boot" && workers.length === 1 ? "first boot failed"
      : name === "load" && fault === "load" && workers.length === 1 ? "invalid definition"
      : name !== "boot" && name !== "load" && this.definition === null ? "experiment not loaded" : null;
    if (name === "load" && !error) {
      this.definition = args[0]; this.dims = 2; this.ticks = 0;
    }
    if (name === "view" && args[0]) this.dims = args[0];
    if (name === "tick") this.ticks += args[0];
    const view = JSON.stringify({figures: [{data: [{type: this.dims === 3 ? "scatter3d" : "scatter"}]}],
      status: "tick " + this.ticks, items: [["tank", "Tank"]], focus: "tank",
      text: this.definition, knobs: [{index: 0, label: "Rate", value: 4}]});
    queueMicrotask(() => this.dispatchEvent(new MessageEvent("message", {data: [id, error, name === "boot" ? "3.test" : view]})));
  }
  terminate() { this.terminated++; }
}
const elements = new Map();
function control() {
  return {disabled: false, dataset: {}, attrs: {}, children: [], value: "", textContent: "",
    get lastChild() { return this.children.at(-1); },
    replaceChildren(...children) { this.children = children; },
    append(...children) { this.children.push(...children); },
    querySelectorAll: () => [], checkValidity: () => true, reportValidity: () => true,
    getAttribute(name) { return this.attrs[name]; }, setAttribute(name, value) { this.attrs[name] = value; },
    addEventListener(name, callback) { this["on" + name] = callback; }, click() { if (!this.disabled) this.onclick?.(); },
    remove() { this.removed = true; }};
}
function element(id) {
  if (!elements.has(id)) elements.set(id, control());
  return elements.get(id);
}
element("knobs").querySelectorAll = () => element("knobs").children.map(label => label.lastChild);
const knob = () => element("knobs").lastChild.lastChild;
const figureType = () => element("figures").lastChild.data[0].type;
const cfg = {module: "lab", pyodide: "https://runtime.test/", sources: "sources.json", renderer: "./modules/図.mjs?caller=1",
  renderer_options: {layout: {font: {family: "Caller font"}}, config: {responsive: true}},
  presets: [{label: "water", text: "experiment"}, {label: "other", text: "other definition"}]};
const root = {dataset: {}, attrs: {}, setAttribute(name, value) { this.attrs[name] = value; },
  querySelector: selector => selector === "[data-pylab-config]" ? {textContent: JSON.stringify(cfg)} : element(selector.match(/data-pylab-([^\]]+)/)[1])};
const imports = [], importCache = new Map(), rendererFault = fault.startsWith("renderer");
let finishRenderer, finishRender, drawCalls = 0;
const renderer = {renderFigure(el, figure, options) {
  assert.deepEqual(options, cfg.renderer_options, "caller-authored options reach the owning renderer unchanged");
  if (++drawCalls === 1) {
    if (fault === "render") return Promise.reject(new Error("render rejected"));
    if (fault === "render-pagehide") return new Promise(resolve => { finishRender = () => {
      el.data = [{type: "stale render"}]; resolve();
    }; });
  }
  if (drawCalls === 2 && fault === "render-view") return Promise.reject(new Error("updated render rejected"));
  el.data = figure.data;
}};
const loadRenderer = source => {
  if (importCache.has(source)) return importCache.get(source);
  imports.push(source);
  let loaded = Promise.resolve(renderer);
  if (imports.length === 1) {
    if (fault === "renderer") loaded = Promise.reject(new Error("module request rejected"));
    if (fault === "renderer-pagehide") loaded = new Promise(resolve => { finishRenderer = resolve; });
    if (fault === "renderer-missing") loaded = Promise.resolve({});
  }
  importCache.set(source, loaded); // Native import() shares pending, rejected and fulfilled entries by URL.
  return loaded;
};
globalThis.document = {hidden: false, createElement: control,
  head: {append() { assert.fail("pylab must not inject classic scripts"); }}};
globalThis.Option = class {};
globalThis.location = {href: "https://lab.test/"};
const settled = () => new Promise(resolve => setImmediate(resolve));
const lab = bindPylab(root, {pythonRoom, startTask, Worker, loadRenderer}); await settled();
if (["boot-pagehide", "renderer-pagehide", "render-pagehide"].includes(fault)) {
  events.get("pagehide")({persisted: true});
  await settled();
}
if (fault === "boot-timeout") await new Promise(resolve => nativeTimeout(resolve, 15));
let finishFile, readingFile;
if (!rendererFault && !["boot", "boot-timeout", "boot-pagehide", "load", "render", "render-pagehide"].includes(fault)) {
  assert.equal(root.dataset.pylabReady, "true");
  element("dims").click(); await settled();
  if (fault !== "render-view") assert.equal(figureType(), "scatter3d");
  if (fault === "render-view") {
    assert.equal(root.dataset.pylabReady, undefined, "an unrendered updated result stops the experiment");
  } else if (fault.startsWith("idle-")) {
    element("run").click();
    assert.equal(intervals.size, 1);
    workers[0].dispatchEvent(new Event(fault.slice(5)));
    assert.equal(root.dataset.pylabReady, undefined, "idle failures invalidate the UI immediately");
  } else {
    hold = true;
    const pending = lab.act("tick", 1); await settled();
    element("reset").click(); // queued behind a request that will lose its worker
    if (fault === "pagehide") {
      element("file").files = [{size: 10, text: () => new Promise(resolve => { finishFile = resolve; })}];
      readingFile = element("file").onchange();
      events.get("pagehide")({persisted: true});
    } else if (fault === "messageerror") workers[0].dispatchEvent(new Event("messageerror"));
    await pending;
  }
  await settled();
  assert.equal(workers[0].messages.some(data => data[1] === "reset"), false);
  assert.equal(knob().disabled, true);
}
const previousWorkers = rendererFault ? 0 : 1;
assert.equal(workers.length, previousWorkers, "queued operations must not create a worker after its state was lost");
assert.equal(imports.length, 1);
assert.equal(new URL(imports[0]).origin, "https://lab.test");
assert.equal(new URL(imports[0]).searchParams.get("caller"), "1");
if (!rendererFault) assert.equal(workers[0].terminated, 1);
assert.equal(urls.size, 0);
assert.equal(intervals.size, 0);
assert.equal(root.dataset.pylabReady, undefined);
assert.equal(root.attrs["aria-busy"], "false");
assert.equal(element("load").disabled, false, "explicit load must remain available after failure");
for (const name of ["run", "step", "reset", "pick", "seed", "stimulate", "dims", "item"])
  assert.equal(element(name).disabled, true, name + " requires an initialized experiment");
assert.match(element("status").textContent, /「適用」.*最初から/);
hold = false;
events.get("pageshow")?.({persisted: true}); await settled();
if (readingFile) {
  finishFile("stale file");
  await readingFile;
  assert.equal(element("text").value, "experiment");
}
element("preset").selectedIndex = 1;
element("preset").onchange();
assert.equal(element("text").value, "other definition");
element("file").files = [{size: 12, text: async () => "revised definition"}];
await element("file").onchange();
await lab.act("tick", 1);
await settled();
assert.equal(workers.length, previousWorkers, "returning and editing the definition must not start a worker");
element("load").click();
element("step").click(); // a user cannot advance while the replacement is loading
await settled();
assert.equal(workers.length, previousWorkers + 1);
assert.equal(imports.length, rendererFault ? 2 : 1);
if (rendererFault)
  assert.equal(new URL(imports[1]).searchParams.get("pylab_attempt"), "1", "interrupted/failed imports require a fresh URL");
finishRenderer?.({renderFigure() { assert.fail("a cancelled import must not replace the current renderer"); }});
finishRender?.();
await settled();
const replacement = workers.at(-1);
assert.deepEqual(replacement.messages.map(data => data[1]), ["boot", "load"]);
assert.deepEqual(replacement.messages[1][2], ["revised definition"]);
assert.equal(root.dataset.pylabReady, "true");
assert.equal(element("status").textContent, "tick 0");
assert.equal(element("dims").getAttribute("aria-pressed"), "false");
assert.equal(figureType(), "scatter");
assert.equal(typeof globalThis.Plotly, "undefined");
assert.equal(knob().disabled, false);
for (let i = 0; i < 3; i++) element("step").click();
await settled();
assert.deepEqual(replacement.messages.map(data => data[1]), ["boot", "load", "tick", "tick", "tick"]);
assert.equal(element("status").textContent, "tick 3");
element("run").click(); assert.equal(intervals.size, 1);
events.get("pagehide")(); await settled();
assert.equal(replacement.terminated, 1); assert.equal(intervals.size, 0); assert.equal(urls.size, 0);
''', fault, timeout=15)
