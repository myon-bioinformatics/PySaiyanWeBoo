"""Optional TOON transport, with the official codec in the pinned provider lane."""
import json
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import ANY, Mock

from support import cli_args

from pswlib import mathml as m
from pswlib import render_market as market


ROOT = Path(__file__).resolve().parents[1]
SOURCES = os.environ.get("RENDER_MARKET_SOURCE_ROOT")


class ToonBoundaryTests(unittest.TestCase):
    def test_provider_is_explicit_and_decode_is_strict(self):
        self.assertNotIn("toon", market.fence_renderers())
        source = "renderer: math\nvalue:\n  frac[2]: x,2"
        decoder = Mock(return_value={"renderer": "math", "value": {"frac": ["x", 2]}})
        provider = SimpleNamespace(loads=decoder)
        renderers = market.fence_renderers(toon=provider)
        self.assertEqual(set(renderers), {"pswb-blocks", "mathml", "toon"})
        expected = market.mathml_block_html(m.math(m.mfrac("x", 2)))
        self.assertEqual(renderers["toon"](source), expected)
        decoder.assert_called_once_with(source, strict=True, object_hook=ANY)
        self.assertTrue(callable(decoder.call_args.kwargs["object_hook"]))

        decoder.reset_mock()
        markdown = SimpleNamespace(markdown_to_html=lambda text, *, fence_renderers:
                                   fence_renderers["toon"](text))
        page = market.render_document(source, markdown=markdown, toon=provider)
        self.assertIn(expected, page)
        decoder.assert_called_once_with(source, strict=True, object_hook=ANY)
        self.assertTrue(callable(decoder.call_args.kwargs["object_hook"]))

    def test_utf8_size_boundary_is_checked_before_decode(self):
        decoder = Mock(return_value={"renderer": "pswb-blocks", "value": [
            {"type": "text", "text": "bounded"},
        ]})
        render = market.fence_renderers(toon=SimpleNamespace(loads=decoder))["toon"]
        for source in (None, b"renderer: math", "a" * 65537, "あ" * 21846, "\ud800"):
            with self.subTest(source_type=type(source).__name__, length=len(source or "")):
                with self.assertRaises(ValueError):
                    render(source)
                decoder.assert_not_called()

        # Isolate this adapter's byte boundary from each renderer's own limits.
        prefix = "renderer: pswb-blocks\nvalue[1]{type,text}:\n  text,"
        for fill in ("a", "あ"):
            remaining = 65536 - len(prefix.encode("utf-8"))
            count, extra = divmod(remaining, len(fill.encode("utf-8")))
            source = prefix + fill * count + "a" * extra
            self.assertEqual(len(source.encode("utf-8")), 65536)
            self.assertIn("bounded", render(source))
            decoder.assert_called_once_with(source, strict=True, object_hook=ANY)
            self.assertTrue(callable(decoder.call_args.kwargs["object_hook"]))
            decoder.reset_mock()

    def test_object_and_member_budget_includes_root_and_resets_per_fence(self):
        def loads(source, *, strict, object_hook):
            self.assertIs(strict, True)
            # 4,094 one-member objects, one empty object, and the two-member
            # envelope cost 8,192 units. Each completed object stays unchanged.
            for index in range(4094):
                value = {"x": index}
                self.assertIs(object_hook(value), value)
            empty = {}
            self.assertIs(object_hook(empty), empty)
            if source == "over-limit":
                object_hook({})
            envelope = {"renderer": "math", "value": "x"}
            self.assertIs(object_hook(envelope), envelope)
            return envelope

        render = market.fence_renderers(toon=SimpleNamespace(loads=loads))["toon"]
        expected = market.mathml_block_html(m.math("x"))
        self.assertEqual(render("at-limit"), expected)
        self.assertEqual(render("at-limit"), expected)
        with self.assertRaisesRegex(ValueError, "^TOON object/member limit exceeded$"):
            render("over-limit")
        self.assertEqual(render("at-limit"), expected)

    def test_decoded_json_utf8_boundary_precedes_renderer(self):
        renderer = Mock(return_value="<p>bounded</p>")
        decoder = Mock()
        render = market.fence_renderers(
            toon=SimpleNamespace(loads=decoder),
            ascii_artist=SimpleNamespace(figure_fence_html=renderer),
        )["toon"]
        for fill in ("a", "あ"):
            remaining = 262144 - len(json.dumps({"x": ""}).encode("utf-8"))
            count, extra = divmod(remaining, len(fill.encode("utf-8")))
            value = {"x": fill * count + "a" * extra}
            decoder.return_value = {"renderer": "ascii-figure", "value": value}
            self.assertEqual(render("decoded expansion fixture"), "<p>bounded</p>")
            renderer.assert_called_once()
            transfer, = renderer.call_args.args
            self.assertEqual(len(transfer.encode("utf-8")), 262144)
            self.assertEqual(json.loads(transfer), value)
            renderer.reset_mock()

            value["x"] += "a"
            with self.assertRaisesRegex(ValueError, "^TOON decoded byte limit exceeded$"):
                render("decoded expansion fixture")
            renderer.assert_not_called()

    def test_exact_envelope_and_selected_renderers(self):
        decoder = Mock()
        render = market.fence_renderers(toon=SimpleNamespace(loads=decoder))["toon"]
        invalid = [None, [], "math", {}, {"renderer": "math"}, {"value": "x"},
                   {"renderer": "math", "value": "x", "extra": 1}]
        invalid.extend({"renderer": name, "value": "x"} for name in
                       (None, True, 1, [], {}, "html", "raw", "mathml", "toon",
                        "ascii-figure", "dragowing-figure"))
        for value in invalid:
            with self.subTest(envelope=value):
                decoder.return_value = value
                with self.assertRaises(ValueError):
                    render("decoded by the injected provider")


