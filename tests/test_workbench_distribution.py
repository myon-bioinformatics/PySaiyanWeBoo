from pathlib import Path

import pysaiyanweboo as ui
from pswlib import sources as sourceslib  # #710: split out of pysaiyanweboo.py
from pswlib import workbench as wb
import pytest
from pswlib import pixel_grid   # 🟦 #711 Phase 3: the pixel grid lives in pswlib/pixel_grid.py


def test_workbench_distribution_matches_provider():
    root = Path(__file__).resolve().parents[1] / "workbench"
    assert {p.name: p.read_bytes() for p in root.iterdir()} == wb.workbench_static_assets()


# The 81-byte RGB PNG used by Portfolio's native chooser regression (19x13).
WORKBENCH_CHOOSER_PNG = "iVBORw0KGgoAAAANSUhEUgAAABMAAAANCAIAAADE7sJwAAAAGElEQVR4nGP4z8CAC+GWAaNRnaM6h6BOAF529gqiPmhaAAAAAElFTkSuQmCC"


def workbench_file_dispatch_source():
    script = wb.workbench_static_assets()["studio.js"].decode()
    start = script.index("function press(name, value)")
    return script[start:script.index("const toolbar =", start)]


def test_workbench_file_dispatch_checks_the_blob_brand_not_its_prototype():
    import json
    import shutil
    import subprocess

    node = shutil.which("node")
    if not node:
        import pytest
        pytest.skip("Node is needed to exercise the file dispatch JS")
    scenario = r'''
const assert = require("node:assert/strict");
const vm = require("node:vm");
const {source, png} = JSON.parse(require("node:fs").readFileSync(0, "utf8"));
const bytes = Buffer.from(png, "base64");
const calls = [], errors = [];
const size = Object.getOwnPropertyDescriptor(Blob.prototype, "size").get;
const accept = name => async value => {
  assert.deepEqual(Buffer.from(await Blob.prototype.arrayBuffer.call(value)), bytes);
  calls.push([name, size.call(value)]);
};
const run = async fn => { try { await fn(); return true; } catch(e) { errors.push(e.message); return false; } };
const stamp = text => { calls.push(["stamp", [...text].join("")]); };
const press = new Function("finishEdit", "files", "acts", "run", "record", "stamp", source + "\nreturn press;")(
  () => {}, {image: accept("image"), open: accept("open"), markdown: accept("markdown")},
  {rect: () => calls.push(["rect"])}, run, () => {}, stamp
);
(async () => {
  const same = new Blob([bytes], {type:"image/png"});
  const other = new Blob([bytes], {type:"image/png"});
  // A genuine Blob with a foreign prototype, so instanceof fails but the native brand survives.
  Object.setPrototypeOf(other, vm.runInNewContext("Object.prototype"));
  assert.equal(other instanceof Blob, false);
  assert.equal(await press("image", same), true);
  assert.equal(await press("camera", other), true);
  assert.equal(await press("open", other), true);
  assert.equal(await press("markdown", other), true);
  assert.equal(await press("stamp", "日本語"), true);
  assert.equal(await press("rect"), true);
  for (const bad of [null, 3, Object.create(Blob.prototype),
      {size: 81, arrayBuffer() {}, [Symbol.toStringTag]: "File"}]) {
    assert.equal(await press("image", bad), false);
  }
  assert.equal(await press("constructor", same), false); // inherited property is not a file action
  assert.deepEqual(calls, [["image",81],["image",81],["open",81],["markdown",81],["stamp","日本語"],["rect"]]);
  assert.equal(errors.length, 5);
  assert.ok(errors.slice(0,4).every(message => message === "ファイルまたは文字列が必要です。"));
})().catch(error => { console.error(error); process.exitCode = 1; });
'''
    subprocess.run([node, "-e", scenario], input=json.dumps({
        "source": workbench_file_dispatch_source(), "png": WORKBENCH_CHOOSER_PNG,
    }), text=True, check=True, capture_output=True)


def test_workbench_pages_load_model_before_controls_and_escape_data():
    pages = wb.workbench_pages({"test": "</script>"}, ([], {"grids": {}}))
    for page in pages.values():
        assert page.index(b"workbench-shell") < page.index(b'model.js"') < page.index(b'studio.js"')
        assert b'\\u003c/script>' in page


