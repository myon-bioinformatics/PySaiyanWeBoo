/* PSWB pylab: 🐍 a Python module that Pyodide runs in a worker answers the page as JSON — Plotly figures, a status, details, items, knobs
and the definition text — and the page draws it (pylab_html is the markup and the contract). Its Python room is async-task.js's pythonRoom. */
export const pylabError = (error) => "⚠️ " + String(error?.message ?? error).trim().split("\n").pop();   // a Python traceback's last line
export function bindPylab(root, {pythonRoom, startTask, Worker = globalThis.Worker, loadRenderer = source => import(source)} = {}) {
  const cfg = JSON.parse(root.querySelector("[data-pylab-config]").textContent);
  const $ = (name) => root.querySelector("[data-pylab-" + name + "]");
  // 🐍 the shared room: started by a load (📜 「適用」) only; lost between calls, the lab stops at once
  const room = pythonRoom({runtime: cfg.pyodide, sources: cfg.sources, module: cfg.module, Worker, onLost: (error) => restart(pylabError(error))});
  let timer = null, queue = Promise.resolve(), waiting = 0, ready = false, generation = 0, knobValues = [], renderer, rendererTask, rendererAttempt = 0;
  const busy = () => root.setAttribute("aria-busy", String(waiting > 0));
  function rangeKnob(knob) {
    const {control = "number", index, label, min, max, step, value, unit = ""} = knob;
    if (control === "number") return false;
    const count = (max - min) / step, position = (value - min) / step;
    const aligned = n => Number.isFinite(n) && Math.abs(n - Math.round(n)) <= 1e-8;
    if (control !== "range" || !Number.isSafeInteger(index) || index < 0 ||
        typeof label !== "string" || !label.trim() || typeof unit !== "string" || unit.length > 32 ||
        ![min, max, step, value].every(Number.isFinite) || !(max > min && step > 0) ||
        value < min || value > max || count < 1 || count > 10000 || !aligned(count) || !aligned(position))
      throw new Error("Invalid pylab range knob");
    return true;
  }
  function rangeReadout(field, value) {
    const input = field.lastChild, out = field.children[field.children.length - 2];
    out.textContent = String(value) + (input.dataset.unit ? " " + input.dataset.unit : "");
  }
  function restoreKnob(field, value) {
    const input = field.lastChild;
    input.value = value;
    if (input.type === "range") {
      delete input.dataset.editing;
      rangeReadout(field, input.value);
    }
  }
  async function show(json, turn) {                                // 🐍 every call answers the same JSON
    const v = JSON.parse(json), figures = $("figures"), item = $("item"), knobs = $("knobs"), gauges = $("gauges");
    // Native range inputs silently clamp/round invalid definitions. Reject the
    // provider response before updating any displayed data instead.
    const ranges = v.knobs.map(rangeKnob);
    while (figures.children.length < v.figures.length) figures.append(Object.assign(document.createElement("div"), {role: "img"}));
    while (figures.children.length > v.figures.length) figures.lastChild.remove();
    await Promise.all(v.figures.map((figure, i) => { figures.children[i].ariaLabel = figure.layout?.title?.text || "figure " + (i + 1);
      return renderer.renderFigure(figures.children[i], figure, cfg.renderer_options); }));
    if (turn !== generation) return;
    $("status").textContent = v.status;
    $("details").textContent = v.details ?? "";
    if (typeof v.text === "string") $("text").value = v.text;
    const items = JSON.stringify(v.items);
    if (item.dataset.key !== items) { item.dataset.key = items; item.replaceChildren(...v.items.map(([value, label]) => new Option(label, value))); }
    const held = v.items.filter(row => row.length > 2), shownKey = JSON.stringify(held.map(([value, label]) => [value, label]));
    if (gauges.dataset.key !== shownKey) {                          // 📊 one display per item that says what it holds
      gauges.dataset.key = shownKey;
      gauges.replaceChildren(...held.map(([, label]) => { const out = document.createElement("output"); out.append("📊 " + label, document.createElement("b")); return out; }));
    }
    held.forEach(([, , now], i) => { gauges.children[i].lastChild.textContent = String(now); });
    item.value = v.focus ?? "";
    const key = JSON.stringify(v.knobs.map(({index, label, min, max, control, step, unit}) =>
      [index, label, min, max, control ?? "number", step, unit]));
    if (knobs.dataset.key !== key) {                               // 🎛 one input per coefficient the module offers
      knobs.dataset.key = key;
      knobs.replaceChildren(...v.knobs.map(({index, label, min, max, step, unit}, i) => {
        const field = document.createElement("label"), input = Object.assign(document.createElement("input"),
          {className: "ui-input", type: ranges[i] ? "range" : "number", step: ranges[i] ? String(step) : "any"});
        if (Number.isFinite(min)) input.min = min;
        if (Number.isFinite(max)) input.max = max;
        if (ranges[i]) {
          const out = document.createElement("span");
          out.setAttribute("data-pylab-range-value", "");
          input.dataset.unit = unit ?? "";
          field.append("🎛 " + label, out, input);
          input.oninput = () => {
            input.dataset.editing = "true";
            rangeReadout(field, input.value);
          };
          input.onblur = () => {
            if (input.dataset.editing) restoreKnob(field, knobValues[i]);
          };
        } else field.append("🎛 " + label, input);
        input.onchange = () => {
          if (ranges[i]) {
            delete input.dataset.editing;
            rangeReadout(field, input.value);
          }
          if (input.reportValidity() && Number.isFinite(input.valueAsNumber)) act("retune", index, input.valueAsNumber);
        };
        return field;
      }));
    }
    v.knobs.forEach(({value}, i) => {                              // the module's value is the truth (a refused one goes back)
      const field = knobs.children[i], input = field.lastChild;
      if (ranges[i]) {
        if (!input.dataset.editing) restoreKnob(field, value);
      } else if (input !== document.activeElement || !input.checkValidity()) input.value = value;
    });
    knobValues = v.knobs.map(({value}) => value);
  }
  function act(name, ...args) {                                    // 🧵 one call at a time, in the order asked
    if (!cfg.sources || (name !== "load" && !ready)) return Promise.resolve();
    const turn = generation;
    waiting++; busy();
    queue = queue.then(async () => {
      if (turn !== generation) return;
      if (name !== "load" && (!ready || !room.ready)) return restart();
      if (name === "load") {
        if (!renderer) {
          const source = new URL(cfg.renderer, globalThis.location.href);
          if (rendererAttempt) source.searchParams.set("pylab_attempt", rendererAttempt);
          rendererTask = startTask(() => loadRenderer(source.href));
          const loaded = await rendererTask.promise;
          if (turn !== generation) return;
          if (typeof loaded.renderFigure !== "function") throw new TypeError("renderer must export renderFigure");
          renderer = loaded;
          rendererTask = null;
        }
        if (turn !== generation) return;
        await room.boot();
      }
      if (turn !== generation) return;
      const result = await room.call(name, args);
      if (turn !== generation) return;
      rendererTask = startTask(() => show(result, turn));
      await rendererTask.promise;
      rendererTask = null;
      if (turn !== generation) return;
      if (name === "load") setReady(true);
    }).catch((error) => {
      if (turn !== generation) return;
      stop();
      if (rendererTask || !room.ready || !ready || name === "load") restart(pylabError(error));
      else {                                                       // 🎛 a refused value: the knobs show what the module still holds
        $("status").textContent = pylabError(error);
        knobValues.forEach((value, i) => { const field = $("knobs").children[i]; if (field?.lastChild) restoreKnob(field, value); });
      }
    })
      .finally(() => { waiting--; busy(); });
    return queue;
  }
  function stop() {
    if (timer !== null) clearInterval(timer);
    timer = null;
    if ($("run")) $("run").textContent = "▶️ 開始";
    if ($("step")) $("step").disabled = !ready;
  }
  function setReady(value) {
    ready = value;
    for (const name of ["run", "step", "reset", "pick", "seed", "stimulate", "dims", "item"]) if ($(name)) $(name).disabled = !ready;
    for (const input of $("knobs").querySelectorAll("input")) input.disabled = !ready;
    if (ready) root.dataset.pylabReady = "true";
    else delete root.dataset.pylabReady;
  }
  function restart(message = "⚠️ 実験が停止しました") {
    generation++;                                                // old queued actions never reach a new experiment
    if (rendererTask) {
      rendererTask.cancel();
      if (!renderer) rendererAttempt++;                         // interrupted/failed imports remain in the browser's module cache
      rendererTask = null;
      $("figures").replaceChildren();                            // late rendering can only touch detached nodes
    }
    room.close();
    setReady(false);
    stop();
    if ($("dims")) { $("dims").setAttribute("aria-pressed", "false"); $("dims").textContent = "🧊 3D"; }
    busy();
    $("status").textContent = message + "。「適用」で、現在の定義から実験を最初からやり直せます。";
  }
  const shown = () => !document.hidden && (root.checkVisibility?.() ?? true);   // 👀 no ticks while nobody looks
  const on = (name, handler, type = "click") => $(name)?.addEventListener(type, handler);
  const presets = cfg.presets ?? [];
  if ($("preset")) $("preset").replaceChildren(...presets.map(({label}) => new Option(label)));
  if (presets.length) $("text").value = presets[0].text;
  on("run", () => {
    if (timer !== null) return stop();
    timer = setInterval(() => { if (!waiting && shown()) act("tick", 1); }, cfg.interval ?? 1000);
    $("run").textContent = "⏯ 一時停止";
    if ($("step")) $("step").disabled = true;
  });
  on("step", () => act("tick", 1));
  on("reset", () => { stop(); act("reset"); });
  on("pick", () => { if ($("seed").reportValidity()) act("pick", $("seed").valueAsNumber); });
  on("stimulate", () => act("stimulate", $("item").value, 1));
  on("item", () => act("view", null, $("item").value), "change");
  on("dims", () => {
    const deep = $("dims").getAttribute("aria-pressed") !== "true";
    $("dims").setAttribute("aria-pressed", String(deep));
    $("dims").textContent = deep ? "🗺 2D" : "🧊 3D";
    act("view", deep ? 3 : 2);
  });
  on("load", () => { stop(); act("load", $("text").value); });
  on("preset", () => { $("text").value = presets[$("preset").selectedIndex].text; if (ready) $("load").click(); }, "change");
  on("file", async () => {
    const file = $("file").files[0];
    if (!file) return;
    if (file.size > 100000) { $("status").textContent = "⚠️ 100 KB まで"; return; }
    const turn = generation;
    try {
      const text = await file.text();
      if (turn !== generation) return;
      $("text").value = text;
      if (ready) $("load").click();
    } catch (error) {
      if (turn === generation) $("status").textContent = pylabError(error);
    }
  }, "change");
  setReady(false);
  addEventListener("pagehide", () => restart("実験を終了しました"));
  $("load").disabled = !cfg.sources;
  if (cfg.sources) act("load", $("text").value);
  return {act, stop, room};
}
