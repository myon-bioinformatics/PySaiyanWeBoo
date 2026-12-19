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