def test_workbench_layout_reorders_only_the_existing_regions():
    import re
    from collections import Counter
    import pytest

    shell = {"test": "</script>"}
    presets = ([], {"grids": {}})
    default = {"page": ["canvas", "deck"],
               "deck": ["library", "editor", "pager", "status", "toolbar", "paste", "pixel"],
               "toolbar": [name for name, _ in wb.workbench_toolbar()[0]]}
    normal = wb.workbench_pages(shell, presets)["index.html"]
    assert wb.workbench_pages(shell, presets, layout=default)["index.html"] == normal
    layout = {"page": ["deck", "canvas"],
              "deck": ["toolbar", "library", "status", "pager", "editor", "pixel", "paste"],
              "toolbar": list(reversed(default["toolbar"]))}
    import pswlib   # 🏷 finds the held ironlib (vendor/ironlib)
    from ironlib.json_structure import parse_toon
    authored = parse_toon("page[2]: deck,canvas\n"
                          "deck[7]: toolbar,library,status,pager,editor,pixel,paste\n"
                          "toolbar[7]: detail,file,pages,order,update,adjust,create\n")
    assert authored == layout
    changed = wb.workbench_pages(shell, presets, layout=authored)["index.html"]
    assert changed != normal
    assert changed.index(b'class="slides-deck"') < changed.index(b'id="slides-stage"') < changed.index(b'id="slides-grid"')
    markers = {
        "toolbar": b'id="slides-toolbar"', "library": b'id="pixel-library"', "status": b'id="slides-status"',
        "pager": b'id="slides-pager"', "editor": b'id="slides-edit"', "pixel": b'id="pixel-editor"', "paste": b'id="slides-paste"',
    }
    indexes = [changed.index(markers[name]) for name in layout["deck"]]
    assert indexes == sorted(indexes)
    assert re.findall(rb'class="ui-toolbar-row" data-ui-group="(\w+)"', changed) == [name.encode() for name in layout["toolbar"]]
    # Each toolbar's subordinate controls (layers, pages, inspector, labels), CSP, download actions, inert data and script order remain intact.
    for key in (b'id', b'data-act', b'data-ui-pager-go', b'data-ui-pager-to', b'data-property'):
        assert Counter(re.findall(rb'\b' + key + rb'="([^"]+)"', changed)) == Counter(re.findall(rb'\b' + key + rb'="([^"]+)"', normal)), key
    for id_ in (b'workbench-shell', b'workbench-presets', b'ui-chrome-rows'):
        pattern = rb'<script[^>]*id="' + id_ + rb'"[^>]*>(.*?)</script>'
        assert re.search(pattern, changed, re.S)[1] == re.search(pattern, normal, re.S)[1]
    assert changed.split(b'</head>')[0] == normal.split(b'</head>')[0]
    assert b"connect-src 'none'" in changed and b' style="' not in changed
    for group in default:
        order = default[group]
        for bad in (order[:-1], order + order[:1], order[:-1] + order[:1], order[:-1] + ["<script>"], None, "bad", [{}]):
            with pytest.raises(ValueError, match="workbench layout"):
                wb.workbench_pages(shell, presets, layout={**default, group: bad})
    for bad in ({}, {**default, "handler": "x"}, {"page": default["page"]}):
        with pytest.raises(ValueError, match="workbench layout"):
            wb.workbench_pages(shell, presets, layout=bad)


def test_workbench_pixel_editor_uses_shared_grid_projection():
    script = wb.workbench_static_assets()["studio.js"].decode()
    assert script.count("function pixelGridRGBA(") == 1
    assert "data.data.set(C.rgba(grid));" in script
    assert "const bytes = C.rgba(g, scale, true);" in script
    assert "const C = WorkbenchPixelGrid;" in script
    assert "const C = IronmateTools;" not in script


def test_pixel_editor_slot_colors_preserve_indices():
    from pswlib.object_part_colors import apply_grid_slot_color

    script = wb.workbench_static_assets()["studio.js"].decode()
    slides = wb.workbench_slides_html(wb.workbench_parts())
    for control in ("ink-color", "reset-ink-color", "reset-all-colors",
                    "region-x1", "region-y1", "region-x2", "region-y2",
                    "region-from", "region-to", "region-nearest", "region-recolor"):
        assert f'id="{control}"' in slides
    assert "baselineColors" in script and "mergeInkColor" in script
    assert "object_part_colors" in script or "grid_slot" in script or "Palette slots are object parts" in script
    colors = [f"#{'%02x' % i}{'%02x' % i}{'%02x' % i}ff" for i in range(7)]
    grid = {
        "schema": pixel_grid.PIXEL_GRID_SCHEMA,
        "width": 2,
        "height": 2,
        "colors": colors,
        "pixels": [[0, 1], [2, 3]],
    }
    before = pixel_grid.pixel_grid_validate(grid)["pixels"]
    recolored = {**grid, "colors": [f"#ff00{'ff' if i == 3 else '00'}ff" for i in range(7)]}
    assert pixel_grid.pixel_grid_validate(recolored)["pixels"] == before
    assert pixel_grid.pixel_grid_png(recolored) != pixel_grid.pixel_grid_png(grid)


