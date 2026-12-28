/**
 * Run a browser task with optional deadline. cancel() rejects the pending result,
 * and the operation can observe the AbortSignal to stop its own work.
 */
export function startTask(run, {timeoutMs} = {}) {
  if (timeoutMs !== undefined && (!Number.isFinite(timeoutMs) || timeoutMs < 0 || timeoutMs > 2147483647))
    throw new RangeError("timeoutMs must be a non-negative timer value");
  const controller = new AbortController();
  const {signal} = controller;
  let timer, onAbort, finished = false;
  const stopped = new Promise((_, reject) => {
    onAbort = () => reject(signal.reason);
    signal.addEventListener("abort", onAbort, {once: true});
  });
  if (timeoutMs !== undefined) {
    timer = setTimeout(() => controller.abort(new DOMException("Task timed out", "TimeoutError")), timeoutMs);
  }
  const work = Promise.resolve().then(() => {
    signal.throwIfAborted();
    return run(signal);
  });
  const promise = Promise.race([stopped, work]).finally(() => {
    finished = true;
    clearTimeout(timer);
    signal.removeEventListener("abort", onAbort);
  });
  return {promise, cancel() { if (!finished) controller.abort(); }};
}

/** Match [id, ...payload] requests with [id, error, value] replies. A cancelled or
 * expired request stops the worker, since its synchronous work cannot observe an
 * AbortSignal. onClose(reason) runs once after the worker is stopped. The caller
 * can create a fresh worker and initialise it explicitly. */
export function workerClient(worker, {timeoutMs = 60000, onClose} = {}) {
  const pending = new Map();
  let sequence = 0, stopped = null;
  const finish = (id, error, value) => {
    const wait = pending.get(id);
    if (!wait) return; // late or duplicate reply
    pending.delete(id);
    wait.signal.removeEventListener("abort", wait.abort);
    if (error == null) wait.resolve(value);
    else wait.reject(error instanceof Error ? error : new Error(String(error)));
  };
  const close = (reason = new DOMException("Worker stopped", "AbortError")) => {
    if (stopped) return;
    stopped = reason instanceof Error ? reason : new Error(String(reason));
    worker.removeEventListener("message", message);
    worker.removeEventListener("error", failure);
    worker.removeEventListener("messageerror", failure);
    for (const id of pending.keys()) finish(id, stopped);
    worker.terminate();
    onClose?.(stopped);
  };
  const message = ({data}) => {
    if (Array.isArray(data)) finish(data[0], data[1], data[2]);
  };
  const failure = event => close(new Error(event.message || "Worker communication failed"));
  worker.addEventListener("message", message);
  worker.addEventListener("error", failure);
  worker.addEventListener("messageerror", failure);
  return {
    request(payload, options = {}) {
      if (!Array.isArray(payload)) throw new TypeError("Worker payload must be an array");
      const id = ++sequence;
      return startTask(signal => new Promise((resolve, reject) => {
        if (stopped) { reject(stopped); return; }
        const abort = () => close(signal.reason);
        signal.addEventListener("abort", abort, {once: true});
        pending.set(id, {resolve, reject, signal, abort});
        try { worker.postMessage([id, ...payload]); }
        catch (error) { finish(id, error); }
      }), {timeoutMs: options.timeoutMs ?? timeoutMs});
    },
    close,
    get pending() { return pending.size; },
    get closed() { return stopped !== null; },
  };
}
