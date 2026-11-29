"""Public Python lab controls retain the shared worker client's failure and disposal contract."""
from support import node26, node_js, pytest


@pytest.mark.parametrize("fault", ["boot", "load", "pagehide", "messageerror", "timeout"])
def test_pylab_recovers_only_after_explicit_load(fault):
    if not node26():
        pytest.skip("Node 26+ not available")
    node_js(r'''
import assert from "node:assert/strict";
import {workerClient} from "./js/async-task.js";
import {bindPylab} from "./js/pylab.js";
const fault = process.argv[2], events = new Map(), workers = [], urls = new Set(), intervals = new Set();
const nativeTimeout = globalThis.setTimeout;
globalThis.setTimeout = (fn, delay) => nativeTimeout(fn, delay === 60000 ? 5 : delay);
globalThis.setInterval = fn => { intervals.add(fn); return fn; };
globalThis.clearInterval = fn => intervals.delete(fn);
globalThis.addEventListener = (name, callback) => events.set(name, callback);
URL.createObjectURL = () => { const url = "blob:" + workers.length; urls.add(url); return url; };
URL.revokeObjectURL = url => urls.delete(url);
const view = JSON.stringify({figures: [], status: "ready", items: [], focus: null, details: "", text: "experiment", knobs: []});
let hold = false;
class Worker extends EventTarget {
  messages = []; terminated = 0; loaded = false;
  constructor() { super(); workers.push(this); }
  postMessage(data) {
    this.messages.push(data);
    const [id, name] = data;
    if (hold && name === "tick") return;
    const error = name === "boot" && fault === "boot" && workers.length === 1 ? "first boot failed"
      : name === "load" && fault === "load" && workers.length === 1 ? "invalid definition"
      : name !== "boot" && name !== "load" && !this.loaded ? "KeyError: net" : null;
    if (name === "load" && !error) this.loaded = true;
    queueMicrotask(() => this.dispatchEvent(new MessageEvent("message", {data: [id, error, name === "boot" ? "3.test" : view]})));
  }
  terminate() { this.terminated++; }
}
const elements = new Map();
function element(id) {
  if (!elements.has(id)) elements.set(id, {disabled: ["run", "step", "reset", "pick", "stimulate", "dims", "load"].includes(id),
    dataset: {}, attrs: {}, children: [], value: "", textContent: "", replaceChildren() {}, append() {}, querySelectorAll: () => [],
    reportValidity: () => true, getAttribute(name) { return this.attrs[name]; }, setAttribute(name, value) { this.attrs[name] = value; },
    addEventListener(name, callback) { this["on" + name] = callback; }, click() { if (!this.disabled) this.onclick?.(); }});
  return elements.get(id);
}
const cfg = {module: "lab", pyodide: "https://runtime.test/", sources: "sources.json", presets: [{label: "water", text: "experiment"}]};
const root = {dataset: {}, attrs: {}, setAttribute(name, value) { this.attrs[name] = value; },
  querySelector: selector => selector === "[data-pylab-config]" ? {textContent: JSON.stringify(cfg)} : element(selector.match(/data-pylab-([^\]]+)/)[1]),
  querySelectorAll: selector => selector.split(",").map(s => root.querySelector(s))};
globalThis.document = {hidden: false, createElement: () => element("new")};
globalThis.Option = class {};
globalThis.Plotly = {react() {}};
globalThis.getComputedStyle = () => ({color: "black"});
globalThis.location = {href: "https://lab.test/"};
const settled = () => new Promise(resolve => setImmediate(resolve));
bindPylab(root, {workerClient, Worker}); await settled();
if (!["boot", "load"].includes(fault)) {
  assert.equal(root.dataset.pylabReady, "true");
  hold = true;
  element("step").click(); await settled();
  element("reset").click(); // queued behind a request that will lose its worker
  if (fault === "pagehide") events.get("pagehide")();
  else if (fault === "messageerror") workers[0].dispatchEvent(new Event("messageerror"));
  else await new Promise(resolve => nativeTimeout(resolve, 20));
  await settled();
}
assert.equal(workers.length, 1, "queued operations must not create a worker after its state was lost");
assert.equal(workers[0].terminated, 1);
assert.equal(urls.size, 0);
assert.equal(intervals.size, 0);
assert.equal(root.dataset.pylabReady, undefined);
assert.equal(root.attrs["aria-busy"], "false");
assert.equal(element("load").disabled, false, "explicit load must remain available after failure");
for (const name of ["run", "step", "reset", "pick", "stimulate", "dims", "item"])
  assert.equal(element(name).disabled, true, name + " requires an initialized experiment");
assert.match(element("status").textContent, /「適用」.*最初から/);
hold = false;
events.get("pageshow")?.({persisted: true}); await settled();
assert.equal(workers.length, 1, "returning to the page must not replay stateful actions");
element("load").click(); await settled();
assert.equal(workers.length, 2);
assert.deepEqual(workers[1].messages.map(data => data[1]), ["boot", "load"]);
assert.equal(root.dataset.pylabReady, "true");
element("step").click(); await settled();
assert.equal(workers[1].messages.at(-1)[1], "tick");
assert.equal(element("status").textContent, "ready");
element("run").click(); assert.equal(intervals.size, 1);
events.get("pagehide")(); await settled();
assert.equal(workers[1].terminated, 1); assert.equal(intervals.size, 0); assert.equal(urls.size, 0);
''', fault, timeout=15)