def test_pixel_editor_resets_the_selected_slot():
    import json
    import shutil
    import subprocess

    import pytest

    node = shutil.which("node")
    if not node:
        pytest.skip("Node is needed to exercise the pixel editor JS")
    scenario = r'''
    const elements = new Map();
    let optionCount = 0;
    const option = function (_, value) { optionCount++; this.value = String(value); };
    const $ = id => {
      if (!elements.has(id)) elements.set(id, {
        value: "", events: {},
        replaceChildren(...opts) { this.value = opts[0]?.value ?? ""; },
        addEventListener(event, fn) { this.events[event] = fn; },
        getContext() { return {createImageData: () => ({data: new Uint8Array(4)}), putImageData() {}}; },
      });
      return elements.get(id);
    };
    const bind = new Function("Option", source + "\nreturn bindPixelEditor;")(option);
    const before = ["#00000000", "#112233ff", "#44556680"], saved = [], said = [];
    const editor = bind({
      root: {querySelector: $},
      catalog: {masks: ["cloud"], effects: ["normal"], sizes: [32], palettes: {test: before},
                labels: {test: "Test"}, grids: {"cloud/normal/32": ["2"]}},
      gridTools: {canonical: value => JSON.parse(JSON.stringify(value)), rgba: () => []},
      status(text, error) { if (error) throw Error(text); said.push(text); },
      saveOriginal: async (name, value) => { saved.push([name, value]); return "TOON"; },
      readOriginal: async text => JSON.parse(text),
    });
    $("#ink").value = "2";
    $("#ink").events.change();
    $("#ink-color").value = "#aabbcc";
    $("#ink-color").events.input();
    const painted = {index: String($("#ink").value), grid: editor.grid};
    await $("#reset-ink-color").events.click();
    const selected = String($("#ink").value), colors = editor.grid.colors;
    const original = {schema: "ironmate-pixel-grid/1", width: 3, height: 2,
      colors: ["#00000000", "#112233ff", "#223344ff", "#11223380"],
      pixels: [[1, 1, 1], [2, 1, 3]]};
    await $("#grid-file").events.change({
      target: {files: [{size: 900, text: async () => JSON.stringify(original)}]}
    });
    $("#region-from").value = "1";
    await $("#region-nearest").events.click();
    const suggested = $("#region-to").value, afterSuggestion = editor.grid;
    for (const [id, value] of Object.entries({
      "region-x1": 1, "region-y1": 1, "region-x2": 2, "region-y2": 2
    })) $("#"+id).value = String(value);
    const beforeOptions = optionCount;
    await $("#region-recolor").events.click();
    const regionalOptions = optionCount - beforeOptions;
    const regional = editor.grid;
    $("#region-from").value = "3"; // absent from the chosen area
    await $("#region-recolor").events.click();
    await $("#undo-grid").events.click();
    const undone = editor.grid;

    const other = {schema: original.schema, width: 1, height: 1,
      colors: ["#00000000", "#abcdef80"], pixels: [[1]]};
    const open = text => $("#grid-file").events.change({target: {files: [{size: 900, text}]}});
    // The editor's own export keeps procedural_mask. Reopening it is
    // still an import, so it must remain protected when switching presets.
    await $("#generate").events.click();
    const generated = editor.grid, clean = editor.edited;
    await $("#grid-toon").events.click();
    await open(async () => JSON.stringify(generated));
    const reloaded = editor.grid, reloadedProtected = editor.edited;
    await $("#generate").events.click();
    const regenerated = editor.edited;
    await $("#undo-grid").events.click();
    const undoImport = editor.edited, undoGrid = editor.grid;
    await $("#undo-grid").events.click();
    const undoGenerate = editor.edited;
    await open(async () => JSON.stringify(original));
    const deferred = () => {
      let resolve, reject;
      const pending = open(() => new Promise((ok, fail) => { resolve = ok; reject = fail; }));
      return {pending, resolve, reject};
    };
    $("#ink").value = "1";
    $("#ink-color").value = "#788899";
    $("#ink-color").events.input();
    const editedOriginal = editor.grid;
    await open(async () => JSON.stringify(other));
    await $("#undo-grid").events.click();
    const restored = editor.grid;
    await $("#reset-all-colors").events.click();
    const restoredReset = editor.grid;

    const stale = deferred();
    $("#ink").value = "1";
    $("#ink-color").value = "#ffccdd";
    $("#ink-color").events.input();
    const editedDuringImport = editor.grid;
    stale.resolve(JSON.stringify(other));
    await stale.pending;
    const afterStale = editor.grid;
    const superseded = deferred(), current = deferred();
    current.resolve(JSON.stringify(other));
    await current.pending;
    superseded.reject(Error("a superseded read must not report an error"));
    await superseded.pending;
    const latest = editor.grid;

    await $("#undo-grid").events.click();
    await $("#undo-grid").events.click(); // existing one-step toggle also returns to the imported image
    $("#ink").value = "1";
    $("#ink-color").value = "#334455";
    $("#ink-color").events.input();
    await $("#reset-ink-color").events.click();
    const latestReset = editor.grid;
    return {painted, selected, colors, original, suggested, afterSuggestion, regional, undone, regionalOptions,
            editedOriginal, restored, restoredReset, editedDuringImport, afterStale, other, latest, latestReset,
            saved, savedSaid: said.includes("TOONで保存しました。"), generated, clean, reloaded, reloadedProtected, regenerated, undoImport, undoGrid, undoGenerate};
    '''
    source = sourceslib.js_source("pixel-editor.js").replace("export function bindPixelEditor", "function bindPixelEditor")
    process = subprocess.run(
        [node, "--input-type=module"],
        input="const source = " + json.dumps(source)
              + ";\nconsole.log(JSON.stringify(await (async () => {" + scenario + "})()));",
        capture_output=True, text=True, check=True, timeout=10,
    )
    result = json.loads(process.stdout)
    assert result["painted"]["index"] == result["selected"] == "2"
    assert result["painted"]["grid"]["colors"] == ["#00000000", "#112233ff", "#aabbcc80"]
    assert result["painted"]["grid"]["pixels"] == [[2]]
    assert result["colors"] == ["#00000000", "#112233ff", "#44556680"]
    assert result["suggested"] == "2"  # the RGB-identical slot 3 has different alpha
    assert result["afterSuggestion"] == result["original"]
    assert result["regional"]["pixels"] == [[2, 2, 1], [2, 2, 3]]
    assert result["regional"]["colors"] == result["original"]["colors"]
    assert result["undone"] == result["original"]
    assert result["regionalOptions"] == 0  # unchanged palette: don't rebuild the three selects
    assert result["restored"] == result["editedOriginal"]
    assert result["restoredReset"] == {**result["original"], "resampling": "edited"}
    assert result["afterStale"] == result["editedDuringImport"]
    assert result["latest"] == result["other"]
    assert result["latestReset"] == {**result["other"], "resampling": "edited"}
    assert result["generated"] == result["reloaded"] == result["undoGrid"]
    assert result["saved"] == [["ironmate-grid", result["generated"]]] and result["savedSaid"] is True
    assert result["generated"]["resampling"] == "procedural_mask"
    assert result["clean"] is result["regenerated"] is result["undoGenerate"] is False
    assert result["reloadedProtected"] is result["undoImport"] is True


