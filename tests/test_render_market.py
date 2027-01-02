"""RenderMarket tests requiring only the independently usable PSWB module."""
import json
import re
import unittest
import tomllib
from html import escape
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pysaiyanweboo as ui
from pswlib import parts as partslib  # #710: split out of pysaiyanweboo.py
from pswlib import page as pagelib  # 📄 #710: page documents live in pswlib/page.py
from pswlib import render_market as market
import pswlib   # 🏷 a source checkout finds the held ironlib (vendor/ironlib) through pswlib
from ironlib import mathml as m
from ironlib.mathml import mathml_fence_html


class RenderMarketTests(unittest.TestCase):
    def test_static_caption_native_composition_and_refused_input(self):
        value = {"runs": [{"text": "残り "}, {"text": "5分", "tone": "yellow", "size": "large"},
                          {"text": "\n<script>alert(1)</script>"}],
                 "surface": "translucent", "ratio": "9:16", "position": "top", "align": "start"}
        html = market.caption_html(value)
        self.assertIn('<figure class="ui-caption" data-ratio="9:16" data-position="top"', html)
        self.assertIn('data-surface="translucent" data-outline="none"', html)
        self.assertIn('<span data-tone="yellow" data-size="large">5分</span>', html)
        self.assertIn('&lt;script&gt;alert(1)&lt;/script&gt;', html)
        self.assertNotIn("<script", html)
        self.assertIn("aspect-ratio:9/16", market.fragment_css(html))
        self.assertNotIn(".ui-caption", market.fragment_css("<p>plain</p>"))
        self.assertIn('data-outline="thin"', market.caption_html({"text": "通常"}))
        for bad in (
            {}, {"text": ""}, {"text": "a", "runs": []}, {"text": "a", "style": "color:red"},
            {"text": "a", "ratio": "1:1"}, {"text": "a", "position": []},
            {"text": "a", "surface": "url(evil)"}, {"text": "a", "outline": 1},
            {"text": "a", "image": "frame.png"}, {"text": "x" * 601},
            {"text": "a\0b"}, {"runs": []}, {"runs": [{"text": "a", "tone": "pink"}]},
            {"runs": [{"text": "a", "size": True}]}, {"runs": [{"text": "a"}] * 17},
            {"runs": [{"text": "x" * 301}, {"text": "x" * 300}]},
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                market.caption_html(bad)

    def test_caption_takes_an_embedded_png_and_no_other_data_address(self):
        from pswlib import studio
        png = studio.studio_png_payload(studio.studio_png_encode(1, 1, bytes([255, 0, 0, 255])))["dataUri"]
        markdown = SimpleNamespace(markdown_image_to_html=Mock(return_value="not an image"))   # Markdown refuses every data: address
        self.assertIn(f'data-outline="thin"><img src="{png}" alt=""><figcaption>', market.caption_html({"text": "a", "image": png}, markdown=markdown))
        self.assertIn(f'<img src="{png}" alt="赤 &lt;1&gt;">', market.caption_html({"text": "a", "image": f"![赤 <1>]({png})"}))   # no Markdown provider needed
        markdown.markdown_image_to_html.assert_not_called()
        self.assertEqual(market.caption_text({"text": "a", "image": f"![赤]({png})", "align": "start"}, color=False), "🎬 16:9\n🖼️ 赤\na\n")
        self.assertEqual(market.caption_text({"text": "a", "image": png, "align": "start", "position": "top"}, color=False), "🎬 16:9\na\n🖼️ PNG\n")
        payload = png.split(",", 1)[1]
        for bad in ("data:image/png;base64,AAAA", "data:image/svg+xml;base64," + payload, "data:image/jpeg;base64," + payload, "data:text/html,<script>alert(1)</script>",
                    png + ")", f"![a]({png}) ", png.replace("base64,", "base64, "), png + "\n", png.upper(), f"![a]b]({png})"):
            with self.subTest(bad=bad[:48]), self.assertRaisesRegex(ValueError, "caption image was refused by Markdown|invalid caption text"):
                market.caption_html({"text": "a", "image": bad}, markdown=markdown)
        with self.assertRaisesRegex(ValueError, "invalid caption text"):   # over the studio's 12,000,000 characters
            market.caption_html({"text": "a", "image": "data:image/png;base64,iVBORw0KGgo" + "A" * 12000000}, markdown=markdown)

    def test_canonical_package_and_retired_demo(self):
        root = Path(__file__).resolve().parents[1]
        self.assertEqual(Path(market.__file__).resolve(), root / 'pswlib/render_market.py')
        config = tomllib.loads((root / 'pyproject.toml').read_text(encoding='utf-8'))
        self.assertEqual(config['tool']['setuptools']['packages'], ['pswlib', 'toon_format', 'ironlib'])
        self.assertEqual(config['tool']['setuptools']['package-dir'],   # 📜 pinned TOON codec, 🏷 Ironmate's modules held in vendor/ironlib
                         {'toon_format': 'vendor/toon_format', 'ironlib': 'vendor/ironlib'})
        self.assertEqual(sorted(path.name for path in (root / 'pswlib').glob('*.py') if (root / 'vendor/ironlib' / path.name).exists()), [])
        self.assertEqual(config['tool']['setuptools']['py-modules'], ['pysaiyanweboo'])
        self.assertEqual(config['project']['dependencies'], [])
        for retired in ('render_market.py', 'rich_markdown.py', 'examples'):
            self.assertFalse((root / retired).exists(), retired)

    def test_select_only_explicit_providers(self):
        ascii_artist = SimpleNamespace(figure_fence_html=Mock())
        dragowing = SimpleNamespace(figure_fence_html=Mock())
        self.assertEqual(market.fence_renderers(), {"pswb-blocks": pagelib.page_fence_html, "mathml": market.mathml_block_html})
        selected = market.fence_renderers(ascii_artist=ascii_artist, dragowing=dragowing)
        self.assertEqual(selected, {
            "pswb-blocks": pagelib.page_fence_html,
            "mathml": market.mathml_block_html,
            "ascii-figure": ascii_artist.figure_fence_html,
            "dragowing-figure": dragowing.figure_fence_html,
        })
        selected.clear()
        self.assertEqual(market.fence_renderers(), {"pswb-blocks": pagelib.page_fence_html, "mathml": market.mathml_block_html})

    def test_markdown_is_delegated_without_modifying_source(self):
        source = "# 日本語\n\n**text**"
        markdown = SimpleNamespace(markdown_to_html=Mock(return_value="<p>body</p>"))
        page = market.render_document(source, markdown=markdown, title="Market")
        markdown.markdown_to_html.assert_called_once_with(
            source, fence_renderers={"pswb-blocks": pagelib.page_fence_html, "mathml": market.mathml_block_html},
            **market.prose_options(),   # ∑ a formula inside a sentence is Ironmate's inline MathML
        )
        self.assertIn('<main class="ui-page"><p>body</p></main>', page)
        self.assertNotIn("<script", page)

    def test_mark_only_document_loads_the_markdown_owned_stylesheet(self):
        stylesheet = "mark{color:inherit}"
        md = SimpleNamespace(markdown_to_html=Mock(return_value="<p><mark>確認</mark></p>"), span_stylesheet=Mock(return_value=stylesheet))
        self.assertIn(stylesheet, market.render_document("==確認==", markdown=md))
        md.span_stylesheet.assert_called_once_with()
        md.markdown_to_html.return_value = "<p>plain</p>"
        self.assertNotIn(stylesheet, market.render_document("plain", markdown=md))
        md.markdown_to_html.return_value = "<code>&lt;mark&gt;</code>"
        self.assertNotIn(stylesheet, market.render_document("`<mark>`", markdown=md))
        md.span_stylesheet.assert_called_once_with()

    def test_native_table_scroll_needs_no_full_page_host(self):
        from pswlib import shared as sharedlib
        from unittest.mock import patch
        import sys
        table = '<table>\n<thead>\n<tr><th>数</th></tr>\n</thead>\n<tbody>\n<tr><td>101325</td></tr>\n</tbody>\n</table>'
        # The Pyodide manuscript room has shared.py but not parts or page.
        self.assertIs(partslib.scroll_html, sharedlib.scroll_html)
        with patch.dict(sys.modules, {"pswlib.parts": None, "pswlib.page": None, "pysaiyanweboo": None}):
            self.assertEqual(market.scroll_markdown_tables(table), sharedlib.scroll_html(table, kind="table", label="表"))

    def test_markdown_table_scroll_preserves_generated_markup_and_existing_regions(self):
        table = '<table>\n<thead>\n<tr><th>量</th></tr>\n</thead>\n<tbody>\n<tr><td>101325 Pa</td></tr>\n</tbody>\n</table>'
        captioned = table.replace('<table>\n', '<table>\n<caption>観測</caption>\n')
        existing = partslib.scroll_html(table, kind="table", label="先行")
        classified = table.replace("<table>", '<table class="ui-table">')
        literal = '<pre>' + escape(table) + '</pre><!--' + table + '--><script>const sample = ' + json.dumps(table).replace('\\n', '\n') + '</script>'
        source = table + captioned + existing + classified + literal
        shown = market.scroll_markdown_tables(source)
        expected = partslib.scroll_html(table, kind="table", label="表") + partslib.scroll_html(captioned, kind="table", label="表") + existing + classified + literal
        self.assertEqual(shown, expected)
        self.assertEqual(market.scroll_markdown_tables(shown), shown)
        self.assertIn(market.table_scroll_css(), market.fragment_css(shown))
        self.assertNotIn(market.table_scroll_css(), market.fragment_css(classified))
        self.assertIn('@media screen{', market.table_scroll_css())
        self.assertIn('width:max-content;min-width:100%;max-width:none;table-layout:auto', market.table_scroll_css())
        self.assertIn('@media print{', market.table_scroll_css())

    def test_table_spacing_is_one_validated_opt_in_site_choice(self):
        from pswlib import chrome
        for default in ("narrow", "normal", "wide"):
            shown = chrome.chrome_html({"table_spacing": default})
            self.assertIn('data-ui-table-spacing-switch data-default="' + default + '"', shown)
            self.assertIn('value="' + default + '" selected', shown)
        self.assertNotIn('data-ui-table-spacing-switch', chrome.chrome_html({}))
        for invalid in ("tight", "", None, 1, []):
            with self.assertRaises(ValueError):
                chrome.chrome_validate({"table_spacing": invalid})
        css = market.table_scroll_css()
        self.assertIn('margin-block:0;--ui-native-table-cell-padding:.125em .25em', css)
        self.assertIn('margin-block:1em;--ui-native-table-cell-padding:.4em .8em', css)
        self.assertIn('margin-block:1.5em', css)
        self.assertIn(':not([style],[data-table-spacing])', css)
        self.assertNotIn('padding:', css.split('@media print{', 1)[1])

    def test_formulas_inside_sentences_are_drawn_by_ironmate_in_html_and_terminal(self):
        # Markdown finds the $...$; Ironmate draws it. The terminal reads the same formula as one line of text.
        self.assertEqual(market.inline_math_text(r"N = -\frac{1}{2}kx"), m.mathml_text(m.formula_inline("N = -(1)/(2)kx")))
        self.assertEqual(market.inline_math_text("v_sep = gT/2"), "v_(sep) = gT/2")
        self.assertEqual(market.inline_math_text("kg/m^3"), "kg/m³")
        with self.assertRaises(ValueError):   # what Ironmate refuses, Markdown leaves as written
            market.inline_math_text(r"\begin{x}")
        markdown = SimpleNamespace(markdown_to_terminal=Mock(return_value="text\n"))
        market.render_terminal("質量 $m$", markdown=markdown, color=False, width=60)
        self.assertIs(markdown.markdown_to_terminal.call_args.kwargs["inline_math"], market.inline_math_text)
        markdown = SimpleNamespace(markdown_to_html=Mock(return_value="<p>x</p>"), markdown_to_terminal=Mock(return_value="x\n"))
        block = {"id": "note", "text": "質量 $m$"}
        market.document_block_html(block, markdown=markdown)
        self.assertEqual(markdown.markdown_to_html.call_args.kwargs["inline_math"]("5 m"), m.formula_inline("5 m"))
        market.document_block_text(block, markdown=markdown, color=False)
        self.assertIs(markdown.markdown_to_terminal.call_args.kwargs["inline_math"], market.inline_math_text)

    def test_unit_si_is_passed_on_only_with_units_and_reaches_the_document_and_the_terminal(self):
        """🧭 What a unit is in SI base units is the caller's words (Aoi's si_base): one more prose option, never sent without units."""
        said = lambda unit, number, kind: None   # noqa: E731
        known = {"km/h"}.__contains__
        self.assertIs(market.prose_options(known, unit_si=said)["unit_si"], said)
        self.assertIs(market.prose_options(known, terminal=True, unit_si=said)["unit_si"], said)
        for options in (market.prose_options(known), market.prose_options(unit_si=said), market.prose_options()):
            self.assertNotIn("unit_si", options)
        md = SimpleNamespace(markdown_to_html=Mock(return_value="<p>x</p>"), markdown_to_terminal=Mock(return_value="shown"))
        self.assertEqual(market.render_terminal("60 km/h", markdown=md, units=known, unit_si=said), "shown")
        self.assertIs(md.markdown_to_terminal.call_args.kwargs["unit_si"], said)
        market.document_block_html({"id": "a", "text": "60 km/h"}, markdown=md, units=known, unit_si=said)
        self.assertIs(md.markdown_to_html.call_args.kwargs["unit_si"], said)

    def test_one_set_of_prose_options_reaches_every_run_of_prose_and_the_sentences_of_blocks(self):
        is_unit = {"kg", "mL"}.__contains__
        calls = []

        def inline(text, *, links=True, **options):   # stands for Markdown's one-line renderer: trusted HTML
            calls.append((text, links, options["units"]))
            return "<i>" + escape(text) + "</i>"
        markdown = SimpleNamespace(markdown_to_html=Mock(return_value="<p>5</p>"), markdown_inline_to_html=inline,
                                   markdown_inline_to_terminal=lambda text, **options: text.replace("*", ""),
                                   markdown_to_terminal=Mock(return_value="x\n"))
        market.render_document("5 kg", markdown=markdown, units=is_unit)
        options = markdown.markdown_to_html.call_args.kwargs
        self.assertEqual({key: options[key] for key in ("bracketed_spans", "inline_marks", "ruby", "units")},
                         {"bracketed_spans": True, "inline_marks": True, "ruby": True, "units": is_unit})
        self.assertIn('<mtext class="md-unit">kg</mtext>', options["inline_math"]('5*"kg"'))
        blocks = [{"type": "text", "text": "*5* kg"}, {"type": "table", "headers": ["*量*"], "rows": [["5 kg"]]},
                  {"type": "list", "items": [{"text": "*a*", "note": "n", "href": "x.html", "value": 5}]},
                  {"type": "card", "title": "*t*", "text": "*b*"}, {"type": "notice", "text": "*c*"}, {"type": "kv", "rows": [["k", "*v*"]]},
                  {"type": "output", "text": "*raw*"}, {"type": "badges", "items": ["*tag*"]}]
        source = json.dumps(blocks, ensure_ascii=False)
        page = market.fence_renderers(markdown=markdown, units=is_unit)["pswb-blocks"](source)
        for shown in ("<p><i>*5* kg</i></p>", '<th scope="col"><i>*量*</i></th>', "<td><i>5 kg</i></td>", "<span><i>*a*</i></span>", "<p><i>*b*</i></p>",
                      "<i>*c*</i></p>", "<dd><i>*v*</i></dd>", "<h3>*t*</h3>", ">*raw*</pre>", ">*tag*</span>"):   # a title, output and a tag stay plain
            self.assertIn(shown, page)
        self.assertIn(("*a*", False, is_unit), calls)                     # a row that is a link holds no other link
        text = market.terminal_fence_renderers(markdown=markdown, units=is_unit)["pswb-blocks"](source)
        self.assertNotIn("*5*", text)
        self.assertIn("*raw*", text)
        red = pagelib.page_fence_text(source, inline=lambda text: "\x1b[31m" + text + "\x1b[0m")   # a color takes no cell of a box
        self.assertIn("│ \x1b[31m5 kg\x1b[0m │", red)
        self.assertEqual(re.sub(r"\x1b\[\d*m", "", red), pagelib.page_fence_text(source))
        self.assertEqual(pagelib.page_fence_html(source), pagelib.page_fence_html(source, inline=None))
        self.assertIn("<p>*5* kg</p>", pagelib.page_fence_html(source))        # without a host's Markdown a sentence is plain text

    def test_fragment_css_only_for_rendered_components(self):
        ascii_artist = SimpleNamespace(
            figure_fence_html=Mock(),
            flow_fragment_css=Mock(return_value="/* flow fixture */"),
        )
        plain = "<p>ordinary Markdown</p>"
        self.assertEqual(market.fragment_css(plain, ascii_artist=ascii_artist),
                         pagelib.page_fragment_css(plain))
        ascii_artist.flow_fragment_css.assert_not_called()

        flow = '<figure class="ui-flow"></figure>'
        self.assertEqual(market.fragment_css(flow, ascii_artist=ascii_artist, theme="terminal"),
                         pagelib.page_fragment_css(flow) + "/* flow fixture */")
        ascii_artist.flow_fragment_css.assert_called_once_with(theme="terminal")

        chart = '<figure class="dragowing-figure"><img alt="chart"></figure>'
        css = market.fragment_css(chart, ascii_artist=ascii_artist)
        self.assertTrue(css.startswith(pagelib.page_fragment_css(chart)))
        self.assertIn("figure.dragowing-figure{box-sizing:border-box;max-width:100%", css)
        self.assertIn("overflow-x:auto", css)
        self.assertIn("figure.dragowing-figure :is(img,svg){display:block;max-width:none!important}", css)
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
        self.assertIn("figure.dragowing-figure :is(img,svg){display:block;max-width:none!important}", page)

    def test_shared_figure_styles_once_per_page_and_hypothesis_outline(self):
        import re

        def once(shared):
            def keep(page):
                seen = set()
                def drop(m):
                    if m[1] not in shared or m[1] not in seen:
                        seen.add(m[1])
                        return m[0]
                    return ""
                return re.sub(r"<style>(.*?)</style>", drop, page)
            return Mock(side_effect=keep)

        aa_css, dw_css = ".ui-flow{gap:8px}", ".dw-scrub{overflow-x:auto}"
        figure = f"<style>{aa_css}</style><pre>A</pre>"
        chart = f'<style>{dw_css}</style><figure class="dragowing-figure"><img alt="c"></figure>'
        def fragment(source, *, fence_renderers, **_):
            return figure + chart + "<style>.own{}</style>" + figure + chart
        markdown = SimpleNamespace(markdown_to_html=fragment)
        old_aa = SimpleNamespace(figure_fence_html=Mock(), flow_fragment_css=Mock(return_value=""))
        old_dw = SimpleNamespace(figure_fence_html=Mock(), FIGURE_KINDS=())
        # Providers without figure_css_once (older pins) leave every copy.
        page = market.render_document("x", markdown=markdown, ascii_artist=old_aa, dragowing=old_dw)
        self.assertEqual((page.count(aa_css), page.count(dw_css)), (2, 2))
        aa = SimpleNamespace(**vars(old_aa), figure_css_once=once({aa_css}))
        dw = SimpleNamespace(**vars(old_dw), figure_css_once=once({dw_css}))
        page = market.render_document("x", markdown=markdown, ascii_artist=aa, dragowing=dw)
        self.assertEqual((page.count(aa_css), page.count(dw_css)), (1, 1))
        self.assertEqual(page.count("<pre>A</pre>"), 2)
        self.assertEqual(page.count('<img alt="c">'), 2)
        self.assertIn("<style>.own{}</style>", page)
        aa.figure_css_once.assert_called_once()
        dw.figure_css_once.assert_called_once()

        # A plan's title is a row, so the block adds no heading under any section depth.
        plan = {"title": "水やりと成長", "phenomenon": "早く育つ",
                "variables": [{"id": "w", "label": "水", "unit": "mL"}, {"id": "h", "label": "高さ"}],
                "axes": {"x": "w", "y": "h"}}
        blocks, = market.hypothesis_records(plan)
        self.assertNotIn("heading", [b["type"] for b in blocks["blocks"]])
        html = pagelib.page_fence_html(__import__("json").dumps(blocks["blocks"]))
        self.assertIsNone(re.search(r"<h[1-6]", html))
        self.assertIn("<dt>検証計画</dt><dd>水やりと成長</dd>", html)
        page = "<h4>部品</h4>" + html + "<h4>次</h4>"
        levels = [int(n) for n in re.findall(r"<h([1-6])", page)]
        self.assertTrue(all(b - a <= 1 for a, b in zip(levels, levels[1:])), levels)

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
        self.assertIn(partslib.card(title="A < B", trusted_html="<p>first</p>"), page)
        self.assertIn(partslib.card(title="B & C", trusted_html="<p>second</p>"), page)
        self.assertLess(page.index("<p>second</p>"), page.index("<p>footer</p>"))
        self.assertNotIn("<script", page)
        for bad in (None, "x", [(" ", "x")], [("a", 1)], [("a",)], [("a", "b")]*9):
            with self.subTest(cards=bad), self.assertRaises(ValueError):
                market.render_document("", markdown=markdown, cards=bad)
        self.assertEqual(markdown.markdown_to_html.call_count, 3)

    def test_figure_spacing_delegates_host_default_without_rewriting_record(self):
        source = '{"kind":"series","args":{"spacing":"wide"}}'
        spec = {"data": []}
        markup = '<figure class="dragowing-figure" data-figure-spacing="wide"></figure>'
        dragowing = SimpleNamespace(figure_fence_spec=Mock(return_value=spec),
                                    figure_fence_html=Mock(return_value=markup))
        renderer = Mock(return_value=markup)
        for selected in ("narrow", "wide"):
            renderers = market.fence_renderers(dragowing=dragowing, figure_spacing=selected)
            self.assertEqual(renderers["dragowing-figure"](source), markup)
            dragowing.figure_fence_html.assert_called_with(source, spacing=selected)
            market.fence_renderers(dragowing=dragowing, figure_spacing=selected,
                figure_renderer=renderer)["dragowing-figure"](source)
            dragowing.figure_fence_spec.assert_called_with(source, spacing=selected)
            renderer.assert_called_with(spec, div_id="market-figure-1")
        def fragment(text, *, fence_renderers, **_):
            return fence_renderers["dragowing-figure"](text)
        page = market.render_document(source, markdown=SimpleNamespace(markdown_to_html=fragment),
            dragowing=dragowing, figure_spacing="narrow")
        self.assertIn(markup, page)
        dragowing.figure_fence_html.assert_called_with(source, spacing="narrow")
        self.assertIn('figure.dragowing-figure[data-figure-spacing=narrow]{margin:4px 0}', page)
        self.assertIn('figure.dragowing-figure[data-figure-spacing=wide]{margin:24px 0}', page)

    def test_figure_fit_is_host_display_only(self):
        svg = '<svg width="700" height="500" viewBox="0 0 700 500"><text>測定値</text></svg>'
        opening = '<figure class="dragowing-figure" data-figure-spacing="wide" data-figure-spacing-explicit="true">'
        static = opening + svg + '</figure>'
        scrub = opening + '<div class="dw-plot">' + svg + '</div><ol class="dw-read"></ol></figure>'
        scrub_wrapped = (opening + '<div class="dw-scrub"><style>.dw-scrub{width:100%}</style>'
                         '<div class="dw-plot">' + svg + '</div><ol class="dw-read"></ol></div></figure>')
        empty_scrub = opening + '<div class="dw-scrub"></div></figure>'
        gif = opening + '<img width="700" height="500" alt="GIF"></figure>'
        foreign = '<div class="plotly">' + svg + '</div>'
        source = '{"kind":"bar","args":{"spacing":"wide"}}'
        provider = SimpleNamespace(figure_fence_html=Mock(return_value=static), figure_fence_spec=Mock(return_value={}))
        native = market.fence_renderers(dragowing=provider, figure_spacing="narrow")
        fit = market.fence_renderers(dragowing=provider, figure_spacing="narrow", figure_display="fit")
        self.assertEqual(native["dragowing-figure"](source), static)
        fitted = fit["dragowing-figure"](source)
        provider.figure_fence_html.assert_called_with(source, spacing="narrow")
        self.assertIn(opening[:-1] + ' data-figure-display="fit">', fitted)
        self.assertEqual(fitted.count(svg), 1)
        self.assertEqual(fitted.count('type="checkbox"'), 1)
        self.assertIn("原寸 / Full size", fitted)
        css = market.fragment_css(fitted)
        self.assertIn('figure.dragowing-figure[data-figure-display=fit] .dw-plot{max-width:100%;min-width:0}', css)
        self.assertIn('figure.dragowing-figure[data-figure-display=fit]>:is(svg,img),'
                      'figure.dragowing-figure[data-figure-display=fit] .dw-plot>svg'
                      '{max-width:100%!important;height:auto}', css)
        self.assertIn('figure.dragowing-figure[data-figure-display=fit]'
                      ':has(>.ui-figure-size>input:checked) .dw-plot{max-width:none}', css)
        self.assertIn(':has(>.ui-figure-size>input:checked)>:is(svg,img),'
                      'figure.dragowing-figure[data-figure-display=fit]'
                      ':has(>.ui-figure-size>input:checked) .dw-plot>svg{max-width:none!important}', css)
        self.assertIn('@media print{.ui-figure-size{display:none}}', css)
        self.assertNotIn('ui-figure-size', market.fragment_css(static))
        # A live host can prepare the very same styles before any chart exists.
        # Pre-rendered fit figures still auto-select them and never duplicate CSS.
        self.assertEqual(market.fragment_css("", figure_display="fit"), css)
        self.assertEqual(market.fragment_css(fitted, figure_display="fit"), css)
        self.assertEqual(market.fragment_css("<p>plain</p>", figure_display="fit"), css)
        self.assertNotIn("dragowing-figure", market.fragment_css(""))
        self.assertEqual(market.fragment_css(static, figure_display="native"), market.fragment_css(static))
        # Interactive scrub figures and GIFs share the same choice; only the
        # opening tag and control are added, the drawing bytes stay put.
        for content in (scrub, scrub_wrapped, gif):
            with self.subTest(content=content):
                provider.figure_fence_html.return_value = content
                fitted_content = fit["dragowing-figure"](source)
                self.assertIn(opening[:-1] + ' data-figure-display="fit">', fitted_content)
                self.assertEqual(fitted_content.count('type="checkbox"'), 1)
                self.assertIn(content[len(opening):], fitted_content)
                # Fitting an already fitted figure never stacks a second control.
                provider.figure_fence_html.return_value = fitted_content
                self.assertEqual(fit["dragowing-figure"](source), fitted_content)
        for skipped in (foreign, empty_scrub):
            with self.subTest(skipped=skipped):
                provider.figure_fence_html.return_value = skipped
                self.assertEqual(fit["dragowing-figure"](source), skipped)
                self.assertNotIn('ui-figure-size', market.fragment_css(skipped))
        # A custom renderer's provider-shaped output gets the same choice,
        # so a live host is not left at native size; foreign markup is not.
        custom = Mock(return_value=scrub_wrapped)
        renderer = market.fence_renderers(dragowing=provider, figure_display="fit", figure_renderer=custom)
        self.assertIn('data-figure-display="fit"', renderer["dragowing-figure"](source))
        custom.assert_called_once_with({}, div_id="market-figure-1")
        custom.return_value = foreign
        self.assertEqual(renderer["dragowing-figure"](source), foreign)
        for invalid in (None, True, "stretch", []):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    market.fence_renderers(figure_display=invalid)
                with self.assertRaises(ValueError):
                    market.fragment_css("", figure_display=invalid)

    def test_comparison_cards_share_interactive_sequence(self):
        def fragment(source, *, fence_renderers, **_):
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
        self.assertIn('width:max-content', block)
        self.assertIn('max-width:100%', block)
        self.assertIn('padding-block:0.5em', block)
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


def test_nav_sections_shows_one_named_section_at_a_time():
    """🧭 look: sections cuts a document at the headings the nav names, into native details of one name; anything else is left alone."""
    import re
    from pswlib import page as pagelib, render_market as market
    nav = pagelib.page_fragment([{"type": "nav", "look": "sticky sections", "items": [
        {"icon": "📈", "label": "図 <a>", "href": "#図"}, {"label": "外", "href": "https://example.com/"}, {"label": "箱の中", "href": "#boxed"},
        {"label": "表", "href": "#表"}, {"label": "無い", "href": "#none"}]}])
    before, figure = '<h1 id="t">題</h1><p>前</p>', '<h2 id="図">図</h2><p>1</p><h3 id="other">ほか</h3><div><h3 id="boxed">箱</h3></div>'
    table, after = '<h3 id="表">表</h3><ul><li>2</li></ul>', '<h1 id="next">次の文書</h1><p>後</p>'
    html = market.nav_sections(before + nav + "<p>案内</p>" + figure + table + after)
    assert html.startswith(before + '<div class="ui-nav-sections">' + nav) and html.endswith("</details></div>" + after)
    sections = re.findall(r'<details class="ui-nav-section" name="(ui-nav-[0-9a-f]{8})" data-ui-nav-at="(\d+)"( open)?><summary>(.*?)</summary>(.*?)</details>', html, re.S)
    assert [(at, shown, label, body) for _, at, shown, label, body in sections] == [
        ("1", " open", "📈図 &lt;a&gt;", figure), ("4", "", "表", table)]                        # a heading in a box, an address and a missing one cut nothing
    assert len({name for name, *_ in sections}) == 1 and "<p>案内</p><details" in html
    css = pagelib.page_fragment_css(html)
    assert '[data-ui-nav-at="4"][open])>.ui-navbar li:nth-child(4)>a' in css and '[data-ui-nav-at="5"]' not in css
    # 📖 The checkbox stands before the sections, not in a :has(): Chrome 161 took seconds for each restyle with :has(:checked) beside
    # a long textarea. All shown, each section has its real height (a guessed one moved what a link had just scrolled to); in a closed
    # section a figure driven by its scroll stands still, or it restyles the page every frame.
    assert not re.search(r"ui-nav-[a-z]+(?:>[^,{]*)?:(?:not\(:)?has\([^{]*:checked", css)
    assert ".ui-nav-every:checked~.ui-nav-section::details-content{content-visibility:visible}" in css
    assert ".ui-nav-every:not(:checked)~.ui-nav-section:not([open]) :is(.dw-dot,.dw-cursor,.ui-tab-row){animation:none!important}" in css
    assert "@media print{.ui-nav-every,.ui-nav-all{display:none}.ui-nav-section::details-content{content-visibility:visible}}" in css
    every, = re.findall(r'</nav><input type="checkbox" class="ui-nav-every" id="([^"]+)"><label class="ui-nav-all" for="([^"]+)">', html)
    assert every[0] == every[1]
    for left in (before + figure + table, before + nav.replace(" sections", "") + figure + table, before + nav + figure):
        assert market.nav_sections(left) == left
