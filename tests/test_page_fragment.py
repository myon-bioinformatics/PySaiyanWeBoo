"""Static Markdown blocks share the existing PSWB component/page implementation."""
import json
import unittest
import pysaiyanweboo as ui


class PageFragmentTests(unittest.TestCase):
    def test_stats_progress_and_existing_components(self):
        blocks = [
            {"type": "stats", "items": [["全体", 24], ["成功", 21], ["残り", 3, "未完了"]]},
            {"type": "progress", "id": "done", "label": "処理状況", "value": 21, "maximum": 24},
            {"type": "details", "summary": "詳細", "blocks": [{"type": "text", "text": "<script>"}]},
            {"type": "tabs", "id": "sample", "tabs": [
                {"label": "結果", "blocks": [{"type": "text", "text": "結果A"}]},
                {"label": "根拠", "blocks": [{"type": "table", "headers": ["項目"], "rows": [["例"]]}]}]},
        ]
        fragment = ui.page_fragment(blocks)
        self.assertEqual(fragment, ui.page_fence_html(json.dumps(blocks)))
        self.assertIn(ui.stat_tiles((("全体", "24"), ("成功", "21"), ("残り", "3", "未完了"))), fragment)
        self.assertIn(ui.progress_html("処理状況", id="done", value=21, maximum=24), fragment)
        self.assertIn("<details", fragment)
        self.assertIn("data-ui-tabs", fragment)
        self.assertIn("&lt;script&gt;", fragment)
        self.assertNotIn("<script", fragment)
        css = ui.page_fragment_css(fragment)
        self.assertIn(ui.css_source("records.css"), css)
        self.assertIn(ui.css_source("busy.css"), css)
        self.assertIn(ui.tabs_css(), css)
        self.assertNotIn(ui.css_source("records.css"), ui.page_fragment_css("<p>x</p>"))
        full = ui.page_document({"schema": "pswb-page/1", "title": "Example", "blocks": blocks})
        self.assertIn(fragment, full)
        self.assertIn(css, full)

    def test_static_only_is_recursive(self):
        for dynamic in ("journal", "runbook"):
            for block in ({"type": dynamic}, {"type": "card", "blocks": [{"type": dynamic}]},
                          {"type": "details", "summary": "x", "blocks": [{"type": dynamic}]},
                          {"type": "tabs", "id": "x", "tabs": [
                              {"label": "one", "blocks": [{"type": dynamic}]},
                              {"label": "two", "blocks": []}]}):
                with self.subTest(dynamic=dynamic, block=block), self.assertRaisesRegex(ValueError, "static"):
                    ui.page_fragment([block])

    def test_malformed_inputs_are_not_raw_html(self):
        for source in ("{}", "null", '[{"type":"raw_html","text":"<script>"}]',
                       '[{"type":"text","type":"output","text":"x"}]',
                       '[{"type":"stats","items":[["bad",NaN]]}]',
                       '[{"type":"stats","items":[["bad",1e999]]}]',
                       '[{"type":"progress","id":"x","label":"x","value":9,"maximum":3}]',
                       '[{"type":"details","summary":"x","open":"yes"}]',
                       " " * (256 * 1024 + 1)):
            with self.subTest(source=source[:120]), self.assertRaises(ValueError):
                ui.page_fence_html(source)
        self.assertIn("&lt;script&gt;", ui.page_fence_html('[{"type":"text","text":"<script>"}]'))

    def test_indeterminate_ring_and_zero(self):
        for value in (None, 0):
            block = {"type":"progress", "id":"count", "label":"作業", "value":value,
                     "maximum":8, "shape":"ring"}
            self.assertEqual(ui.page_fragment([block]),
                             ui.progress_html("作業", id="count", value=value, maximum=8, shape="ring"))


if __name__ == "__main__":
    unittest.main()