def test_workbench_scene_core_and_page_operations():
    """🖌️ ``StudioCore`` on the slides' page gives Ironmate's recorded answers; the page buttons go through the deck's ``edit``; an
    original is TOON where a host writes it, else JSON, and opens from either."""
    import json
    import shutil
    import subprocess

    node = shutil.which("node")
    if not node:
        pytest.skip("Node is needed to run the workbench's scene core")
    script = wb.workbench_static_assets()["studio.js"].decode()
    between = lambda start, end: script[script.index(start):script.index(end, script.index(start))]
    check = r'''
const assert = require("node:assert/strict");
const cases = JSON.parse(require("node:fs").readFileSync(0, "utf8")), C = globalThis.StudioCore, made = {};
const calls = {validate: C.validate, layerSVG: l => C.layerSVG(l), svg: ([scene, scale]) => C.svg(scene, undefined, scale), textLayout: l => C.textLayout(l)};
for (const {fn, arg, ...want} of cases) {
  if (!calls[fn]) continue;
  let got;
  try { got = {ok: calls[fn](arg)}; } catch (error) { got = {error: error.message}; }
  // the page keeps the emoji font before the generic one (PSWB's own order is in the record)
  if (typeof got.ok === "string") got.ok = got.ok.replaceAll("'Noto Color Emoji', sans-serif", "sans-serif, 'Noto Color Emoji'");
  assert.deepEqual(got, want, fn);
  made[fn] = (made[fn] || 0) + 1;
}
// Japanese breaks between the dictionary's words; a long word breaks between whole characters
const wrap = (text, w) => C.textLayout({text, w, wrap: true}, s => [...new Intl.Segmenter("ja").segment(s)].length);
assert.deepEqual(wrap("カタカナとひらがなと漢字", 11), [["カタカナとひらがなと", "漢字"]]);
assert.deepEqual(wrap("one two three", 7), [["one two", "three"]]);
assert.deepEqual(wrap("👨‍👩‍👧‍👦e\u0301🇯🇵XYZ", 1), [["👨‍👩‍👧‍👦", "e\u0301", "🇯🇵", "X", "Y", "Z"]]);
assert.deepEqual(wrap("first\r\n\r\nlast\n", 20), [["first"], [""], ["last"], [""]]);
const refused = text => { try { return C.imageText(text).mime; } catch (error) { return error.message; } };
assert.deepEqual(["data:image/gif;base64,R0lGODlh", "data:image/png,abc", "!!!", "data:image/jpeg;base64,iVBORw0KGgoAAAAN"].map(refused),
  ["対応していない画像MIMEです", "data URIが不正です", "Base64形式または容量が不正です", "画像形式またはMIME宣言が実データと一致しません"]);
(async () => {
  const clip = text => C.clipboardImage(async () => { throw Error("入れられません"); }, {readText: async () => text}).catch(error => [error.code, error.message]);
  assert.deepEqual(await clip("メモ"), ["clipboard-no-image", "クリップボードにPNG・JPEG・WebP画像または画像Base64テキストがありません"]);
  assert.deepEqual(await clip("data:image/png;base64,!!!"), ["clipboard-invalid-image", "クリップボードの画像が不正です: Base64形式または容量が不正です"]);
  assert.deepEqual(await clip("iVBORw0KGgoAAAAN"), ["clipboard-invalid-image", "入れられません"]);
  const asked = [], D = {edit: (deck, action, active) => {
    asked.push([action, active]);
    if (action === "up" || action === "down") {
      const slides = [...deck.slides], to = active + (action === "up" ? -1 : 1);
      [slides[active], slides[to]] = [slides[to], slides[active]];
      return {deck: {...deck, slides}, active: to};
    }
    if (deck.slides.length >= 3 && action !== "delete") throw Error("スライドは最大20枚です。");
    const slides = action === "delete" ? deck.slides.slice(1) : [...deck.slides, action];
    return {deck: {...deck, slides}, active: slides.length - 1};
  }};
  const page = new Function("D", 'let deck = {slides: ["a"]}, active = 0, selected = "layer"; let changes = 0; const change = fn => { changes++; fn(); };' + TURN
    + ' return {acts, turn, movePage, get changes() { return changes; }, get state() { return [deck.slides, active, selected]; }};')(D);
  page.acts["slide-copy"]();
  assert.deepEqual(page.state, [["a", "duplicate"], 1, "layer"]);   // the copy keeps the selection
  page.acts["slide-add"]();
  assert.deepEqual(page.state, [["a", "duplicate", "add"], 2, null]);
  assert.throws(() => page.acts["slide-add"](), /最大20枚/);
  page.acts["slide-delete"]();
  assert.deepEqual([page.state, asked.length], [[["duplicate", "add"], 1, null], 4]);
  page.acts["slide-up"]();
  assert.deepEqual(page.state, [["add", "duplicate"], 0, null]);
  page.acts["slide-up"](); // already first
  page.movePage(0, 0); page.movePage(-1, 0); page.movePage(0, 99);
  assert.deepEqual([page.state, asked.length, page.changes], [[["add", "duplicate"], 0, null], 5, 5]);
  page.acts["slide-add"]();
  const changeCount = page.changes;
  page.movePage(0, 2);
  assert.deepEqual(page.state, [["duplicate", "add", "add"], 2, null]);
  assert.equal(page.changes, changeCount + 1); // a many-tab drop is a single edit
  assert.deepEqual(asked.slice(-2), [["down", 0], ["down", 1]]);
  const files = [], toon = new Function("save", "toonViaHost", ORIGINAL + " return {saveOriginal, readOriginal};"),
    keep = (name, data) => files.push([name, data]);
  const host = toon(keep, async (op, value) => op === "dump" ? "a: 1" : {a: 1}), alone = toon(keep, async () => { throw Error("no TOON host"); });
  assert.deepEqual([await host.saveOriginal("x", {a: 1}), await alone.saveOriginal("x", {a: 1})], ["TOON", "JSON"]);
  assert.deepEqual(files, [["x.toon", "a: 1"], ["x.json", '{"a":1}']]);
  assert.deepEqual([await host.readOriginal("a: 1"), await alone.readOriginal(' {"a": 1}')], [{a: 1}, {a: 1}]);
  await assert.rejects(alone.readOriginal("a: 1"), /JSON なら開けます/);
  console.log(JSON.stringify(made));
})().catch(error => { console.error(error); process.exitCode = 1; });
'''
    source = (between("globalThis.StudioCore = ", "const WorkbenchPixelGrid = ")
              + "const TURN = " + json.dumps(between("const turn = ", "const acts = ") + "const acts = {" + between('  "slide-add": ', "  new: () =>") + "};") + ";\n"
              + "const ORIGINAL = " + json.dumps(between("async function saveOriginal(", "// 📋 Copied as text")) + ";\n" + check)
    golden = (Path(__file__).parent / "fixtures/studio_golden.json").read_text(encoding="utf-8")
    done = subprocess.run([node, "-e", source], input=json.dumps(json.loads(golden)["cases"]), text=True, capture_output=True, timeout=60)
    assert done.returncode == 0, done.stderr[-3000:]
    assert json.loads(done.stdout) == {"svg": 78, "validate": 147, "layerSVG": 102, "textLayout": 30}


