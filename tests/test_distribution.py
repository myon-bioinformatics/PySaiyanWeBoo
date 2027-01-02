"""Audit actual wheel/sdist and isolated installed behavior with canonical providers."""
import json
import os
import sys
import tarfile
import zipfile
from email.parser import BytesParser

import pytest

from support import cli_args, ROOT
from scripts.ci_checks import render_market_pins, stage_render_sources


# Same audited provider as DRAgoWing's distribution regression.
AUDIT_PIN = (
    "CaChereCyCle", "db6044fbabd2d83337bfdf2e71ab700a2edc62f9",
    "cccclib/distribution.py", "d6288f9fe880a3ab9a43fd3d8fec563f91fd86a1",
)
LIBRARY_PATHS = ("pysaiyanweboo.py", "pswlib/__init__.py", "pswlib/render_market.py", "pswlib/interactive_preview.py", "pswlib/sfx.py",
                 "pswlib/browser.py", "pswlib/sensory_face.py", "pswlib/etch_sketch_ui.py", "pswlib/pyramid_sort_wave.py", "pswlib/tetris_board.py",
                 "pswlib/object_part_colors.py", "pswlib/element_appearance.py", "pswlib/studio_data.py", "pswlib/studio.py", "pswlib/workbench.py", "pswlib/pixel_grid.py", "pswlib/round_face.py", "pswlib/journal.py", "pswlib/chat.py", "pswlib/quiz.py", "pswlib/showcase.py", "pswlib/coordinates.py", "pswlib/play.py", "pswlib/html_import.py", "pswlib/doors.py", "pswlib/pylab.py",
                 "pswlib/cacherecycle.py", "pswlib/rgba.py", "pswlib/ascii_artist.py", "pswlib/coordinate_route.py", "pswlib/rotor_replay.py", "pswlib/magsafe_ui.py", "pswlib/rotary_dial.py", "pswlib/object_state.py", "pswlib/alarm.py",
                 "pswlib/chrome_icons.py", "pswlib/makimono_pyodide.py", "pswlib/workshop_figures.py", "pswlib/diagram.py", "pswlib/piano.py", "pswlib/webmcp.py", "pswlib/toon_view.py", "pswlib/document.py", "pswlib/menu_elements.py", "pswlib/ar_entry.py", "pswlib/customizable_select.py", "pswlib/corner_shape.py", "pswlib/file_convert.py", "pswlib/self_save.py", "pswlib/instanced.py",
                 "pswlib/chrome.py", "pswlib/page.py", "pswlib/guide.py", "pswlib/views.py", "pswlib/tool_screens.py", "pswlib/runbook.py", "pswlib/controls.py", "pswlib/study_media.py", "pswlib/overlays.py", "pswlib/theme.py", "pswlib/forms.py", "pswlib/shared.py", "pswlib/sources.py", "pswlib/parts.py", "pswlib/bundles.py", "pswlib/gif.py", "pswlib/diagnostics.py", "pswlib/btk_adapters.py", "pswlib/components.py", "pswlib/counter_orbs.py", "pswlib/site.py", "pswlib/slide_deck.py", "pswlib/assets.py", "pswlib/assets/round-face-model.js", "pswlib/assets/play.js", "pswlib/assets/timeline.js", "pswlib/assets/studio-audio.js", "pswlib/assets/sfx.js",
                 "pswlib/assets/quiz.js", "pswlib/assets/chat.js", "pswlib/assets/chat.css", "pswlib/assets/journal.js", "pswlib/assets/journal.css", "pswlib/assets/pixel-editor.js",
                 "pswlib/assets/coordinates.js", "pswlib/assets/coordinates.css", "pswlib/assets/door.js", "pswlib/assets/door.css",
                 "pswlib/assets/source.js", "pswlib/assets/source.css", "pswlib/assets/studio-pages.css", "pswlib/assets/words.toon",
                 "pswlib/assets/html-import.mjs", "pswlib/assets/html-import-body.txt", "pswlib/assets/html-import.css", "pswlib/assets/pylab.js", "pswlib/assets/pylab.css", "pswlib/assets/views.js", "pswlib/assets/chrome.css", "pswlib/assets/parts.css", "pswlib/assets/chrome.js",
                 "pswlib/assets/ui.js", "pswlib/assets/records.js", "pswlib/assets/controls.js", "pswlib/assets/camera-session.js", "pswlib/assets/collection.js", "pswlib/assets/navigation.js", "pswlib/assets/repository-diagnostics.js", "pswlib/assets/gif.js",
                 "pswlib/assets/shell.css", "pswlib/assets/tokens.css", "pswlib/assets/base.css", "pswlib/assets/components.css", "pswlib/assets/shared.css", "pswlib/assets/matrix.css", "pswlib/assets/repository-diagnostics.css", "pswlib/assets/stub.css", "pswlib/assets/themes__github-like.css", "pswlib/assets/themes__terminal.css", "pswlib/assets/themes__modern.css", "pswlib/assets/records.css", "pswlib/assets/highlight.css", "pswlib/assets/annotate.css", "pswlib/assets/count-badge.css", "pswlib/assets/revision.css", "pswlib/assets/tool-screens.css", "pswlib/assets/states.css", "pswlib/assets/file-capacity.css", "pswlib/assets/input.css", "pswlib/assets/bubble.css", "pswlib/assets/switch.css", "pswlib/assets/conclusion.css", "pswlib/assets/skeleton.css", "pswlib/assets/output.css", "pswlib/assets/dial.css", "pswlib/assets/scroll.css", "pswlib/assets/toast.css", "pswlib/assets/rows.css", "pswlib/assets/busy.css", "pswlib/assets/notice.css", "pswlib/assets/stage.css", "pswlib/assets/status.css", "pswlib/assets/pager.css", "pswlib/assets/carousel.css", "pswlib/assets/compare.css", "pswlib/assets/params.css", "pswlib/assets/keyboard.css", "pswlib/assets/trackpad.css", "pswlib/assets/toolbar.css", "pswlib/assets/current-item.css", "pswlib/assets/capture.css", "pswlib/assets/sheet.css", "pswlib/assets/confirm.css", "pswlib/assets/coachmark.css", "pswlib/assets/studio.css", "pswlib/assets/imagestudio.css",
                 "pswlib/assets/study.js", "pswlib/assets/file-capacity.js", "pswlib/assets/input.js", "pswlib/assets/switch.js", "pswlib/assets/theme.js", "pswlib/assets/scroll.js", "pswlib/assets/toast.js", "pswlib/assets/rows.js", "pswlib/assets/busy.js", "pswlib/assets/carousel.js", "pswlib/assets/compare.js", "pswlib/assets/keyboard.js", "pswlib/assets/trackpad.js", "pswlib/assets/async-task.js", "pswlib/assets/current-item.js", "pswlib/assets/capture.js", "pswlib/assets/sheet.js", "pswlib/assets/confirm.js", "pswlib/assets/coachmark.js", "pswlib/assets/local-model.js", "pswlib/assets/nli-judge.js", "pswlib/assets/curl.js", "pswlib/assets/heatmap-color.js", "pswlib/assets/pixel-grid.js", "pswlib/assets/image-effects.js", "pswlib/assets/imagestudio.js", "pswlib/assets/media-timeline.js", "pswlib/assets/element-appearance.js",
                 "pswlib/assets/media-timeline-css.css", "pswlib/assets/tabs-css.css", "pswlib/assets/runbook-page-css.css", "pswlib/assets/features-shim.js", "pswlib/assets/overlay-read.js", "pswlib/assets/dial-css.css", "pswlib/assets/dial-js.js", "pswlib/assets/pager-js.js", "pswlib/assets/object-part-colors-js.js", "pswlib/assets/front-css.css", "pswlib/assets/components.json", "pswlib/assets/btk-adapters.json", "pswlib/assets/cli-icons.json", "pswlib/assets/examples.json", "pswlib/assets/media-timeline.css")   # 🐍 MAKIMONO's Pyodide room, vendored: async-task.js's pythonRoom
