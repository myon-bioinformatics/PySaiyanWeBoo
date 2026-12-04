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