def test_studio_layer_reset_is_local_and_preserves_no_fill():
    import json
    import shutil
    import subprocess

    import pytest
    from pswlib.element_appearance import studio_layer_appearance_hooks_js

    node = shutil.which("node")
    if not node:
        pytest.skip("Node is needed to exercise the slide layer JS")
    setup = r'''
    let current;
    let hooks;
    let fitCalls = 0;
    const slide = () => current;
    const picked = () => current.layers[0];
    const fit = () => { fitCalls++; };
    const run = callback => callback();
    const change = callback => callback();
    const bindObjectElementAppearance = (_, adapter) => { hooks = adapter; };
    const rect = (id, fill) => ({id, kind: "rect", fill, stroke: "#224466", strokeWidth: 2, h: 24});
    const first = {layers: [rect("caption", "#112233")]};
    const outline = rect("outline", "none");
    const second = {layers: [rect("caption", "#445566"), outline]};
    const replacement = {layers: [rect("caption", "#778899")]};
    const caption = () => current.layers[0];
    '''
    scenario = r'''
    current = first;
    hooks.apply(caption(), {color: "#aabbcc"});
    current = second;
    hooks.apply(caption(), {color: "#aa0000"});
    hooks.resetOne(caption());
    const secondReset = caption().fill;
    hooks.resetAll();
    const untouchedOutline = outline.fill;
    hooks.apply(outline, {color: "#ff0000"});
    hooks.resetOne(outline);
    current = replacement;
    hooks.apply(caption(), {color: "#aabbcc"});
    hooks.resetOne(caption());
    const text = {id:"text", kind:"text", fill:"#334455", fontSize:24, font:"mono", h:48};
    hooks.apply(text, {font:"Meiryo"});
    hooks.resetOne(text);
    hooks.apply(text, {color:"#aabbcc"});
    hooks.resetOne(text);
    return {first: first.layers[0].fill, secondReset, untouchedOutline, outline,
            replacement: caption().fill, text, fitCalls};
    '''
    source = setup + studio_layer_appearance_hooks_js(scope="slides-layer") + scenario
    result = subprocess.run(
        [node, "--input-type=module"],
        input="console.log(JSON.stringify((() => {" + source + "})()));",
        capture_output=True, text=True, check=True, timeout=10,
    )
    actual = json.loads(result.stdout)
    assert actual["first"] == "#AABBCC"
    assert actual["secondReset"] == "#445566"
    assert actual["untouchedOutline"] == "none"
    assert actual["outline"] == {"id": "outline", "kind": "rect", "fill": "none",
                                 "stroke": "#224466", "strokeWidth": 2, "h": 24}
    assert actual["replacement"] == "#778899"
    assert actual["text"] == {"id": "text", "kind": "text", "fill": "#334455",
                              "fontSize": 24, "font": "mono", "h": 48}
    assert actual["fitCalls"] == 2  # only change/reset typography; color does not reflow text


def test_the_shapes_to_try_are_the_pull_down_at_the_top_of_the_deck():
    """📚 👾's shapes are the 「📚 ライブラリから選択」 pull-down at the top of the deck; picking one opens 👾 and draws it."""
    page = wb.workbench_slides_html(wb.workbench_parts())
    deck = page.index('<div class="slides-deck">')
    assert page.index('<p class="library-picker"><label for="pixel-library">📚 ライブラリから選択</label>') == deck + len('<div class="slides-deck">')
    assert [value for value in __import__("re").findall(r'<option value="([a-z]*)"', page[deck:page.index("</select>", deck)])] == ["", *pixel_grid.PIXEL_GRID_MASKS]
    script = wb.workbench_static_assets()["studio.js"].decode()
    assert '$("pixel-library")?.addEventListener("change"' in script and '$("generate").click()' in script
    # ✏️ a painted or imported 👾 is kept unless the person says yes to drawing the picked shape over it
    assert 'window.IronmateWorkbench?.edited && !confirm(' in script and "get edited()" in script


