"""Optional TOON transport, with the official codec in the pinned provider lane."""
import json
import os
import sys
import shutil
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from support import cli_args

import pswlib   # 🏷 a source checkout finds the held ironlib (vendor/ironlib) through pswlib
from pswlib import page as pagelib  # 📄 #710: page documents live in pswlib/page.py
from ironlib import mathml as m
from pswlib import render_market as market
from pswlib import round_face   # 🙂 #711 Phase 3: the round face lives in pswlib/round_face.py


ROOT = Path(__file__).resolve().parents[1]
SOURCES = os.environ.get("RENDER_MARKET_SOURCE_ROOT")


class ToonBoundaryTests(unittest.TestCase):
    def test_native_word_catalog_checks_groups_types_and_copy_boundary(self):
        from ironlib.json_structure import dump_toon, parse_toon
        from pswlib import assets
        native = parse_toon(assets.asset_text("words.toon"))
        self.assertEqual(set(native), {"chrome", "page"})
        for group in ("chrome", "page"):
            expected = {key: tuple(words) for key, words in native[group].items()}
            copy = assets.asset_words(group)
            self.assertEqual(copy, expected)
            copy.clear()
            self.assertEqual(assets.asset_words(group), expected)
        valid = {"chrome": {"one": ["入力", "Input"]}, "page": {"two": ["出力", "Output"]}}
        with patch.object(assets, "asset_text", return_value=dump_toon(valid)):
            self.assertEqual(assets._word_catalog.__wrapped__(), {
                "chrome": {"one": ("入力", "Input")}, "page": {"two": ("出力", "Output")}
            })
        for invalid in (
            {}, {"chrome": {}}, {**valid, "obsolete": {}},
            {"chrome": ["not a mapping"], "page": {}},
            {"chrome": {"one": "not an array"}, "page": {}},
            {"chrome": {"one": ["Input", 1]}, "page": {}},
        ):
            with self.subTest(invalid=invalid), patch.object(assets, "asset_text", return_value=dump_toon(invalid)):
                with self.assertRaises(ValueError):
                    assets._word_catalog.__wrapped__()
        with self.assertRaises(KeyError):
            assets.asset_words("obsolete")

    def test_locked_text_art_uses_provider_data_and_fixed_box_rows(self):
        from html import unescape
        import re
        from pswlib import ascii_artist as held
        tree = {"本": {"題": "<星>", "貸出中": False, "日": None}, "棚": [1, "01", 0.25]}
        html_renderer = market.fence_renderers(ascii_artist=held)["ascii-figure"]
        terminal = market.terminal_fence_renderers(ascii_artist=held, color=False, width=80)["ascii-figure"]
        for art in (dict(art="json-tree", data=tree), dict(art="box", text="日本語\nＡBC", box_title="箱")):
            with self.subTest(art=art["art"]):
                figure = held.make_figure("text-art", **art)
                native = json.dumps(figure, ensure_ascii=False)
                page = html_renderer(native)
                words = terminal(native)
                self.assertEqual(page, held.figure_html(figure))
                self.assertEqual(words, held.figure_text(figure))
                pre = re.search(r"<pre[^>]*>(.*?)</pre>", page, re.S)[1]
                self.assertEqual(unescape(re.sub(r"<[^>]+>", "", pre)), words)
                if art["art"] == "box":
                    self.assertIn("line-height:1;", page)
                    self.assertIn("height:1em;vertical-align:top", pre)
                    self.assertEqual(len({held.display_width(line) for line in words.splitlines()}), 1)
                else:
                    self.assertEqual(words, held.json_tree(json.dumps(tree, ensure_ascii=False)))
                    self.assertIn("&lt;星&gt;", page)
        for invalid in ({"source": '{"a":1}'}, {"data": 1, "source": "1"}):
            with self.assertRaises(ValueError):
                held.make_figure("text-art", art="json-tree", **invalid)

    def test_host_delegates_to_markdown_and_supplies_only_selected_callbacks(self):
        self.assertNotIn("toon", market.fence_renderers())
        codec = SimpleNamespace(loads=Mock())
        callback = Mock(return_value="<p>from Markdown</p>")
        factory = Mock(return_value=callback)
        markdown = SimpleNamespace(
            toon_fence_renderer=factory,
            markdown_to_html=lambda text, *, fence_renderers, **_: fence_renderers["toon"](text),
        )
        with self.assertRaisesRegex(TypeError, "Markdown toon_fence_renderer"):
            market.fence_renderers(toon=codec)
        renderers = market.fence_renderers(markdown=markdown, toon=codec)
        self.assertEqual(set(renderers), {"pswb-blocks", "mathml", "toon"})
        self.assertIs(renderers["toon"], callback)
        factory.assert_called_once()
        self.assertEqual(factory.call_args.args, (codec,))
        options = factory.call_args.kwargs
        self.assertEqual(options["text_renderers"], {"blocks": renderers["pswb-blocks"]})
        self.assertEqual(set(options["value_renderers"]), {"math", "caption", "frame", "montage", "hypothesis", "preview", "document-block"})
        self.assertEqual(options["value_renderers"]["caption"]({"text": "字幕"}),
                         market.caption_html({"text": "字幕"}))
        self.assertEqual(options["value_renderers"]["math"]({"frac": ["x", 2]}),
                         market.mathml_block_html(m.math(m.mfrac("x", 2))))
        self.assertEqual(options["plain_renderer"]('"H"_2"O"'),
                         market.mathml_block_html(m.formula_line('"H"_2"O"')))
        self.assertEqual(options["value_renderers"]["math"]('"H"_2"O"'),
                         market.mathml_block_html(m.formula_line('"H"_2"O"')))
        self.assertIn("<p>from Markdown</p>",
                      market.render_document("source", markdown=markdown, toon=codec))
        callback.assert_called_once_with("source")
        codec.loads.assert_not_called()

    def test_terminal_selection_mirrors_the_page_with_each_owners_text_form(self):
        import pysaiyanweboo as ui
        bare = market.terminal_fence_renderers(width=40)
        self.assertEqual(set(bare), {"mathml", "pswb-blocks"})
        self.assertIs(bare["mathml"], market.mathml_text)
        blocks = '[{"type": "heading", "text": "見出し"}]'
        self.assertEqual(bare["pswb-blocks"](blocks), pagelib.page_fence_text(blocks, width=40))
        # 📜 A pswb-blocks body may be written in TOON too: the same blocks give the same page and terminal text.
        toon_blocks = "[1]{type,text}:\n  heading,見出し\n"
        self.assertEqual(pagelib.page_fence_html(toon_blocks), pagelib.page_fence_html(blocks))
        self.assertEqual(pagelib.page_fence_text(toon_blocks, width=40), pagelib.page_fence_text(blocks, width=40))
        with self.assertRaisesRegex(ValueError, "JSON or TOON text"):
            pagelib.page_fence_html(None)
        self.assertEqual(set(market.terminal_fence_renderers(blocks=False)), {"mathml"})
        drawn = Mock(return_value="drawn")
        ascii_artist = SimpleNamespace(figure_fence_renderer=Mock(return_value=drawn), figure_render=Mock(return_value="fig"),
                                       FIGURE_KINDS=("flow",), FIGURE_SCHEMA="ascii-artist-figure/1")
        factory = Mock(return_value="toon")
        markdown = SimpleNamespace(toon_fence_renderer=factory)
        charts = SimpleNamespace(FIGURE_KINDS=("bar",), figure_fence_text=Mock(return_value="chart"))
        renderers = market.terminal_fence_renderers(markdown=markdown, toon=object(), ascii_artist=ascii_artist,
                                                    dragowing=charts, color=False, width=40)
        self.assertEqual(set(renderers), {"mathml", "pswb-blocks", "ascii-figure", "dragowing-figure", "toon"})
        ascii_artist.figure_fence_renderer.assert_called_once_with("text", width=40)
        options = factory.call_args.kwargs
        self.assertEqual(set(options["text_renderers"]), {"blocks", "flow", "bar"})
        self.assertEqual(options["text_renderers"]["bar"]('{"labels": ["a"]}'), "chart")
        charts.figure_fence_text.assert_called_once_with('{"kind": "bar", "args": {"labels": ["a"]}}',
                                                         width=40, ascii_artist=ascii_artist)
        self.assertEqual(options["text_renderers"]["blocks"](blocks), pagelib.page_fence_text(blocks, width=40))
        self.assertEqual(options["text_renderers"]["flow"]("{}"), "fig")
        ascii_artist.figure_render.assert_called_once_with(
            {"schema": "ascii-artist-figure/1", "kind": "flow", "data": {}}, "text", width=40)
        values = options["value_renderers"]
        self.assertEqual(values["math"]({"frac": [{"sub": ["x", 1]}, 2]}), "x₁/2")
        self.assertEqual(values["math"]('"H"_2"O"'), "H₂O")
        self.assertEqual(options["plain_renderer"]('"H"_2"O"'), "H₂O")
        # The same canonical MathML subtree must retain its grouping in both
        # native fences and the TOON value callback.
        for spec, expected in (
            ({"sup": [{"row": ["a", {"op": "+"}, "b"]}, 2]}, "(a + b)²"),
            ({"sup": [{"frac": ["a", "b"]}, 2]}, "(a/b)²"),
            ({"sup": [{"sup": ["x", 2]}, 3]}, "(x²)³"),
            ({"sup": ["ab", 2]}, "ab²"),
            ({"sup": [{"row": ["a", "b"]}, 2]}, "(ab)²"),
            ({"sqrt": {"row": ["a", "b"]}}, "√(ab)"),
            ({"sqrt": {"sup": ["x", 2]}}, "√(x²)"),
            ({"root": [{"sup": ["x", 2]}, 3]}, "³√(x²)"),
            ({"sqrt": "ab"}, "√ab"),
        ):
            with self.subTest(spec=spec):
                self.assertEqual(bare["mathml"](m.formula(spec)), expected)
                self.assertEqual(values["math"](spec), expected)
        self.assertEqual(values["caption"]({"text": "字幕", "align": "start"}), "🎬 16:9\n字幕\n")
        # A DRAgoWing without a text form keeps its charts as source.
        market.terminal_fence_renderers(markdown=markdown, toon=object(), dragowing=SimpleNamespace(FIGURE_KINDS=("bar",)))
        self.assertIsNone(factory.call_args.kwargs["text_renderers"]["bar"]("{}"))
        with self.assertRaisesRegex(TypeError, "Markdown toon_fence_renderer"):
            market.terminal_fence_renderers(toon=object())
        with self.assertRaisesRegex(ValueError, "conflicting"):
            market.terminal_fence_renderers(markdown=markdown, toon=object(), kinds={"math": print})
        terminal = Mock(return_value="out")
        self.assertEqual(market.render_terminal("# x", markdown=SimpleNamespace(markdown_to_terminal=terminal)), "out")
        self.assertEqual(set(terminal.call_args.kwargs["fence_renderers"]), {"mathml", "pswb-blocks"})

    def test_hypothesis_plan_and_recorded_timeline_share_axis_definitions(self):
        plan = {"title": "変化を比べる", "substance": "A & B", "phenomenon": "<増加>",
                "conditions": "短時間と持続", "criterion": "最大値を比べる",
                "variables": [{"id": "t", "label": "経過", "unit": "min"},
                              {"id": "n", "label": "在庫", "unit": "個"}],
                "arguments": [{"id": "a", "label": "初期量", "value": 0},
                              {"id": "b", "label": "係数", "value": None}]}
        plan["axes"] = {"x": "t", "y": "n"}
        factory = Mock()
        md = SimpleNamespace(toon_fence_renderer=factory)
        outputs = []
        for register in (market.fence_renderers, market.terminal_fence_renderers):
            register(markdown=md, toon=object())
            draw = factory.call_args.kwargs["value_renderers"]["hypothesis"]
            outputs.append(draw(plan))
            with self.assertRaisesRegex(ValueError, "conflicting"):
                register(markdown=md, toon=object(), kinds={"hypothesis": print})
        html, text = outputs
        self.assertIn("A &amp; B", html)
        self.assertIn("&lt;増加&gt;", html)
        self.assertIn("<増加>", text)
        for out in outputs:
            for item in ("変化を比べる", "仮説物質", "仮説現象", "比較条件", "検証基準",
                         "横軸", "経過 (min)", "縦軸", "在庫 (個)", "未設定", "0"):
                self.assertIn(item, out)
            self.assertNotIn("dragowing-figure", out)
        cases = {"A": [{"t": 0, "n": 0}]}
        provider = Mock(return_value={"chart": {"title": "在庫"}, "terminal": [{"frames": []}]})
        records = market.hypothesis_records(plan, timeline=provider, cases=cases)
        provider.assert_called_once_with(cases, x="t", x_label="経過", x_unit="min", y="n", label="在庫", unit="個")
        self.assertEqual(records, market.hypothesis_records(plan) + [
            {"multi-series": {"title": "在庫"}}, {"terminal": {"frames": []}}])
        for bad in ({"solver": "call"}, {"variables": plan["variables"] * 2},
                    {"axes": {"x": "t", "y": "a"}}, {"axes": {"x": "n", "y": "n"}},
                    {"title": "a\x1b[31m"}, {"arguments": [{"id": "k", "label": "k", "value": float("nan")}]},
                    {"arguments": [{"id": "n", "label": "N"}]}, {"variables": []}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                market.hypothesis_records(plan | bad, timeline=provider, cases=cases)
        self.assertEqual(provider.call_count, 1)
        with self.assertRaises(ValueError):
            market.hypothesis_records(plan, cases=cases)

    def test_caption_text_keeps_runs_alignment_and_the_page_checks(self):
        value = {"runs": [{"text": "注意", "tone": "red", "size": "large"}, {"text": " 本文\n二行目"}], "align": "end"}
        self.assertEqual(market.caption_text(value, color=False, width=12),
                         "🎬 16:9\n   注意 本文\n      二行目\n")
        self.assertIn("\x1b[1;31m注意\x1b[0m", market.caption_text(value, width=12))
        with self.assertRaisesRegex(ValueError, "caption"):
            market.caption_text({"text": "x", "surface": "neon"})
        with self.assertRaisesRegex(ValueError, "image requires"):
            market.caption_text({"text": "x", "image": "a.png"})

    def test_document_block_uses_one_checked_style_without_altering_source(self):
        md = SimpleNamespace(markdown_to_html=Mock(return_value="<p>本文</p>"),
                             markdown_to_terminal=Mock(return_value="本文"))
        prose = "**本文**"
        value = {"id": "chapter-1", "text": prose,
                 "appearance": {"color": "#AA3377", "font": "Yu Mincho", "size": 22,
                                "bold": False, "italic": True}}
        html = market.document_block_html(value, markdown=md)
        self.assertIn('data-document-block="chapter-1"', html)
        self.assertIn("font-size:22px;color:#aa3377;font-weight:normal;font-style:italic", html)
        md.markdown_to_html.assert_called_once()
        self.assertEqual((md.markdown_to_html.call_args.args, md.markdown_to_html.call_args.kwargs["raw_html"]), ((prose,), False))
        baseline = market.document_block_html({"id": "other", "text": prose}, markdown=md)
        self.assertIn("Meiryo", baseline)
        self.assertNotIn("color:", baseline)
        self.assertEqual(market.document_block_text(value, markdown=md, color=False), "本文")
        md.markdown_to_terminal.assert_called_once_with(prose, color=False, width=80, **market.prose_options(terminal=True))
        self.assertEqual(value["appearance"]["color"], "#AA3377")
        for patch in ({"font": "x'; color: red"}, {"size": True}, {"size": 513},
                      {"color": "#AA3377\n"}, {"italic": "yes"}, {"extra": 1}):
            with self.subTest(patch=patch), self.assertRaises((TypeError, ValueError)):
                market.document_block(value | {"appearance": patch})

    def test_prose_blocks_mode_shares_native_table_and_rejects_page_operations(self):
        from html import escape
        from pswlib import shared
        def dispatch(codec, *, text_renderers, value_renderers, plain_renderer):
            self.assertFalse(text_renderers)
            return value_renderers["blocks"]
        inline = Mock(side_effect=lambda text, **_: escape(text))
        md = SimpleNamespace(toon_fence_renderer=dispatch, markdown_inline_to_html=inline)
        selected = market.fence_renderers(markdown=md, toon=object(), blocks="prose")
        self.assertEqual(set(selected), {"mathml", "toon"})
        blocks = [
            {"type": "text", "text": "本文<iframe>"},
            {"type": "table", "headers": ["量", "値"], "caption": "結果",
             "rows": [["圧力", 101325], ["周波数", None], ["<img src=x onerror=x>", "0.5 s"]]},
        ]
        shown = selected["toon"](blocks)
        self.assertEqual(shown, pagelib.page_fragment(blocks))
        self.assertIn('<div class="ui-shell-scroll" data-ui-scroll="table"', shown)
        self.assertEqual(market.scroll_markdown_tables(shown), shown)
        self.assertEqual(shown.count('data-ui-scroll="table"'), 1)
        self.assertIn('@media print{', market.table_scroll_css())
        self.assertIn('{overflow:visible}', market.table_scroll_css())
        self.assertIn("<td>101325</td>", shown)
        self.assertIn("&lt;iframe&gt;", shown)
        self.assertIn("&lt;img src=x onerror=x&gt;", shown)
        self.assertNotIn("<iframe", shown)
        self.assertNotIn("<img", shown)
        self.assertTrue(all(call.kwargs["links"] is False for call in inline.call_args_list))
        for bad in (
            {"type": "search", "action": "/"},
            {"type": "tool-screen", "html": "<iframe>"},
            {"type": "screen", "blocks": []},
            {"type": "params", "buttons": []},
            {"type": "image", "src": "https://example.invalid/x.png"},
            {"type": "card", "blocks": blocks},
            {"type": "text", "text": "x", "html": "<iframe>"},
            {"type": "text", "text": "x", "onclick": "evil()"},
            {"type": "table", "headers": ["量"], "rows": [[1, 2]]},
            {"type": "table", "headers": ["量"], "rows": [{"html": "x"}]},
            {"type": "table", "headers": ["量"], "rows": [[{"html": "x"}]]},
            {"type": []}, {"type": "text", "text": "x\x00y"},
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                selected["toon"]([blocks[0], bad])
        with self.assertRaises(ValueError):
            shared.prose_blocks_html([blocks[0]] * 501)
        with self.assertRaises(ValueError):
            market.fence_renderers(markdown=md, toon=object(), blocks="prose", kinds={"blocks": print})

    def test_lightweight_selection_never_imports_the_page_host(self):
        code = r'''
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from pswlib import render_market as market
assert set(market.fence_renderers(blocks=False)) == {"mathml"}
from html import escape
def prose_dispatch(codec, *, text_renderers, value_renderers, plain_renderer):
    assert not text_renderers
    return value_renderers["blocks"]
from types import SimpleNamespace
render = market.fence_renderers(markdown=SimpleNamespace(toon_fence_renderer=prose_dispatch,
    markdown_inline_to_html=lambda text, **options: escape(text)), blocks="prose", toon=object())["toon"]
assert "<td>0.5 s</td>" in render([{"type": "table", "headers": ["値"], "rows": [["0.5 s"]]}])
assert "pswlib.page" not in sys.modules and "pswlib.parts" not in sys.modules
assert "<mfrac>" in market.mathml_block_html(market.formula({"frac": ["x", 2]}))
from types import SimpleNamespace
def dispatch(codec, *, text_renderers, value_renderers, plain_renderer):
    assert not text_renderers
    return value_renderers["caption"]
live = market.fence_renderers(
    markdown=SimpleNamespace(toon_fence_renderer=dispatch), toon=object(), blocks=False)
assert set(live) == {"mathml", "toon"}
assert live["toon"]({"text": "字幕", "surface": "band"}) == market.caption_html(
    {"text": "字幕", "surface": "band"})
assert ".ui-caption" in market.caption_css()

spec = {"sup": [{"row": ["a", {"op": "+"}, "b"]}, 2]}
terminal = market.terminal_fence_renderers(blocks=False)
assert terminal["mathml"](market.formula(spec)) == "(a + b)²"
assert terminal["mathml"](market.formula({"sqrt": {"row": ["a", "b"]}})) == "√(ab)"
assert terminal["mathml"](market.formula({"root": [{"sup": ["x", 2]}, 3]})) == "³√(x²)"

assert "pysaiyanweboo" not in sys.modules
assert not (Path(sys.argv[1]) / "pysaiyanweboo.py").exists()
'''
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "pswlib"
            target.mkdir()
            for name in ("render_market.py", "interactive_preview.py", "shared.py", "assets.py"):
                (target / name).write_bytes((ROOT / "pswlib" / name).read_bytes())
            (target / "assets").mkdir()
            shutil.copyfile(ROOT / "pswlib/assets/words.toon", target / "assets/words.toon")
            held = Path(directory) / "ironlib"                    # 🏷 Ironmate's modules, under their own names beside pswlib
            held.mkdir()
            # 📖 mathml.py reads TaxOntOy's table of written forms (math-notation.toon) with Ironmate's TOON reader
            for name in ("html_structure.py", "mathml.py", "json_structure.py", "math-notation.toon"):
                (held / name).write_bytes((ROOT / "vendor/ironlib" / name).read_bytes())
            shutil.copytree(ROOT / "vendor/toon_format", Path(directory) / "toon_format")
            result = cli_args.run_cli("-c", code, directory,
                                      python_options=("-I", "-S"), cwd=directory)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_conflicting_provider_names_are_rejected_before_dispatch(self):
        markdown = SimpleNamespace(toon_fence_renderer=Mock())
        ascii_artist = SimpleNamespace(FIGURE_KINDS=("bar",), figure_fence_html=Mock())
        dragowing = SimpleNamespace(FIGURE_KINDS=("bar", "graph"), figure_fence_html=Mock())
        with self.assertRaisesRegex(ValueError, "conflicting TOON figure names"):
            market.fence_renderers(markdown=markdown, toon=object(),
                                   ascii_artist=ascii_artist, dragowing=dragowing)
        markdown.toon_fence_renderer.assert_not_called()
        ascii_artist.figure_fence_html.assert_not_called()
        dragowing.figure_fence_html.assert_not_called()


    def test_caller_kinds_join_the_value_renderers_and_never_replace_a_provider(self):
        callback = Mock(return_value="<p>dispatched</p>")
        factory = Mock(return_value=callback)
        markdown = SimpleNamespace(toon_fence_renderer=factory)
        simulation = Mock(return_value="<figure>run</figure>")
        renderers = market.fence_renderers(markdown=markdown, toon=object(), blocks=False,
                                           kinds={"ffss": simulation})
        values = factory.call_args.kwargs["value_renderers"]
        self.assertEqual(set(values), {"math", "caption", "frame", "montage", "ffss", "document-block"})
        self.assertIs(values["ffss"], simulation)
        self.assertIs(renderers["toon"], callback)
        for bad in ({"math": simulation}, {"caption": simulation}, {"frame": simulation}, {"montage": simulation}, {"": simulation},
                    {"ffss": "not callable"}):
            with self.assertRaises(ValueError, msg=bad):
                market.fence_renderers(markdown=markdown, toon=object(), blocks=False, kinds=bad)
        with self.assertRaisesRegex(ValueError, "kinds require TOON"):
            market.fence_renderers(kinds={"ffss": simulation})
        dragowing = SimpleNamespace(FIGURE_KINDS=("bar", "graph"), figure_fence_html=Mock())
        with self.assertRaisesRegex(ValueError, "conflicting TOON figure names"):
            market.fence_renderers(markdown=markdown, toon=object(), blocks=False,
                                   dragowing=dragowing, kinds={"graph": simulation})
        simulation.assert_not_called()


    def test_named_frame_resolves_markdown_prose_only_when_selected(self):
        md = SimpleNamespace(toon_fence_renderer=lambda codec, **kw: kw["value_renderers"]["frame"])
        page = market.fence_renderers(markdown=md, toon=object(), blocks=False)["toon"]
        self.assertIn("<mfrac>", page({"border": 2, "math": {"frac": ["x", 2]}}))
        # No Markdown renderer is needed for registration or a provider block.
        # But Markdown prose must still go through its real selected owner.
        with self.assertRaises(AttributeError):
            page({"border": 2, "markdown": "**本文**"})
        md.markdown_to_html = Mock(return_value="<strong>本文</strong>")
        self.assertIn("<strong>本文</strong>", page({"border": 2, "markdown": "**本文**"}))
        md.markdown_to_html.assert_called_once_with("**本文**", **market.prose_options())

    def test_frame_only_decorates_one_checked_block(self):
        md = SimpleNamespace(toon_fence_renderer=lambda codec, **kw: kw["value_renderers"]["frame"],
                             markdown_to_html=Mock(return_value="<p>本文</p>"))
        options = dict(markdown=md, toon=object(), blocks=False)
        page = market.fence_renderers(**options)["toon"]
        terminal = market.terminal_fence_renderers(**options)["toon"]
        spec = {"image": "/assets/a.png", "slice": [4, 8, 6, 10], "repeat": "repeat", "fill": True}
        html = page(dict(spec, markdown="本文"))
        self.assertIn("border-width:4px 8px 6px 10px;border-image:url(/assets/a.png) 4 8 6 10 fill repeat", html)
        self.assertIn("<p>本文</p>", html)
        value = dict(spec, math={"frac": ["x", 2]})
        self.assertIn("<mfrac>", page(value))
        self.assertEqual(terminal(value), "x/2")
        for bad in ({"image": "//host/x.png"}, {"image": "a.png);color:red;/*"}, {"image": "https://host/x.png"},
                    {"image": "data:image/svg+xml;base64,AAAA"}, {"slice": True}, {"slice": [0]}, {"slice": 65},
                    {"slice": [1]*5}, {"repeat": "round;display:none"}, {"fill": 1}, {"markdown": "extra"}):
            for render in (page, terminal):
                with self.assertRaises(ValueError, msg=bad):
                    render(value | bad)
        for body in ({}, {"frame": value}, {"montage": {}}, {"unknown": {}}, {"markdown": " "}):
            with self.assertRaises(ValueError):
                page(spec | body)

    def test_a_face_mood_is_resolved_by_the_hosts_vocabulary(self):
        from pswlib import render_market as market
        import pysaiyanweboo as ui
        words = {"号泣": "😭", "お祝い": "🥳"}
        asked = []

        def moods(word):
            asked.append(word)
            if word not in words:
                raise ValueError(f"no face is tied to {word!r}")
            return words[word]
        body = json.dumps([{"type": "face", "mood": "号泣", "wear": ["hat"]}, {"type": "card", "title": "t", "blocks": [{"type": "face", "mood": "お祝い"}]},
                           {"type": "face", "expression": "happy"}], ensure_ascii=False)
        html = market.fence_renderers(moods=moods)["pswb-blocks"](body)
        self.assertEqual(asked, ["号泣", "お祝い"])
        self.assertIn(round_face.round_face_html(expression="cry", wear=["hat"]), html)
        self.assertIn(round_face.round_face_html(emoji="🥳"), html)
        self.assertIn(round_face.round_face_html(expression="happy"), html)
        text = market.terminal_fence_renderers(moods=moods, color=False)["pswb-blocks"](body)
        self.assertIn("😭🎩", text)
        self.assertIn("🥳", text)
        self.assertIs(market.fence_renderers()["pswb-blocks"], pagelib.page_fence_html)                # no vocabulary: the renderer as it is
        with self.assertRaises(ValueError):
            market.fence_renderers()["pswb-blocks"](body)                                         # and a mood is an unknown field
        for bad in ([{"type": "face", "mood": "むずむず"}], [{"type": "face", "mood": "号泣", "emoji": "😭"}],
                    [{"type": "face", "mood": "号泣", "expression": "cry"}]):
            with self.subTest(blocks=bad):
                with self.assertRaises(ValueError):
                    market.fence_renderers(moods=moods)["pswb-blocks"](json.dumps(bad, ensure_ascii=False))

    def test_a_head_marked_by_a_figure_gets_the_round_face(self):
        from pswlib import render_market as market
        import pysaiyanweboo as ui
        slot = '<g class="aa-mock-face" transform="translate(0.35 -2.66) scale(0.22)">'
        drawn = market._round_faces('<svg>' + slot + '<circle vector-effect="non-scaling-stroke" r="1"/></g>'
                                    '<circle vector-effect="non-scaling-stroke" cx="1" cy="1" r="1"/></svg>')
        self.assertEqual(drawn, '<svg>' + slot + '<g transform="scale(0.011364) translate(-130 -130)" stroke="none">'
                         + round_face.round_face_shapes() + '</g></g><circle vector-effect="non-scaling-stroke" cx="1" cy="1" r="1"/></svg>')
        self.assertEqual(drawn.count('class="ui-face-eye"'), 2)
        plain = '<svg><circle r="1"/></svg>'
        self.assertIs(market._round_faces(plain), plain)
        painted = market._round_faces('<svg><g class="aa-mock-face" transform="scale(2)" style="--face-head:#93c5fd;--face-mouth:#B91C1C">'
                                      '<circle r="1"/></g></svg>')
        self.assertIn(round_face.round_face_shapes(colors={"head": "#93c5fd", "mouth": "#B91C1C"}), painted)
        self.assertIn('class="ui-face-head" cx="130" cy="130" r="88" fill="#93c5fd"', painted)
        self.assertIn('stroke="#B91C1C"', painted)
        self.assertIn('class="ui-face-eye" cx="98" cy="112" r="16" fill="#ffffff"', painted)   # an unnamed part keeps its default
        self.assertEqual(round_face.round_face_shapes(colors={}), round_face.round_face_shapes())
        for bad in ({"hair": "#000000"}, {"head": "red"}, {"head": "#fff"}, {"head": '#000000" onload="x'}):
            with self.subTest(colors=bad):
                with self.assertRaises(ValueError):
                    round_face.round_face_shapes(colors=bad)
        with self.assertRaises(ValueError):
            market._round_faces('<g class="aa-mock-face" transform="scale(1)" style="--face-hair:#000000"><circle r="1"/></g>')
        dressed = market._round_faces('<g class="aa-mock-face" transform="scale(1)" data-wear="glasses hat-left" '
                                      'style="--face-hat:#065f46"><circle r="1"/></g>')
        self.assertIn(round_face.round_face_shapes(wear=["glasses", "hat-left"], colors={"hat": "#065f46"}), dressed)
        with self.assertRaises(ValueError):
            market._round_faces('<g class="aa-mock-face" transform="scale(1)" data-wear="scarf"><circle r="1"/></g>')
        looking = market._round_faces('<g class="aa-mock-face" transform="scale(1)" data-wear="look-sleepy mouth-open mask hat-left">'
                                      '<circle r="1"/></g>')
        self.assertIn(round_face.round_face_shapes(expression="sleepy", mouth="open", wear=["mask", "hat-left"]), looking)
        plain = market._round_faces('<g class="aa-mock-face" transform="scale(1)" data-wear="eyes-oval mouth-none cheeks-none" '
                                    'style="--face-head:#83deed;--face-eyes:#172f40"><circle r="1"/></g>')
        self.assertIn(round_face.round_face_shapes(eyes="oval", mouth="none", cheeks="none",
                                           colors={"head": "#83deed", "eyes": "#172f40"}), plain)
        shaped = market._round_faces('<g class="aa-mock-face" transform="scale(1)" data-wear="shape-heart monocle"><circle r="1"/></g>')
        self.assertIn('<path class="ui-face-head" d="M 130 218', shaped)
        self.assertIn('data-wear="monocle"', shaped)
        ball = market._round_faces('<g class="aa-mock-face" transform="scale(1)" data-wear="style-solid look-happy"><circle r="1"/></g>')
        self.assertIn(round_face.round_face_shapes(expression="happy", style="solid"), ball)
        for names in ("look-angry", "eyes-laser", "look-happy look-sad", "style-kaomoji"):
            with self.subTest(names=names):
                with self.assertRaises(ValueError):
                    market._round_faces(f'<g class="aa-mock-face" transform="scale(1)" data-wear="{names}"><circle r="1"/></g>')

    def test_frame_emphasises_a_block_with_a_line_shadow_or_background_and_no_image(self):
        """A frame needs no image: a plain border, a corner, a named shadow, a (see-through) background and padding are
        checked values turned into exactly those declarations. The terminal keeps the block's own text."""
        md = SimpleNamespace(toon_fence_renderer=lambda codec, **kw: kw["value_renderers"]["frame"],
                             markdown_to_html=Mock(return_value="<p>本文</p>"))
        options = dict(markdown=md, toon=object(), blocks=False)
        page = market.fence_renderers(**options)["toon"]
        terminal = market.terminal_fence_renderers(**options)["toon"]
        start = 'style="box-sizing:border-box;max-width:100%;overflow-wrap:anywhere;overflow-x:auto;'
        self.assertIn(start + 'border:2px solid currentColor;padding:16px"', page({"border": 2, "markdown": "本文"}))
        full = page({"border": 4, "line": "dashed", "color": "#C0392B", "radius": 8, "shadow": "lifted",
                     "background": "#FFF8E180", "padding": 24, "markdown": "本文"})
        self.assertIn(start + "border:4px dashed #C0392B;border-radius:8px;box-shadow:0 8px 24px rgba(0,0,0,.24);"
                      'background:#FFF8E180;padding:24px"', full)
        self.assertIn(start + 'box-shadow:0 2px 8px rgba(0,0,0,.16);padding:16px"', page({"shadow": "soft", "markdown": "本文"}))
        self.assertIn(start + 'background:#fff;padding:0px"', page({"background": "#fff", "padding": 0, "markdown": "本文"}))
        pictured = page({"image": "/assets/a.png", "slice": 8, "shadow": "hard", "radius": 16, "markdown": "本文"})
        self.assertIn("border-image:url(/assets/a.png) 8 round;border-radius:16px;box-shadow:8px 8px 0 rgba(0,0,0,.32)\"", pictured)
        self.assertEqual(terminal({"border": 2, "shadow": "soft", "math": {"frac": ["x", 2]}}), "x/2")
        for bad in ({"border": 17}, {"border": True}, {"border": 2, "line": "wavy"}, {"border": 2, "color": "red"},
                    {"border": 2, "color": "#12345"}, {"border": 2, "color": "#fff;display:none"}, {"line": "dashed"},
                    {"color": "#000000"}, {"radius": 65}, {"radius": 8}, {"border": 0}, {"shadow": "glow"}, {"shadow": ["soft"]},
                    {"background": "url(x)"}, {"background": "transparent"}, {"padding": -1}, {"shadow": "none"},
                    {"border": 2, "repeat": "round"}, {"border": 2, "fill": True}, {}):
            for render in (page, terminal):
                with self.assertRaises(ValueError, msg=bad):
                    render(bad | {"markdown": "本文"})
        for bad in ({"border": 2}, {"line": "solid"}, {"color": "#000000"}):
            with self.assertRaises(ValueError, msg=bad):
                page({"image": "/assets/a.png", "slice": 8, "markdown": "本文"} | bad)

    def test_montage_places_named_blocks_with_their_owners_and_refuses_strays(self):
        factory = Mock(side_effect=lambda codec, *, text_renderers, value_renderers, plain_renderer: (text_renderers, value_renderers))
        markdown = SimpleNamespace(toon_fence_renderer=factory)
        drawn = []
        def chart(body):
            drawn.append(json.loads(body))
            return '<figure class="dragowing-figure">chart</figure>'
        dragowing = SimpleNamespace(FIGURE_KINDS=("graph",), figure_fence_html=chart)
        simulation = Mock(return_value="<p>run</p>")
        texts, values = market.fence_renderers(markdown=markdown, toon=object(), blocks=False,
                                               dragowing=dragowing, kinds={"ffss": simulation})["toon"]
        montage = {"title": "ネットワーク", "columns": 2, "items": [
            {"tag": "L2", "graph": {"nodes": ["a"]}, "caption": {"text": "字幕"}},
            {"ffss": {"run": 1}}, {"math": {"frac": ["x", 2]}}]}
        page = values["montage"](montage)
        self.assertTrue(page.startswith('<figure class="ui-montage" style="--ui-montage-cols:2"><figcaption>ネットワーク'))
        self.assertEqual(page.count('<article class="ui-card">'), 3)
        self.assertIn('<header><span class="ui-tag">L2</span></header><figure class="dragowing-figure">chart</figure>'
                      + market.caption_html({"text": "字幕"}), page)
        self.assertEqual(drawn, [{"kind": "graph", "args": {"nodes": ["a"]}}])
        simulation.assert_called_once_with({"run": 1})
        self.assertIn(market.mathml_block_html(m.math(m.mfrac("x", 2))), page)
        self.assertIn(".ui-montage-grid{", market.fragment_css(page))
        self.assertNotIn(".ui-montage-grid{", market.fragment_css("<p>x</p>"))
        # Its classes are its own: no PSWB component (the fixed bottom .ui-sheet, the records .ui-board) styles them too.
        self.assertNotIn(".ui-montage", (ROOT / "pysaiyanweboo.py").read_text(encoding="utf-8"))
        tag = values["montage"]({"items": [{"tag": "<b>", "math": {"frac": ["x", 2]}}]})
        self.assertIn('<span class="ui-tag">&lt;b&gt;</span>', tag)
        self.assertIn("--ui-montage-cols:3", tag)
        for bad in (
            [], {"items": []}, {"items": [{}] * 17}, {"items": [{"tag": "L2"}]},
            {"items": [{"montage": {"items": [{"math": {}}]}}]}, {"items": [{"unknown": {}}]},
            {"items": [{"math": {}, "caption": {}, "ffss": {}, "graph": {}}]},
            {"items": [{"math": {"frac": ["x", 2]}}], "columns": 5},
            {"items": [{"math": {"frac": ["x", 2]}}], "title": " "},
            {"items": [{"math": {"frac": ["x", 2]}, "tag": "x" * 25}]},
            {"items": [{"math": {"frac": ["x", 2]}}], "style": "x"},
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                values["montage"](bad)

    def test_montage_text_numbers_cards_and_keeps_blocks_without_a_text_form(self):
        factory = Mock(side_effect=lambda codec, *, text_renderers, value_renderers, plain_renderer: value_renderers)
        markdown = SimpleNamespace(toon_fence_renderer=factory)
        dragowing = SimpleNamespace(FIGURE_KINDS=("graph",))
        values = market.terminal_fence_renderers(markdown=markdown, toon=object(), blocks=False,
                                                 dragowing=dragowing, color=False, width=40)["toon"]
        text = values["montage"]({"title": "動き", "items": [
            {"tag": "L2", "graph": {"nodes": ["a"]}}, {"math": {"frac": ["x", 2]}}]})
        self.assertEqual(text, '🗂 動き\n── ① [L2] ──\n{"graph": {"nodes": ["a"]}}\n── ② ──\nx/2\n')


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
import pswlib   # 🏷 finds the held ironlib (vendor/ironlib)
from ironlib import mathml as m
from pswlib import render_market as market

for module, path in ((toon, staged / "toon-format/toon-python/src/toon_format/__init__.py"),
                     (md, staged / "markdown/markdown.py"),
                     (aa, staged / "ascii_artist/ascii_artist.py"),
                     (dw, staged / "DRAgoWing/dragowing.py"),
                     (bp, staged / "BlueProbe/blueprobe.py"),
                     (ui, root / "pysaiyanweboo.py"),
                     (m, root / "vendor/ironlib/mathml.py"),
                     (market, root / "pswlib/render_market.py")):
    assert Path(module.__file__).resolve() == path
'''


@unittest.skipUnless(SOURCES, "explicit RenderMarket source fixture not staged")
class ToonProviderIntegrationTests(unittest.TestCase):
    def test_locked_text_art_named_toon_reaches_same_provider_as_native(self):
        # This is the installed PSWB provider, not the older staged
        # upstream fixture. Markdown decodes the named TOON tree.
        code = _IMPORTS + r'''
from pswlib import ascii_artist as held
assert Path(held.__file__).resolve() == root / "pswlib/ascii_artist.py"
options = dict(markdown=md, toon=toon, ascii_artist=held)
data = {"本": {"題": "<星>", "貸出中": False, "日": None}, "棚": [1, "01", 0.25]}
html_renderer = market.fence_renderers(**options)
terminal = market.terminal_fence_renderers(color=False, width=80, **options)
for art in (dict(art="json-tree", data=data), dict(art="box", text="日本語\nＡBC", box_title="箱")):
    figure = held.make_figure("text-art", **art)
    named = toon.dumps({"text-art": art})
    native = json.dumps(figure, ensure_ascii=False)
    assert html_renderer["toon"](named) == html_renderer["ascii-figure"](native) == held.figure_html(figure)
    assert terminal["toon"](named) == terminal["ascii-figure"](native) == held.figure_text(figure)
for invalid in ({"source": '{"a":1}'}, {"data": 1, "source": "1"}):
    try:
        html_renderer["toon"](toon.dumps({"text-art": {"art": "json-tree", **invalid}}))
    except ValueError:
        pass
    else:
        raise AssertionError("obsolete encoded JSON source accepted")
'''
        compile(code, "<locked-text-art-toon>", "exec")
        result = cli_args.run_cli("-c", code, str(ROOT), str(Path(SOURCES).resolve()),
                                  python_options=("-I", "-S"), cwd=ROOT, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_tabular_expansion_stops_before_renderer(self):
        code = _IMPORTS + r'''
from types import SimpleNamespace
from unittest.mock import Mock

renderer = Mock(return_value="<p>unexpected dispatch</p>")
render = market.fence_renderers(
    markdown=md, toon=toon, ascii_artist=SimpleNamespace(figure_fence_html=renderer,
        FIGURE_KINDS=("diagram",), FIGURE_SCHEMA="ascii-artist-figure/1"),
)["toon"]
# A compact nested header repeats an object tree for every row. The second
# source repeats a long key instead; its object count fits but JSON bytes do not.
nested = ("diagram[512]{" + "x{" * 50 + "v" + "}" * 50
          + "}:\n" + "\n".join(["  1"] * 512))
long_key = ("diagram[128]{" + "x" * 4096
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
small = "math:\n  frac[2]: x,2"
assert render(small) == market.mathml_block_html(m.math(m.mfrac("x", 2)))
print("both official-codec expansion cases rejected before dispatch")
'''
        compile(code, "<render-market-toon-expansion>", "exec")
        result = cli_args.run_cli("-c", code, str(ROOT), str(Path(SOURCES).resolve()),
                                  python_options=("-I", "-S"), cwd=ROOT, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_hypothesis_toon_matches_portable_blocks_without_results(self):
        code = _IMPORTS + r'''
body = """hypothesis:
  title: 条件ごとの減少を比べる
  phenomenon: 残量の推移
  variables[2]{id,label,unit}:
    t,経過時間,min
    n,残量,個
  arguments[2]{id,label,value,unit}:
    start,開始,0,min
    end,終了,null,min
  axes:
    x: t
    y: n"""
plan = toon.loads(body, strict=True)["hypothesis"]
plain, = market.hypothesis_records(plan)
source = md.code_block(body, "toon")
portable = md.code_block(toon.dumps(plain), "toon")
kw = dict(markdown=md, toon=toon, ascii_artist=aa, dragowing=dw)
page = market.render_document(source, **kw)
assert page == market.render_document(portable, **kw)
tree = bp.HtmlTree(page)
assert len(tree.css("main table")) == 2
assert not tree.css("main figure") and not tree.css("main script")
for color in (True, False):
    text = market.render_terminal(source, **kw, color=color)
    assert text == market.render_terminal(portable, **kw, color=color)
    assert all(v in text for v in ("経過時間 (min)", "残量 (個)", "未設定", "開始"))
'''
        result = cli_args.run_cli("-c", code, str(ROOT), str(Path(SOURCES).resolve()),
                                  python_options=("-I", "-S"), cwd=ROOT, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_handwritten_math_and_machine_authored_roundtrip(self):
        code = _IMPORTS + r'''
cases = [
    ("math:\n  frac[2]: x,2", {"frac": ["x", 2]},
     m.math(m.mfrac("x", 2))),
    ("math:\n  frac[2]:\n    - sub[2]: x,1\n    - 2",
     {"frac": [{"sub": ["x", 1]}, 2]}, m.math(m.mfrac(m.msub("x", 1), 2))),
    ("math:\n  matrix[2]:\n    - [2]: 1,0\n    - [2]: 0,1",
     {"matrix": [[1, 0], [0, 1]]}, m.math(m.matrix([[1, 0], [0, 1]]))),
]
renderers = market.fence_renderers(markdown=md, toon=toon)
handwritten, generated, native = [], [], []
for source, value, mathml in cases:
    envelope = {"math": value}
    assert toon.loads(source, strict=True) == envelope
    encoded = toon.dumps(envelope)
    assert toon.loads(encoded, strict=True) == envelope
    assert renderers["toon"](source) == market.mathml_block_html(mathml)
    assert renderers["toon"](encoded) == renderers["toon"](source)
    handwritten.append(md.code_block(source, "toon"))
    generated.append(md.code_block(encoded, "toon"))
    native.append(md.code_block(mathml, "mathml"))
for line in ('"H"_2"O"', "x_1/2", "v_T = sqrt(v_0^2 - 4*g*R)", "k = ln(2)/T", "N = N_0*e^-t/T1 + 1.5×10⁻³", '500*~~"mg"~~'):
    assert renderers["toon"](line) == market.mathml_block_html(m.formula_line(line))
    assert market.terminal_fence_renderers(markdown=md, toon=toon)["toon"](line) == m.mathml_text(m.formula_line(line))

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

    folded_source = md.details("数式の詳細", handwritten[0])
    folded = bp.HtmlTree(market.render_document(folded_source, **options))
    assert len(folded.css("main details math mfrac")) == 1
    assert not folded.css("main details pre")
    terminal = market.render_terminal(folded_source, markdown=md, toon=toon, color=False)
    assert "数式の詳細" in terminal and "x" in terminal and "2" in terminal and "frac[2]" not in terminal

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
renderers = market.fence_renderers(markdown=md, toon=toon, ascii_artist=aa, dragowing=dw)
toon_fences, json_fences = [], []
for name, value, native_name, record in (("blocks", blocks, "pswb-blocks", blocks),
    ("flow", figure["data"], "ascii-figure", figure),
    ("bar", chart["args"], "dragowing-figure", chart)):
    document = {name: value}
    encoded = toon.dumps(document)
    assert toon.loads(encoded, strict=True) == document
    native = json.dumps(record, ensure_ascii=False, allow_nan=False)
    assert renderers["toon"](encoded) == renderers[native_name](native), name
    toon_fences.append(md.code_block(encoded, "toon"))
    json_fences.append(md.code_block(native, native_name))

# Every existing schematic kind uses the same owner; the compact authoring
# record drops machine metadata even for a panel's child figures and axes.
from copy import deepcopy

def named(spec):
    data = deepcopy(spec["data"])
    if spec["kind"] == "axis":
        data.pop("schema")
    if spec["kind"] == "panel":
        data["figures"] = [named(child) for child in data["figures"]]
    return {spec["kind"]: data}

for kind in aa.FIGURE_KINDS:
    record = aa.figure_template(kind)
    before = deepcopy(record)
    compact = named(record)
    assert "schema" not in toon.dumps(compact)
    assert renderers["toon"](toon.dumps(compact)) == aa.figure_html(record), kind
    assert record == before

for theme in ("modern", "github-like"):
    options = dict(markdown=md, toon=toon, ascii_artist=aa, dragowing=dw, theme=theme)
    page = market.render_document("\n\n".join(toon_fences), **options)
    assert page == market.render_document("\n\n".join(json_fences), **options)
    tree = bp.HtmlTree(page)
    assert [node.text() for node in tree.css("main .ui-stat-value")] == ["3", "0"]
    assert len(tree.css("main figure.ui-flow")) == 1
    assert len(tree.css("main figure.dragowing-figure svg[role=img][aria-label]")) == 1
    assert not tree.css("script") and not tree.css("main pre")

    # TOON and native chart fences must share one sequence, including cards.
    from pswlib.browser import mount_html
    def mount_figure(spec, *, div_id):
        return mount_html("div", id=div_id, module="./assets/plotly.js", entry="newPlot",
                          args=(spec["data"], spec.get("layout", {}), spec.get("config", {})),
                          attrs={"class": "ui-panel"})
    options = dict(markdown=md, toon=toon, dragowing=dw, theme=theme, figure_renderer=mount_figure)
    encoded, native = toon_fences[-1], json_fences[-1]
    page = market.render_document(encoded, cards=[("A", encoded), ("B", native)], **options)
    assert page == market.render_document(native, cards=[("A", native), ("B", native)], **options)
    tree = bp.HtmlTree(page)
    ids = [node.attributes.get("id") for node in tree.css("main div.ui-panel")]
    assert ids == ["market-figure-1", "market-figure-2", "market-figure-3"], ids
    assert not tree.css("figure.dragowing-figure img") and not tree.css("figure.dragowing-figure svg")
    scripts = tree.css("script")
    assert len(scripts) == 3
    assert all(node.attributes.get("type") == "module" and
               "./assets/plotly.js" in node.text() and 'provider["newPlot"]' in node.text()
               for node in scripts)
    assert not any(node.attributes.get("src") for node in scripts)
    fresh = bp.HtmlTree(market.render_document(encoded, **options))
    assert len(fresh.css("#market-figure-1")) == 1
    assert not fresh.css("#market-figure-2")
print("three native routes and document-scoped interactive IDs agree")
'''
        compile(code, "<render-market-toon-native>", "exec")
        result = cli_args.run_cli("-c", code, str(ROOT), str(Path(SOURCES).resolve()),
                                  python_options=("-I", "-S"), cwd=ROOT, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_terminal_draws_the_same_document_with_the_same_owners(self):
        code = _IMPORTS + r'''
figure = aa.make_figure("flow", title="入力から表示へ",
                        sources=[{"title": "TOON", "note": "構造化データ"}],
                        steps=[{"title": "PSWB", "note": "既存の表示"}])
chart = {"labels": ["一", "二"], "values": [1.25, 2.5]}
seen = []
def run_summary(value):
    seen.append(value)
    return "run: " + value["name"]
source = "\n\n".join((
    "# 端末とHTML",
    md.code_block(toon.dumps({"flow": figure["data"]}), "toon"),
    md.code_block(json.dumps(figure, ensure_ascii=False), "ascii-figure"),
    md.code_block(toon.dumps({"bar": chart}), "toon"),
    md.code_block(toon.dumps({"math": {"frac": ["x", 2]}}), "toon"),
    md.code_block(toon.dumps({"math": {"sqrt": {"row": ["a", "b"]}}}), "toon"),
    md.code_block(m.formula({"sqrt": {"row": ["a", "b"]}}), "mathml"),
    md.code_block(toon.dumps({"math": {"root": [{"sup": ["x", 2]}, 3]}}), "toon"),
    md.code_block(m.formula({"root": [{"sup": ["x", 2]}, 3]}), "mathml"),
    md.code_block(toon.dumps({"run": {"name": "回路"}}), "toon"),
    md.code_block(toon.dumps({"blocks": [{"type": "kv", "rows": [["担当", "myon"]]}]}), "toon"),
    md.code_block(toon.dumps({"caption": {"text": "字幕の一行"}}), "toon"),
    md.code_block(toon.dumps({"frame": {"image": "trim.png", "slice": 8,
                                      "markdown": "**枠内** <script>bad()</script>"}}), "toon"),
    dw.figure_markdown("needle", value=3, lo=0, hi=10, unit="℃"),
))
options = dict(markdown=md, toon=toon, ascii_artist=aa, dragowing=dw, kinds={"run": run_summary})
plain = market.render_terminal(source, color=False, width=60, **options)
drawn = aa.figure_render(figure, "text", width=60)
assert plain.count(drawn.rstrip("\n").splitlines()[0]) == 2, plain
assert "┌─ toon" not in plain and "dragowing-figure" not in plain, plain
assert dw.figure_fence_text(json.dumps({"kind": "bar", "args": chart}), width=60, ascii_artist=aa) in plain
assert "x/2" in plain and "担当  myon" in plain and "字幕の一行" in plain and "3℃" in plain, plain
assert "枠内" in plain and "trim.png" not in plain, plain
assert plain.count("√(ab)") == 2 and plain.count("³√(x²)") == 2, plain
assert "run: 回路" in plain and seen == [{"name": "回路"}]
assert "\x1b[" not in plain
coloured = market.render_terminal(source, color=True, width=60, **options)
assert "\x1b[" in coloured and aa.figure_render(figure, "ansi", width=60).splitlines()[0] in coloured
# The page takes the same source with the HTML callbacks of the same owners.
page = market.render_document(source, **{**options, "kinds": {"run": lambda value: "<p>run</p>"}})
assert "border-image:url(trim.png) 8 round" in page and "<strong>枠内</strong>" in page
assert "<script>bad()" not in page
assert page.count('class="ui-flow') >= 2 and 'class="dragowing-figure"' in page and "<mfrac>" in page
tree = bp.HtmlTree(page)
assert len(tree.css("main math msqrt")) == 2
assert len(tree.css("main math mroot msup")) == 2
print("terminal and page")
'''
        compile(code, "<render-market-terminal>", "exec")
        result = cli_args.run_cli("-c", code, str(ROOT), str(Path(SOURCES).resolve()),
                                  python_options=("-I", "-S"), cwd=ROOT, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "terminal and page")

    def test_terminal_chart_transports_reuse_ascii_owner_at_narrow_width(self):
        code = _IMPORTS + r'''
args = {"labels": ["日本語の長い項目名" * 3, "減少"], "values": [1.25, -2.5],
        "title": "流量", "value_suffix": " L"}
record = {"kind": "bar", "args": args}
native = json.dumps(record, ensure_ascii=False)
named = toon.dumps({"bar": args})
for color in (False, True):
    for width in (24, 40, 80):
        callbacks = market.terminal_fence_renderers(markdown=md, toon=toon, ascii_artist=aa,
                                                   dragowing=dw, color=color, width=width)
        expected = dw.figure_fence_text(native, width=width, ascii_artist=aa)
        assert callbacks["dragowing-figure"](native) == callbacks["toon"](named) == expected
        assert all(aa.display_width(line) <= width for line in expected.splitlines()), expected
        assert "-2.5" in expected and " L" in expected and "減少" in expected
        assert "\x1b[" not in expected
        assert "┌" in expected  # table or wrapped long line from ascii_artist
print("native and TOON delegate to ascii_artist")
'''
        compile(code, "<render-market-terminal-chart-width>", "exec")
        result = cli_args.run_cli("-c", code, str(ROOT), str(Path(SOURCES).resolve()),
                                  python_options=("-I", "-S"), cwd=ROOT, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "native and TOON delegate to ascii_artist")

    def test_real_link_chain_keeps_every_observation_in_gif_html_and_terminal(self):
        code = _IMPORTS + r'''
import base64, copy, math, re
sys.path[:0] = [str(staged / name) for name in ("FluidFullSpeedSimulation", "PythDRagoras")]
from fluidlib import link_chain
from pythlib import conditions
assert Path(link_chain.__file__).resolve() == staged / "FluidFullSpeedSimulation/fluidlib/link_chain.py"
assert Path(conditions.__file__).resolve() == staged / "PythDRagoras/pythlib/conditions.py"
case = toon.loads((root / "tests/fixtures/link_chain.toon").read_text(encoding="utf-8"), strict=True)
result = link_chain.simulate_link_chain(**case)
frames = result["frames"]
args = dict(frames=frames, title="連結物体 🐍", width=160, height=120, delay_cs=11, color="#38bdf8",
            axes={axis: {"type": "continuous", "unit": "cm", "label": label}
                  for axis, label in (("x", "横 & 奥"), ("y", "高さ"))})
native = json.dumps({"kind": "gif-chain", "args": args}, ensure_ascii=False)
named = toon.dumps({"gif-chain": args})
options = dict(markdown=md, toon=toon, ascii_artist=aa, dragowing=dw)
assert dw.FIGURE_KINDS["gif-chain"] is dw.gif_chain_figure
spec = dw.figure_fence_spec(native)
gif = spec["layout"]["meta"]["gif"]
expected_nodes = [frame["nodes"] for frame in frames]
expected_steps = [frame["step"] for frame in frames]
turns, errors = [], []
for points in expected_nodes:
    segments = [(x2-x1, y2-y1) for (x1,y1),(x2,y2) in zip(points, points[1:])]
    errors.extend(abs(math.hypot(*v) - case["link_length"]) for v in segments)
    angles = [math.atan2(y, x) for x, y in segments]
    turns.extend(abs(math.degrees(math.remainder(b-a, math.tau))) for a,b in zip(angles, angles[1:]))
facts = {"steps": gif["steps"], "nodes": gif["frames"], "heads": [p[0] for p in gif["frames"]],
         "max_length_error": max(errors), "max_bend": max(turns),
         "hold1": gif["frames"][1], "hold2": gif["frames"][4],
         "delay": gif["delay_cs"], "axes": spec["layout"]["meta"]["axes"] == args["axes"]}
checks = {
    "step_order": {"col":"steps","op":"sequence_equals","value":expected_steps},
    "all_coordinates": {"col":"nodes","op":"sequence_equals","value":expected_nodes},
    "head_path": {"col":"heads","op":"sequence_equals","value":case["head_path"]},
    "length": {"col":"max_length_error","op":"<=","value":1e-12},
    "bend": {"col":"max_bend","op":"<=","value":case["max_bend_deg"] + 1e-9},
    "hold1": {"col":"hold1","op":"sequence_equals","value":expected_nodes[2]},
    "hold2": {"col":"hold2","op":"sequence_equals","value":expected_nodes[5]},
    "interval": {"col":"delay","op":"==","value":11},
    "units": {"col":"axes","op":"==","value":True},
}
verdict = conditions.compare_conditions(facts, checks)
assert all(v is True for v in verdict.values()), verdict
assert conditions.compare_conditions(dict(facts, steps=gif["steps"][:-1]), checks)["step_order"] is False
assert conditions.compare_conditions(dict(facts, nodes=gif["frames"][:1]), checks)["all_coordinates"] is False
assert conditions.compare_conditions(dict(facts, nodes=list(reversed(gif["frames"]))), checks)["all_coordinates"] is False

# Chain GIF carries the existing fence record in the leading standard comment.
raw = dw.figure_gif(spec)
assert raw.startswith(b"GIF89a")
offset = 13 + 3 * (2 << (raw[10] & 7))
assert raw[offset:offset+2] == b"\x21\xfe"
offset += 2
comment = bytearray()
while raw[offset]:
    size = raw[offset]
    comment.extend(raw[offset+1:offset+1+size])
    offset += 1 + size
restored = json.loads(comment)
assert restored == {"kind": "gif-chain", "args": args}
assert dw.figure_gif(dw.figure_fence_spec(json.dumps(restored))) == raw
assert raw.count(b"\x21\xf9\x04\x04\x0b\0\0\0") == len(frames)

html_callbacks = market.fence_renderers(**options)
for fragment in (html_callbacks["dragowing-figure"](native), html_callbacks["toon"](named)):
    assert base64.b64decode(re.search(r'base64,([^"]+)', fragment)[1], validate=True) == raw
    assert "横 &amp; 奥 (cm)" in fragment and "高さ (cm)" in fragment
    assert re.findall(r"step (\d+) · (\d+) ms", fragment) == [(str(i), str(i*110)) for i in expected_steps]
    observed = re.findall(r"<span>#(\d+)　([^,]+), ([^<]+)</span>", fragment)
    assert observed == [(str(n), str(x), str(y)) for points in expected_nodes for n,(x,y) in enumerate(points)]

sources = (md.code_block(native, "dragowing-figure"), md.code_block(named, "toon"))
for color in (False, True):
    for width in (24, 40, 80):
        for source in sources:
            terminal = market.render_terminal(source, **options, color=color, width=width)
            assert all(aa.display_width(line) <= width for line in terminal.splitlines()), terminal
            assert "横 & 奥 (cm)" in terminal and "高さ (cm)" in terminal and "再生間隔 110 ms" in terminal
            assert re.findall(r"step (\d+) · (\d+) ms", terminal) == [(str(i), str(i*110)) for i in expected_steps]
            chunks = re.split(r"step \d+ · \d+ ms\n", terminal)[1:]
            for chunk, points in zip(chunks, expected_nodes, strict=True):
                # At narrow widths DRAgoWing displays vertical rows, otherwise ascii_artist draws the table.
                rows = re.findall(r"#(\d+)\n[xX]:\s*([^\n]+)\n[yY]:\s*([^\n]+)", chunk)
                if not rows:
                    rows = re.findall(r"#(\d+)\s*│\s*([^│]+?)\s*│\s*([^│]+?)\s*│", chunk)
                assert [(n, x.strip(), y.strip()) for n,x,y in rows] == [
                    (str(n), str(x), str(y)) for n,(x,y) in enumerate(points)], chunk
# Corrupt a middle frame only; both registered paths must reject it before rasterizing.
broken = copy.deepcopy(args)
broken["frames"][2]["nodes"].pop()
for color in (False, True):
    callbacks = market.terminal_fence_renderers(**options, color=color)
    for callback, payload in ((callbacks["dragowing-figure"], json.dumps({"kind":"gif-chain","args":broken})),
                              (callbacks["toon"], toon.dumps({"gif-chain":broken})),
                              (html_callbacks["dragowing-figure"], json.dumps({"kind":"gif-chain","args":broken})),
                              (html_callbacks["toon"], toon.dumps({"gif-chain":broken}))):
        try:
            callback(payload)
        except ValueError:
            pass
        else:
            raise AssertionError("damaged middle frame was rendered")
print("FFSS link-chain round trip")
'''
        compile(code, "<render-market-link-chain>", "exec")
        result = cli_args.run_cli("-c", code, str(ROOT), str(Path(SOURCES).resolve()),
                                  python_options=("-I", "-S"), cwd=ROOT, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "FFSS link-chain round trip")

    def test_strict_syntax_schemas_and_text_escaping(self):
        code = _IMPORTS + r'''
options = dict(markdown=md, toon=toon, ascii_artist=aa, dragowing=dw)
invalid = [
    ("duplicate name", "math: x\nmath: y"),
    ("declared count", "math:\n  frac[2]: x"),
    ("nested duplicate", "math:\n  frac[2]: x,2\n  frac[2]: y,3"),
    ("tab indentation", "math:\n\tfrac[2]: x,2"),
    ("extra envelope key", "math: x\nextra: 1"),
    ("top array", "[2]: math,x"),
    ("unregistered name", "value: x"),
    ("old envelope", "renderer: math\nvalue: x"),
]
for value in (None, True, [], {"raw": "<math/>"}, {"mathml": "<math/>"},
              {"frac": ["x"]}, {"sub": ["x", 1, 2]}, {"row": []},
              {"matrix": [[1, 2], [3]]}, {"frac": ["x", 2], "op": "+"}):
    invalid.append(("math schema " + repr(value), toon.dumps({"math": value})))
for name in ("mathml", "html", "raw", "toon", "not-selected"):
    invalid.append(("unavailable renderer " + name,
                    toon.dumps({name: "<script>bad()</script>"})))
for name, value in (
    ("blocks", [{"type": "raw_html", "text": "<script>bad()</script>"}]),
    ("blocks", [{"type": "progress", "id": "bad", "label": "bad", "value": 2, "maximum": 1}]),
    ("diagram", {"kind": "raw", "data": {}}),
    ("bar", {"kind": "raw", "args": {}}),
    ("panel", {"title": "old child", "figures": [aa.figure_template("flow")]}),
    ("panel", {"title": "nested", "figures": [{"panel": {"title": "nested", "figures": []}}]}),
    ("axis", {"schema": "foreign", "title": "bad", "min": 0, "max": 1, "rows": []}),
    ("bar", {"labels": ["one"], "values": [1], "value_format": "999999999f"}),
):
    invalid.append(("provider schema " + name, toon.dumps({name: value})))
for label, source in invalid:
    try:
        market.render_document(md.code_block(source, "toon"), **options)
    except ValueError:
        pass
    else:
        raise AssertionError("accepted " + label)

# Importing modules does not select them as renderer providers.
for name in ("diagram", "bar"):
    try:
        market.fence_renderers(markdown=md, toon=toon)["toon"](toon.dumps({name: {}}))
    except ValueError:
        pass
    else:
        raise AssertionError("implicitly selected " + name)

# Tag-looking strings remain data in both the UI and math token schemas.
hostile = '</script><script>bad()</script><img src=x onerror=bad()> & 日本語'
for name, value in (("blocks", [{"type": "text", "text": hostile}]),
                    ("math", {"text": hostile})):
    source = md.code_block(toon.dumps({name: value}), "toon")
    tree = bp.HtmlTree(market.render_document(source, **options))
    assert hostile in tree.css_first("main").text()
    assert not tree.css("script") and not tree.css("img") and not tree.css("[onerror]")
print(json.dumps({"rejected": len(invalid), "escaped": 2}))
'''
        compile(code, "<render-market-toon-rejection>", "exec")
        result = cli_args.run_cli("-c", code, str(ROOT), str(Path(SOURCES).resolve()),
                                  python_options=("-I", "-S"), cwd=ROOT, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {"rejected": 31, "escaped": 2})


    def test_interactive_preview_delegates_real_stick_pose_figures(self):
        code = _IMPORTS + r'''
from copy import deepcopy
from pswlib.interactive_preview import preview_spec
spec = toon.loads((root / "tests/fixtures/interactive_preview.toon").read_text(encoding="utf-8"), strict=True)
options = dict(markdown=md, toon=toon, dragowing=dw)
source = md.code_block(toon.dumps({"preview": spec}), "toon")
assert toon.loads(toon.dumps({"preview": spec}), strict=True) == {"preview": spec}
page = market.render_document(source, **options)
tree = bp.HtmlTree(page)
assert len(tree.css(".ui-preview-screen figure")) == 3
assert len(tree.css(".ui-preview-screen [data-frame][hidden]")) == 2
assert len(tree.css("section.ui-preview")) == 1
assert len(tree.css(".ui-preview-controls input[type=range]")) == 1
assert len(tree.css(".ui-preview-controls select option")) == 3
assert len(tree.css(".ui-preview-screen figure.dragowing-figure svg[role=img][aria-label]")) == 3
for frame in spec["frames"]:
    record = frame["screen"]
    actual = dw.figure_fence_html(json.dumps({"kind": "spatial", "args": record["spatial"]}))
    assert actual in page
text = market.render_terminal(source, color=False, **options)
for frame in spec["frames"]:
    assert frame["label"] in text
assert "Static projection" in text and "Seed 1" in text
standard = dict(spec, layout="standard")
assert preview_spec(spec, dw.FIGURE_KINDS)["identity"] == preview_spec(standard, dw.FIGURE_KINDS)["identity"]
for field, bad in (("seed", True), ("seed", -1), ("frames", []), ("frames", spec["frames"] * 11),
                   ("layout", "unknown"), ("revision", ""), ("direction", 1),
                   ("buttons", [{"action": "eval", "label": "x"}])):
    try:
        preview_spec(dict(spec, **{field: bad}), dw.FIGURE_KINDS)
    except ValueError:
        pass
    else:
        raise AssertionError(field)
damaged = deepcopy(spec)
damaged["frames"][1]["screen"] = {"spatial": {"elements": [{"type": "line", "points": [[0, 0], ["bad", 1]]}]}}
try:
    market.fence_renderers(**options)["toon"](toon.dumps({"preview": damaged}))
except ValueError:
    pass
else:
    raise AssertionError("invalid geometry was rendered")
print("preview provider round trip")
'''
        compile(code, "<render-market-preview>", "exec")
        result = cli_args.run_cli("-c", code, str(ROOT), str(Path(SOURCES).resolve()),
                                  python_options=("-I", "-S"), cwd=ROOT, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "preview provider round trip")


if __name__ == "__main__":
    unittest.main()
