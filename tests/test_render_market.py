"""RenderMarket tests requiring only the independently usable PSWB module."""
import unittest
import tomllib
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pysaiyanweboo as ui
from pswlib import render_market as market
from pswlib import mathml as m
from pswlib.mathml import mathml_fence_html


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
        self.assertEqual(market.fence_renderers(), {"pswb-blocks": ui.page_fence_html, "mathml": market.mathml_block_html})
        selected = market.fence_renderers(ascii_artist=ascii_artist, dragowing=dragowing)
        self.assertEqual(selected, {
            "pswb-blocks": ui.page_fence_html,
            "mathml": market.mathml_block_html,
            "ascii-figure": ascii_artist.figure_fence_html,
            "dragowing-figure": dragowing.figure_fence_html,
        })
        selected.clear()
        self.assertEqual(market.fence_renderers(), {"pswb-blocks": ui.page_fence_html, "mathml": market.mathml_block_html})

    def test_markdown_is_delegated_without_modifying_source(self):
        source = "# 日本語\n\n**text**"
        markdown = SimpleNamespace(markdown_to_html=Mock(return_value="<p>body</p>"))
        page = market.render_document(source, markdown=markdown, title="Market")
        markdown.markdown_to_html.assert_called_once_with(
            source, fence_renderers={"pswb-blocks": ui.page_fence_html, "mathml": market.mathml_block_html},
        )
        self.assertIn('<main class="ui-page"><p>body</p></main>', page)
        self.assertNotIn("<script", page)

    def test_fragment_css_only_for_rendered_components(self):
        ascii_artist = SimpleNamespace(
            figure_fence_html=Mock(),
            flow_fragment_css=Mock(return_value="/* flow fixture */"),
        )
        plain = "<p>ordinary Markdown</p>"
        self.assertEqual(market.fragment_css(plain, ascii_artist=ascii_artist),
                         ui.page_fragment_css(plain))
        ascii_artist.flow_fragment_css.assert_not_called()

        flow = '<figure class="ui-flow"></figure>'
        self.assertEqual(market.fragment_css(flow, ascii_artist=ascii_artist, theme="terminal"),
                         ui.page_fragment_css(flow) + "/* flow fixture */")
        ascii_artist.flow_fragment_css.assert_called_once_with(theme="terminal")

        chart = '<figure class="dragowing-figure"><img alt="chart"></figure>'
        css = market.fragment_css(chart, ascii_artist=ascii_artist)
        self.assertTrue(css.startswith(ui.page_fragment_css(chart)))
        self.assertIn("figure.dragowing-figure{box-sizing:border-box;max-width:100%", css)
        self.assertIn("overflow-x:auto", css)
        self.assertIn("figure.dragowing-figure img{display:block;max-width:none!important}", css)
        self.assertNotIn("/* flow fixture */", css)
        self.assertNotIn("dragowing-figure", market.fragment_css(plain))

        # A document already produced by Markdown is composed once; selecting
        # a figure provider does not force unrelated CSS into ordinary prose.
        markdown = SimpleNamespace(markdown_to_html=Mock(return_value=plain))
        page = market.render_document("ordinary Markdown", markdown=markdown, ascii_artist=ascii_artist)
        markdown.markdown_to_html.assert_called_once()
        self.assertNotIn("/* flow fixture */", page)
        self.assertNotIn("figure.dragowing-figure{", page)
        ascii_artist.flow_fragment_css.assert_called_once_with(theme="terminal")

        markdown.markdown_to_html.reset_mock(return_value=True)
        markdown.markdown_to_html.return_value = chart
        page = market.render_document("chart", markdown=markdown)
        markdown.markdown_to_html.assert_called_once()
        self.assertIn(chart, page)
        self.assertIn("figure.dragowing-figure img{display:block;max-width:none!important}", page)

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
        renderer = Mock(return_value="<div>chart</div>")
        page = market.render_document("footer", markdown=markdown, dragowing=dragowing,
            figure_renderer=renderer, cards=[("A", "one"), ("B", "two")])
        self.assertEqual([call.kwargs["div_id"] for call in renderer.call_args_list],
                         ["market-figure-1", "market-figure-2", "market-figure-3"])
        self.assertNotIn("<script", page)

    def test_mathml_block_preserves_validated_native_markup(self):
        formula = m.math(m.mfrac(1, 2))
        block = market.mathml_block_html(formula)
        self.assertIn('class="ui-math-scroll"', block)
        self.assertIn('tabindex="0"', block)
        self.assertIn('overflow-x:auto', block)
        self.assertIn('min-width:max-content', block)
        self.assertIn(mathml_fence_html(formula), block)
        with self.assertRaises(ValueError):
            market.mathml_block_html('<math><mi onclick="bad()">x</mi></math>')

    def test_interactive_is_explicit_and_scoped_to_one_document(self):
        renderer = Mock(return_value="chart")
        with self.assertRaisesRegex(ValueError, "requires a callable and a DRAgoWing provider"):
            market.fence_renderers(figure_renderer=renderer)
        spec = {"data": []}
        dragowing = SimpleNamespace(figure_fence_spec=Mock(return_value=spec),
                                    figure_fence_html=Mock())
        with self.assertRaisesRegex(ValueError, "requires a callable"):
            market.fence_renderers(dragowing=dragowing, figure_renderer="not callable")
        first = market.fence_renderers(dragowing=dragowing, figure_renderer=renderer)
        second = market.fence_renderers(dragowing=dragowing, figure_renderer=renderer)
        first["dragowing-figure"]("a")
        first["dragowing-figure"]("b")
        second["dragowing-figure"]("c")
        self.assertEqual(
            [call.kwargs["div_id"] for call in renderer.call_args_list],
            ["market-figure-1", "market-figure-2", "market-figure-1"],
        )
        self.assertTrue(all(call.args[0] is spec for call in renderer.call_args_list))
        self.assertIs(market.fence_renderers(dragowing=dragowing)["dragowing-figure"],
                      dragowing.figure_fence_html)