def workbench_design_spec():
    regions = "library editor pager status toolbar paste pixel".split()
    return {
        "schema": "pswb-design-presets/1", "scope": "workbench", "default": "standard",
        "presets": [
            {"id": "standard", "label": "標準", "labels": "iconic", "regions": regions,
             "vars": {"--ui-workbench-gap": "16px", "--ui-workbench-padding": "16px"}},
            {"id": "compact", "label": "文字 <見本>", "labels": "words",
             "regions": ["status"] + [r for r in regions if r != "status"],
             "vars": {"--ui-workbench-gap": "8px", "--ui-workbench-padding": "8px"}},
        ],
    }


def workbench_card_design_spec():
    spec = workbench_design_spec()
    for row in spec["presets"]:
        row["vars"]["--ui-workbench-rail"] = "0px"
    spec["presets"].append({
        "id": "cards", "label": "カード操作卓", "labels": "words",
        "regions": list(spec["presets"][0]["regions"]),
        "vars": {"--ui-workbench-gap": "16px", "--ui-workbench-padding": "16px",
                 "--ui-workbench-rail": "400px"},
    })
    return spec


def test_workbench_cards_are_opt_in_checked_and_keep_existing_runtime():
    import re
    from collections import Counter
    from copy import deepcopy

    legacy = workbench_design_spec()
    cards = workbench_card_design_spec()
    args = ({}, ([], {"grids": {}}))
    old = wb.workbench_pages(*args, design_presets=legacy)["index.html"]
    page = wb.workbench_pages(*args, design_presets=cards)["index.html"]
    old_assets = wb.workbench_static_assets(design_presets=legacy)
    assets = wb.workbench_static_assets(design_presets=cards)
    # An added design is CSS and one option, never another runtime or control.
    assert assets["studio.js"] == old_assets["studio.js"]
    for key in (b"id", b"data-act", b"data-ui-file", b"data-ui-pager-go", b"data-ui-pager-to", b"data-property"):
        assert Counter(re.findall(rb'\b' + key + rb'="([^"]+)"', old)) == Counter(re.findall(rb'\b' + key + rb'="([^"]+)"', page)), key
    assert page.count(b'<option value="cards"') == 1
    assert b'data-ui-design-scope="workbench" data-ui-design="standard"' in page
    assert b' style="' not in page
    css = assets["style.css"]
    assert b'.slides-deck{flex:0 0 var(--ui-workbench-rail)' in css
    assert b'.ui-toolbar-row:is([data-ui-group],[data-ui-candidates]):not([hidden])' in css
    # The complementary queries share one boundary, including fractional CSS pixels.
    assert b'@media not all and (max-width:960px)' in css and b'@media(max-width:960px)' in css
    assert b'@media(min-width:961px)' not in css
    assert b'--ui-workbench-rail' not in old_assets["style.css"]
    card_rules = css.split(b':where([data-ui-design-scope="workbench"][data-ui-design="cards"])', 1)[1]
    assert b'data-ui-design="standard"' not in card_rules and b'data-ui-design="compact"' not in card_rules
    for bad in ("1px", "401px", "400px;}body{color:red", "100vw"):
        invalid = deepcopy(cards)
        invalid["presets"][2]["vars"]["--ui-workbench-rail"] = bad
        with pytest.raises(ValueError):
            wb.workbench_pages(*args, design_presets=invalid)
        with pytest.raises(ValueError):
            wb.workbench_static_assets(design_presets=invalid)
    invalid = deepcopy(cards)
    del invalid["presets"][0]["vars"]["--ui-workbench-rail"]
    with pytest.raises(ValueError):
        wb.workbench_static_assets(design_presets=invalid)


def test_workbench_design_presets_keep_the_existing_live_editor_and_actions():
    import json
    import re
    from collections import Counter
    from copy import deepcopy

    import pytest

    spec = workbench_design_spec()
    normal = wb.workbench_pages({}, ([], {"grids": {}}))["index.html"]
    page = wb.workbench_pages({}, ([], {"grids": {}}), design_presets=spec)["index.html"]
    assets = wb.workbench_static_assets(design_presets=spec)
    assert b' data-ui-design-scope="workbench" data-ui-design="standard" data-ui-labels="emoji"' in page
    assert b'<label for="workbench-design">' in page
    assert page.count(b'data-ui-draft="workbench-design"') == 1
    # The host can adopt/hide the library picker without hiding the independent design control.
    library = re.search(rb'<p class="library-picker">(.*?)</p>', page, re.S)[1]
    assert b'id="pixel-library"' in library and b'id="workbench-design"' not in library
    assert re.search(rb'</p><div data-ui-design-local>.*?id="workbench-design"', page, re.S)
    assert "文字 &lt;見本&gt;" in page.decode()
    assert re.findall(rb'data-ui-design-region="([^"]+)"', page) == [r.encode() for r in spec["presets"][0]["regions"]]
    assert page.count(b'data-ui-design-movable') == 1
    assert b'data-ui-design-region="status" data-ui-design-movable' in page
    assert page.index(b'id="slides-stage"') < page.index(b'id="slides-grid"')
    # Preserve every operational ID (only the replaced manual label control changes) and all action names.
    for key in (b'id', b'data-act', b'data-ui-pager-go', b'data-ui-pager-to', b'data-property'):
        old = Counter(re.findall(rb'\b' + key + rb'="([^"]+)"', normal))
        new = Counter(re.findall(rb'\b' + key + rb'="([^"]+)"', page))
        if key == b'id':
            old.pop(b'labels-switch', None)
            new.pop(b'workbench-design', None)
            new.pop(b'workbench-design-presets', None)
        assert old == new, key
    assert b"connect-src 'none'" in page and b' style="' not in page
    assert b'workbench-design-presets' in page and b'\\u003c' in page
    rows = json.loads(re.search(rb'<script[^>]*id="ui-chrome-rows"[^>]*>(.*?)</script>', page, re.S)[1])
    assert all(row["key"] != "labels" for row in rows["screen"])
    assert b"PySaiyanWeBoo.bindLabels();" not in assets["studio.js"]
    assert b"PySaiyanWeBoo.bindDesignPresets(document.body" in assets["studio.js"]
    assert b'[data-ui-design-scope="workbench"][data-ui-design="compact"]' in assets["style.css"]
    for path, value in (
        (("scope",), "another"), (("default",), "unknown"),
        (("presets", 1, "regions"), "library pager editor status toolbar paste pixel".split()),
        (("presets", 1, "vars", "--ui-workbench-gap"), "0px"),
        (("presets", 1, "vars", "--ui-workbench-gap"), "8px;}body{color:red"),
    ):
        bad = deepcopy(spec)
        item = bad
        for k in path[:-1]:
            item = item[k]
        item[path[-1]] = value
        for build in (lambda: wb.workbench_pages({}, ([], {}), design_presets=bad),
                      lambda: wb.workbench_static_assets(design_presets=bad)):
            with pytest.raises(ValueError):
                build()
    layout = {"page": ["canvas", "deck"], "deck": spec["presets"][1]["regions"],
              "toolbar": [name for name, _ in wb.workbench_toolbar()[0]]}
    with pytest.raises(ValueError, match="deck order"):
        wb.workbench_pages({}, ([], {}), layout=layout, design_presets=spec)


