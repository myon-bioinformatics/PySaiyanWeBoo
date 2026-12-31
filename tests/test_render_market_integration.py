"""Actual producer/consumer integration using test-only, SHA-verified source files."""
import json
import os
import sys
import unittest
from pathlib import Path

from support import cli_args


ROOT = Path(__file__).resolve().parents[1]
SOURCES = os.environ.get("RENDER_MARKET_SOURCE_ROOT")


@unittest.skipUnless(SOURCES, "explicit RenderMarket source fixture not staged")
class RenderMarketIntegrationTests(unittest.TestCase):
    def test_formulas_inside_sentences_with_the_real_markdown_and_ironmate(self):
        code = r'''
import sys
from pathlib import Path
root, staged = map(Path, sys.argv[1:])
sys.path[:0] = [str(root), str(staged / "markdown")]
import markdown as md
from pswlib import render_market as market

source = "\n\n".join((
    "同じ質量 $m$ の 2 物体、垂直抗力 $N = -\\frac{1}{2}kx$ が 0。値段は $5 and $10、`$x$`、$\\begin{x}$。",
    "| 量 | 式 |\n|---|---|\n| 周期 | $T = 2π√(m/k)$ |",
))
page = market.render_document(source, markdown=md)
body = page[page.index("<body"):]
assert body.count("<math") == 3 and 'display="block"' not in body, body          # inline: two in the sentence, one in the table cell
assert "<mfrac><mrow><mo>−</mo><mn>1</mn></mrow><mn>2</mn></mfrac>" in body and "<msqrt>" in body
assert "$5 and $10" in body and "<code>$x$</code>" in body and "$\\begin{x}$" in body   # prices, code and what Ironmate refuses stay as written
assert "$m$" not in body and "$N" not in body
text = market.render_terminal(source, markdown=md, color=False, width=100)
assert "質量 m の 2 物体" in text and "T = 2π√(m/k)" in text and "$5 and $10" in text and "$m$" not in text, text
'''
        result = cli_args.run_cli("-c", code, ROOT, SOURCES, python_options=("-I", "-S"))
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_figure_spacing_with_real_toon_and_draw(self):
        code = r'''
import json
import sys
from pathlib import Path
root, staged = map(Path, sys.argv[1:])
sys.path[:0] = [str(root), str(staged / "DRAgoWing"), str(staged / "markdown"),
                str(staged / "toon-format/toon-python/src")]
import dragowing as dw
import markdown as md
import toon_format
from pswlib import render_market as market

args = dict(x=[0, 1], y=[2, 3], title="観測", x_title="時間", y_title="量")
baseline = dw.figure_fence_spec(json.dumps({"kind": "series", "args": args}))
for explicit in (None, *dw.figure_spacing_options()):
    given = {**args, **({"spacing": explicit} if explicit else {})}
    source = md.code_block(toon_format.dumps({"series": given}), "toon")
    selected = explicit or "narrow"
    for theme in ("github-like", "terminal"):
        page = market.render_document(source, markdown=md, dragowing=dw, toon=toon_format,
                                      figure_spacing="narrow", theme=theme)
        assert f'data-figure-spacing="{selected}"' in page and "観測" in page
        assert ('data-figure-spacing-explicit="true"' in page) == bool(explicit)
    seen = []
    def render(spec, *, div_id):
        seen.append((spec, div_id))
        return "<p>chart</p>"
    market.render_document(source, markdown=md, dragowing=dw, toon=toon_format,
                           figure_spacing="narrow", figure_renderer=render)
    expected = dw.figure_fence_spec(json.dumps({"kind": "series", "args": given}), spacing="narrow")
    assert seen == [(expected, "market-figure-1")] and expected["data"] == baseline["data"]
    # The same host default appears in live editor fence composition, without a page host.
    live = market.fence_renderers(markdown=md, dragowing=dw, toon=toon_format,
                                  blocks=False, figure_spacing="narrow")
    result = md.markdown_to_html(source, fence_renderers=live)
    assert f'data-figure-spacing="{selected}"' in result
'''
        result = cli_args.run_cli("-c", code, ROOT, SOURCES, python_options=("-I", "-S"))
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_native_markdown_and_toon_tables_keep_their_content_and_roundtrip(self):
        code = r'''
import sys
from pathlib import Path
root, staged = map(Path, sys.argv[1:])
sys.path[:0] = [str(root), str(staged / "markdown"), str(staged / "toon-format/toon-python/src")]
import markdown as md
import toon_format
from pswlib import render_market as market

table = "| 記号 | 量 | 式 | 数値 | 差 | SI |\n|---|---|---|---|---|---|\n| p | 圧力 | `n * R_gas * T / p` | 101325 Pa | 24.4654 L/mol | 0.0489308 m³ |"
units = {"Pa", "L/mol", "m³"}.__contains__
raw = md.markdown_to_html(table, **market.prose_options(units))
wrapped = market.scroll_markdown_tables(raw)
assert raw.rstrip() in wrapped
assert md.html_to_markdown(wrapped) == md.html_to_markdown(raw)
toon = md.code_block(toon_format.dumps({"document-block": {"id": "table-note", "text": table}}), "toon")
for theme in ("github-like", "terminal"):
    page = market.render_document(table + "\n\n" + toon, markdown=md, toon=toon_format, theme=theme, units=units)
    body = page[page.index("<body"):]
    assert body.count(wrapped.rstrip()) == 2, body
    assert body.count('data-ui-scroll="table"') == 2
    assert 'data-document-block="table-note"' in body
    assert market.table_scroll_css() in page
    assert "main.ui-page table{width:100%;max-width:100%;table-layout:fixed}" in page
    assert "<script" not in body
# Portable HTML is drawn by Markdown itself; presentation is not added to that source.
assert 'data-ui-scroll' not in md.markdown_to_html(table, **market.prose_options(units))
assert "101325" in market.render_terminal(table, markdown=md, color=False, width=100, units=units)
'''
        result = cli_args.run_cli("-c", code, ROOT, SOURCES, python_options=("-I", "-S"))
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_word_table_keeps_native_code_separate_from_math_in_render_market(self):
        code = r'''
import sys
from pathlib import Path
root, staged = map(Path, sys.argv[1:])
sys.path[:0] = [str(root), str(staged / "markdown")]
import markdown as md
import pswlib
from ironlib import page_ooxml
from pswlib import render_market as market

tick = chr(96)
table = (
    "| 記号 | 量 |\n|---|---|\n| " + tick + "$x_T / x_B$" + tick + " | $x_T / x_B$ |\n"
    "| **強調** *斜体* ~~消し~~ | [参照](https://example.test/) |\n"
    "| 101325 Pa | 0.5 |"
)
blocks = md.markdown_to_blocks(table)
assert blocks[0]["rows"][1] == ["$x_T / x_B$", "$x_T / x_B$"]
assert blocks[0]["cell_runs"][1] == [[{"text": "$x_T / x_B$", "code": True}], None]
assert blocks[0]["cell_runs"][3] == [None, None]
data = page_ooxml.page_bytes("docx", blocks)
restored = page_ooxml.file_blocks("docx", data)["blocks"]
assert restored == blocks and page_ooxml.page_bytes("docx", restored) == data
source = md.blocks_to_markdown(restored)
for theme in ("github-like", "terminal"):
    before = market.render_document(table, markdown=md, theme=theme)
    after = market.render_document(source, markdown=md, theme=theme)
    body = after[after.index("<body"):]
    assert body == before[before.index("<body"):], body
    assert body.count("<code>$x_T / x_B$</code>") == 1 and body.count("<math") == 1
    assert "<strong>強調</strong>" in body and "<em>斜体</em>" in body and "<del>消し</del>" in body
    assert 'href="https://example.test/"' in body
# The sparse PSWB host carries the Word writer only. Other Office
# writers are independently exercised by Ironmate; their plain data is unchanged.
assert page_ooxml.page_blocks(blocks)[0]["rows"] == blocks[0]["rows"]
'''
        result = cli_args.run_cli("-c", code, ROOT, SOURCES, python_options=("-I", "-S"))
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_toon_caption_static_semantics_with_blueprobe(self):
        code = r'''
import sys
from pathlib import Path
root, staged = map(Path, sys.argv[1:])
sys.path[:0] = [str(root), str(staged / "markdown"), str(staged / "BlueProbe"),
                str(staged / "toon-format/toon-python/src")]
import markdown as md
import toon_format
from blueprobe import HtmlTree
from pswlib import render_market as market

specs = [
    {"text": "背景を選ばず読む"},
    {"runs": [{"text": "ここだけ", "tone": "yellow"}], "outline": "thick"},
    {"text": "やさしく見せる", "surface": "white"},
    {"text": "映画風", "surface": "band"},
    {"text": "映像を隠さない", "surface": "translucent"},
    {"runs": [{"text": "編集は "}, {"text": "5分", "tone": "yellow"}]},
    {"runs": [{"text": "月額 "}, {"text": "1,980円", "tone": "red"}]},
    {"runs": [{"text": "ここが\n"}, {"text": "重要", "size": "large"}]},
    {"runs": [{"text": "音量には "}, {"text": "注意", "tone": "blue"}]},
    {"text": "顔を避けた上部", "position": "top", "align": "start"},
    {"text": "章の始まり", "surface": "blue", "position": "center"},
    {"text": "枠線だけ", "surface": "outline"},
    {"text": "縦画面\n大きな文字", "ratio": "9:16"},
    {"text": "<script>悪意のある文字</script>", "image": "![背景](frame.png)"},
]
source = "\n\n".join(md.code_block(toon_format.dumps({"caption": spec}), "toon")
                      for spec in specs)
doc = market.render_document(source, markdown=md, toon=toon_format)
tree = HtmlTree(doc)
frames = tree.css("main figure.ui-caption")
assert len(frames) == len(specs), len(frames)
captions = tree.css("main figure.ui-caption > figcaption")
assert len(captions) == len(specs)
for i, spec in enumerate(specs):
    runs = spec.get("runs", [{"text": spec.get("text")}])
    assert captions[i].text().strip() == "".join(run["text"] for run in runs).strip()
    assert frames[i].attributes["data-ratio"] == spec.get("ratio", "16:9")
    assert frames[i].attributes["data-surface"] == spec.get("surface", "none")
    assert frames[i].attributes["data-position"] == spec.get("position", "bottom")
    assert frames[i].attributes["data-align"] == spec.get("align", "center")
image, = tree.css("main figure.ui-caption > img")
assert image.attributes["src"] == "frame.png" and image.attributes["alt"] == "背景"
assert not tree.css("script") and not tree.css("[onerror]")
assert len(tree.css("main .ui-caption span[data-tone=yellow]")) == 2
assert len(tree.css("main .ui-caption span[data-tone=red]")) == 1
assert len(tree.css("main .ui-caption span[data-tone=blue]")) == 1
assert len(tree.css("main .ui-caption span[data-size=large]")) == 1
# The same named input must remain available in the lightweight editor mode.
live = market.fence_renderers(markdown=md, toon=toon_format, blocks=False)
assert "pswb-blocks" not in live
assert live["toon"](toon_format.dumps({"caption": specs[0]})) == market.caption_html(specs[0])
for image in ("javascript:alert(1)", "![x](javascript:evil)", "data:text/html,bad"):
    try:
        market.caption_html({"text": "caption", "image": image}, markdown=md)
    except ValueError:
        pass
    else:
        raise AssertionError("unsafe image accepted")
'''
        compile(code, "<toon-caption-static>", "exec")
        result = cli_args.run_cli("-c", code, str(ROOT), str(Path(SOURCES).resolve()),
                                  python_options=("-I", "-S"), cwd=ROOT, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_canonical_heatmap_converter_and_editor_boundary(self):
        code = r'''
import json, sys
from pathlib import Path

root, staged = map(Path, sys.argv[1:])
sys.path[:0] = [str(root), str(staged / "DRAgoWing")]
import dragowing as dw
import pysaiyanweboo as ui
from pswlib import sources as sourceslib  # #710: split out of pysaiyanweboo.py
from pswlib import page as pagelib
assert Path(dw.__file__).resolve() == staged / "DRAgoWing/dragowing.py"
from pswlib import studio   # 🖌️ #717: the studio lives in pswlib/studio.py
assert Path(ui.__file__).resolve() == root / "pysaiyanweboo.py"
source = {"data": [{"type": "heatmap", "z": [[-2.123456789012345, None], [0, 2]],
                   "x": ["列A", "列B"], "y": ["行1", "行2"], "zmin": -4, "zmax": 8}]}
scene = dw.heatmap_scene(source)
assert studio.studio_validate(scene) == scene
assert "欠測" in studio.studio_render(scene)
layer = scene["layers"][0]
assert layer["z"] == source["data"][0]["z"]
assert (layer["xlabels"], layer["ylabels"], layer["low"], layer["high"]) == (
    ["列A", "列B"], ["行1", "行2"], -4, 8)
# DRAW owns invalid numeric inputs and source/layer detachment; see
# its tests/test_figures.py at the same pinned source revision.
defaults = dw.heatmap_scene({"z": [[None, None]], "x": None, "y": None})
assert studio.studio_validate(defaults) == defaults
assert defaults["layers"][0]["xlabels"] == [0, 1]
print(json.dumps(scene, ensure_ascii=False))
'''
        compile(code, "<heatmap-editor-boundary>", "exec")
        staged = Path(SOURCES).resolve()
        result = cli_args.run_cli("-c", code, str(ROOT), str(staged),
                                  python_options=("-I", "-S"), cwd=ROOT, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        scene = json.loads(result.stdout)
        converted = cli_args.run_cli(staged / "DRAgoWing/dragowing.py", "--heatmap", "-",
                                     stdin=json.dumps(scene["source"]), python_options=("-I", "-S"),
                                     cwd=ROOT, timeout=60)
        self.assertEqual(converted.returncode, 0, converted.stderr)
        self.assertEqual(json.loads(converted.stdout), scene)

    def test_observed_comparison_card(self):
        """Fixed display fixture; the renderer does not obtain CI timings or infer improvement."""
        code = r'''
import json, re, sys
import xml.etree.ElementTree as ET
from pathlib import Path
root, staged = map(Path, sys.argv[1:])
sys.path[:0] = [str(root), *(str(staged / name) for name in ("DRAgoWing", "markdown", "BlueProbe"))]
import dragowing as dw
import markdown as md
from blueprobe import HtmlTree
from pswlib import render_market as market

assert Path(dw.__file__).resolve() == staged / "DRAgoWing/dragowing.py"
chart = dw.figure_markdown("bar", labels=["#201 統合後", "#202 統合後"],
                           values=[416, 369], orientation="h", value_suffix=" 秒")
stats = md.code_block(json.dumps([{"type": "stats", "items": [
    ["観測時間差", "−47 秒"], ["観測短縮率", "11.3%"]]}], ensure_ascii=False), "pswb-blocks")
note = "固定表示例。ランナー負荷を統制した比較ではありません。"
for theme in ("github-like", "terminal"):
    doc = market.render_document(note, markdown=md, dragowing=dw, theme=theme,
        cards=[("Python 3.15・JUnit テスト工程", chart + "\n\n" + stats)])
    tree = HtmlTree(doc)
    image, = tree.css("main .ui-card figure.dragowing-figure svg")
    assert image.attributes["role"] == "img" and image.attributes["aria-label"]
    svg, = map(ET.fromstring, re.findall(r'<figure class="dragowing-figure">(<svg\b.*?</svg>)', doc, re.S))
    assert svg.tag == "svg" and svg.get("viewBox")
    labels = {"".join(node.itertext()) for node in svg.iter("text")}
    assert {"416 秒", "369 秒"} <= labels, labels
    assert [n.text() for n in tree.css("main .ui-stat-value")] == ["−47 秒", "11.3%"]
    assert note in tree.css_first("main").text()
    assert not tree.css("script")
'''
        compile(code, "<comparison-card>", "exec")
        result = cli_args.run_cli("-c", code, str(ROOT), str(Path(SOURCES).resolve()),
                                  python_options=("-I", "-S"), cwd=ROOT, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_generated_asset_observation(self):
        """Measure actual PSWB output in an isolated process, using pinned providers."""
        code = r'''
import gc, hashlib, json, sys, time
from pathlib import Path
from urllib.parse import clear_cache

root, staged = map(Path, sys.argv[1:])
sys.path[:0] = [str(root), *(str(staged / name) for name in
                             ("BlueProbe", "SakAnalytics", "xprobe", "DRAgoWing", "markdown"))]
import blueprobe as bp
import sakanalytics as sa
import xprobe
import dragowing as dw
import markdown as md
import pysaiyanweboo as ui
from pswlib import page as pagelib
from pswlib import render_market as market

for module, path in ((bp, staged / "BlueProbe/blueprobe.py"),
                     (sa, staged / "SakAnalytics/sakanalytics.py"),
                     (xprobe, staged / "xprobe/xprobe.py"),
                     (dw, staged / "DRAgoWing/dragowing.py"),
                     (md, staged / "markdown/markdown.py"),
                     (ui, root / "pysaiyanweboo.py"),
                     (market, root / "pswlib/render_market.py")):
    assert Path(module.__file__).resolve() == path

def digest(data):
    return hashlib.sha256(data).hexdigest()

def encoded(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode()

def generate(body, theme="modern"):
    return pagelib.render_document(title="Asset observation fixture", theme=theme, trusted_html=body,
                              stylesheets=("style.css",), scripts=("app.mjs",))

def small_observation(case):
    page, base, manifest = case
    combined = bp.observe_resources(page, base + "index.html", declared_urls=manifest, max_records=1)
    result, references = combined["assets"], combined["references"]
    assert result["source_sha256"] == references["source_sha256"] == digest(page.encode("utf-8"))
    assert result["references"] == 3 and result["omitted_records"] == 2 and not result["complete"]
    assert references["references"] == 2 and references["omitted_records"] == 1 and not references["complete"]
    assert references["records"][0]["target"] == "asset-heading"
    return [result["counts"], result["unreferenced_declared_count"], references["counts"]]

cases = []
base, moved = "https://example.test/original/", "https://example.test/relocated/"
names = ("style.css", "image.png", "app.mjs")
for theme in ("modern", "github-like"):
    page = generate('<main><h1 id="asset-heading">Asset observation</h1>'
                    '<button aria-describedby="asset-heading">Resolved</button>'
                    '<button aria-controls="missing-panel">Missing target</button>'
                    '<img src="image.png#fragment"></main>', theme)
    inventory = [base + name for name in names]
    for name, target, manifest, expected in (
        ("declared", base, inventory, [{"declared": 3}, 0]),
        ("stale-relocation", moved, inventory, [{"not_declared": 3}, 3]),
        ("coordinated-relocation", moved, [moved + n for n in names], [{"declared": 3}, 0]),
        ("absent", base, None, [{"unverified_inventory": 3}, None]),
        ("empty", base, [], [{"not_declared": 3}, 0]),
    ):
        cases.append({"name": theme + "-" + name, "value": (page, target, manifest),
                      "expected": [*expected, {"resolved": 1, "missing": 1}]})
receipt = xprobe.run_cases(small_observation, cases)
assert len(receipt["results"]) == len(cases) and receipt["passed"], receipt

def measure(call, *, input_bytes, max_peak_bytes):
    # Keep three cold, untraced timing samples; cache reset is outside the
    # measured call. xprobe owns the separate peak allocation measurement.
    samples = []
    expected = None
    for _ in range(3):
        gc.collect()
        clear_cache()
        start = time.perf_counter_ns()
        value = call()
        samples.append(time.perf_counter_ns() - start)
        fingerprint = digest(encoded(value))
        if expected is None:
            expected = fingerprint
        assert fingerprint == expected, "timed result differs between cold calls"
        del value
    gc.collect()
    clear_cache()
    value = None

    def check(result):
        nonlocal value
        value = result
        return digest(encoded(result)) == expected

    try:
        receipt = xprobe.resource_probe(
            call, check=check, input_bytes=input_bytes,
            max_peak_bytes=max_peak_bytes,
        )
    finally:
        clear_cache()
    assert receipt["passed"], receipt
    return value, {"elapsed_ns_samples": samples, "elapsed_ns": sa.describe(samples),
                   "peak_bytes": receipt["tracemalloc_peak_bytes"],
                   "resource_probe": receipt}

body = "<main>" + "".join(f'<img src="{index:04d}.png">' for index in range(5000)) + "</main>"
page, rendering = measure(lambda: generate(body), input_bytes=len(body.encode("utf-8")),
                          max_peak_bytes=24 * 1024 * 1024 - 1)
html_bytes = len(page.encode("utf-8"))
assert 100_000 < html_bytes < 2 * 1024 * 1024
contract = {"html_sha256": digest(page.encode("utf-8")), "html_bytes": html_bytes,
            "mutation_cases": len(cases), "scenarios": {}}
measurements = {"pswb_render": rendering, "blueprobe": {}}
for label, prefix in (("short", "https://example.test/deep/"),
                      ("long", "https://example.test/" + "p" * 7900 + "/")):
    manifest = [prefix + name for name in ("style.css", "4999.png", "app.mjs", "unused.png")]
    page_url = prefix + "index.html"
    result, measurement = measure(
        lambda: bp.assets.observe(page, page_url, declared_urls=manifest, max_records=5000),
        input_bytes=html_bytes + len(page_url.encode("utf-8"))
        + sum(len(url.encode("utf-8")) for url in manifest),
        max_peak_bytes=24 * 1024 * 1024 - 1,
    )
    assert result["counts"] == {"declared": 3, "not_declared": 4999}, result["counts"]
    assert result["references"] == 5002 and result["declared_count"] == 4
    assert result["unreferenced_declared_count"] == 1 and result["inventory_supplied"]
    assert result["status"] == "truncated" and not result["complete"]
    records = result["records"]
    record_bytes = len(encoded(records))
    assert result["omitted_records"] == 5002 - len(records)
    assert result["source_sha256"] == contract["html_sha256"]
    assert records[0]["url"] == prefix + "style.css"
    assert all(row["raw"] not in ("4999.png", "app.mjs") for row in records)
    assert 0 < record_bytes <= 4 * 1024 * 1024
    if label == "short":
        assert len(records) == 5000
    else:
        assert 1 < len(records) < 5000
    contract["scenarios"][label] = {
        "report_sha256": digest(encoded(result)), "counts": result["counts"],
        "references": result["references"], "declared_count": result["declared_count"],
        "unreferenced_declared_count": result["unreferenced_declared_count"],
        "complete": result["complete"], "omitted_records": result["omitted_records"],
        "retained_records": len(records), "record_bytes": record_bytes,
        "declared_proportion": sa.observed_proportion(3, 5002, 5002),
    }
    measurement["peak_bytes_per_html_byte"] = sa.observed_density(measurement["peak_bytes"], html_bytes)
    measurements["blueprobe"][label] = measurement
    del result, records

# Use the existing chart and Markdown providers to present measured values only.
labels = ["short base", "long base"]
rows = measurements["blueprobe"]
source = "\n\n".join((
    "# PSWB asset observation: measured synthetic input",
    "Three untraced timing samples per case; separate tracemalloc run. "
    "Python allocations only, not browser load or process RSS.",
    dw.figure_markdown("bar", labels=labels,
                       values=[round(rows[k]["peak_bytes"] / (1024 * 1024), 3) for k in ("short", "long")],
                       orientation="h", value_suffix=" MiB"),
    dw.figure_markdown("bar", labels=labels,
                       values=[round(rows[k]["elapsed_ns"]["median"] / 1_000_000, 3) for k in ("short", "long")],
                       orientation="h", value_suffix=" ms"),
))
chart = market.render_document(source, markdown=md, dragowing=dw)
assert len(bp.HtmlTree(chart).css("figure.dragowing-figure svg[role=img][aria-label]")) == 2
print(json.dumps({"schema": "pswb-asset-observation/1",
                  "python": ".".join(map(str, sys.version_info[:2])),
                  "provider_sha256": {m.__name__: digest(Path(m.__file__).read_bytes())
                                      for m in (bp, sa, xprobe, dw, md, ui, market)},
                  "contract": contract, "measurements": measurements,
                  "chart": chart}, ensure_ascii=True))
'''
        compile(code, "<render-market-assets>", "exec")
        result = cli_args.run_cli(
            "-c", code, str(ROOT), str(Path(SOURCES).resolve()),
            python_options=("-I", "-S"), cwd=ROOT, timeout=120,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        evidence = json.loads(result.stdout)
        version = ".".join(map(str, sys.version_info[:2]))
        self.assertEqual(evidence["schema"], "pswb-asset-observation/1")
        self.assertEqual(evidence["python"], version)
        chart = evidence.pop("chart")
        destination = os.environ.get("RENDER_MARKET_EVIDENCE_DIR")
        if destination:
            directory = Path(destination)
            directory.mkdir(parents=True, exist_ok=True)
            (directory / f"assets-python-{version}.json").write_text(
                json.dumps(evidence, ensure_ascii=True, sort_keys=True, indent=2) + "\n",
                encoding="utf-8",
            )
            (directory / f"assets-python-{version}.html").write_text(chart, encoding="utf-8")

    def test_taxonomy_topology_comparison(self):
        """Produce real topology summaries and render the same original edges."""
        code = r'''
import hashlib, json, os, re, sys
import xml.etree.ElementTree as ET
from pathlib import Path

root, staged = map(Path, sys.argv[1:])
sys.path[:0] = [str(root), *(str(staged / name) for name in
                            ("TopOntoLogy", "DRAgoWing", "markdown", "BlueProbe"))]
import topontology as topology   # 📦 reads ONTO and OnTautoLogy from its own pinned copies (TopOntoLogy/vendor)
graph_algorithms, ontautology_graphs = (sys.modules[name] for name in ("ontolib.graph_algorithms", "tautolib.ontautology_graphs"))
import dragowing as dw
import markdown as md
import blueprobe
from pswlib import render_market as market
from pswlib import sources as sourceslib  # #710: split out of pysaiyanweboo.py

providers = {
    topology: staged / "TopOntoLogy/topontology.py",
    graph_algorithms: staged / "TopOntoLogy/vendor/ontolib/graph_algorithms.py",
    ontautology_graphs: staged / "TopOntoLogy/vendor/tautolib/ontautology_graphs.py",
    dw: staged / "DRAgoWing/dragowing.py",
    md: staged / "markdown/markdown.py",
    blueprobe: staged / "BlueProbe/blueprobe.py",
    market: root / "pswlib/render_market.py",
}
for module, path in providers.items():
    assert Path(module.__file__).resolve() == path
table_path = staged / "TaxOntOy/otl-relations.json"
table = json.loads(table_path.read_text(encoding="utf-8"))
assert table["concepts"]["narrower"] == "hierarchy"
assert table["direction"]["narrower"] == "forward"

# Synthetic topology, not CI timing or a claim about real repository structure.
fixtures = (
    ("正常な多重階層", ["A", "B", "C", "D"],
     [("A", "B"), ("A", "C"), ("B", "D"), ("C", "D")],
     {"A": [0, 1], "B": [-1, 0], "C": [1, 0], "D": [0, -1]}, False),
    ("矛盾する階層", ["A", "B", "D"],
     [("A", "B"), ("B", "D"), ("D", "A")],
     {"A": [0, 1], "B": [-1, 0], "D": [0, -1]}, True),
)
cards, contract, raw_figures = [], [], []
margin = {"l": 128, "r": 48, "t": 96, "b": 80}
for heading, nodes, edges, positions, expect_cycle in fixtures:
    graph = {"nodes": [{"id": node} for node in nodes],
             "edges": [{"source": a, "kind": "narrower", "target": b} for a, b in edges]}
    row = topology.summarize(graph, table["concepts"],
                             directions=table["direction"])["classes"]["hierarchy"]
    cyclic = row["order_cycle"] is not None
    assert cyclic == expect_cycle
    assert row["incident_nodes"] == len(nodes) and row["edges"] == len(edges)
    assert row["weakly_connected_components"] == {"count": 1, "sizes": [len(nodes)]}
    assert row["independent_cycles"] == row["cycle_basis"]["independent_cycles"] == 1
    assert row["depth"] == (None if cyclic else 2)
    assert row["multiple_sources"] == ([] if cyclic else ["D"])
    if cyclic:
        assert row["order_cycle"][0] == row["order_cycle"][-1]
        assert set(zip(row["order_cycle"], row["order_cycle"][1:])) == set(edges)
    color = "#c64b4b" if cyclic else "#579b78"
    status = "有向循環あり" if cyclic else "有向循環なし"
    args = dict(nodes=nodes, edges=edges, positions=positions, directed=True,
                node_colors=[color]*len(nodes), edge_colors=[color]*len(edges), margin=margin)
    # DRAgoWing supplies the figure spec and its canonical Markdown transport.
    spec = dw.graph_figure(**args)
    line, markers = spec["data"]
    assert line["meta"]["edges"] == [list(edge) for edge in edges]
    assert line["meta"]["edge_indices"] == list(range(len(edges)))
    assert line["x"].count(None) == 2*len(edges)  # path and arrow per edge
    assert markers["ids"] == nodes
    assert markers["marker"]["color"] == [color]*len(nodes)
    source = "\n\n".join((dw.figure_markdown("graph", **args), "**" + status + "**",
        f"E={row['edges']} / V={row['incident_nodes']} / "
        f"C={row['weakly_connected_components']['count']} / β₁={row['independent_cycles']}"))
    cards.append((heading, source))
    raw_figures.append(ET.fromstring(dw.figure_svg(spec)))
    contract.append({"graph": graph, "hierarchy": row, "status": status, "color": color,
                     "margin": spec["layout"]["margin"]})

import pswlib   # 🏷 a source checkout finds the held ironlib (vendor/ironlib) through pswlib
from ironlib import mathml as m
footer = "\n\n".join((
    "## 独立閉路数",
    md.code_block(m.math(m.msub("β", 1), m.mo("="), "E", m.mo("−"), "V", m.mo("+"), "C"), "mathml"),
    "模式入力を実際の分析APIで評価。独立閉路数が同じでも有向循環の有無は異なる。",
))
pages = {}
ns = "{http://www.w3.org/2000/svg}"
for theme in ("modern", "github-like"):
    page = market.render_document(footer, markdown=md, dragowing=dw, cards=cards,
                                  theme=theme, title="階層と閉路の比較")
    tree = blueprobe.HtmlTree(page)
    assert len(tree.css("main .ui-grid")) == 1
    articles = tree.css("main .ui-grid article.ui-card")
    images = tree.css("main .ui-grid article.ui-card figure.dragowing-figure svg")
    svgs = list(map(ET.fromstring, re.findall(r'<figure class="dragowing-figure">(<svg\b.*?</svg>)', page, re.S)))
    assert len(articles) == len(images) == len(svgs) == 2
    for article, image, svg, raw, record in zip(articles, images, svgs, raw_figures, contract):
        assert record["status"] in article.text()
        assert svg.tag == "svg" and image.attributes["role"] == "img" and image.attributes["aria-label"]
        texts = {"".join(node.itertext()) for node in svg.iter("text")}
        assert {node["id"] for node in record["graph"]["nodes"]} == texts
        # DRAgoWing now uses an ID-free polygon clip in the inline theme-aware SVG.
        # Compare its exact corners and shape geometry to the canonical static drawing.
        rect = raw.find(ns + "clipPath/" + ns + "rect")
        assert rect is not None and record["margin"] == margin
        assert {key: float(rect.get(key)) for key in ("x", "y", "width", "height")} == {
            "x": margin["l"], "y": margin["t"],
            "width": float(svg.get("width")) - margin["l"] - margin["r"],
            "height": float(svg.get("height")) - margin["t"] - margin["b"],
        }
        l,t,w,h = (float(rect.get(key)) for key in ("x","y","width","height"))
        corners = ",".join(f"{x:g}px {y:g}px" for x,y in ((l,t),(l+w,t),(l+w,t+h),(l,t+h)))
        clipped = [node for node in svg.iter() if "clip-path:" in node.get("style","")]
        assert clipped and all("clip-path:polygon("+corners+") view-box" in node.get("style") and
                               not list(node.iter("text")) and not list(node.iter("circle")) for node in clipped)
        paths = [path for node in clipped for path in node.iter("path")]
        assert len(paths) == 2*record["hierarchy"]["edges"]
        assert [p.get("d") for p in paths] == [p.get("d") for p in raw.iter(ns+"path")]
        assert [(n.get("cx"),n.get("cy"),n.get("r")) for n in svg.iter("circle")] == [
            (n.get("cx"),n.get("cy"),n.get("r")) for n in raw.iter(ns+"circle")]
        color = record["color"]
        assert sum(n.get("fill") == color for n in svg.iter("circle")) == record["hierarchy"]["incident_nodes"]
        assert all(n.get("stroke") == color or color in n.get("style","") for n in paths)
        assert all(n.get("fill") == "currentColor" for n in svg.iter("text"))
        assert not list(svg.iter("clipPath")) and not any(n.get("id") for n in svg.iter())
    assert len(tree.css("main math msub")) == 1
    assert [n.text() for n in tree.css("main math mi")] == ["β", "E", "V", "C"]
    assert [n.text() for n in tree.css("main math mo")] == ["=", "−", "+"]
    assert not tree.css("script")
    pages[theme] = page
print(json.dumps({
    "schema": "pswb-taxonomy-topology/1",
    "python": ".".join(map(str, sys.version_info[:2])),
    "provider_sha256": {module.__name__: hashlib.sha256(path.read_bytes()).hexdigest()
                        for module, path in providers.items()} |
                       {"TaxOntOy": hashlib.sha256(table_path.read_bytes()).hexdigest()},
    "contract": contract, "pages": pages,
}, ensure_ascii=True))
'''
        compile(code, "<render-market-topology>", "exec")
        result = cli_args.run_cli(
            "-c", code, str(ROOT), str(Path(SOURCES).resolve()),
            python_options=("-I", "-S"), cwd=ROOT, timeout=120,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        evidence = json.loads(result.stdout)
        version = ".".join(map(str, sys.version_info[:2]))
        self.assertEqual(evidence["schema"], "pswb-taxonomy-topology/1")
        self.assertEqual(evidence["python"], version)
        pages = evidence.pop("pages")
        destination = os.environ.get("RENDER_MARKET_EVIDENCE_DIR")
        if destination:
            directory = Path(destination)
            directory.mkdir(parents=True, exist_ok=True)
            (directory / f"topology-python-{version}.json").write_text(
                json.dumps(evidence, ensure_ascii=True, sort_keys=True, indent=2) + "\n",
                encoding="utf-8",
            )
            for theme, page in pages.items():
                (directory / f"topology-python-{version}-{theme}.html").write_text(page, encoding="utf-8")

    def test_existing_renderers_and_verified_temporary_cache(self):
        code = '''
import hashlib, json, os, re, sys, tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

root, staged = map(Path, sys.argv[1:])
sys.path[:0] = [str(root), *(str(staged / name) for name in
                             ("ascii_artist", "markdown", "DRAgoWing", "QueRyu", "BlueProbe", "xprobe", "yourself",
                              "PythDRagoras", "CaChereCyCle"))]
import ascii_artist as aa
import dragowing as dw
import markdown as md
import pysaiyanweboo as ui
from pswlib import page as pagelib
from pswlib import render_market as market
from pswlib import sources as sourceslib  # #710: split out of pysaiyanweboo.py
from pswlib import study_media as studylib  # 📖 #710: media timeline tracks live in pswlib/study_media.py
from functools import partial
import queryu
import queryulib
from queryulib import diagram_records, task_queue
from blueprobe import HtmlTree
import blueprobe
import xprobe
import yourself
import pythdragoras
from pythlib import matrix_factors
import cacherecycle
assert Path(ui.__file__).resolve() == root / "pysaiyanweboo.py"
assert Path(market.__file__).resolve() == root / "pswlib" / "render_market.py"
for module, name, filename in ((aa, "ascii_artist", "ascii_artist.py"),
                               (dw, "DRAgoWing", "dragowing.py"),
                               (md, "markdown", "markdown.py"),
                               (queryu, "QueRyu", "queryu.py"),
                               (queryulib, "QueRyu", "queryulib/__init__.py"),
                               (diagram_records, "QueRyu", "queryulib/diagram_records.py"),
                               (task_queue, "QueRyu", "queryulib/task_queue.py"),
                               (blueprobe, "BlueProbe", "blueprobe.py"),
                               (xprobe, "xprobe", "xprobe.py"),
                               (yourself, "yourself", "yourself.py"),
                               (pythdragoras, "PythDRagoras", "pythdragoras.py"),
                               (matrix_factors, "PythDRagoras", "pythlib/matrix_factors.py"),
                               (cacherecycle, "CaChereCyCle", "cacherecycle.py")):
    assert Path(module.__file__).resolve() == staged / name / filename

# Observe the actual Python interpreter, job image and collection timestamp
# now, in the same process that validates the Markdown/HTML. Old CI logs do
# not provide a valid current runtime fingerprint.
runner = yourself.runner_fingerprint()
observed_version = ".".join(map(str, sys.version_info[:2]))
expected_version = os.environ.get("RENDER_MARKET_EXPECTED_PYTHON")
if expected_version is not None:
    assert expected_version == observed_version, (expected_version, observed_version)
assert runner["python"]["version"].startswith(observed_version + "."), runner["python"]
image = runner["github_actions_env"]
from datetime import datetime, timezone
observed_at_utc = datetime.fromisoformat(runner["observed_at_utc"])
assert observed_at_utc.utcoffset().total_seconds() == 0
# The runner's actual GitHub run/attempt, not a cached or manually copied
# observation, must match the job that is executing this exact test.
ci_keys = ("GITHUB_REPOSITORY", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT",
           "GITHUB_JOB", "GITHUB_SHA")
for key in ci_keys:
    record = image[key]
    actual = os.environ.get(key)
    if expected_version is not None:
        assert actual and record == {"ok": True, "value": actual}, (key, record)
    elif actual is not None:
        assert record == {"ok": True, "value": actual}, (key, record)
# The orchestrator observed the shared checkout once before both Python lanes.
# This is a parent observation, not a second Git probe in this subprocess.
checkout = json.loads(os.environ.get("RENDER_MARKET_CHECKOUT", "null"))
if expected_version is not None:
    assert checkout and checkout["schema"] == "gh-identity-checkout-tree/1"
    assert checkout["commit_sha"] == image["GITHUB_SHA"]["value"]
    assert checkout["repository"].casefold() == image["GITHUB_REPOSITORY"]["value"].casefold()
runtime_evidence = {
    "schema": "render-market-runtime/1",
    "checkout": checkout,
    "repository": image["GITHUB_REPOSITORY"].get("value"),
    "event_sha": image["GITHUB_SHA"].get("value"), # GitHub event SHA is not checkout HEAD
    "run_id": image["GITHUB_RUN_ID"].get("value"),
    "run_attempt": image["GITHUB_RUN_ATTEMPT"].get("value"),
    "github_job": image["GITHUB_JOB"].get("value"),
    "observed_at_utc": runner["observed_at_utc"],
    "python": runner["python"],
    "runner_image": {
        key: (image[key]["value"] if image[key].get("ok") else None)
        for key in ("RUNNER_OS", "RUNNER_ARCH", "ImageOS", "ImageVersion")
    },
}
if os.environ.get("RENDER_MARKET_EVIDENCE_DIR"):
    evidence_dir = Path(os.environ["RENDER_MARKET_EVIDENCE_DIR"])
    evidence_dir.mkdir(parents=True, exist_ok=True)
    destination = evidence_dir / f"python-{observed_version}.json"
    destination.write_text(json.dumps(runtime_evidence, ensure_ascii=False,
                                      sort_keys=True, indent=2) + "\\n",
                           encoding="utf-8")

# Assemble only in the isolated integration test invoked by CI.
# The public library contains neither report fixtures nor a CLI.
def matrix_panel():
    """Caller-side composition of exact and approximate arrays, not a new renderer."""
    from pythlib.matrix_factors import (identity_matrix, matrix_approximation,
                                        matrix_approximation_view)
    identity = identity_matrix(3)
    source = [[1, 2, 3], [2, 4, 6], [3, 6, 9.05]]
    trial = matrix_approximation(source, rank=1, max_abs_error=0.1)
    view = matrix_approximation_view(source, trial)
    if not view["accepted"]:
        raise ValueError("fixture approximation exceeds its declared budget")
    approx = view["approximation"]
    return aa.make_figure("panel", title="標準基底と近似行列", columns=2,
        figures=[
            aa.make_figure("grid", title="単位行列", matrix=identity,
                colors=dw.matrix_colors(identity, color_range=[0, 1]), show_values=True),
            aa.make_figure("grid", title="低ランク近似", matrix=approx,
                colors=dw.matrix_colors(approx, color_range=[0, 10])),
        ], formula="A ≈ UᵣΣᵣVᵣᵀ",
        caption=f"架空データ。rank={view['rank']} · 最大絶対誤差 {view['max_abs_error']:.6g}。原本は別に保持。")


def sample_record_figures():
    """Exercise real QueRyu APIs with local fixture inputs, never a live service."""
    from tempfile import TemporaryDirectory
    from queryu import acquire_required
    from queryulib.diagram_records import acquisition_diagram_data, queue_history_diagram_data
    from queryulib.task_queue import TaskQueue

    def fetch(key):
        if key == "available":
            return {"state": "observed", "value": "record-hidden-value",
                    "source": "record-hidden-source"}
        if key == "unavailable":
            return {"state": "unavailable", "reason": "fixture unavailable",
                    "source": "record-hidden-source"}
        raise AssertionError("unexpected fetch: " + key)

    report = acquire_required(
        lambda _: ["prior", "available", "unavailable", "untried"], fetch,
        observations={"prior": {"state": "observed", "value": "record-hidden-value",
                                "source": "record-hidden-source"}},
        max_requests=2,
    )
    acquisition = aa.make_figure("diagram", **acquisition_diagram_data(report))
    with TemporaryDirectory() as directory:
        queue = TaskQueue(Path(directory) / "queue.db", clock=lambda: 1)
        queue.enqueue("sample-task", {"payload": "record-hidden-payload"})
        claim = queue.claim("record-hidden-worker")[0]
        queue.finish("sample-task", claim["token"], state="failed",
                     result={"detail": "record-hidden-result"})
        before = aa.make_figure("diagram", **queue_history_diagram_data(
            queue.status("sample-task"), queue.history("sample-task")))
        queue.retry("sample-task", expected_attempt=1)
        claim = queue.claim("record-hidden-worker")[0]
        queue.finish("sample-task", claim["token"], state="succeeded",
                     result={"detail": "record-hidden-result"})
        after = aa.make_figure("diagram", **queue_history_diagram_data(
            queue.status("sample-task"), queue.history("sample-task")))
    return acquisition, before, after


def report_samples_markdown():
    """Three report patterns composed from existing owners; statuses are fixtures."""
    checklist = aa.make_figure("checklist", title="部品ごとの状態一覧",
        caption="表示確認用の固定例です。現在の実装・CI状態を示しません。",
        sections=[{"heading": "機能拡張の担当", "items": [
            {"label": name, "state": state, "note": note} for name, state, note in (
                ("xprobe", "done", "配置・依存関係の変異と異常検出"),
                ("cli_args", "done", "実行環境・引数・入出力の制御"),
                ("NagoyAction", "done", "宣言型CI・横断検査"),
                ("Err-o-RoadRunner", "todo", "密結合による失敗の分類"),
                ("gh_identity", "todo", "検査対象・提供元のSHA管理"),
                ("CaChereCyCle", "todo", "キャッシュ有無による動作差の検査"),
                ("BrowserTestKit", "todo", "配信先・相対URL・Worker配置の変異検査"),
                ("BlueProbe", "todo", "HTML・DOM・資産参照の結合検査"),
            )
        ]}])
    changes = [{"type": "card", "title": name, "blocks": [
        {"type": "revision", "id": "report-change-" + str(index),
         "old": "− scripts/" + name, "new": "+ talklib/" + name,
         "old_label": "削除", "new_label": "追加"},
    ]} for index, name in enumerate(("bracket_chunk.py", "bracket_roles.py"), 1)]
    changes.append({"type": "text", "text": "移設を説明する作図例です。元と先の文字列をそのまま表示します。"})
    comparison = aa.make_figure("diagram", title="呼び出し口の整理（概念図）",
        layout="cards", appearance="tinted", connections="lines",
        nodes=[
            {"id": "report-before", "label": "従来の入口",
             "rows": [["report-callable", "report-removed"]]},
            {"id": "report-callable", "label": "汎用 callable"},
            {"id": "report-removed", "label": "generate_light 互換", "note": "削除",
             "icon": "−", "tone": "danger"},
            {"id": "report-after", "label": "統合後",
             "rows": [["report-entry"], ["report-render"]]},
            {"id": "report-entry", "label": "汎用 callable のみ", "tone": "success"},
            {"id": "report-render", "label": "ASCII描画・出力整形"},
        ], rows=[["report-before"], ["report-after"]],
        edges=[{"source": "report-entry", "target": "report-render"}],
        caption="変更前後の構成例。矢印は明示した接続だけを表します。")
    return "\\n\\n".join((
        "## 状態一覧・差分・変更前後の作図例",
        aa.figure_markdown(checklist),
        md.code_block(json.dumps(changes, ensure_ascii=False), "pswb-blocks"),
        aa.figure_markdown(comparison),
    )) + "\\n"


def sample_markdown(*, interactive=False):
    """Illustrative data plus real offline producer records from fixture inputs."""
    acquisition, _, queue_history = sample_record_figures()
    summary = [{"type": "card", "title": "処理状況", "blocks": [
        {"type": "stats", "items": [["全体", 24], ["成功", 21], ["残り", 3]]},
        {"type": "progress", "id": "sample-complete", "label": "完了",
         "value": 21, "maximum": 24},
    ]}]
    disclosure = [{"type": "accordion", "items": [{"text": "判断の根拠", "blocks": [
        {"type": "text", "text": "すべて架空データです。21 / 24 = 87.5% は計算例です。"},
        {"type": "tabs", "id": "sample-tabs", "tabs": [
            {"label": "結果", "blocks": [{"type": "text", "text": "改善後 3.2 秒"}]},
            {"label": "条件", "blocks": [{"type": "table", "headers": ["条件", "値"],
                                           "rows": [["データ", "架空"]]}]},
        ]},
    ]}]}]
    flow = {"title": "RenderMarketの責務分担（概念図）", "connector": "both", "align": "start",
            "sources": [{"title": "Markdown", "note": "文章・表・描画の委譲"},
                        {"title": "ascii_artist", "note": "構造図"},
                        {"title": "DRAgoWing", "note": "数値・グラフ"}],
            "steps": [{"title": "PySaiyanWeBoo", "note": "既存の画面部品・CSS・JS"},
                      {"title": "BlueProbe / xprobe", "note": "構造観測・回帰検証"}]}
    # Illustrative directed relations, not a workflow runtime or execution log.
    workflow = {
        "title": "エージェントの処理と補助機能（概念図）",
        "layout": "cards", "connections": "lines", "appearance": "tinted",
        "caption": "架空の構成図。実行経路・補助機能の関係を明示する。実行成功や権限を示さない。",
        "nodes": [
            {"id": "form", "label": "申請フォーム", "note": "入力"},
            {"id": "agent", "label": "AI Agent", "note": "処理と参照の起点", "tone": "info"},
            {"id": "decision", "label": "管理者か？", "tone": "accent"},
            {"id": "invite", "label": "チャンネルに招待", "tone": "success"},
            {"id": "update", "label": "プロフィール更新", "tone": "neutral"},
            {"id": "model", "label": "言語モデル"},
            {"id": "memory", "label": "記憶ストア"},
            {"id": "directory", "label": "ユーザー情報"},
            {"id": "ticket", "label": "作業チケット"},
        ],
        "rows": [["form"], ["agent"], ["decision"], ["invite", "update"],
                 ["model", "memory", "directory", "ticket"]],
        "edges": [
            {"source": "form", "target": "agent"},
            {"source": "agent", "target": "decision"},
            {"source": "decision", "target": "invite", "label": "true"},
            {"source": "decision", "target": "update", "label": "false"},
            {"source": "agent", "target": "model", "label": "モデル参照", "style": "dashed"},
            {"source": "agent", "target": "memory", "label": "記憶参照", "style": "dashed"},
            {"source": "agent", "target": "directory", "label": "情報取得", "style": "dashed"},
            {"source": "agent", "target": "ticket", "label": "ツール呼出", "style": "dashed"},
        ],
    }
    axis = {"schema": "ascii-artist-axis/1", "title": "数直線の例", "min": 0, "max": 10,
            "rows": [{"label": "範囲", "segments": [{"from": 2, "to": 8,
                       "closed_start": False, "closed_end": True}],
                      "markers": [{"value": 5, "label": "候補", "symbol": "diamond"}]}]}
    # Only role associations, not a measured repository dependency graph.
    roles = {
        "親リポジトリ": ("共通CI", "依存・証跡管理"),
        "CCCC": ("可逆変換", "完全性検証"),
        "QueRyu": ("取得", "一時保管"),
        "ascii_artist": ("構造図", "配置・整列"),
        "Markdown": ("研究レポート", "Web・文書"),
    }
    spine = list(roles)
    nodes = spine + [role for branches in roles.values() for role in branches]
    edges = [(owner, role) for owner, branches in roles.items() for role in branches]
    grid = aa.make_figure("grid", title="共通の数値行列",
        matrix=[[0, 1, 0], [1, 2, 1], [0, 1, 0]],
        items=[{"value": 0, "char": " ", "color": "#eeeeee"},
               {"value": 1, "char": ".", "color": "#27865e"},
               {"value": 2, "char": "#", "color": "#318ca8"}])
    rows = grid["data"]["matrix"]
    ui_fence = lambda blocks: md.code_block(json.dumps(blocks, ensure_ascii=False), "pswb-blocks")
    parts = [
        "# 横断表示の作例",
        "架空データによる作例です。取得・キュー図のみ実APIを使ったローカル試験記録であり、実サービスの観測ではありません。",
        ui_fence(summary),
        "## 音楽・映像の共通タイムライン（架空データ）",
        ui_fence([{"type": "media-timeline", "duration_us": 1_000_000,
                   "position_us": 500_000,
                   "tracks": [studylib.media_audio_track([{"note": name, "start_us": start, "duration_us": 250000} for name, start in zip(("A4", "C5", "D5", "E5"), (0, 250000, 500000, 750000), strict=True)]),
                              studylib.media_frame_track([200, 300, 500])]}]),
        "## 処理時間の比較",
        dw.figure_markdown("bar", labels=["改善前", "改善後"], values=[12.8, 3.2],
                           orientation="h", value_suffix=" 秒"),
        "## 共通機能の利用先数（架空データ）",
        dw.figure_markdown("bar", labels=["親リポジトリ", "cli_args", "gh_identity",
                                          "xprobe", "ascii_artist", "Markdown"],
                           values=[12, 9, 6, 4, 3, 2], orientation="h",
                           value_suffix=" 件"),
        "## 構成図", aa.figure_markdown(aa.make_figure("flow", **flow)),
        "## 処理経路と補助機能", aa.figure_markdown(aa.make_figure("diagram", **workflow)),
        "## 条件付き取得（ローカル試験記録）", aa.figure_markdown(acquisition),
        "## SQLiteキュー（ローカル試験記録）", aa.figure_markdown(queue_history),
        "## 数直線", aa.figure_markdown(aa.make_figure("axis", **axis)),
        "## 枢軸と分岐",
        "概念図であり、実際の依存関係を断定する図ではありません。",
        dw.figure_markdown("graph", nodes=nodes, edges=edges, spine=spine,
                           labels="spine" if interactive else "all", dims=3 if interactive else 2),
        "## 折れ線と欠損値",
        dw.figure_markdown("series", x=[0, 1, 2, 3], y=[0, 1, None, 2]),
        "## 同じ配列から文字・セル・数値図", aa.figure_markdown(grid),
        "## 基底と近似", aa.figure_markdown(matrix_panel()),
        "## ヒートマップ",
        dw.figure_markdown("matrix", x=[0, 1, 2], y=[0, 1, 2], z=rows),
        *(["## 高さの3D投影", dw.figure_markdown("grid-height", matrix=rows, connect=True)]
          if interactive else []),
        "## 通常のMarkdown", "| 項目 | 値 |\\n| --- | ---: |\\n| 成功 | 21 |",
        "計算例: **21 / 24 = 0.875**。",
        ui_fence(disclosure),
        report_samples_markdown(),
    ]
    return "\\n\\n".join(part.rstrip("\\n") for part in parts) + "\\n"

source = sample_markdown()
render = partial(market.render_document, markdown=md, ascii_artist=aa, dragowing=dw)
# The market is only a callback provider: ordinary Markdown and unregistered
# fences use the canonical Markdown implementation unchanged.
plain = "# Heading\\n\\n**text**\\n\\n" + md.code_block("not a figure", "ascii-figure")
assert md.markdown_to_html(plain, fence_renderers=market.fence_renderers()) == md.markdown_to_html(plain)
assert set(market.fence_renderers(ascii_artist=aa, dragowing=dw)) == {"pswb-blocks", "mathml", "ascii-figure", "dragowing-figure"}
expected = render(source)
def observe_static(page):
    """Consumer expectations, observations by the canonical BlueProbe tree."""
    tree = HtmlTree(page)
    assert tree.css_first("main.ui-page") is not None
    progress = tree.css("main progress")
    assert len(progress) == 1
    assert (progress[0].attributes["value"], progress[0].attributes["max"]) == ("21", "24")
    assert [n.text() for n in tree.css(".ui-stat-value")] == ["24", "21", "3"]
    assert "共通機能の利用先数（架空データ）" in tree.css_first("main").text()
    assert len(tree.css("figure.ui-flow[data-flow-connector=both]")) == 1
    assert len(tree.css("figure.ascii-artist-axis svg")) == 1
    # Preserve the provider's native-size scroll contract through Markdown.
    # Browser font/viewport acceptance is verified at the provider's capture.
    axis_scroll, = tree.css("figure.ascii-artist-axis > [data-axis-scroll]")
    assert axis_scroll.attributes["role"] == "region"
    assert axis_scroll.attributes["tabindex"] == "0"
    assert axis_scroll.attributes["aria-label"]
    axis_svg, = tree.css("figure.ascii-artist-axis > [data-axis-scroll] > svg")
    assert "width:800px;min-width:800px;" in axis_svg.attributes["style"]
    all_cells = tree.css("figure.ascii-artist-grid rect")
    assert len(all_cells) == 27
    cells = all_cells[:9]
    assert [(int(n.attributes["data-grid-row"]), int(n.attributes["data-grid-column"]),
             int(n.attributes["data-grid-value"])) for n in cells] == [
        (y, x, v) for y, row in enumerate([[0, 1, 0], [1, 2, 1], [0, 1, 0]])
        for x, v in enumerate(row)]
    panel = tree.css("figure.ascii-artist-panel")
    assert len(panel) == 1
    panel_cells = tree.css("figure.ascii-artist-panel rect")
    assert len(panel_cells) == 18
    identity = matrix_factors.identity_matrix(3)
    approximation = matrix_panel()["data"]["figures"][1]["data"]["matrix"]
    for observed_cells, matrix, bounds in ((panel_cells[:9], identity, [0,1]),
                                          (panel_cells[9:], approximation, [0,10])):
        colors = dw.matrix_colors(matrix, color_range=bounds)
        assert [(int(n.attributes["data-grid-row"]), int(n.attributes["data-grid-column"]),
                 float(n.attributes["data-grid-value"]), n.attributes["fill"]) for n in observed_cells] == [
            (y, x, v, colors[y][x]) for y, row in enumerate(matrix) for x, v in enumerate(row)]
    assert "A ≈ UᵣΣᵣVᵣᵀ" in panel[0].text()
    diagrams = tree.css("figure.ascii-artist-card-diagram")
    assert len(diagrams) == 4
    diagram_nodes = tree.css("figure.ascii-artist-card-diagram [data-diagram-node]")
    assert [n.attributes["data-diagram-node"] for n in diagram_nodes[:9]] == [
            "form", "agent", "decision", "invite", "update",
            "model", "memory", "directory", "ticket"]
    all_relations = tree.css("figure.ascii-artist-card-diagram [data-diagram-edge-source]")
    relations = all_relations[:8]
    observed = [(n.attributes["data-diagram-edge-source"],
                 n.attributes["data-diagram-edge-target"],
                 n.attributes["data-diagram-edge-style"]) for n in relations]
    assert observed == [
        ("form", "agent", "solid"), ("agent", "decision", "solid"),
        ("decision", "invite", "solid"), ("decision", "update", "solid"),
        ("agent", "model", "dashed"), ("agent", "memory", "dashed"),
        ("agent", "directory", "dashed"), ("agent", "ticket", "dashed")]
    assert "true" in relations[2].text() and "false" in relations[3].text()
    assert [(n.attributes["data-diagram-line-source"], n.attributes["data-diagram-line-target"])
            for n in tree.css("figure.ascii-artist-card-diagram [data-diagram-line-source]")] == [
                ("form", "agent"), ("agent", "decision"), ("decision", "invite"), ("decision", "update"),
                ("report-entry", "report-render")]
    assert [n.attributes["data-diagram-arrow-target"] for n in tree.css(
        "figure.ascii-artist-card-diagram [data-diagram-arrow-target]")] == [
        "agent", "decision", "invite", "update", "report-render"]
    assert "実行成功や権限を示さない" in diagrams[0].text()

    # Check the actual producer order and status, rather than generating
    # expectations from the projected figure or inferring dependencies.
    def fact(key):
        return "fact-" + hashlib.sha256(key.encode("utf-8")).hexdigest()
    available, unavailable, prior, untried = map(fact, (
        "available", "unavailable", "prior", "untried"))
    records = [
        ("scope", "取得範囲", "neutral", ""),
        (available, "available", "success", "observed | 今回取得"),
        (unavailable, "unavailable", "warning", "unavailable | unresolved | 今回取得"),
        (prior, "prior", "success", "observed | 引継ぎ観測"),
        (untried, "untried", "neutral", "unattempted | unresolved | 未試行"),
        ("stop", "取得停止（記録）", "neutral", "budget"),
        ("task", "sample-task", "success", "status: succeeded | attempt 2"),
        ("attempt-1", "attempt 1", "danger", "failed"),
        ("attempt-2", "attempt 2", "success", "succeeded"),
    ]
    assert [(n.attributes["data-diagram-node"], n.attributes["aria-label"],
             n.attributes["data-diagram-tone"]) for n in diagram_nodes[9:18]] == [
        (identity, label, tone) for identity, label, tone, _ in records]
    for node, (_, _, _, note) in zip(diagram_nodes[9:18], records):
        assert note in node.text(), (note, node.text())
    expected_relations = [
        ("scope", available, "取得順"),
        (available, unavailable, "取得順"),
        ("scope", prior, "範囲内"),
        ("scope", untried, "範囲内"),
        ("scope", "stop", "停止理由"),
        ("task", "attempt-1", "観測履歴"),
        ("task", "attempt-2", "観測履歴"),
    ]
    assert [(n.attributes["data-diagram-edge-source"],
             n.attributes["data-diagram-edge-target"],
             n.attributes["data-diagram-edge-style"]) for n in all_relations[8:15]] == [
        (src, dst, "solid") for src, dst, _ in expected_relations]
    for node, (_, _, label) in zip(all_relations[8:15], expected_relations):
        assert label in node.text()
    assert "取得順は依存・真偽を意味しない" in diagrams[1].text()
    assert "欠落・同時点の整合・再試行の許可は推論しない" in diagrams[2].text()
    checklist = tree.css("figure.ascii-artist-checklist li")
    assert [n.attributes["data-state"] for n in checklist] == ["done"] * 3 + ["todo"] * 5
    assert [n.text() for n in tree.css("figure.ascii-artist-checklist strong")] == [
        "xprobe", "cli_args", "NagoyAction", "Err-o-RoadRunner", "gh_identity",
        "CaChereCyCle", "BrowserTestKit", "BlueProbe"]
    assert "配信先・相対URL・Worker配置の変異検査" in checklist[6].text()
    assert len(tree.css(".ui-revision")) == 2
    for index, name in enumerate(("bracket_chunk.py", "bracket_roles.py"), 1):
        assert tree.css_first(f"#report-change-{index} del").text() == "削除: − scripts/" + name
        assert tree.css_first(f"#report-change-{index} ins").text() == "追加: + talklib/" + name
    assert sourceslib.css_source("revision.css") in page
    assert [(n.attributes["data-diagram-node"], n.attributes["data-diagram-tone"])
            for n in diagram_nodes[18:]] == [
        ("report-before", "neutral"), ("report-callable", "neutral"),
        ("report-removed", "danger"), ("report-after", "neutral"),
        ("report-entry", "success"), ("report-render", "neutral")]
    assert "削除" in diagram_nodes[20].text()
    assert [(n.attributes["data-diagram-edge-source"], n.attributes["data-diagram-edge-target"])
            for n in all_relations[15:]] == [("report-entry", "report-render")]
    assert "record-hidden-" not in page
    assert len(tree.css("details .ui-tabs")) == 1
    assert tree.css("details table") and tree.css("main table")
    timeline = tree.css_first("figure.ui-media-timeline")
    assert timeline.attributes["data-duration-us"] == "1000000"
    assert timeline.attributes["data-position-us"] == "500000"
    assert [n.attributes["data-start-us"] for n in tree.css("[data-track=audio] .ui-media-clip")] == ["0", "250000", "500000", "750000"]
    assert [n.attributes["data-duration-us"] for n in tree.css("[data-track=video] .ui-media-clip")] == ["200000", "300000", "500000"]
    assert not tree.css("script")
    assert "架空データ" in tree.css_first("main").text()
    images = tree.css("figure.dragowing-figure svg")
    assert len(images) == 5
    assert all(node.attributes.get("role") == "img" and node.attributes.get("aria-label") for node in images)
    svgs = list(map(ET.fromstring, re.findall(r'<figure class="dragowing-figure">(?:(?!</figure>).)*?(<svg\\b.*?</svg>)', page, re.S)))
    assert len(svgs) == 5 and all(svg.tag == "svg" and svg.get("viewBox") for svg in svgs), [(svg.tag, svg.attrib) for svg in svgs]
    # Exact text nodes, not substrings that could match unrelated SVG coordinates.
    def labels(svg):
        return {node.text for node in svg.iter("text")}
    assert {"12.8 秒", "3.2 秒"} <= labels(svgs[0])
    assert {"12 件", "9 件", "6 件", "4 件", "3 件", "2 件"} <= labels(svgs[1])
    assert {"CCCC", "可逆変換", "完全性検証", "Markdown", "Web・文書"} <= labels(svgs[2])
    assert "実際の依存関係を断定する図ではありません" in tree.css_first("main").text()
    return {"charts": len(images), "progress": len(progress), "scripts": 0}

assert observe_static(expected) == {"charts": 5, "progress": 1, "scripts": 0}
assert len(HtmlTree(md.markdown_to_html(source)).css("code.language-ascii-figure")) == 9
assert "record-hidden-" not in source

# Make the verification sensitive to real errors, not merely a passing positive
# fixture. xprobe executes caller-defined expected failures; BlueProbe supplies
# the DOM observation. Neither package needs a domain-specific assertion.
def changed_html(old, new):
    count = expected.count(old)
    assert count == 1, (old, count)  # fail closed if the producer changed markup
    return expected.replace(old, new, 1)

def changed_one_chart(page, old, new):
    count = page.count(old)
    assert count == 5, ("expected five independent DRAgoWing figures", count)
    return page.replace(old, new, 1)


mutated_pages = [
    {"name": "wrong-checklist-label", "value": changed_html(
        '<strong>BlueProbe</strong>', '<strong>missing</strong>'), "raises": AssertionError},
    {"name": "wrong-revision-target", "value": changed_html(
        '+ talklib/bracket_chunk.py', '+ scripts/bracket_chunk.py'), "raises": AssertionError},
    {"name": "missing-comparison-arrow", "value": changed_html(
        'data-diagram-arrow-target="report-render"', 'data-diagram-arrow-removed="report-render"'),
     "raises": AssertionError},
    {"name": "wrong-progress-value", "value": changed_html('value="21"', 'value="20"'),
     "raises": AssertionError},
    {"name": "wrong-stat-number", "value": changed_html(
        'class="ui-stat-value">21</b>', 'class="ui-stat-value">22</b>'),
     "raises": AssertionError},
    {"name": "missing-axis-figure", "value": changed_html(
        '<figure class="ascii-artist-axis"', '<figure class="axis-removed"'),
     "raises": AssertionError},
    {"name": "shrunk-axis-canvas", "value": changed_html(
        'width:800px;min-width:800px;', 'width:100%;min-width:0;'),
     "raises": AssertionError},
    {"name": "unfocusable-axis-scroll", "value": changed_html(
        'data-axis-scroll="" role="region" tabindex="0"',
        'data-axis-scroll="" role="region" tabindex="-1"'),
     "raises": AssertionError},
    {"name": "missing-panel", "value": changed_html(
        '<figure class="ascii-artist-panel"', '<figure class="panel-removed"'),
     "raises": AssertionError},
    {"name": "wrong-workflow-edge", "value": changed_html(
        'data-diagram-edge-source="agent" data-diagram-edge-target="decision"',
        'data-diagram-edge-source="agent" data-diagram-edge-target="missing"'),
     "raises": AssertionError},
    {"name": "missing-workflow-arrow", "value": changed_html(
        'data-diagram-arrow-target="decision"', 'data-diagram-arrow-removed="decision"'),
     "raises": AssertionError},
    {"name": "missing-queue-attempt", "value": changed_html(
        'data-diagram-node="attempt-2"', 'data-diagram-node="attempt-9"'),
     "raises": AssertionError},
    {"name": "wrong-queue-history-edge", "value": changed_html(
        'data-diagram-edge-source="task" data-diagram-edge-target="attempt-2"',
        'data-diagram-edge-source="task" data-diagram-edge-target="attempt-1"'),
     "raises": AssertionError},
    {"name": "wrong-queue-state", "value": changed_html(
        'data-diagram-node="attempt-1" data-diagram-kind="card" data-diagram-tone="danger"',
        'data-diagram-node="attempt-1" data-diagram-kind="card" data-diagram-tone="success"'),
     "raises": AssertionError},
    {"name": "invented-acquisition-edge", "value": changed_html(
        'data-diagram-edge-source="scope" data-diagram-edge-target="fact-' +
        hashlib.sha256(b"untried").hexdigest() + '"',
        'data-diagram-edge-source="stop" data-diagram-edge-target="fact-' +
        hashlib.sha256(b"untried").hexdigest() + '"'),
     "raises": AssertionError},
    # The sample deliberately has five DRAgoWing figures. Remove exactly
    # one while asserting that the baseline still has all five, so a changed
    # producer never makes this mutation silently vacuous.
    {"name": "missing-chart-figure", "value": changed_one_chart(
        expected, '<figure class="dragowing-figure"',
        '<figure class="chart-removed"'),
     "raises": AssertionError},
    {"name": "injected-script", "value": changed_html(
        '<main class="ui-page">', '<main class="ui-page"><script>void(0)</script>'),
     "raises": AssertionError},
]
receipt = xprobe.run_cases(observe_static, mutated_pages)
assert len(receipt["results"]) == len(mutated_pages), receipt
assert receipt["passed"], receipt


# xprobe owns case execution; the consumer states expected results. A hostile
# string is not necessarily invalid data: test escaping and rejection separately.
hostile = "</script><script>alert(1)</script><img src=x onerror=alert(1)>"
def observe_text(value):
    data = [{"type": "text", "text": value}]
    rendered = pagelib.page_fence_html(json.dumps(data, ensure_ascii=False))
    tree = HtmlTree(rendered)
    paragraphs = tree.css("p")
    return {"text": paragraphs[0].text(), "scripts": len(tree.css("script")),
            "images": len(tree.css("img")), "handlers": len(tree.css("[onerror]"))}
cases = [{"name": "hostile-text", "value": hostile,
          "expected": {"text": hostile, "scripts": 0, "images": 0, "handlers": 0}}]
for case in xprobe.boundary_cases("text"):
    value = case["value"]
    # PSWB text blocks require nonblank text and reject control chars except LF/TAB.
    item = {"name": case["name"], "value": value}
    if not value.strip() or "\\x00" in value or len(value) > 4000:
        item["raises"] = ValueError
    else:
        item["expected"] = {"text": value, "scripts": 0, "images": 0, "handlers": 0}
    cases.append(item)
report = xprobe.run_cases(observe_text, cases)
assert len(report["results"]) == len(cases) and report["passed"], report

# Each registered renderer must reject malformed or domain-invalid JSON before
# the document is returned. Do not reinterpret invalid producer input as HTML.
def render_fence(pair):
    language, raw = pair
    return render(md.code_block(raw, language))
invalid = [
    ("figure-json", "ascii-figure", "{"),
    ("figure-duplicate", "ascii-figure", '{"kind":"flow","kind":"axis"}'),
    ("chart-json", "dragowing-figure", "{"),
    ("mathml-script", "mathml", "<math><script>bad</script></math>"),
    ("mathml-attribute", "mathml", '<math><mi href="https://example.com">x</mi></math>'),
    ("mathml-arity", "mathml", "<math><mfrac><mn>1</mn></mfrac></math>"),
    ("blocks-json", "pswb-blocks", "{"),
    ("flow-schema", "ascii-figure", '{"schema":"ascii-artist-figure/1","kind":"flow","data":{"title":"x","sources":[],"steps":[]}}'),
    ("axis-schema", "ascii-figure", '{"schema":"ascii-artist-figure/1","kind":"axis","data":{"schema":"ascii-artist-axis/1","title":"x","min":1,"max":0,"rows":[]}}'),
    ("diagram-dangling", "ascii-figure", json.dumps({"schema": "ascii-artist-figure/1",
        "kind": "diagram", "data": {"title": "bad", "layout": "cards",
        "nodes": [{"id": "a", "label": "A"}], "rows": [["a"]],
        "edges": [{"source": "a", "target": "missing"}]}})),
    ("figure-kind", "ascii-figure", '{"schema":"ascii-artist-figure/1","kind":"raw","data":{}}'),
    ("chart-unknown", "dragowing-figure", '{"kind":"raw","args":{}}'),
    ("graph-margin-negative", "dragowing-figure", '{"kind":"graph","args":{"nodes":["a"],"edges":[],"margin":{"l":-1}}}'),
    ("graph-margin-bool", "dragowing-figure", '{"kind":"graph","args":{"nodes":["a"],"edges":[],"margin":{"l":true}}}'),
    ("blocks-raw-html", "pswb-blocks", '[{"type":"raw_html","text":"<script>"}]'),
    ("blocks-duplicate", "pswb-blocks", '[{"type":"text","type":"output","text":"x"}]'),
    ("timeline-invalid", "pswb-blocks", '[{"type":"media-timeline","duration_us":0,"tracks":[]}]'),
    ("blocks-progress", "pswb-blocks", '[{"type":"progress","id":"x","label":"x","value":2,"maximum":1}]'),
]
# Existing flow JSON parser may raise JSONDecodeError (a ValueError subclass).
report = xprobe.run_cases(render_fence, [
    {"name": name, "value": (language, raw), "raises": ValueError}
    for name, language, raw in invalid
])
assert len(report["results"]) == len(invalid) and report["passed"], report

# A real child import failure must remain nonzero, and xprobe must recognize
# the observed Python exception in the stderr captured by canonical cli_args.
# An error scan does not replace the child's exit status or explain its cause.
sys.path.insert(0, str(root / "tests"))
from support import cli_args as test_cli
failed = test_cli.run_cli("-c", "import render_market_intentionally_missing_module",
                          python_options=("-I", "-S"), cwd=root, timeout=10)
assert failed.returncode != 0 and not failed.timed_out
import_pattern = xprobe.pattern_presets()["python-exception"]["regex"]
assert xprobe.search_text(failed.stderr, import_pattern, regex=True), failed.stderr

with tempfile.TemporaryFile(mode="w+", encoding="utf-8") as temp:
    temp.write(source)
    temp.seek(0)
    assert render(temp.read()) == expected
with cacherecycle.temporary_compressed(spool_limit=32, max_bytes=1 << 20) as cache:
    cache.write(source.encode("utf-8"))
    assert cache.sha256 == hashlib.sha256(source.encode("utf-8")).hexdigest()
    with cache.restore() as raw:
        assert render(raw.read().decode("utf-8")) == expected

# Record snapshots are independent from the live SQLite queue. Store only
# reviewed, validated presentation data, not payloads, tokens or raw reports.
acquisition, before, after = sample_record_figures()
with tempfile.TemporaryDirectory() as directory:
    cache = cacherecycle.BinaryCache(Path(directory))
    restored = []
    for figure in (acquisition, before, after):
        payload = json.dumps(figure, ensure_ascii=False, sort_keys=True,
                             allow_nan=False, separators=(",", ":")).encode("utf-8")
        key = hashlib.sha256(payload).hexdigest()
        cache[key] = payload
        raw = cache[key]
        assert hashlib.sha256(raw).hexdigest() == key
        assert b"record-hidden-" not in raw
        record = aa.parse_figure_json(raw)
        assert record == figure
        assert render(aa.figure_markdown(record)) == render(aa.figure_markdown(figure))
        restored.append(record)

    # Same task and observation scope: no invented attempt or causal edge.
    changes = aa.diagram_diff(restored[1], restored[2])
    assert changes["nodes"] == {
        "added": ["attempt-2"], "removed": [], "changed": ["task"],
        "unchanged": ["attempt-1"]}
    assert changes["edges"] == {
        "added": [{"source": "task", "target": "attempt-2", "label": "観測履歴"}],
        "removed": [], "changed": [],
        "unchanged": [{"source": "task", "target": "attempt-1", "label": "観測履歴"}]}
    # An added node is not a move of the existing nodes (provider's placement contract).
    assert not changes["layout_changed"] and not changes["figure_fields_changed"], changes
    moved = json.loads(json.dumps(restored[2]))
    moved["data"]["rows"] = [list(reversed(row)) for row in reversed(moved["data"]["rows"])]
    moved_changes = aa.diagram_diff(restored[2], moved)
    assert moved_changes["layout_changed"] and not moved_changes["nodes"]["changed"] and not moved_changes["edges"]["changed"], moved_changes
    assert not aa.diagram_diff(restored[2], restored[2])["layout_changed"]
    comparison = aa.compare_diagram_figures(restored[1], restored[2],
        title="同一タスクの履歴差分", before_label="再試行前", after_label="再試行後")
    assert comparison["changes"] == changes
    diff_tree = HtmlTree(render(aa.figure_markdown(comparison["figure"])))
    assert len(diff_tree.css("figure.ascii-artist-card-diagram")) == 1
    assert len(diff_tree.css("[data-diagram-edge-source]")) == 3
    ids = comparison["node_ids"]
    diff_nodes = {n.attributes["data-diagram-node"]: n
                  for n in diff_tree.css("[data-diagram-node]")}
    assert "attempt-2" not in ids["before"]
    assert diff_nodes[ids["after"]["attempt-2"]].attributes["data-diagram-tone"] == "success"
    assert diff_nodes[ids["before"]["task"]].attributes["data-diagram-tone"] == "warning"
    assert diff_nodes[ids["after"]["task"]].attributes["data-diagram-tone"] == "warning"
    assert not diff_tree.css("script")
    (Path(directory) / (key + ".ccz")).write_bytes(b"corrupt")
    receipt = xprobe.run_cases(lambda name: cache[name], [
        {"name": "corrupt-diagram-record", "value": key, "raises": cacherecycle.IntegrityError}])
    assert len(receipt["results"]) == 1 and receipt["passed"], receipt

# One exact source array reaches every display: ASCII/cells, heatmap and 3D height.
# The display-independent numeric packet, factor-record cache and corrupt-cache
# rejections are Aoi's C004 NumericCacheIntegration (Aoi #535); exhaustive bit widths
# and malformed inputs belong to TalkCompress, PythDRagoras and CaChereCyCle.
original = [[1.0, 2.0, 3.0], [2.0, 4.0, 6.0]]
grid = aa.make_figure("grid", matrix=original)
restored = aa.parse_figure_json(json.dumps(grid, sort_keys=True, allow_nan=False).encode())
assert restored == grid and aa.grid_text(restored["data"]) == aa.grid_text(grid["data"])
rows = restored["data"]["matrix"]
assert dw.matrix_figure([0,1,2], [0,1], rows)["data"][0]["z"] == original
assert dw.grid_height_figure(rows)["data"][-1]["z"] == [v for row in original for v in row]
shared = [0, 10]
trace = dw.matrix_figure([0,1,2], [0,1], rows, color_range=shared)["data"][0]
assert trace["z"] == original and [trace["zmin"], trace["zmax"]] == shared
assert render(aa.figure_markdown(restored)) == render(aa.figure_markdown(grid))

from pswlib.browser import mount_html

def mount_figure(spec, *, div_id):
    return mount_html("div", id=div_id, module="./assets/plotly.js", entry="newPlot",
                      args=(spec["data"], {**spec.get("layout", {}), "height": 360}, spec.get("config", {})),
                      attrs={"class": "ui-panel"})

interactive = render(sample_markdown(interactive=True), figure_renderer=mount_figure)
interactive_tree = HtmlTree(interactive)
assert not interactive_tree.css("figure.dragowing-figure img") and not interactive_tree.css("figure.dragowing-figure svg")
for n in range(1, 7):
    assert len(interactive_tree.css(f"#market-figure-{n}")) == 1
scripts = interactive_tree.css("script")
assert len(scripts) == 6
assert any("scatter3d" in node.attributes["data-pswb-args"] for node in interactive_tree.css("main div[data-pswb-args]"))
assert all(node.attributes.get("type") == "module" and
           "./assets/plotly.js" in node.text() and 'provider["newPlot"]' in node.text()
           for node in scripts)
assert not any(node.attributes.get("src") for node in scripts)
# Verify direct caller-side file/stdin transport without a public CLI.
with tempfile.TemporaryDirectory() as directory:
    path = Path(directory) / "render market 日本語.md"
    path.write_text(source, encoding="utf-8")
    assert render(path.read_text(encoding="utf-8")) == expected
stdin_code = (
    "import sys, hashlib; from pathlib import Path; "
    "root, staged = map(Path, sys.argv[1:]); "
    "sys.path[:0] = [str(root), *(str(staged / n) for n in "
    "('ascii_artist', 'markdown', 'DRAgoWing'))]; "
    "import ascii_artist as aa, dragowing as dw, markdown as md; "
    "from pswlib import render_market as market; "
    "page = market.render_document(sys.stdin.read(), markdown=md, ascii_artist=aa, dragowing=dw); "
    "print(hashlib.sha256(page.encode()).hexdigest())"
)
streamed = test_cli.run_cli("-c", stdin_code, str(root), str(staged),
                            stdin=source, python_options=("-I", "-S"), cwd=root, timeout=120)
assert streamed.returncode == 0, streamed.stderr
assert streamed.stdout.strip() == hashlib.sha256(expected.encode()).hexdigest()
tree = HtmlTree(expected)
main = tree.css("main.ui-page")
assert len(main) == 1 and "架空データ" in main[0].text()
assert len(tree.css("main figure.dragowing-figure svg[role=img][aria-label]")) == 5
assert len(tree.css("main figure.ui-flow")) == 1
assert len(tree.css("main figure.ascii-artist-axis svg")) == 1
assert len(tree.css("main figure.ascii-artist-grid rect")) == 27
assert len(tree.css("main figure.ascii-artist-panel rect")) == 18
assert len(tree.css("main figure.ascii-artist-card-diagram")) == 4
assert len(tree.css("main figure.ascii-artist-checklist li")) == 8
assert len(tree.css("main .ui-revision del")) == 2
assert len(tree.css("main .ui-revision ins")) == 2
assert len(tree.css('main [data-diagram-node="attempt-2"][data-diagram-tone="success"]')) == 1
assert len(tree.css('main [data-diagram-node="attempt-1"][data-diagram-tone="danger"]')) == 1
assert "取得順は依存・真偽を意味しない" in main[0].text()
assert "record-hidden-" not in main[0].text()
assert len(tree.css("main figure.ascii-artist-card-diagram [data-diagram-edge-style=dashed]")) == 4
assert len(tree.css("main figure.ascii-artist-card-diagram [data-diagram-arrow-target]")) == 5
progress = tree.css("main progress")
assert len(progress) == 1
assert (progress[0].attributes["value"], progress[0].attributes["max"]) == ("21", "24")
assert [n.text() for n in tree.css("main .ui-stat-value")] == ["24", "21", "3"]
assert len(tree.css("main details .ui-tabs")) == 1
assert tree.css("main details table")
assert not tree.css("script") and not tree.css("[onerror]")

# Data-only relocation fixture: render and observe both themes through CI.
relocation_source = (root / "tests/fixtures/relocation_diagnostics.md").read_text(encoding="utf-8")
for theme in ("modern", "github-like"):
    tree = HtmlTree(render(relocation_source, theme=theme))
    assert len(tree.css("main.ui-page")) == 1
    assert len(tree.css("main figure.ascii-artist-card-diagram")) == 7
    assert [n.text() for n in tree.css("main .ui-stat-value")] == ["35", "3", "0"]
    assert len(tree.css('main [data-diagram-node="canonical"][data-diagram-tone="success"]')) == 1
    assert len(tree.css('main [data-diagram-node="drawing"][data-diagram-tone="danger"]')) == 1
    edges = {(n.attributes["data-diagram-edge-source"], n.attributes["data-diagram-edge-target"],
              n.attributes["data-diagram-edge-style"])
             for n in tree.css("main [data-diagram-edge-source]")}
    assert ("url-html", "url-css", "dashed") in edges
    assert ("selector-css", "selector-class", "dashed") in edges
    assert ("stale-dom", "stale-js", "dashed") in edges
    assert ("coordinated-dom", "coordinated-js", "solid") in edges
    cells = tree.css("main figure.ascii-artist-grid rect")
    expected_grid = [[0,0,0,0,0,0,0], [0,1,0,1,0,1,1], [0,0,1,0,1,1,1],
                [0,1,1,1,1,1,1], [0,0,2,0,2,2,2]]
    assert [(int(n.attributes["data-grid-row"]), int(n.attributes["data-grid-column"]),
             int(n.attributes["data-grid-value"])) for n in cells] == [
             (y, x, v) for y, row in enumerate(expected_grid) for x, v in enumerate(row)]
    # The producer owns label placement and the scroll container; the market
    # merely delivers the same validated figure through Markdown into HTML.
    assert len(tree.css("main figure.ascii-artist-grid [data-grid-scroll]")) == 1
    assert [(int(n.attributes["data-grid-column-label"]), n.text())
            for n in tree.css("main figure.ascii-artist-grid [data-grid-column-label]")] == list(
                enumerate(["M", "F", "A", "MF", "MA", "FA", "MFA"]))
    assert [(int(n.attributes["data-grid-row-label"]), n.text())
            for n in tree.css("main figure.ascii-artist-grid [data-grid-row-label]")] == list(
                enumerate(["正常実装", "古い関数名", "固定ファイルパス", "両方の違反", "出力へのパス混入"]))
    assert not tree.css("script") and not tree.css("[onerror]")

# Screenshot-inspired time intervals and formulas: illustrative, never live CI.
schedule = [("初期準備", 0, 2, True), ("単体テスト", 2, 5, False),
            ("静的検査", 2, 4, False), ("配布物生成", 2, 7, True),
            ("E2E検査", 7, 11, True), ("証跡集約", 11, 12, True)]
schedule_figure = aa.make_figure("axis", schema="ascii-artist-axis/1",
    title="工程の時間区間（模式例）", min=0, max=12, ticks=6,
    rows=[{"label": name, "segments": [{"from": start, "to": end,
           "endpoints": False, "tone": "danger" if critical else "neutral"}]}
          for name, start, end, critical in schedule],
    legend=[{"label": "クリティカルパス（指定）", "tone": "danger"},
            {"label": "並列工程（指定）", "tone": "neutral"}])
import pswlib   # 🏷 finds the held ironlib (vendor/ironlib)
from ironlib import mathml as m
formulas = [
    m.math("Ready", m.mo("("), "v", m.mo(")"), m.mo("="),
           m.munder(m.mo("⋀"), m.mrow("u", m.mo("∈"), "Pred", m.mo("("), "v", m.mo(")"))),
           "Satisfied", m.mo("("), "u", m.mo(","), "v", m.mo(")")),
    m.math(m.msub("T", "min"), m.mo("="),
           m.munder("max", m.mrow("p", m.mo("∈"), "Paths")),
           m.munder(m.mo("∑"), m.mrow("v", m.mo("∈"), "p")),
           "t", m.mo("("), "v", m.mo(")")),
    m.math(m.msub("P", "valid"), m.mo("="),
           m.munderover(m.mo("⋀"), m.mrow("i", m.mo("="), 1), 8), m.msub("P", "i")),
    m.math(m.mo("("), m.matrix([[1, 0], [0, 1]]), m.mo(")")),
]
check_source = "\\n\\n".join([
    "# 概念図・数式（実測ではない）",
    aa.figure_markdown(schedule_figure),
    *[md.code_block(value, "mathml") for value in formulas],
])
for theme in ("modern", "github-like"):
    observed = HtmlTree(render(check_source, theme=theme))
    assert len(observed.css("main math")) == 4
    assert [n.text() for n in observed.css("main math mtable mtd")] == ["1", "0", "0", "1"]
    assert len(observed.css("main math mtable mtr")) == 2
    assert len(observed.css("main math munderover")) == 1
    assert len(observed.css("main math munder")) == 3
    assert all(n.attributes.get("display") == "block" for n in observed.css("main math"))
    assert len(observed.css("figure.ascii-artist-axis svg")) == 1
    assert len(observed.css("figure.ascii-artist-axis > [data-axis-scroll] > svg")) == 1
    assert not observed.css("script")
    # Confirm the colored segments from the canonical provider, not a pixel comparison.
    lines = [node for node in observed.css("figure.ascii-artist-axis svg line")
             if node.attributes.get("stroke-width") == "9"]
    assert len(lines) == len(schedule)
    assert [line.attributes["stroke"] for line in lines] == [
        "#c44747" if critical else "#617083" for _, _, _, critical in schedule]   # ascii_artist's danger and neutral tones, as pinned

print(hashlib.sha256(expected.encode()).hexdigest())
'''
        # The existing test-only vendor assembles interpreter flags, argv and
        # UTF-8 capture. Do not create another subprocess wrapper here.
        # Fail immediately on malformed nested Python source; never rely on
        # a successful command wrapper test to imply that the payload parses.
        compile(code, "<render-market-integration>", "exec")
        result = cli_args.run_cli(
            "-c", code, str(ROOT), str(Path(SOURCES).resolve()),
            python_options=("-I", "-S"), cwd=ROOT, timeout=120,
        )
        self.assertEqual(result.argv[:4], (sys.executable, "-I", "-S", "-c"))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertRegex(result.stdout.strip(), r"^[0-9a-f]{64}$")


if __name__ == "__main__":
    unittest.main()