# 🏷 Ironmate's modules are held in vendor/ironlib (vendor.lock.json) under Ironmate's own names, not in pswlib:
# they install as ironlib beside pswlib, and the sdist keeps them at their vendored place.
HELD = tuple(sorted(p.name for p in (ROOT / "vendor/ironlib").iterdir() if p.suffix in (".py", ".toon")))   # 📖 .toon: the written forms ironlib.mathml reads
# 📜 The pinned TOON codec (vendor.lock.json: toon-format/toon-python) installs as toon_format beside pswlib,
# where ironlib.json_structure._toon() looks; the sdist keeps it at its vendored place.
CODEC = tuple(sorted(p.name for p in (ROOT / "vendor/toon_format").glob("*.py"))) + ("LICENSE",)
WHEEL_CODEC = (*(f"toon_format/{name}" for name in CODEC), *(f"ironlib/{name}" for name in HELD))
SDIST_CODEC = (*(f"vendor/toon_format/{name}" for name in CODEC), *(f"vendor/ironlib/{name}" for name in HELD))
FORBIDDEN = (
    "tests/*", "docs/*", "examples/*", "reports/*", "build/*",
    "scripts/*", "tools/*", "vendor/*", "contract/*", "workbench/*",
    ".github/*", "ci/*", "render_market.py", "rich_markdown.py",
    "*/__pycache__/*", "*.pyc",
    "pswlib/assets/stage-css.css", "pswlib/assets/status-css.css", "pswlib/assets/pager-css.css",
    "pswlib/assets/chrome-words.json", "pswlib/assets/page-words.json",
)