_IMPORTS = r'''
import json, sys
from pathlib import Path

root, staged = map(Path, sys.argv[1:])
sys.path[:0] = [str(root), str(staged / "toon-format/toon-python/src"),
               *(str(staged / name) for name in
                 ("markdown", "ascii_artist", "DRAgoWing", "BlueProbe"))]
import toon_format as toon
import markdown as md
import ascii_artist as aa
import dragowing as dw
import blueprobe as bp
import pysaiyanweboo as ui
from pswlib import mathml as m
from pswlib import render_market as market

for module, path in ((toon, staged / "toon-format/toon-python/src/toon_format/__init__.py"),
                     (md, staged / "markdown/markdown.py"),
                     (aa, staged / "ascii_artist/ascii_artist.py"),
                     (dw, staged / "DRAgoWing/dragowing.py"),
                     (bp, staged / "BlueProbe/blueprobe.py"),
                     (ui, root / "pysaiyanweboo.py"),
                     (m, root / "pswlib/mathml.py"),
                     (market, root / "pswlib/render_market.py")):
    assert Path(module.__file__).resolve() == path
'''


@unittest.skipUnless(SOURCES, "explicit RenderMarket source fixture not staged")
class ToonProviderIntegrationTests(unittest.TestCase):
    def test_tabular_expansion_stops_before_renderer(self):
        code = _IMPORTS + r'''
from types import SimpleNamespace
from unittest.mock import Mock

renderer = Mock(return_value="<p>unexpected dispatch</p>")
render = market.fence_renderers(
    toon=toon, ascii_artist=SimpleNamespace(figure_fence_html=renderer),
)["toon"]
# A compact nested header repeats an object tree for every row. The second
# source repeats a long key instead; its object count fits but JSON bytes do not.
nested = ("renderer: ascii-figure\nvalue[512]{" + "x{" * 50 + "v" + "}" * 50
          + "}:\n" + "\n".join(["  1"] * 512))
long_key = ("renderer: ascii-figure\nvalue[128]{" + "x" * 4096
            + "}:\n" + "\n".join(["  1"] * 128))
assert len(nested.encode("utf-8")) < 2300
assert len(long_key.encode("utf-8")) < 4700
for source, message in (
    (nested, "TOON object/member limit exceeded"),
    (long_key, "TOON decoded byte limit exceeded"),
):
    try:
        render(source)
    except ValueError as exc:
        assert str(exc) == message, str(exc)
    else:
        raise AssertionError("accepted tabular expansion")
    renderer.assert_not_called()

# Rejecting either source must not exhaust a later fence's decode budget.
small = "renderer: math\nvalue:\n  frac[2]: x,2"
assert render(small) == market.mathml_block_html(m.math(m.mfrac("x", 2)))
print("both official-codec expansion cases rejected before dispatch")
'''
        compile(code, "<render-market-toon-expansion>", "exec")
        result = cli_args.run_cli("-c", code, str(ROOT), str(Path(SOURCES).resolve()),
                                  python_options=("-I", "-S"), cwd=ROOT, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_handwritten_math_and_machine_authored_roundtrip(self):
        code = _IMPORTS + r'''
cases = [
    ("renderer: math\nvalue:\n  frac[2]: x,2", {"frac": ["x", 2]},
     m.math(m.mfrac("x", 2))),
    ("renderer: math\nvalue:\n  frac[2]:\n    - sub[2]: x,1\n    - 2",
     {"frac": [{"sub": ["x", 1]}, 2]}, m.math(m.mfrac(m.msub("x", 1), 2))),
    ("renderer: math\nvalue:\n  matrix[2]:\n    - [2]: 1,0\n    - [2]: 0,1",
     {"matrix": [[1, 0], [0, 1]]}, m.math(m.matrix([[1, 0], [0, 1]]))),
]
renderers = market.fence_renderers(toon=toon)
handwritten, generated, native = [], [], []
for source, value, mathml in cases:
    envelope = {"renderer": "math", "value": value}
    assert toon.loads(source, strict=True) == envelope
    encoded = toon.dumps(envelope)
    assert toon.loads(encoded, strict=True) == envelope
    assert renderers["toon"](source) == market.mathml_block_html(mathml)
    assert renderers["toon"](encoded) == renderers["toon"](source)
    handwritten.append(md.code_block(source, "toon"))
    generated.append(md.code_block(encoded, "toon"))
    native.append(md.code_block(mathml, "mathml"))

source = "\n\n".join(handwritten)
for theme in ("modern", "github-like"):
    options = dict(markdown=md, toon=toon, theme=theme)
    page = market.render_document(source, **options)
    assert page == market.render_document("\n\n".join(generated), **options)
    assert page == market.render_document("\n\n".join(native), **options)
    tree = bp.HtmlTree(page)
    assert len(tree.css("main math")) == 3
    assert len(tree.css("main math mfrac")) == 2
    assert len(tree.css("main math msub")) == 1
    assert len(tree.css("main math mtable mtr")) == 2
    assert len(tree.css('main .ui-math-scroll[tabindex="0"]')) == 3
    assert all(node.attributes.get("display") == "block" for node in tree.css("main math"))
    assert not tree.css("script") and not tree.css("main pre")

    # Without explicit injection the existing Markdown owner shows code.
    fallback = market.render_document(source, markdown=md, theme=theme)
    tree = bp.HtmlTree(fallback)
    assert len(tree.css("main code.language-toon")) == 3
    assert not tree.css("main math")
    assert md.markdown_to_html(source, fence_renderers=market.fence_renderers()) == md.markdown_to_html(source)
print("handwritten and generated math agree in both themes")
'''
        compile(code, "<render-market-toon-math>", "exec")
        result = cli_args.run_cli("-c", code, str(ROOT), str(Path(SOURCES).resolve()),
                                  python_options=("-I", "-S"), cwd=ROOT, timeout=60)
        self.assertEqual(result.argv[:4], (sys.executable, "-I", "-S", "-c"))
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_existing_json_routes_and_interactive_sequence_are_preserved(self):
        code = _IMPORTS + r'''
blocks = [{"type": "card", "title": "日本語 < & >", "blocks": [
    {"type": "text", "text": 'quoted "text", a:b and 日本語'},
    {"type": "stats", "items": [["完了", 3], ["残り", 0]]},
]}]
figure = aa.make_figure("flow", title="入力から表示へ",
                        sources=[{"title": "TOON", "note": "構造化データ"}],
                        steps=[{"title": "PSWB", "note": "既存の表示"}])
chart = {"kind": "bar", "args": {"labels": ["一", "二"], "values": [1.25, 2.5],
                                  "orientation": "h"}}
renderers = market.fence_renderers(toon=toon, ascii_artist=aa, dragowing=dw)
toon_fences, json_fences = [], []
for name, value in (("pswb-blocks", blocks), ("ascii-figure", figure),
                    ("dragowing-figure", chart)):
    envelope = {"renderer": name, "value": value}
    encoded = toon.dumps(envelope)
    assert toon.loads(encoded, strict=True) == envelope
    native = json.dumps(value, ensure_ascii=False, allow_nan=False)
    assert renderers["toon"](encoded) == renderers[name](native), name
    toon_fences.append(md.code_block(encoded, "toon"))
    json_fences.append(md.code_block(native, name))

for theme in ("modern", "github-like"):
    options = dict(markdown=md, toon=toon, ascii_artist=aa, dragowing=dw, theme=theme)
    page = market.render_document("\n\n".join(toon_fences), **options)
    assert page == market.render_document("\n\n".join(json_fences), **options)
    tree = bp.HtmlTree(page)
    assert [node.text() for node in tree.css("main .ui-stat-value")] == ["3", "0"]
    assert len(tree.css("main figure.ui-flow")) == 1
    assert len(tree.css("main figure.dragowing-figure img")) == 1
    assert not tree.css("script") and not tree.css("main pre")

    # TOON and native chart fences must share one sequence, including cards.
    options = dict(markdown=md, toon=toon, dragowing=dw, theme=theme, interactive=True)
    encoded, native = toon_fences[-1], json_fences[-1]
    page = market.render_document(encoded, cards=[("A", encoded), ("B", native)], **options)
    assert page == market.render_document(native, cards=[("A", native), ("B", native)], **options)
    tree = bp.HtmlTree(page)
    ids = [node.attributes.get("id") for node in tree.css("main div.ui-panel")]
    assert ids == ["market-figure-1", "market-figure-2", "market-figure-3"], ids
    assert not tree.css("figure.dragowing-figure img")
    scripts = tree.css("script")
    assert sum("Plotly.newPlot" in node.text() for node in scripts) == 3
    assert sum("plotly" in (node.attributes.get("src") or "") for node in scripts) == 1
    fresh = bp.HtmlTree(market.render_document(encoded, **options))
    assert len(fresh.css("#market-figure-1")) == 1
    assert not fresh.css("#market-figure-2")
print("three native routes and document-scoped interactive IDs agree")
'''
        compile(code, "<render-market-toon-native>", "exec")
        result = cli_args.run_cli("-c", code, str(ROOT), str(Path(SOURCES).resolve()),
                                  python_options=("-I", "-S"), cwd=ROOT, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_strict_syntax_schemas_and_text_escaping(self):
        code = _IMPORTS + r'''
options = dict(markdown=md, toon=toon, ascii_artist=aa, dragowing=dw)
invalid = [
    ("duplicate renderer", "renderer: math\nrenderer: math\nvalue: x"),
    ("declared count", "renderer: math\nvalue:\n  frac[2]: x"),
    ("nested duplicate", "renderer: math\nvalue:\n  frac[2]: x,2\n  frac[2]: y,3"),
    ("tab indentation", "renderer: math\nvalue:\n\tfrac[2]: x,2"),
    ("extra envelope key", "renderer: math\nvalue: x\nextra: 1"),
    ("top array", "[2]: math,x"),
    ("missing renderer", "value: x"),
    ("missing value", "renderer: math"),
]
for value in (None, True, [], {"raw": "<math/>"}, {"mathml": "<math/>"},
              {"frac": ["x"]}, {"sub": ["x", 1, 2]}, {"row": []},
              {"matrix": [[1, 2], [3]]}, {"frac": ["x", 2], "op": "+"}):
    invalid.append(("math schema " + repr(value), toon.dumps({"renderer": "math", "value": value})))
for name in ("mathml", "html", "raw", "toon", "not-selected"):
    invalid.append(("unavailable renderer " + name,
                    toon.dumps({"renderer": name, "value": "<script>bad()</script>"})))
for name, value in (
    ("pswb-blocks", [{"type": "raw_html", "text": "<script>bad()</script>"}]),
    ("pswb-blocks", [{"type": "progress", "id": "bad", "label": "bad", "value": 2, "maximum": 1}]),
    ("ascii-figure", {"schema": "ascii-artist-figure/1", "kind": "raw", "data": {}}),
    ("dragowing-figure", {"kind": "raw", "args": {}}),
):
    invalid.append(("provider schema " + name, toon.dumps({"renderer": name, "value": value})))
for label, source in invalid:
    try:
        market.render_document(md.code_block(source, "toon"), **options)
    except ValueError:
        pass
    else:
        raise AssertionError("accepted " + label)

# Importing modules does not select them as renderer providers.
for name in ("ascii-figure", "dragowing-figure"):
    try:
        market.fence_renderers(toon=toon)["toon"](toon.dumps({"renderer": name, "value": {}}))
    except ValueError:
        pass
    else:
        raise AssertionError("implicitly selected " + name)

# Tag-looking strings remain data in both the UI and math token schemas.
hostile = '</script><script>bad()</script><img src=x onerror=bad()> & 日本語'
for name, value in (("pswb-blocks", [{"type": "text", "text": hostile}]),
                    ("math", {"text": hostile})):
    source = md.code_block(toon.dumps({"renderer": name, "value": value}), "toon")
    tree = bp.HtmlTree(market.render_document(source, **options))
    assert hostile in tree.css_first("main").text()
    assert not tree.css("script") and not tree.css("img") and not tree.css("[onerror]")
print(json.dumps({"rejected": len(invalid), "escaped": 2}))
'''
        compile(code, "<render-market-toon-rejection>", "exec")
        result = cli_args.run_cli("-c", code, str(ROOT), str(Path(SOURCES).resolve()),
                                  python_options=("-I", "-S"), cwd=ROOT, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {"rejected": 27, "escaped": 2})


if __name__ == "__main__":
    unittest.main()
