from support import node_js


def test_browser_task_resolves_cancels_and_times_out():
    node_js("""
import assert from "node:assert/strict";
import {startTask} from "./js/async-task.js";

assert.equal(await startTask(() => 42).promise, 42);
assert.throws(() => startTask(() => {}, {timeoutMs: -1}), RangeError);

let cleanup = 0;
const running = startTask(signal => new Promise(() =>
  signal.addEventListener("abort", () => cleanup++, {once: true})
));
await Promise.resolve();
running.cancel();
await assert.rejects(running.promise, {name: "AbortError"});
assert.equal(cleanup, 1);

let signal, rejectLate;
const timed = startTask(taskSignal => {
  signal = taskSignal;
  return new Promise((_, reject) => { rejectLate = reject; });
}, {timeoutMs: 5});
await assert.rejects(timed.promise, {name: "TimeoutError"});
assert.equal(signal.aborted, true);
rejectLate(new Error("late failure"));
await new Promise(resolve => setTimeout(resolve, 0));
""")


def test_worker_requests_release_waiters_and_stop_on_cancel_or_failure():
    node_js("""
import assert from "node:assert/strict";
import {workerClient} from "./js/async-task.js";
class Worker extends EventTarget {
  messages = []; terminated = 0;
  postMessage(data) { this.messages.push(data); }
  terminate() { this.terminated++; }
  reply(data) { this.dispatchEvent(new MessageEvent("message", {data})); }
}
const worker = new Worker(), client = workerClient(worker);
for (let i = 0; i < 256; i++) {
  const task = client.request(["echo", i]);
  await Promise.resolve();
  const [id, name, value] = worker.messages.at(-1);
  assert.equal(name, "echo");
  worker.reply([id, null, value]);
  assert.equal(await task.promise, i);
  assert.equal(client.pending, 0);
  worker.reply([id, null, "late duplicate"]);
}
const rejected = client.request(["fail"]);
await Promise.resolve();
worker.reply([worker.messages.at(-1)[0], "bad input"]);
await assert.rejects(rejected.promise, /bad input/);
assert.equal(client.pending, 0);
assert.equal(client.closed, false);
worker.postMessage = () => { throw new DOMException("cannot clone", "DataCloneError"); };
await assert.rejects(client.request(["bad payload"]).promise, {name: "DataCloneError"});
assert.equal(client.pending, 0);
client.close(); client.close();
assert.equal(worker.terminated, 1);

for (const action of ["cancel", "timeout", "error", "messageerror"]) {
  const worker = new Worker(), client = workerClient(worker);
  const first = client.request(["pending"], {timeoutMs: action === "timeout" ? 5 : 60000});
  const second = client.request(["also pending"]);
  const results = Promise.allSettled([first.promise, second.promise]);
  await Promise.resolve();
  if (action === "cancel") first.cancel();
  else if (action !== "timeout") worker.dispatchEvent(new Event(action));
  assert.ok((await results).every(result => result.status === "rejected"), action);
  assert.equal(client.pending, 0, action);
  assert.equal(worker.terminated, 1, action);
  assert.equal(client.closed, true, action);
  await assert.rejects(client.request(["after close"]).promise);
}
""")