@pytest.mark.skipif(os.environ.get("PSWB_DISTRIBUTION_CHECK") != "1",
                    reason="distribution check is enabled by the existing tooling CI")
def test_built_distribution_outside_checkout(tmp_path):
    """Build once, audit with CCCC, and verify actual installed imports and rendering."""
    provider = cli_args.load_vendored(
        "pysaiyanweboo_distribution_gh_identity", ROOT / "vendor/gh_identity.py")
    staged = tmp_path / "sources"
    pins = tuple(pin for pin in render_market_pins(provider)
                 if pin[0] in {"markdown", "toon-format/toon-python"})
    stage_render_sources(staged, provider, pins=(AUDIT_PIN, *pins))
    audit = cli_args.load_vendored(
        "pysaiyanweboo_distribution_audit",
        staged / AUDIT_PIN[0] / AUDIT_PIN[2],
    ).audit_distribution

    def run(*args, cwd=tmp_path):
        return cli_args.run_command(
            cli_args.Command(list(map(str, args))), cwd=cwd,
            check=True, timeout=180,
        ).stdout

    dist = tmp_path / "dist"
    run("uv", "build", "--python", sys.executable, "--out-dir", dist, cwd=ROOT)
    wheel, = dist.glob("*.whl")
    sdist, = dist.glob("*.tar.gz")

    def payload_contract(artifact, required, codec=WHEEL_CODEC):
        # CCCC owns archive observation. PSWB owns the exact runtime file
        # allowlist, so a newly added module needs an explicit distribution decision.
        # The sdist carries the codec under vendor/; every other vendor/ member stays forbidden.
        forbidden = FORBIDDEN if codec == WHEEL_CODEC else tuple(p for p in FORBIDDEN if p != "vendor/*")
        receipt = audit(artifact, required=(*required, *codec), forbidden=forbidden)
        extra_python = sorted(
            path for path in receipt["members"]
            if (path.endswith((".py", ".pyi")) or path.startswith("vendor/"))
            and path not in LIBRARY_PATHS and path not in codec
        )
        return receipt, extra_python

    for archive, required, codec in (
        (wheel, LIBRARY_PATHS, WHEEL_CODEC),
        (sdist, (*LIBRARY_PATHS, "pyproject.toml", "LICENSE"), SDIST_CODEC),
    ):
        report, extra_python = payload_contract(archive, required, codec)
        assert report["passed"] and not extra_python, (report, extra_python)

    # Byte equality is deliberately separate from CCCC's path inventory.
    with zipfile.ZipFile(wheel) as archive:
        for path in LIBRARY_PATHS:
            assert archive.read(path) == (ROOT / path).read_bytes(), path
        for path in WHEEL_CODEC:
            assert archive.read(path) == (ROOT / "vendor" / path).read_bytes(), path
        assert any(name.endswith(".dist-info/licenses/LICENSE")
                   or name.endswith(".dist-info/LICENSE")
                   for name in archive.namelist())
        metadata, = (name for name in archive.namelist()
                     if name.endswith(".dist-info/METADATA"))
        assert not BytesParser().parsebytes(archive.read(metadata)).get_all("Requires-Dist")

    with tarfile.open(sdist, "r:gz") as archive:
        # The canonical inventory already validated a single enclosing root.
        prefix = archive.getnames()[0].split("/", 1)[0]
        for path in (*LIBRARY_PATHS, *SDIST_CODEC, "pyproject.toml", "LICENSE"):
            with archive.extractfile(f"{prefix}/{path}") as member:
                assert member.read() == (ROOT / path).read_bytes(), path

    # Deliberate name mutation on a disposable copy of the real wheel. This
    # checks the same consumer contract, never installs the invalid archive,
    # and makes no claim that the unchanged RECORD authenticates the mutation.
    mutant = tmp_path / "distribution-mutant.whl"
    with zipfile.ZipFile(wheel) as source, zipfile.ZipFile(
        mutant, "w", compression=zipfile.ZIP_DEFLATED
    ) as changed:
        for info in source.infolist():
            name = ("render_market.py" if info.filename == "pswlib/render_market.py"
                    else info.filename)
            changed.writestr(name, source.read(info))
        changed.writestr("pswlib/unapproved_probe.py", b"# synthetic negative input\\n")
        changed.writestr("examples/unapproved_probe.md", b"synthetic negative input\\n")
    report, extra_python = payload_contract(mutant, LIBRARY_PATHS)
    assert not report["passed"]
    assert report["missing"] == ["pswlib/render_market.py"]
    assert report["unexpected"] == ["examples/unapproved_probe.md", "render_market.py"]
    assert extra_python == ["pswlib/unapproved_probe.py", "render_market.py"]

    target = tmp_path / "installed"
    run("uv", "pip", "install", "--python", sys.executable,
        "--target", target, "--no-deps", wheel)

    code = r"""
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

base, provider = (Path(arg).resolve() for arg in sys.argv[1:])
sys.path[:0] = [str(base), str(provider)]
import pysaiyanweboo as ui
from pswlib import parts as partslib  # #710: split out of pysaiyanweboo.py
from pswlib import sources as sourceslib  # #710: split out of pysaiyanweboo.py
from pswlib import chrome as chromelib  # 🧰 #710: the page chrome lives in pswlib/chrome.py
from pswlib import page as pagelib  # 📄 #710: page documents live in pswlib/page.py
assert "markdown" not in sys.modules
assert {n for n in sys.modules if n.startswith("pswlib")} <= {"pswlib", "pswlib.assets", "pswlib.play", "pswlib.chrome", "pswlib.page", "pswlib.guide", "pswlib.views", "pswlib.tool_screens", "pswlib.runbook", "pswlib.controls", "pswlib.study_media", "pswlib.overlays", "pswlib.theme", "pswlib.forms", "pswlib.shared", "pswlib.sources", "pswlib.parts", "pswlib.bundles", "pswlib.gif", "pswlib.components", "pswlib.site", "pswlib.object_part_colors", "pswlib.btk_adapters"}   # 📦 #710: browser data and the chrome read at import
assert importlib.util.find_spec("render_market") is None
for kinds in (64, 128, 4096, "kana"):
    state = {"文字": "保存🍠" * 20}
    assert partslib.save_state(partslib.save_text(state, kinds), kinds) == state
assert "pswlib.rgba" not in sys.modules
pixel = (1, 1, bytes((60, 80, 120, 127)))
from pswlib import rgba, studio   # 🖌️ #717: the studio lives in pswlib/
assert studio.studio_png_decode(studio.studio_png_encode(*pixel)) == pixel
assert rgba.metrics(pixel, rgba.tile(*pixel, 1, 1))["exact_rgba_pixels"] == 1
for name in ("cacherecycle", "rgba"):
    assert Path(sys.modules["pswlib." + name].__file__).resolve() == base / "pswlib" / (name + ".py")
assert "btklib" not in sys.modules and "PIL" not in sys.modules
from pswlib import chrome_icons, coordinate_route, rotor_replay, render_market as market
from pswlib import coordinates as coordlib   # 📍 #710: the coordinate tool lives in pswlib/coordinates.py
import pswlib   # 🏷 a source checkout finds the held ironlib (vendor/ironlib) through pswlib
from ironlib import html_structure as html_authoring, mathml
from pswlib import browser, etch_sketch_ui, pyramid_sort_wave, sensory_face, studio_data, tetris_board
import pswlib
assert "markdown" not in sys.modules and "toon_format" in sys.modules  # the native word catalog already uses the held codec
assert "ssislib" not in sys.modules and "dragowing" not in sys.modules
held = "vendor/ironlib" if (base / "vendor/ironlib").is_dir() else "ironlib"
codec = base / ("vendor/toon_format" if (base / "vendor/toon_format").is_dir() else "toon_format") / "__init__.py"
assert Path(sys.modules["toon_format"].__file__).resolve() == codec.resolve()   # 🏷 the checkout holds them in vendor/, an install beside pswlib
for module, relative in (
    (ui, "pysaiyanweboo.py"),
    (pswlib, "pswlib/__init__.py"),
    (market, "pswlib/render_market.py"),
    (coordinate_route, "pswlib/coordinate_route.py"),
    (rotor_replay, "pswlib/rotor_replay.py"),
    (chrome_icons, "pswlib/chrome_icons.py"),
    (mathml, held + "/mathml.py"),
    (html_authoring, held + "/html_structure.py"),
    (browser, "pswlib/browser.py"),
    (sensory_face, "pswlib/sensory_face.py"),
    (etch_sketch_ui, "pswlib/etch_sketch_ui.py"),
    (pyramid_sort_wave, "pswlib/pyramid_sort_wave.py"),
    (tetris_board, "pswlib/tetris_board.py"),
    (studio_data, "pswlib/studio_data.py"),
):
    assert Path(module.__file__).resolve() == base / relative, (module.__file__, relative)
assert "data-ui-chrome-icon" not in chromelib.chrome_html()
assert chrome_icons.icon_html("⭐") in chromelib.chrome_html(svg_icons=True)
assert 'data-chrome-copy="中間データ"' in studio_data.studio_data_html("installed", {"toon": "TOON"})
etch = etch_sketch_ui.etch_sketch_html(title="<fixture>", element_id="installed-etch")
assert 'id="installed-etch"' in etch and '<strong>&lt;fixture&gt;</strong>' in etch
assert 'data-axis="x"' in etch and 'data-axis="y"' in etch
pyramid = pyramid_sort_wave.pyramid_sort_wave_html(title="<fixture>", element_id="installed-pyramid")
assert 'id="installed-pyramid"' in pyramid and 'aria-label="&lt;fixture&gt;"' in pyramid
assert 'data-psw-canvas' in pyramid and '280 bars' in pyramid
board = tetris_board.tetris_board_html(title="<fixture>", element_id="installed-tetris")
assert 'id="installed-tetris"' in board and 'aria-label="&lt;fixture&gt;"' in board
assert "data-tb-canvas" in board
assert html_authoring.tag("x-test", "A < B") == "<x-test>A &lt; B</x-test>"
assert 'provider["setCurrentItem"]' in browser.mount_html("ol", id="items",
    module="./js/current-item.js", entry="setCurrentItem", args=[0])
import markdown as md
assert Path(md.__file__).resolve() == provider / "markdown.py"
assert market.fence_renderers() == {"pswb-blocks": pagelib.page_fence_html, "mathml": market.mathml_block_html}
import toon_format
from ironlib import json_structure as canonical_toon
# The independent staged pin and already-loaded held codec must be wholly identical, including loaded submodule origins.
assert canonical_toon._same_toon_source(toon_format, provider.parent / "toon-format/toon-python/src/toon_format/__init__.py")
fields_toon = toon_format.dumps({"blocks": [{"type": "params", "fields": [
    {"id": "receipt-bpm", "label": "BPM", "type": "number", "value": 120},
    {"id": "receipt-order", "label": "Order", "type": "text", "value": "A B"},
]}]})
assert type(toon_format.loads(fields_toon)["blocks"][0]["fields"][0]["value"]) is int
fields_markdown = md.code_block(fields_toon, "toon")
fields_html = market.render_document(fields_markdown, markdown=md, toon=toon_format)
fields_terminal = market.render_terminal(fields_markdown, markdown=md, toon=toon_format, color=False)
assert fields_html.index('id="receipt-bpm"') < fields_html.index('id="receipt-order"')
assert 'value="120" enterkeyhint="next"' in fields_html
assert 'value="A B" enterkeyhint="done"' in fields_html
assert fields_terminal.index("BPM: 120") < fields_terminal.index("Order: A B")
assert "<msup><mn>2</mn><mrow><mo>−</mo><mn>3</mn></mrow></msup>" in mathml.formula_line("2^-3=0.125")
assert "<mo>(</mo>" in mathml.formula_line("2*(3+4)=14")
assert market.inline_math_text("2^-3=0.125") == "2⁻³ = 0.125"
native = mathml.math(mathml.mfrac(1, 2))
encoded = toon_format.dumps({"math": {"row": [
    {"frac": [{"sub": ["x", 1]}, 2]}, {"text": "&lt;caption>"},
]}})
caption = "Caption &lt;source&gt; &amp; value"
blocks = json.dumps([{"type": "stats", "items": [["検証済み", 2], ["対象", "<fixture>"]]}],
                    ensure_ascii=False)
cards = ('<div class="ui-grid" markdown="1">\n'
         '<article class="ui-card" markdown="1">\n' +
         md.section("Native {#native}", ["\n", md.code_block(native, "mathml"), "\n", caption], level=3) +
         '\n</article>\n<article class="ui-card" markdown="1">\n' +
         md.section("TOON {#toon}", ["\n", md.code_block(encoded, "toon"), "\n", caption], level=3) +
         '\n</article>\n</div>\n')
source = '<main class="ui-page" markdown="1">\n' + md.section("確認 <fixture>", [
    "\n", md.table(["入力", "結果"], [["配布検査", "<fixture>"]]), "\n",
    md.details("説明", caption), "\n", md.code_block(blocks, "pswb-blocks"), "\n", cards,
], level=1) + '\n</main>\n'
renderers = market.fence_renderers(markdown=md, toon=toon_format)
body = md.markdown_to_html(source, raw_html=True, attr_list=True, fence_renderers=renderers)
page = pagelib.render_document(title="Distribution", theme="github-like", trusted_html=body,
                          css=ui.core_css("github-like") + pagelib.page_fragment_css(body))
assert '<div class="ui-grid">' in body and body.count('<article class="ui-card">') == 2
assert '<h1>確認 &lt;fixture&gt;</h1>' in body
assert '<h3 id="native">Native</h3>' in body and '<h3 id="toon">TOON</h3>' in body
assert '<td>配布検査</td><td>&lt;fixture&gt;</td>' in body
assert pagelib.page_fence_html(blocks) in body and 'class="ui-stat-value"' in body
assert "検証済み" in pagelib.page_fence_text(blocks)
assert Path(sys.modules["ironlib.json_structure"].__file__).resolve() == base / held / "json_structure.py"
assert '<details>\n<summary>説明</summary>' in body
assert body.count('<p>Caption &lt;source&gt; &amp; value</p>') == 3
assert 'markdown="1"' not in body
assert renderers["mathml"](native) in body and renderers["toon"](encoded) in body
assert "<mfrac><mn>1</mn><mn>2</mn></mfrac>" in body
assert "<mfrac><msub><mi>x</mi><mn>1</mn></msub><mn>2</mn></mfrac>" in body
assert "<mtext>&amp;lt;caption&gt;</mtext>" in body
assert body in page and "<script" not in page
from pswlib import components as componentslib  # #710
views = componentslib.component_parts("views", [{"source": "tools/#report", "document": page}], at="tools/index.html")
screen = pagelib.render_document(title="Tools", theme="github-like", trusted_html=views["html"], css=views["css"])
screen = pagelib.add_part(screen, {"js": views["js"]})
assert '<section id="report"' in screen and '<template>' in screen
route = coordlib.coordinate_route_html({"id":"installed-route","point":{"lat":0,"lon":179},"end":{"lat":0,"lon":-179}})
assert 'data-coordinate-route=' in route and 'data-route-map' in route and 'data-share' not in route
assert "coordinate-route.js" in sourceslib.js_modules() and sourceslib.js_source("coordinate-route.js") == coordinate_route.JS
record = {"schema": "aoi-rotor-replay/1", "models": [
    {"assumptions": {"id": shape, "inertia_kg_m2": 1},
     "cases": [{"id": case, "inertia_kg_m2": 1, "drag_b": int(case != "ideal"), "duration_s": 1,
                "energy0_j": 4, "rows": [
                    {"time_s": t, "angle_rad": 3*t, "omega_rad_s": 3,
                     "kinetic_energy_j": 4, "energy_lost_j": 0, "loss_power_w": 0}
                    for t in (0, 1)]}
               for case in ("ideal", "near", "damped", "fast")]}
    for shape in ("ball", "spinner", "custom")]}
rotor = rotor_replay.rotor_replay_html(record=record)
assert "<details data-rotor-appearance>" in rotor and "data-rotor-play" in rotor
assert body in screen and screen.count('<html ') == 1 and screen.count('<body ') == 1
assert '<script type="module">' in screen and "https://cdn.plot.ly/" not in screen
print(json.dumps({
    "body": hashlib.sha256(body.encode("utf-8")).hexdigest(),
    "page": hashlib.sha256(page.encode("utf-8")).hexdigest(),
    "screen": hashlib.sha256(screen.encode("utf-8")).hexdigest(),
    "route": hashlib.sha256(route.encode("utf-8")).hexdigest(),
    "rotor": hashlib.sha256(rotor.encode("utf-8")).hexdigest(),
    "route_js": hashlib.sha256(sourceslib.js_source("coordinate-route.js").encode("utf-8")).hexdigest(),
}, sort_keys=True))
"""
    # Isolated stdlib interpreter, cwd outside checkout, exact origin assertions.
    expected = json.loads(run(sys.executable, "-I", "-S", "-c", code,
                              ROOT, staged / "markdown"))
    actual = json.loads(run(sys.executable, "-I", "-S", "-c", code,
                            target, staged / "markdown"))
    assert actual == expected
