"""RenderMarket tests requiring only the independently usable PSWB module."""
import unittest
import tomllib
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pysaiyanweboo as ui
from pswlib import render_market as market
from pswlib.mathml import mathml_fence_html
from xml.etree import ElementTree as ET


class RenderMarketTests(unittest.TestCase):
    def test_canonical_package_and_retired_demo(self):
        root = Path(__file__).resolve().parents[1]
        self.assertEqual(Path(market.__file__).resolve(), root / 'pswlib/render_market.py')
        config = tomllib.loads((root / 'pyproject.toml').read_text(encoding='utf-8'))
        self.assertEqual(config['tool']['setuptools']['packages'], ['pswlib'])
        self.assertEqual(config['tool']['setuptools']['py-modules'], ['pysaiyanweboo'])
        self.assertEqual(config['project']['dependencies'], [])
        for retired in ('render_market.py', 'rich_markdown.py', 'examples'):
            self.assertFalse((root / retired).exists(), retired)

    def test_select_only_explicit_providers(self):
        ascii_artist = SimpleNamespace(figure_fence_html=Mock())
        dragowing = SimpleNamespace(figure_fence_html=Mock())
        self.assertEqual(market.fence_renderers(), {"pswb-blocks": ui.page_fence_html, "mathml": mathml_fence_html})
        selected = market.fence_renderers(ascii_artist=ascii_artist, dragowing=dragowing)
        self.assertEqual(selected, {
            "pswb-blocks": ui.page_fence_html,
            "mathml": mathml_fence_html,
            "ascii-figure": ascii_artist.figure_fence_html,
            "dragowing-figure": dragowing.figure_fence_html,
        })
        selected.clear()
        self.assertEqual(market.fence_renderers(), {"pswb-blocks": ui.page_fence_html, "mathml": mathml_fence_html})

    def test_markdown_is_delegated_without_modifying_source(self):
        source = "# 日本語\n\n**text**"
        markdown = SimpleNamespace(markdown_to_html=Mock(return_value="<p>body</p>"))
        page = market.render_document(source, markdown=markdown, title="Market")
        markdown.markdown_to_html.assert_called_once_with(
            source, fence_renderers={"pswb-blocks": ui.page_fence_html, "mathml": mathml_fence_html},
        )
        self.assertIn('<main class="ui-page"><p>body</p></main>', page)
        self.assertNotIn("<script", page)

    def test_comparison_cards_delegate_and_escape_headings(self):
        markdown = SimpleNamespace(markdown_to_html=Mock(
            side_effect=["<p>first</p>", "<p>second</p>", "<p>footer</p>"]))
        page = market.render_document("footer", markdown=markdown,
            cards=[("A < B", "left"), ("B & C", "right")])
        calls = markdown.markdown_to_html.call_args_list
        self.assertEqual([call.args[0] for call in calls], ["left", "right", "footer"])
        self.assertTrue(all(call.kwargs["fence_renderers"] is calls[0].kwargs["fence_renderers"]
                            for call in calls))
        self.assertIn('<div class="ui-grid">', page)
        self.assertIn(ui.card(title="A < B", trusted_html="<p>first</p>"), page)
        self.assertIn(ui.card(title="B & C", trusted_html="<p>second</p>"), page)
        self.assertLess(page.index("<p>second</p>"), page.index("<p>footer</p>"))
        self.assertNotIn("<script", page)
        for bad in (None, "x", [(" ", "x")], [("a", 1)], [("a",)], [("a", "b")]*9):
            with self.subTest(cards=bad), self.assertRaises(ValueError):
                market.render_document("", markdown=markdown, cards=bad)
        self.assertEqual(markdown.markdown_to_html.call_count, 3)

    def test_comparison_cards_share_interactive_sequence(self):
        def fragment(source, *, fence_renderers):
            return fence_renderers["dragowing-figure"](source)
        markdown = SimpleNamespace(markdown_to_html=fragment)
        dragowing = SimpleNamespace(figure_fence_spec=Mock(return_value={"data": []}))
        with patch.object(ui, "plotly_figure", return_value="<div>chart</div>") as plotly:
            market.render_document("footer", markdown=markdown, dragowing=dragowing,
                interactive=True, cards=[("A", "one"), ("B", "two")])
            self.assertEqual([call.kwargs["div_id"] for call in plotly.call_args_list],
                             ["market-figure-1", "market-figure-2", "market-figure-3"])

    def test_native_mathml_subset_and_rejected_markup(self):
        xml = '<math><mfrac><msub><mi>x</mi><mn>1</mn></msub><mn>2</mn></mfrac><mo>&lt;</mo><mn>3</mn></math>'
        root = ET.fromstring(mathml_fence_html(xml))
        ns = "{http://www.w3.org/1998/Math/MathML}"
        self.assertEqual(root.tag, ns + "math")
        self.assertEqual(root.attrib, {"display": "block"})
        self.assertEqual(root.find(".//" + ns + "mo").text, "<")
        self.assertEqual(root.find(".//" + ns + "msub")[1].text, "1")
        for bad in (
            '<math><mi onclick="alert(1)">x</mi></math>',
            '<math><mi href="https://example.com">x</mi></math>',
            '<math><mtext><script>alert(1)</script></mtext></math>',
            '<math><annotation-xml><svg/></annotation-xml></math>',
            '<math><mrow xmlns="https://example.com"><mi>x</mi></mrow></math>',
            '<math><mfrac><mn>1</mn></mfrac></math>',
            '<math><mi>x</mi>unexpected</math>',
            '<!DOCTYPE math [<!ENTITY x "bad">]><math><mi>&x;</mi></math>',
            '<?xml version="1.0"?><math><mi>x</mi></math>',
            '<math>' + '<mrow>' * 25 + '<mi>x</mi>' + '</mrow>' * 25 + '</math>',
            '<math>' + '<mi>x</mi>' * 257 + '</math>',
            '<math><mtext>' + 'x' * 16384 + '</mtext></math>',
        ):
            with self.subTest(source=bad[:100]), self.assertRaises(ValueError):
                mathml_fence_html(bad)

    def test_native_mathml_matrix_preserves_cells_and_rejects_invalid_structure(self):
        xml = ('<math><mo>(</mo><mtable><mtr><mtd><mn>1</mn></mtd>'
               '<mtd><mn>2</mn></mtd></mtr><mtr><mtd><mi>α</mi></mtd>'
               '<mtd><mfrac><mn>3</mn><mn>4</mn></mfrac></mtd></mtr>'
               '</mtable><mo>)</mo></math>')
        ns = "{http://www.w3.org/1998/Math/MathML}"
        root = ET.fromstring(mathml_fence_html(xml))
        rows = root.findall("./" + ns + "mtable/" + ns + "mtr")
        self.assertEqual([[list(cell.itertext()) for cell in row] for row in rows],
                         [[["1"], ["2"]], [["α"], ["3", "4"]]])
        self.assertTrue(all(row.tag == ns + "mtr" for row in rows))
        for bad in (
            '<math><mtr><mtd><mn>1</mn></mtd></mtr></math>',
            '<math><mtd><mn>1</mn></mtd></math>',
            '<math><mtable><mn>1</mn></mtable></math>',
            '<math><mtable><mtr><mn>1</mn></mtr></mtable></math>',
            '<math><mtable><mtr><mtd onclick="bad()"><mn>1</mn></mtd></mtr></mtable></math>',
            '<math><mtable><mtr><mtd><script>bad()</script></mtd></mtr></mtable></math>',
        ):
            with self.subTest(source=bad), self.assertRaises(ValueError):
                mathml_fence_html(bad)

    def test_interactive_is_explicit_and_scoped_to_one_document(self):
        with self.assertRaisesRegex(ValueError, "requires a DRAgoWing provider"):
            market.fence_renderers(interactive=True)
        dragowing = SimpleNamespace(figure_fence_spec=Mock(return_value={"data": []}),
                                    figure_fence_html=Mock())
        with patch.object(ui, "plotly_figure", return_value="chart") as plotly:
            first = market.fence_renderers(dragowing=dragowing, interactive=True)
            second = market.fence_renderers(dragowing=dragowing, interactive=True)
            first["dragowing-figure"]("a")
            first["dragowing-figure"]("b")
            second["dragowing-figure"]("c")
            self.assertEqual(
                [call.kwargs["div_id"] for call in plotly.call_args_list],
                ["market-figure-1", "market-figure-2", "market-figure-1"],
            )
        self.assertIs(market.fence_renderers(dragowing=dragowing)["dragowing-figure"],
                      dragowing.figure_fence_html)
