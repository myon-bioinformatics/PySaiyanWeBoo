from pathlib import Path

import pysaiyanweboo as ui


def test_workbench_distribution_matches_provider():
    root = Path(__file__).resolve().parents[1] / "workbench"
    assert {p.name: p.read_bytes() for p in root.iterdir()} == ui.workbench_static_assets()


def test_workbench_pages_load_model_before_controls_and_escape_data():
    pages = ui.workbench_pages({"test": "</script>"}, ([], {"grids": {}}))
    for page in pages.values():
        assert page.index(b"workbench-shell") < page.index(b'model.js"') < page.index(b'studio.js"')
        assert b'\\u003c/script>' in page


def test_workbench_pixel_editor_uses_shared_grid_projection():
    script = ui.workbench_static_assets()["studio.js"].decode()
    assert script.count("function pixelGridRGBA(") == 1
    assert "data.data.set(C.rgba(grid));" in script
    assert "const bytes = C.rgba(g, scale, true);" in script
    assert "const C = WorkbenchPixelGrid;" in script
    assert "const C = IronmateTools;" not in script


def test_pixel_editor_slot_colors_preserve_indices():
    from pswlib.object_part_colors import apply_grid_slot_color

    script = ui.workbench_static_assets()["studio.js"].decode()
    slides = ui.workbench_slides_html(ui.workbench_parts())
    for control in ("ink-color", "reset-ink-color", "reset-all-colors"):
        assert f'id="{control}"' in slides
    assert "baselineColors" in script and "mergeInkColor" in script
    assert "object_part_colors" in script or "grid_slot" in script or "Palette slots are object parts" in script
    colors = [f"#{'%02x' % i}{'%02x' % i}{'%02x' % i}ff" for i in range(7)]
    grid = {
        "schema": ui.PIXEL_GRID_SCHEMA,
        "width": 2,
        "height": 2,
        "colors": colors,
        "pixels": [[0, 1], [2, 3]],
    }
    before = ui.pixel_grid_validate(grid)["pixels"]
    recolored = {**grid, "colors": [f"#ff00{'ff' if i == 3 else '00'}ff" for i in range(7)]}
    assert ui.pixel_grid_validate(recolored)["pixels"] == before
    assert ui.pixel_grid_svg(recolored) != ui.pixel_grid_svg(grid)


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
    const option = function (_, value) { this.value = String(value); };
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
    const before = ["#00000000", "#112233ff", "#44556680"];
    const editor = bind({
      root: {querySelector: $},
      catalog: {masks: ["cloud"], effects: ["normal"], sizes: [32], palettes: {test: before},
                labels: {test: "Test"}, grids: {"cloud/normal/32": ["2"]}},
      gridTools: {canonical: value => JSON.parse(JSON.stringify(value)), rgba: () => []},
      status(text, error) { if (error) throw Error(text); },
    });
    $("#ink").value = "2";
    $("#ink").events.change();
    $("#ink-color").value = "#aabbcc";
    $("#ink-color").events.input();
    const painted = {index: String($("#ink").value), grid: editor.grid};
    await $("#reset-ink-color").events.click();
    return {painted, selected: String($("#ink").value), colors: editor.grid.colors};
    '''
    source = ui.js_source("pixel-editor.js").replace("export function bindPixelEditor", "function bindPixelEditor")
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