@pytest.mark.parametrize("cards", (False, True))
def test_workbench_design_actual_classic_runtime_keeps_live_nodes(tmp_path, cards):
    import json
    import re
    import shutil
    import subprocess

    import pytest

    node = shutil.which("node")
    if not node:
        pytest.skip("Node is needed to exercise the workbench classic runtime")
    spec = workbench_card_design_spec() if cards else workbench_design_spec()
    page = wb.workbench_pages({}, ([], {}), design_presets=spec)["index.html"].decode()
    script = wb.workbench_static_assets(design_presets=spec)["studio.js"].decode()
    # Execute the emitted classic runtime and its exact design boot call. Browser model startup is
    # not mocked as a successful render; it is separate from this focused node identity regression.
    boot = next(line.split("; //")[0] + ";" for line in script.splitlines()
                if line.startswith("PySaiyanWeBoo.bindDesignPresets(document.body"))
    (tmp_path / "studio.js").write_text(script)
    data = re.search(r'<script[^>]*id="workbench-design-presets"[^>]*>(.*?)</script>', page, re.S)[1]
    scenario = r'''
import assert from "node:assert/strict";
await import("./studio.js");
const spec=JSON.parse(process.argv[2]), memory=new Map([
  ["pswb-labels","words"], ["pswb-drafts:workbench-design","compact"]
]);
globalThis.localStorage={getItem:k=>memory.get(k)??null,setItem:(k,v)=>memory.set(k,v)};
let moved=0, resizes=0;
globalThis.dispatchEvent=e=>{assert.equal(e.type,"resize");resizes++};
class Node {
 constructor(dataset={},children=[]){this.dataset=dataset;this.children=children;this.isConnected=true;this.ev={};for(const n of children)n.parent=this}
 get nextElementSibling(){return this.parent?.children[this.parent.children.indexOf(this)+1]??null}
 matches(){return false}
 querySelector(s){return s==="select[data-ui-draft]"?this.children[0]:this.liveChild??null}
 querySelectorAll(s){return s==="[data-ui-draft]"?this.children.filter(n=>n.dataset.uiDraft):[]}
 insertBefore(node,next){assert.equal(node.dataset.uiDesignRegion,"status");moved++;this.children.splice(this.children.indexOf(node),1);this.children.splice(next?this.children.indexOf(next):this.children.length,0,node)}
 addEventListener(t,fn){(this.ev[t]??=[]).push(fn)}
 removeEventListener(){}
 dispatchEvent(e){for(const fn of this.ev[e.type]??[])fn(e)}
}
const field=new Node({uiDraft:"workbench-design"});field.value="standard";
const local=new Node({},[field]), stage=new Node(), grid=new Node(), canvas=new Node();
const editor=new Node({uiDesignRegion:"editor"});editor.value="編集中";editor.selectionStart=1;editor.selectionEnd=3;
const status=new Node({uiDesignRegion:"status",uiDesignMovable:""});
const originals=spec.regions.map(r=>r==="editor"?editor:r==="status"?status:new Node({uiDesignRegion:r},r==="pixel"?[canvas]:[]));
const workspace=new Node({},[...originals]), root=new Node({uiDesignScope:"workbench",uiDesign:"standard",uiLabels:"emoji"},[stage,grid,workspace]);
root.querySelector=s=>local;
root.querySelectorAll=s=>s==="[data-ui-design-workspace]"?[workspace]:[];
globalThis.document={body:root,activeElement:editor,querySelectorAll:()=>[],
 getElementById:()=>({textContent:JSON.stringify(spec)}),addEventListener(){},removeEventListener(){}};
'''
    scenario += "\n" + boot + r'''
assert.equal(root.dataset.uiDesign,"compact");assert.equal(root.dataset.uiLabels,"words");
assert.equal(field.value,"compact");assert.equal(local.hidden,false);
assert.equal(workspace.children[0],status);assert.equal(moved,1);
function change(value){field.value=value;field.dispatchEvent(new Event("input"))}
change("standard");
assert.equal(root.dataset.uiLabels,"emoji");assert.deepEqual(workspace.children,originals);
assert.equal(editor.value,"編集中");assert.equal(editor.selectionStart,1);assert.equal(editor.selectionEnd,3);
assert.equal(document.activeElement,editor);
status.liveChild=canvas;change("compact");assert.equal(root.dataset.uiDesign,"standard");assert.equal(field.value,"standard");
assert.equal(memory.get("pswb-drafts:workbench-design"),"standard");
status.liveChild=null;change("compact");assert.equal(root.dataset.uiLabels,"words");
assert.equal(root.children[0],stage);assert.equal(root.children[1],grid);
assert.deepEqual(workspace.children.filter(n=>n!==status),originals.filter(n=>n!==status));
assert.equal(originals.at(-1).children[0],canvas);
assert.equal(moved,3);assert.equal(resizes,3);
assert.equal(memory.get("pswb-drafts:workbench-design"),"compact");
assert.equal(memory.get("pswb-labels"),"words");assert.equal(memory.size,2);
if (spec.presets.some(p=>p.id==="cards")) {
  change("cards");assert.equal(root.dataset.uiDesign,"cards");assert.equal(root.dataset.uiLabels,"words");
  assert.deepEqual(workspace.children,originals);
  assert.equal(memory.get("pswb-drafts:workbench-design"),"cards");
  assert.equal(editor.value,"編集中");assert.equal(editor.selectionStart,1);assert.equal(editor.selectionEnd,3);
  assert.equal(document.activeElement,editor);assert.equal(root.children[0],stage);assert.equal(root.children[1],grid);
  assert.equal(originals.at(-1).children[0],canvas);assert.equal(moved,4);assert.equal(resizes,4);
  change("standard");assert.equal(root.dataset.uiDesign,"standard");assert.equal(root.dataset.uiLabels,"emoji");
  assert.deepEqual(workspace.children,originals);assert.equal(moved,4);assert.equal(resizes,5);
}
console.log("workbench design runtime ok");
'''
    (tmp_path / "check.mjs").write_text(scenario)
    subprocess.run([node, "--check", str(tmp_path / "studio.js")], check=True)
    result = subprocess.run([node, str(tmp_path / "check.mjs"), data], check=True,
                            text=True, capture_output=True)
    assert "workbench design runtime ok" in result.stdout


