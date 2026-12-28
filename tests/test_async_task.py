from support import node_js
from pswlib import sources as sourceslib  # #710: split out of pysaiyanweboo.py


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


def test_python_room_is_makimonos_source_byte_for_byte():
    """🐍 async-task.js = PSWB's workerClient + MAKIMONO's room (pswlib/makimono_pyodide.py); its lifecycle tests live in MAKIMONO."""
    import pysaiyanweboo
    from pswlib.makimono_pyodide import python_room_source
    source = sourceslib.js_source("async-task.js")
    assert source.endswith(python_room_source()) and "export function workerClient" in source
    assert source.count("export function pythonRoom") == 1