def test_python_room_recovery_releases_worker_and_abort_listeners():
    node_js("""
import assert from "node:assert/strict";
import {getEventListeners} from "node:events";
import {pythonRoom} from "./js/async-task.js";

const workers = [], urls = new Set(), timers = new Set(), signals = [], lost = [];
const nativeSetTimeout = globalThis.setTimeout, nativeClearTimeout = globalThis.clearTimeout;
const NativeAbortController = globalThis.AbortController;
globalThis.setTimeout = (callback, delay) => {
  const id = nativeSetTimeout(() => { timers.delete(id); callback(); }, delay);
  timers.add(id); return id;
};
globalThis.clearTimeout = id => { timers.delete(id); nativeClearTimeout(id); };
globalThis.AbortController = class extends NativeAbortController {
  constructor() { super(); signals.push(this.signal); }
};
globalThis.location = {href: "https://lab.test/"};
let nextURL = 0, fault;
URL.createObjectURL = () => { const url = "blob:room/" + ++nextURL; urls.add(url); return url; };
URL.revokeObjectURL = url => urls.delete(url);
class Worker extends EventTarget {
  terminated = 0;
  constructor() { super(); this.fault = fault; workers.push(this); }
  postMessage([id, name]) {
    if (name === "hang" || (name === "boot" && this.fault === "boot-timeout")) return;
    const error = name === "boot" && this.fault === "boot-error" ? "boot failed" : null;
    queueMicrotask(() => this.dispatchEvent(new MessageEvent("message", {
      data: [id, error, name === "boot" ? {python: "3.test"} : "answer"],
    })));
  }
  terminate() { this.terminated++; }
}
const room = pythonRoom({runtime: "runtime/", sources: "sources.json", module: "lab", Worker,
                         bootMs: 5, onLost: error => lost.push(error)});
for (let cycle = 0; cycle < 4; cycle++) {
  for (fault of ["close", "error", "messageerror", "timeout", "boot-error", "boot-timeout"]) {
    const previousLost = lost.length, previousWorkers = workers.length;
    if (fault.startsWith("boot-")) {
      await assert.rejects(room.boot(), fault === "boot-error" ? /boot failed/ : {name: "TimeoutError"});
    } else {
      await room.boot();
      assert.equal(await room.call("echo"), "answer");
      if (fault === "timeout") await assert.rejects(room.call("hang", [], undefined, {timeoutMs: 5}), {name: "TimeoutError"});
      else if (fault === "close") room.close();
      else workers.at(-1).dispatchEvent(new Event(fault));
    }
    room.close(); // repeated closes do not notify, terminate twice, or retain listeners
    assert.equal(room.ready, false, fault);
    assert.equal(workers.length, previousWorkers + 1, fault);
    assert.equal(lost.length, previousLost + Number(!["close", "boot-error"].includes(fault)), fault);
    await assert.rejects(room.call("after close"), /not started/);
    for (const worker of workers) {
      assert.equal(worker.terminated, 1, fault);
      for (const event of ["message", "error", "messageerror"])
        assert.equal(getEventListeners(worker, event).length, 0, fault + " must release " + event);
    }
    assert.equal(urls.size, 0, fault);
    assert.equal(timers.size, 0, fault);
    assert.ok(signals.every(signal => getEventListeners(signal, "abort").length === 0), fault);
  }
}
""")


def test_python_room_restarts_a_failed_boot_from_its_loss_callback():
    node_js("""
import assert from "node:assert/strict";
import {pythonRoom} from "./js/async-task.js";

globalThis.location = {href: "https://lab.test/"};
for (const event of ["error", "messageerror"]) {
  const workers = [];
  let replacement, lost = 0;
  class Worker extends EventTarget {
    terminated = 0;
    constructor() { super(); workers.push(this); }
    postMessage([id, name]) {
      assert.equal(name, "boot");
      if (workers.length === 1) return;
      queueMicrotask(() => this.dispatchEvent(new MessageEvent("message", {data: [id, null, {python: "3.test"}]})));
    }
    terminate() { this.terminated++; }
  }
  const room = pythonRoom({runtime: "runtime/", sources: "sources.json", module: "lab", Worker,
    onLost() { lost++; replacement = room.boot(); }});
  const first = room.boot();
  const rejected = assert.rejects(first, /communication failed/);
  await new Promise(resolve => setImmediate(resolve));
  workers[0].dispatchEvent(new Event(event));
  assert.notStrictEqual(replacement, first, "the loss callback must start a new boot");
  assert.strictEqual(room.boot(), replacement, "concurrent retry shares the replacement boot");
  await rejected;
  assert.deepEqual(await replacement, {python: "3.test"});
  assert.equal(workers.length, 2);
  assert.equal(workers[0].terminated, 1);
  assert.equal(lost, 1);
  assert.equal(room.ready, true);
  room.close();
  assert.equal(workers[1].terminated, 1);
  assert.equal(lost, 1, "an intentional close is not a worker loss");
}
""")


def test_python_room_close_invalidates_an_unstarted_boot():
    node_js("""
import assert from "node:assert/strict";
import {pythonRoom} from "./js/async-task.js";

let created = 0, terminated = 0;
class Worker extends EventTarget {
  constructor() { super(); created++; }
  postMessage([id, name]) {
    assert.equal(name, "boot");
    queueMicrotask(() => this.dispatchEvent(new MessageEvent("message", {data: [id, null, {python: "3.test"}]})));
  }
  terminate() { terminated++; }
}

globalThis.location = {href: "https://lab.test/"};
const room = pythonRoom({runtime: "runtime/", sources: "sources.json", module: "lab", Worker});
for (let i = 0; i < 8; i++) {
  const discarded = room.boot();
  assert.strictEqual(room.boot(), discarded);
  room.close();
  const replacement = room.boot();
  assert.notStrictEqual(replacement, discarded);
  await assert.rejects(discarded, {name: "AbortError"});
  assert.deepEqual(await replacement, {python: "3.test"});
  assert.equal(created, i + 1);
  assert.equal(room.ready, true);
  room.close();
  assert.equal(room.ready, false);
  assert.equal(terminated, created);
}
""")