def test_handwriting_outside_pointer_waits_for_native_toolbar_and_tab_activation():
    """A capture-phase outside pointer must not reflow its pending native action before click."""
    import json
    import subprocess
    from support import node26

    node = node26()
    if not node:
        pytest.skip("Node 26 is needed to exercise the generated dispatch")
    source = wb.workbench_static_assets()["studio.js"].decode()
    start = source.index("  const finishOutside =")
    stop = source.index('  document.addEventListener("focusin", finishOutside);', start)
    harness = r"""
const assert=require("node:assert/strict");
const source=JSON.parse(require("node:fs").readFileSync(0,"utf8"));
let finishes=0;
const build=editing=>new Function("editing","handScope","finishEdit",source+"\nreturn finishOutside;")(
 editing,{contains:target=>target.inside},()=>finishes++);
const handler=build(true);
const selectors=["#slides-toolbar button","#slides-tabs [data-ui-artifact-tab]","#slides-tab-add","#slides-tab-list"];
const target=(kind,inside=false)=>({inside,closest:selector=>selector.split(", ").includes(kind)?{}:null});
for(const kind of selectors)handler({type:"pointerdown",target:target(kind)});
assert.equal(finishes,0);
handler({type:"pointerdown",target:target("inside",true)});assert.equal(finishes,0);
handler({type:"pointerdown",target:target("unrelated")});assert.equal(finishes,1);
handler({type:"focusin",target:target(selectors[0])});assert.equal(finishes,2);
build(false)({type:"pointerdown",target:target("unrelated")});assert.equal(finishes,2);
"""
    subprocess.run([node, "-e", harness], input=json.dumps(source[start:stop]),
                   text=True, check=True, capture_output=True)


def test_workbench_handwriting_is_an_explicit_local_text_input_opt_in():
    normal = wb.workbench_pages({}, ([], {"grids": {}}))["index.html"]
    optional = wb.workbench_pages({}, ([], {"grids": {}}),
                                  handwriting_module="../handwriting-text.mjs")["index.html"]
    assert b"data-slide-handwriting" not in normal
    assert b"connect-src 'none'" in normal and b"wasm-unsafe-eval" not in normal
    assert b'data-slide-handwriting="../handwriting-text.mjs"' in optional
    assert b"connect-src 'self'" in optional and b"worker-src 'self'" in optional
    assert b"script-src 'self' 'wasm-unsafe-eval'" in optional
    assert b"'unsafe-eval'" not in optional
    assert b"data-hand-confirm disabled" in optional
    assert b"data-hand-close" in optional
    for name in (b"slides-hand-open", b"slides-hand-host", b"slides-hand-template"):
        identity = b'id="' + name + b'"'
        assert normal.count(identity) == 0 and optional.count(identity) == 1
    for invalid in ("https://example.invalid/handwriting.mjs", "//example.invalid/handwriting.mjs",
                    "javascript:alert(1)", "handwriting.js", 1):
        with pytest.raises(ValueError):
            wb.workbench_pages({}, ([], {"grids": {}}), handwriting_module=invalid)
    assets = wb.workbench_static_assets()
    assert assets["style.css"].count(sourceslib.css_source("input.css").strip().encode()) == 1
