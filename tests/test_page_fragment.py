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

    def test_shared_relative_media_timeline(self):
        import copy
        audio = ui.media_audio_track(ui.studio_audio_plan("A4 C5 D5 E5", 120, 8))
        video = ui.media_frame_track([200, 300, 500])
        tracks = [audio, video]
        original = copy.deepcopy(tracks)
        block = {"type": "media-timeline", "tracks": tracks, "duration_us": 1_000_000,
                 "position_us": 500_000}
        html = ui.page_fragment([block])
        self.assertEqual(html, ui.page_fence_html(json.dumps([block])))
        self.assertEqual(html, ui.media_timeline_html(tracks, duration_us=1_000_000,
                                                      position_us=500_000))
        self.assertEqual(tracks, original)
        self.assertEqual([n["start_us"] for n in audio["clips"]], [0, 250000, 500000, 750000])
        self.assertEqual([n["start_us"] for n in video["clips"]], [0, 200000, 500000])
        self.assertIn('data-position-us="500000"', html)
        self.assertIn('data-duration-us="1000000"', html)
        self.assertIn(ui.media_timeline_css(), ui.page_fragment_css(html))
        self.assertNotIn(ui.media_timeline_css(), ui.page_fragment_css("<p>plain</p>"))
        full = ui.page_document({"schema": "pswb-page/1", "title": "Timeline", "blocks": [block]})
        self.assertIn(html, full)
        self.assertIn(ui.media_timeline_css(), full)
        self.assertNotIn("<script", html)

    def test_media_timeline_boundaries_and_frame_order(self):
        import copy
        track = ui.media_frame_track([100, 200, 300], order="pingpong")
        self.assertEqual([n["label"] for n in track["clips"]], ["Frame 1", "Frame 2", "Frame 3", "Frame 2"])
        self.assertEqual([n["start_us"] for n in track["clips"]], [0, 100000, 300000, 600000])
        self.assertEqual(sum(n["duration_us"] for n in track["clips"]), 800000)
        clip = {"id": "a", "label": "<script>&", "start_us": 5, "duration_us": 5}
        row = {"id": "a", "label": "字幕", "clips": [clip]}
        original = copy.deepcopy(row)
        self.assertIn("&lt;script&gt;&amp;", ui.media_timeline_html([row], duration_us=10, position_us=10))
        self.assertEqual(ui.media_timeline_spec([row], duration_us=10)["tracks"][0], row)
        for changed in ({"start_us": -1}, {"start_us": True}, {"duration_us": 0},
                        {"duration_us": 6}, {"duration_us": 1.0}, {"extra": 1}):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                ui.media_timeline_spec([{**row, "clips": [{**clip, **changed}]}], duration_us=10)
        for bad in ([row, row], [{**row, "clips": [clip, {**clip, "id": "b"}]}],
                    [{**row, "clips": [clip, {**clip, "start_us": 0}]}]):
            with self.assertRaises(ValueError):
                ui.media_timeline_spec(bad, duration_us=10)
        self.assertEqual(ui.media_timeline_spec([{**row, "clips": []}], duration_us=10)["tracks"][0]["clips"], [])
        with self.assertRaises(ValueError):
            ui.media_timeline_html([row], duration_us=10, position_us=11)
        self.assertEqual(row, original)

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
