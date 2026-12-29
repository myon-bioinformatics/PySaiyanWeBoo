export function bindPixelEditor({ root, catalog, gridTools: C, save, saveOriginal, readOriginal, copyOrSave, pngPayload, status }) {
  // Palette slots are object parts (pswlib.object_part_colors.grid_slot_*); #ink selects the part.
  const $ = id => root.querySelector("#" + id);
  let grid, previous = null, baselineColors = null, imported = false;
  let pendingImport = null, renderedColors = null;
  const slotIds = ["ink", "region-from", "region-to"];
  const inkColorInputValue = hex8 => hex8.slice(0, 7);
  const mergeInkColor = (hex6, existing) => `${hex6}${(existing.length === 9 ? existing.slice(7) : "ff")}`;
  const action = (id, fn) => $(id).addEventListener("click", () =>
    Promise.resolve().then(fn).catch(error => status(error.message, true))
  );
  const choose = (id, items) => {
    $(id).replaceChildren(
      ...items.map(([value, text]) => new Option(text, value)),
    );
  };
  choose(
    "mask",
    catalog.masks.map((x) => [
      x,
      {
        triangle: "三角",
        diamond: "ひし形",
        cloud: "雲",
        circle: "丸",
        rock: "岩",
      }[x],
    ]),
  );
  $("mask").value = "cloud";
  choose(
    "size",
    catalog.sizes.map((x) => [x, `${x} × ${x}`]),
  );
  $("size").value = 32;
  choose(
    "effect",
    catalog.effects.map((x) => [
      x,
      {
        normal: "通常",
        shadow: "影",
        highlight: "ハイライト",
        outline: "輪郭",
      }[x],
    ]),
  );
  choose(
    "palette",
    Object.keys(catalog.palettes).map((x) => [
      x,
      `${x} / ${catalog.labels[x]}`,
    ]),
  );
  function draw() {
    const canvas = $("grid");
    canvas.width = grid.width;
    canvas.height = grid.height;
    const ctx = canvas.getContext("2d"),
      data = ctx.createImageData(grid.width, grid.height);
    data.data.set(C.rgba(grid));
    ctx.putImageData(data, 0, 0);
    // CSS scales the canvas; the backing pixels remain the original grid.
    $("width").value = grid.width;
    $("height").value = grid.height;
    $("grid-info").textContent =
      `${grid.width} × ${grid.height} cells · ${grid.colors.length} colors`;
    if (!renderedColors || renderedColors.length !== grid.colors.length ||
        grid.colors.some((color, i) => color !== renderedColors[i])) {
      const options = grid.colors.map((color, i) => [i, `${i} / ${color}`]);
      for (const id of slotIds) {
        const selected = $(id).value;
        choose(id, options);
        const index = selected === "" ? -1 : Number(selected);
        $(id).value = Number.isInteger(index) && index >= 0 && index < grid.colors.length
          ? index : id === "ink" ? Math.min(1, grid.colors.length - 1) : 0;
      }
      renderedColors = grid.colors;
    }
    if ($("ink-color")) $("ink-color").value = inkColorInputValue(grid.colors[Number($("ink").value)]);
    for (const id of ["region-x1", "region-x2"]) $(id).max = grid.width;
    for (const id of ["region-y1", "region-y2"]) $(id).max = grid.height;
  }
  function update(value, { baseline = false, fromImport = false } = {}) {
    const next = C.canonical(value);
    pendingImport = null;
    if (grid) previous = { grid, baselineColors, imported };
    grid = next;
    if (baseline || baselineColors === null) {
      baselineColors = next.colors.slice();
      imported = fromImport; // editor provenance, not serialized interpolation metadata
    }
    draw();
  }
  function generate() {
    const mask = $("mask").value,
      effect = $("effect").value,
      size = Number($("size").value),
      palette = $("palette").value;
    const rows = catalog.grids[`${mask}/${effect}/${size}`];
    // 📐 The catalog has only what PIXEL_GRID_MASK_BOUNDS lets each shape be drawn at (a cloud needs 16 or more)
    if (!rows) return status(`⚠️ この形は ${size} × ${size} では描けません。大きさを上げてください。`);
    update({
      schema: "ironmate-pixel-grid/1",
      mask,
      effect,
      palette,
      width: size,
      height: size,
      colors: catalog.palettes[palette],
      pixels: rows.map((r) => Array.from(r, Number)),
      resampling: "procedural_mask",
    }, { baseline: true });
    status(
      "Python版のプリセットから生成しました。クリックで色番号を編集できます。",
    );
  }
  async function png() {
    const scale = Number($("scale").value),
      g = C.canonical(grid),
      width = g.width * scale,
      height = g.height * scale;
    // Direct RGBA encoding preserves hidden RGB in transparent cells, unlike Canvas exports.
    if (!globalThis.CompressionStream)
      throw Error(
        "PNG出力にはCompressionStream対応ブラウザが必要です。JSON / SVG保存を利用できます。",
      );
    const bytes = C.rgba(g, scale, true);
    const compressed = await new Response(
      new Blob([bytes]).stream().pipeThrough(new CompressionStream("deflate")),
    ).arrayBuffer();
    const ihdr = new Uint8Array(13),
      view = new DataView(ihdr.buffer);
    view.setUint32(0, width);
    view.setUint32(4, height);
    ihdr[8] = 8;
    ihdr[9] = 6;
    const metadata =
      "ironmate\0" +
      JSON.stringify(C.pngHeader(g)).replace(
        /[\u007f-\uffff]/g,
        (c) => "\\u" + c.charCodeAt(0).toString(16).padStart(4, "0"),
      );
    return new Blob(
      [
        new Uint8Array([137, 80, 78, 71, 13, 10, 26, 10]),
        C.pngChunk("IHDR", ihdr),
        C.pngChunk("tEXt", new TextEncoder().encode(metadata)),
        C.pngChunk("IDAT", new Uint8Array(compressed)),
        C.pngChunk("IEND", new Uint8Array()),
      ],
      { type: "image/png" },
    );
  }
  action("generate", generate);
  action("resize", () => {
    update(C.resize(grid, Number($("width").value), Number($("height").value)));
    status("最近傍でサイズ変更しました。縮小は不可逆です。");
  });
  action("recolor", () => {
    if (grid.colors.length > 5)
      throw Error("配色IDの置換は5役割までのグリッドに対応します。");
    update({
      ...grid,
      palette: $("palette").value,
      colors: catalog.palettes[$("palette").value],
    });
    status("色番号を保持して配色を変更しました。");
  });
  action("reset-ink-color", () => {
    if (!baselineColors) return;
    const i = Number($("ink").value);
    const colors = grid.colors.slice();
    if (i >= baselineColors.length) return status("この色番号に元の色はありません。");
    colors[i] = baselineColors[i];
    update({ ...grid, colors });
    status("選択した色番号を元の色に戻しました。");
  });
  action("reset-all-colors", () => {
    if (!baselineColors) return;
    update({ ...grid, colors: baselineColors.map(c => c) });
    status("色表を開いたとき／生成時の色に戻しました。");
  });
  const regionSlot = id => {
    const raw = $(id).value, index = Number(raw);
    if (raw === "" || !Number.isInteger(index) || index < 0 || index >= grid.colors.length)
      throw Error("色番号を選んでください。");
    return index;
  };
  action("region-nearest", () => {
    const from = regionSlot("region-from");
    const color = grid.colors[from].toLowerCase();
    const channels = value => [1, 3, 5].map(pos => parseInt(value.slice(pos, pos + 2), 16));
    const ref = channels(color);
    let best = -1, bestScore = Infinity;
    for (const [index, value] of grid.colors.entries()) {
      if (index === from || value.toLowerCase().slice(7) !== color.slice(7)) continue;
      const score = channels(value).reduce((sum, byte, n) => sum + (byte - ref[n]) ** 2, 0);
      if (score < bestScore) { bestScore = score; best = index; }
    }
    if (best === -1) return status("同じ透明度の別の色番号がありません。");
    $("region-to").value = String(best);
    status("近い色番号を候補にしました。まだ変更していません。");
  });
  action("region-recolor", () => {
    const from = regionSlot("region-from"), to = regionSlot("region-to");
    const coordinate = (id, limit) => {
      const raw = $(id).value, n = Number(raw);
      if (raw === "" || !Number.isInteger(n) || n < 1 || n > limit)
        throw Error("範囲は画像内の整数で指定してください。");
      return n - 1;
    };
    const x1 = coordinate("region-x1", grid.width), x2 = coordinate("region-x2", grid.width);
    const y1 = coordinate("region-y1", grid.height), y2 = coordinate("region-y2", grid.height);
    if (x1 > x2 || y1 > y2) throw Error("範囲は左上から右下の順で指定してください。");
    if (from === to) return status("同じ色番号のため、変更していません。");
    let next = null, changed = 0;
    for (let y = y1; y <= y2; y++) for (let x = x1; x <= x2; x++) {
      if (grid.pixels[y][x] !== from) continue;
      next ??= C.canonical(grid);
      next.pixels[y][x] = to;
      changed++;
    }
    if (!next) return status("この範囲に指定した色番号はありません。");
    next.resampling = "edited";
    update(next);
    status(`${changed}マスを変更しました。「ひとつ戻す」で元に戻せます。`);
  });
  action("undo-grid", () => {
    if (previous) {
      pendingImport = null;
      const current = { grid, baselineColors, imported };
      ({ grid, baselineColors, imported } = previous);
      previous = current;
      draw();
      status("ひとつ前の状態に戻しました。");
    }
  });
  action("grid-toon", async () => status(`${await saveOriginal("ironmate-grid", C.canonical(grid))}で保存しました。`));
  action("grid-svg", () =>
    save("ironmate-grid.svg", C.svg(grid, Number($("scale").value)), "image/svg+xml"),
  );
  action("grid-png", async () =>
    save("ironmate-grid.png", await png(), "image/png"),
  );
  action("grid-base64", async () => {
    const blob = await png(),
      bytes = new Uint8Array(await blob.arrayBuffer());
    const copied = await copyOrSave(pngPayload(bytes).dataUri, "ironmate-grid.base64.txt");
    status(
      `PNG ${blob.size.toLocaleString()} bytes / data URI ${C.base64Length(blob.size, true).toLocaleString()}文字を${copied ? "コピー" : ".txt で保存"}しました。`,
    );
  });
  $("grid").addEventListener("click", (e) => {
    const bounds = e.currentTarget.getBoundingClientRect(),
      x = Math.min(
        grid.width - 1,
        Math.floor(((e.clientX - bounds.left) * grid.width) / bounds.width),
      ),
      y = Math.min(
        grid.height - 1,
        Math.floor(((e.clientY - bounds.top) * grid.height) / bounds.height),
      ),
      ink = $("ink").value;
    const next = C.canonical(grid);
    next.pixels[y][x] = Number(ink);
    next.resampling = "edited";
    update(next);
    status("セルを編集しました。");
  });
  $("ink").addEventListener("change", () => {
    if ($("ink-color")) $("ink-color").value = inkColorInputValue(grid.colors[Number($("ink").value)]);
  });
  if ($("ink-color")) {
    $("ink-color").addEventListener("input", () => {
      const i = Number($("ink").value);
      const colors = grid.colors.slice();
      colors[i] = mergeInkColor($("ink-color").value, grid.colors[i]);
      update({ ...grid, colors, resampling: grid.resampling || "edited" });
      status("色番号の色を変更しました（ピクセル番号はそのまま）。");
    });
  }
  $("grid-file").addEventListener("change", async (e) => {
    const file = e.target.files[0];
    e.target.value = "";
    if (!file) return;
    const request = {};
    pendingImport = request;
    try {
      if (file.size > 4 * 1024 * 1024) throw Error("グリッドは4MiB以下です。");
      const contents = await readOriginal(await file.text());
      if (pendingImport !== request) return;
      update(contents, { baseline: true, fromImport: true });
      status("グリッドを読み込みました。");
    } catch (err) {
      if (pendingImport === request) status(err.message, true);
    } finally {
      if (pendingImport === request) pendingImport = null;
    }
  });
  generate();
  // ✏️ edited: cells painted, colours changed or a picture imported since the last preset, so 📚 asks before drawing over it
  return { get grid() { return C.canonical(grid); }, png,
    get edited() { return !!grid && (imported || grid.resampling !== "procedural_mask" || grid.colors.some((c, i) => c !== baselineColors[i])); } };
}
