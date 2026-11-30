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
