"""RenderMarket tests requiring only the independently usable PSWB module."""
import unittest
import tomllib
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pysaiyanweboo as ui
from pswlib import render_market as market


class RenderMarketTests(unittest.TestCase):
    def test_canonical_package_and_retired_demo(self):
        root = Path(__file__).resolve().parents[1]
        self.assertEqual(Path(market.__file__).resolve(), root / 'pswlib/render_market.py')
        config = tomllib.loads((root / 'pyproject.toml').read_text(encoding='utf-8'))
        self.assertIn('pswlib', config['tool']['setuptools']['packages'])
        self.assertEqual(config['tool']['setuptools']['py-modules'], ['pysaiyanweboo'])
        for retired in ('render_market.py', 'examples/render_market_demo.py',
                        'examples/rich_markdown.py', 'examples/relocation_diagnostics.md'):
            self.assertFalse((root / retired).exists(), retired)

    def test_select_only_explicit_providers(self):
        ascii_artist = SimpleNamespace(figure_fence_html=Mock())
        dragowing = SimpleNamespace(figure_fence_html=Mock())
        self.assertEqual(market.fence_renderers(), {"pswb-blocks": ui.page_fence_html})
        selected = market.fence_renderers(ascii_artist=ascii_artist, dragowing=dragowing)
        self.assertEqual(selected, {
            "pswb-blocks": ui.page_fence_html,
            "ascii-figure": ascii_artist.figure_fence_html,
            "dragowing-figure": dragowing.figure_fence_html,
        })
        selected.clear()
        self.assertEqual(market.fence_renderers(), {"pswb-blocks": ui.page_fence_html})

    def test_markdown_is_delegated_without_modifying_source(self):
        source = "# 日本語\n\n**text**"
        markdown = SimpleNamespace(markdown_to_html=Mock(return_value="<p>body</p>"))
        page = market.render_document(source, markdown=markdown, title="Market")
        markdown.markdown_to_html.assert_called_once_with(
            source, fence_renderers={"pswb-blocks": ui.page_fence_html},
        )
        self.assertIn('<main class="ui-page"><p>body</p></main>', page)
        self.assertNotIn("<script", page)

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
