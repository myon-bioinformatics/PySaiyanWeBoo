"""Static Markdown blocks share the existing PSWB component/page implementation."""
import json
import re, unittest
from unittest.mock import patch

import pysaiyanweboo as ui
from pswlib import components as componentslib  # #710: split out of pysaiyanweboo.py
from pswlib import parts as partslib  # #710: split out of pysaiyanweboo.py
from pswlib import sources as sourceslib  # #710: split out of pysaiyanweboo.py
from pswlib import forms as formslib  # 📝 #710: form controls and small parts live in pswlib/forms.py
from pswlib import page as pagelib  # 📄 #710: page documents live in pswlib/page.py
from pswlib import study_media as studylib  # 📖 #710: study cards, mode panels and the media timeline live in pswlib/study_media.py
from pswlib import controls as controlslib  # 🎛️ #710: page controls live in pswlib/controls.py
import pswlib   # 🏷 a source checkout finds the held ironlib (vendor/ironlib) through pswlib
from ironlib import json_structure
from pswlib import round_face as rf   # 🙂 #711 Phase 3: the round face lives in pswlib/round_face.py


class PageFragmentTests(unittest.TestCase):
    def test_revision_reuses_existing_component_and_styles(self):
        block = {"type": "revision", "old": "scripts/<old>&.py", "new": "talklib/<new>&.py",
                 "old_label": "削除 <旧>", "new_label": "追加 <新>", "id": "path-change"}
        original = dict(block)
        fragment = pagelib.page_fragment([block])
        self.assertEqual(fragment, partslib.revision_html(
            block["old"], block["new"], old_label=block["old_label"],
            new_label=block["new_label"], id=block["id"]))
        self.assertEqual(fragment, pagelib.page_fence_html(json.dumps([block], ensure_ascii=False)))
        self.assertIn("&lt;old&gt;&amp;", fragment)
        self.assertIn("&lt;new&gt;&amp;", fragment)
        self.assertIn("削除 &lt;旧&gt;", fragment)
        self.assertNotIn("<old>", fragment)
        self.assertEqual(block, original)
        nested = [{"type": "card", "title": "移設差分", "blocks": [block]}]
        self.assertIn(fragment, pagelib.page_fragment(nested))
        full = pagelib.page_document({"schema": "pswb-page/1", "title": "差分", "blocks": nested})
        self.assertIn(fragment, full)
        for name in ("shared.css", "revision.css"):
            self.assertIn(sourceslib.css_source(name), pagelib.page_fragment_css(fragment))
            self.assertIn(sourceslib.css_source(name), full)
            self.assertNotIn(sourceslib.css_source(name), pagelib.page_fragment_css("<p>plain</p>"))
        self.assertNotIn("<script", full)

    def test_revision_empty_side_and_text_boundaries(self):
        for old, new in (("", "追加"), ("削除", ""), ("旧" * 4000, "新" * 4000)):
            with self.subTest(old_length=len(old), new_length=len(new)):
                block = {"type": "revision", "old": old, "new": new}
                self.assertEqual(pagelib.page_fragment([block]), partslib.revision_html(old, new))
        block = {"type": "revision", "old": "旧", "new": "新", "old_label": "削" * 100, "new_label": "追" * 100}
        self.assertEqual(pagelib.page_fragment([block]), partslib.revision_html(
            "旧", "新", old_label=block["old_label"], new_label=block["new_label"]))

    def test_revision_rejects_invalid_fields_and_duplicate_json(self):
        base = {"type": "revision", "old": "旧", "new": "新"}
        invalid = [base | {"unexpected": "value"}, base | {"id": "bad id"},
                   {"type": "revision", "new": "新"}, {"type": "revision", "old": "旧"}]
        for field in ("old", "new"):
            invalid.extend(base | {field: value} for value in (None, 1, [], "x" * 4001, "\x00", "\ud800"))
        for field in ("old_label", "new_label"):
            invalid.extend(base | {field: value} for value in (None, 1, "", " ", "x" * 101, "\x00", "\ud800"))
        for block in invalid:
            with self.subTest(block=block), self.assertRaises(ValueError):
                pagelib.page_fragment([block])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            pagelib.page_fence_html('[{"type":"revision","old":"a","old":"b","new":"c"}]')

    def test_browser_media_timeline_contract(self):
        from support import node26, node_js
        if not node26():
            self.skipTest("Node 26+ required")
        notes = [{"note": name, "start_us": start, "duration_us": 218978}
                 for name, start in zip(("A4", "C5", "E5"), (0, 218978, 437956), strict=True)]
        audio = studylib.media_audio_track(notes)
        video = studylib.media_frame_track([100, 200, 300], order="pingpong")
        duration = 1_000_000
        expected = studylib.media_timeline_spec([audio, video], duration_us=duration)
        fixtures = {"notes": notes, "video": video, "duration": duration}
        script = r"""
import assert from "node:assert/strict";
import {mediaTimelineSpec, mediaAudioTrack, mediaDurationUs, mediaSpanTrack, secondsToMediaUs} from "./js/media-timeline.js";
const {notes, video, duration} = JSON.parse(process.argv[2]);
const audio = mediaAudioTrack(notes);
const actual = mediaTimelineSpec([audio, video], duration);
assert.equal(mediaDurationUs([video]), 800000);
assert.equal(secondsToMediaUs(0.2125), 212500);
assert.equal(secondsToMediaUs(1 / 3), 333333);
assert.equal(secondsToMediaUs(2 / 3), 666667);
assert.equal(secondsToMediaUs(0), 0);
for (const invalid of [-1, NaN, Infinity, "1", null]) assert.throws(() => secondsToMediaUs(invalid));
const song = {notes: Array.from({length:9}, (_, i) => ({hz:440, start:i/3, duration:0.85/3})), starts:[0,1,2]};
const track = mediaAudioTrack(song.notes.map(n => ({note:n.hz, start_us:secondsToMediaUs(n.start), duration_us:secondsToMediaUs(n.duration)})));
const total = mediaDurationUs([track]);
const sections = mediaSpanTrack(["B","A","B"], song.starts.map(secondsToMediaUs), total);
assert.deepEqual(sections.clips.map(c=>[c.label,c.start_us,c.duration_us]), [["B",0,1000000],["A",1000000,1000000],["B",2000000,950000]]);
assert.equal(track.clips[1].start_us, 333333);
assert.equal(track.clips[1].duration_us, 283333);
assert.equal(total, 2950000);
assert.throws(() => mediaTimelineSpec([audio, audio], duration));
assert.throws(() => mediaTimelineSpec([{...audio, clips:[audio.clips[0],{...audio.clips[1],start_us:0}]}],duration));
assert.throws(() => mediaTimelineSpec([audio], 0));
assert.throws(() => mediaSpanTrack(["A","B"],[0,0],100));
assert.throws(() => mediaTimelineSpec([{...audio,id:"bad\n"}],duration));
assert.equal(mediaTimelineSpec([{...audio,clips:[]}],duration).tracks[0].clips.length,0);
console.log(JSON.stringify(actual));
"""
        self.assertEqual(json.loads(node_js(script, json.dumps(fixtures)).stdout), expected)
        self.assertIn(studylib.media_timeline_css(), sourceslib.bundled_css())
        self.assertIn('data-ui-media-timeline', sourceslib.js_source("media-timeline.js"))

    def test_stats_progress_and_existing_components(self):
        blocks = [
            {"type": "stats", "items": [["全体", 24], ["成功", 21], ["残り", 3, "未完了"]]},
            {"type": "progress", "id": "done", "label": "処理状況", "value": 21, "maximum": 24},
            {"type": "details", "summary": "詳細", "blocks": [{"type": "text", "text": "<script>"}]},
            {"type": "tabs", "id": "sample", "tabs": [
                {"label": "結果", "blocks": [{"type": "text", "text": "結果A"}]},
                {"label": "根拠", "blocks": [{"type": "table", "headers": ["項目"], "rows": [["例"]]}]}]},
        ]
        fragment = pagelib.page_fragment(blocks)
        self.assertEqual(fragment, pagelib.page_fence_html(json.dumps(blocks)))
        self.assertIn(formslib.stat_tiles((("全体", "24"), ("成功", "21"), ("残り", "3", "未完了"))), fragment)
        self.assertIn(controlslib.progress_html("処理状況", id="done", value=21, maximum=24), fragment)
        self.assertIn("<details", fragment)
        self.assertIn("data-ui-tabs", fragment)
        self.assertIn("&lt;script&gt;", fragment)
        self.assertNotIn("<script", fragment)
        css = pagelib.page_fragment_css(fragment)
        self.assertIn(sourceslib.css_source("records.css"), css)
        self.assertIn(sourceslib.css_source("busy.css"), css)
        self.assertIn(pagelib.tabs_css(), css)
        self.assertNotIn(sourceslib.css_source("records.css"), pagelib.page_fragment_css("<p>x</p>"))
        full = pagelib.page_document({"schema": "pswb-page/1", "title": "Example", "blocks": blocks})
        self.assertIn(fragment, full)
        self.assertIn(css, full)

    def test_shared_relative_media_timeline(self):
        import copy
        audio = studylib.media_audio_track([{"note": name, "start_us": start, "duration_us": 250000}
                                      for name, start in zip(("A4", "C5", "D5", "E5"), (0, 250000, 500000, 750000), strict=True)])
        video = studylib.media_frame_track([200, 300, 500])
        tracks = [audio, video]
        original = copy.deepcopy(tracks)
        block = {"type": "media-timeline", "tracks": tracks, "duration_us": 1_000_000,
                 "position_us": 500_000}
        html = pagelib.page_fragment([block])
        self.assertEqual(html, pagelib.page_fence_html(json.dumps([block])))
        self.assertEqual(html, studylib.media_timeline_html(tracks, duration_us=1_000_000,
                                                      position_us=500_000))
        self.assertEqual(tracks, original)
        self.assertEqual([n["start_us"] for n in audio["clips"]], [0, 250000, 500000, 750000])
        self.assertEqual([n["start_us"] for n in video["clips"]], [0, 200000, 500000])
        self.assertIn('data-position-us="500000"', html)
        self.assertIn('data-duration-us="1000000"', html)
        self.assertIn(studylib.media_timeline_css(), pagelib.page_fragment_css(html))
        self.assertNotIn(studylib.media_timeline_css(), pagelib.page_fragment_css("<p>plain</p>"))
        full = pagelib.page_document({"schema": "pswb-page/1", "title": "Timeline", "blocks": [block]})
        self.assertIn(html, full)
        self.assertIn(studylib.media_timeline_css(), full)
        self.assertNotIn("<script", html)

    def test_media_timeline_at_half_open_boundaries(self):
        notes = studylib.media_audio_track([{"note": "D4", "start_us": 6, "duration_us": 3},
                                      {"note": "C4", "start_us": 1, "duration_us": 5}])
        contact = {"id": "lf", "label": "左前", "clips": [
            {"id": "on", "label": "接地", "start_us": 4, "duration_us": 4}]}
        tracks = [notes, contact, {"id": "empty", "label": "空", "clips": []}]
        block = {"type": "media-timeline", "tracks": tracks, "duration_us": 10}
        for at, expected in [(0, {}), (1, {"audio": "note-1"}), (5, {"audio": "note-1", "lf": "on"}),
                             (6, {"audio": "note-0", "lf": "on"}), (8, {"audio": "note-0"}), (10, {})]:
            with self.subTest(at=at):
                self.assertEqual(studylib.media_timeline_at(tracks, duration_us=10, position_us=at), expected)
                source = json.dumps([dict(block, position_us=at)])
                self.assertEqual(pagelib.page_fence_html(source).count('aria-current="time"'), len(expected))
                self.assertEqual(pagelib.page_fence_text(source).count("* ["), len(expected))
        text = pagelib.page_fence_text(json.dumps([dict(block, position_us=6)]), width=24)
        self.assertIn("* [6,9) D4 (note-0)", text)
        self.assertIn("* [4,8) 接地 (on)", text)
        self.assertIn("空 (empty)", text)
        self.assertNotIn("\x1b", text)
        self.assertLess(text.index("C4"), text.index("D4"))
        unsafe = dict(block, label="位置\x9b31m\x7f")
        self.assertIn("位置\ufffd31m\ufffd", pagelib.page_fence_text(json.dumps([unsafe])))
        for at in (-1, True, None, 1.5, 11):
            with self.subTest(at=at), self.assertRaises(ValueError):
                studylib.media_timeline_at(tracks, duration_us=10, position_us=at)
        with self.assertRaises(ValueError):
            studylib.media_timeline_at([contact, contact], duration_us=10, position_us=0)

    def test_media_timeline_boundaries_and_frame_order(self):
        import copy
        track = studylib.media_frame_track([100, 200, 300], order="pingpong")
        self.assertEqual([n["label"] for n in track["clips"]], ["Frame 1", "Frame 2", "Frame 3", "Frame 2"])
        self.assertEqual([n["start_us"] for n in track["clips"]], [0, 100000, 300000, 600000])
        self.assertEqual(sum(n["duration_us"] for n in track["clips"]), 800000)
        clip = {"id": "a", "label": "<script>&", "start_us": 5, "duration_us": 5}
        row = {"id": "a", "label": "字幕", "clips": [clip]}
        original = copy.deepcopy(row)
        self.assertIn("&lt;script&gt;&amp;", studylib.media_timeline_html([row], duration_us=10, position_us=10))
        self.assertEqual(studylib.media_timeline_spec([row], duration_us=10)["tracks"][0], row)
        for changed in ({"start_us": -1}, {"start_us": True}, {"duration_us": 0},
                        {"duration_us": 6}, {"duration_us": 1.0}, {"extra": 1}):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                studylib.media_timeline_spec([{**row, "clips": [{**clip, **changed}]}], duration_us=10)
        for bad in ([row, row], [{**row, "clips": [clip, {**clip, "id": "b"}]}],
                    [{**row, "clips": [clip, {**clip, "start_us": 0}]}]):
            with self.assertRaises(ValueError):
                studylib.media_timeline_spec(bad, duration_us=10)
        self.assertEqual(studylib.media_timeline_spec([{**row, "clips": []}], duration_us=10)["tracks"][0]["clips"], [])
        with self.assertRaises(ValueError):
            studylib.media_timeline_html([row], duration_us=10, position_us=11)
        self.assertEqual(row, original)

    def test_static_only_is_recursive(self):
        for dynamic in ("journal", "runbook"):
            for block in ({"type": dynamic}, {"type": "card", "blocks": [{"type": dynamic}]},
                          {"type": "details", "summary": "x", "blocks": [{"type": dynamic}]},
                          {"type": "tabs", "id": "x", "tabs": [
                              {"label": "one", "blocks": [{"type": dynamic}]},
                              {"label": "two", "blocks": []}]}):
                with self.subTest(dynamic=dynamic, block=block), self.assertRaisesRegex(ValueError, "static"):
                    pagelib.page_fragment([block])

    def test_both_fences_use_one_ironmate_decode_at_the_utf8_limit(self):
        blocks = [{"type": "text", "text": "日本語🍠"}]
        source = json.dumps(blocks, ensure_ascii=False)
        source += " " * (256 * 1024 - len(source.encode("utf-8")))
        for render, expected in ((pagelib.page_fence_html, pagelib.page_fragment(blocks)),
                                 (pagelib.page_fence_text, "日本語🍠\n")):
            with self.subTest(render=render.__name__), \
                 patch.object(json_structure, "parse_json", wraps=json_structure.parse_json) as parse, \
                 patch.object(ui, "json", wraps=json) as local:
                self.assertEqual(render(source), expected)
                parse.assert_called_once_with(source, preserve_numbers=False)   # 📜 JSON first; a TOON body takes parse_toon
                local.loads.assert_not_called()
                with self.assertRaisesRegex(ValueError, "256 KiB"):
                    render(source + " ")

    def test_malformed_inputs_are_not_raw_html(self):
        for source in (b"[]", "{", "{}", "null", '[{"type":"raw_html","text":"<script>"}]',
                       '[{"type":"text","text":"\ud800"}]', r'[{"type":"text","text":"\ud800"}]',
                       '[{"type":"text","type":"output","text":"x"}]',
                       '[{"type":"stats","items":[["bad",NaN]]}]',
                       '[{"type":"stats","items":[["bad",1e999]]}]',
                       '[{"type":"progress","id":"x","label":"x","value":9,"maximum":3}]',
                       '[{"type":"details","summary":"x","open":"yes"}]',
                       " " * (256 * 1024 + 1)):
            for render in (pagelib.page_fence_html, pagelib.page_fence_text):
                with self.subTest(render=render.__name__, source=source[:120]), self.assertRaises(ValueError):
                    render(source)
        self.assertIn("&lt;script&gt;", pagelib.page_fence_html('[{"type":"text","text":"<script>"}]'))

    def test_indeterminate_ring_and_zero(self):
        for value in (None, 0):
            block = {"type":"progress", "id":"count", "label":"作業", "value":value,
                     "maximum":8, "shape":"ring"}
            self.assertEqual(pagelib.page_fragment([block]),
                             controlslib.progress_html("作業", id="count", value=value, maximum=8, shape="ring"))

    def test_parameter_controls_html_and_css(self):
        fragment = partslib.parameter_controls_html(
            [
                {"id": "ma", "label": "球 A の質量 m_A", "unit": "[kg]", "min": 0.5, "max": 3.0, "step": 0.1, "value": 1.0},
                {"id": "th0", "label": "初期角 θ0", "unit": "[deg]", "min": 1, "max": 30, "step": 1, "value": 3, "value_text": "3°"},
            ],
            buttons=[{"id": "toggle", "label": "一時停止", "primary": True}, {"id": "reset", "label": "リセット"}],
            metrics=[{"id": "ysep", "label": "壁離脱高さ", "value": "1.000 m"}],
            title="パラメータ",
            id="sim-controls",
        )
        self.assertIn('class="ui-params"', fragment)
        self.assertIn('id="sim-controls"', fragment)
        self.assertIn('<output class="ui-params-value" id="th0-value" for="th0">3°</output>', fragment)
        self.assertIn('class="ui-button ui-button-primary" id="toggle"', fragment)
        self.assertIn('<dl class="ui-params-metrics">', fragment)
        mode_panel = partslib.parameter_controls_html(
            choices=[
                {"label": "素焼き板", "value": "porous", "selected": True},
                {"label": "イオンを通さない壁", "value": "impermeable"},
            ],
            buttons=[{"id": "reset-cell", "label": "リセット"}],
            metrics=[{"id": "m-current", "label": "外部電流", "value": "1.10 V"}],
            note="素焼き板は電荷を中和します。",
            note_id="cell-note",
        )
        self.assertIn('data-ui-choice="porous" aria-pressed="true"', mode_panel)
        self.assertIn('data-ui-choice="impermeable" aria-pressed="false"', mode_panel)
        self.assertIn('<p class="ui-params-note" id="cell-note">', mode_panel)
        css = pagelib.page_fragment_css(fragment)
        self.assertIn(partslib.parameter_controls_css(), css)
        self.assertNotIn(partslib.parameter_controls_css(), pagelib.page_fragment_css("<p>x</p>"))
        for bad in ([], [{"id": "a", "label": "", "min": 0, "max": 1, "step": 0.1, "value": 0.5}],
                    [{"id": "a", "label": "x", "min": 2, "max": 1, "step": 0.1, "value": 1.5}],
                    [{"id": "a", "label": "x", "min": 0, "max": 1, "step": 0, "value": 0.5}]):
            with self.assertRaises(ValueError):
                partslib.parameter_controls_html(bad)


    def test_parameter_controls_reject_ambiguous_dom_ids_and_out_of_range_value(self):
        control = {"id": "a", "label": "長いパラメータ A", "min": 0, "max": 1, "step": 0.1, "value": 0.5}
        other = {**control, "id": "b"}
        for controls, kwargs in (
            ([control, control], {}),
            ([control, {**other, "id": "a-value"}], {}),
            ([{**control, "value_id": "a"}], {}),
            ([{**control, "value_id": ""}], {}),
            ([control], {"id": "a-value"}),
            ([control], {"choices": [{"id": "a", "label": "選択"}]}),
            ([control], {"note_id": "a-value"}),
            ([control], {"choices": [{"id": "mode", "label": "選択"}], "note_id": "mode"}),
            ([control], {"choices": [{"id": "mode", "label": "A"}, {"id": "mode", "label": "B"}]}),
            ([control], {"buttons": [{"id": "a", "label": "開始"}]}),
            ([control], {"metrics": [{"id": "a-value", "label": "計測"}]}),
            ([control], {"buttons": [{"id": "same", "label": "開始"}],
                         "metrics": [{"id": "same", "label": "計測"}]}),
            ([{**control, "value": -0.1}], {}),
            ([{**control, "value": 1.1}], {}),
        ):
            with self.subTest(controls=controls, kwargs=kwargs), self.assertRaises(ValueError):
                partslib.parameter_controls_html(controls, **kwargs)
        for value in (0, 1):
            fragment = partslib.parameter_controls_html(
                [{**control, "id": "renamed", "value": value, "value_id": "readout"}, other],
                id="panel", buttons=[{"id": "go", "label": "開始"}],
                choices=[{"id": "mode", "label": "選択"}], note_id="note",
                metrics=[{"id": "result", "label": "計測"}])
            self.assertIn('id="mode" data-ui-choice=', fragment)
            self.assertIn('id="note"', fragment)
            self.assertIn('id="readout" for="renamed"', fragment)
            self.assertIn('for="renamed"', fragment)
            self.assertIn(f'value="{value}"', fragment)

    def test_keyboard_and_trackpad_components(self):
        kb = partslib.keyboard_html(target_id="prompt-box", id="kb")
        self.assertIn('data-ui-keyboard', kb)
        self.assertIn('data-ui-keyboard-target="prompt-box"', kb)
        self.assertIn('data-ui-key="Backspace"', kb)
        custom = partslib.keyboard_html([[{"key": "a", "label": "A", "wide": True}]])
        self.assertIn('data-ui-wide="true"', custom)
        tp = partslib.trackpad_html(x=25, y=75, id="tp")
        self.assertIn('data-ui-trackpad', tp)
        self.assertIn('data-ui-cursor', tp)
        self.assertIn('x: 25% · y: 75%', tp)
        css = pagelib.page_fragment_css(kb + tp)
        self.assertIn(partslib.keyboard_css(), css)
        self.assertIn(partslib.trackpad_css(), css)
        self.assertNotIn(partslib.keyboard_css(), pagelib.page_fragment_css("<p>x</p>"))
        self.assertIn("export function pressKey", sourceslib.js_source("keyboard.js"))
        self.assertIn("export function moveCursor", sourceslib.js_source("trackpad.js"))
        for bad in ([], [[]], [[{"label": "missing-key"}]]):
            with self.assertRaises(ValueError):
                partslib.keyboard_html(bad)
        with self.assertRaises(ValueError):
            partslib.trackpad_html(x=101, y=50)

    def test_page_fence_params_block(self):
        import json
        spec = [{
            "type": "params",
            "id": "filter-params",
            "title": "ろ材パラメータ",
            "choices": [
                {"label": "流動性ろ材 (エア循環)", "value": "fluidized", "selected": True},
                {"label": "ロールろ材 (固定式)", "value": "roll"},
            ],
            "buttons": [{"id": "clean", "label": "週1掃除 (リセット)"}],
            "controls": [
                {"id": "air", "label": "エアレーション流量", "unit": "[L/min]", "min": 0, "max": 20, "step": 1, "value": 12},
            ],
            "metrics": [
                {"id": "clog", "label": "目詰まり率", "value": "0%"},
                {"id": "eff", "label": "硝化効率", "value": "74%"},
            ],
            "note": "エアレーションでろ材が循環し目詰まりを防ぎます。",
        }]
        html = pagelib.page_fence_html(json.dumps(spec))
        self.assertIn('class="ui-params"', html)
        self.assertIn('data-ui-choice="fluidized" aria-pressed="true"', html)
        self.assertIn('id="air"', html)
        self.assertIn('id="clog"', html)
        self.assertIn(partslib.parameter_controls_css(), pagelib.page_fragment_css(html))
        with self.assertRaises(ValueError):
            pagelib.page_fence_html(json.dumps([{"type": "params", "unknown": 1}]))

    def test_notice_stepper_and_list_blocks(self):
        """The parts first tried as ui-mock pictures (toast, stepper, rows), as real static blocks."""
        blocks = [{"type": "notice", "text": "保存 <済>", "title": "完了"}, {"type": "notice", "text": "残りわずか", "tone": "warn"},
                  {"type": "stepper", "steps": ["入力", "確認 <b>", "完了"], "current": 2},
                  {"type": "list", "items": [{"text": "見積もり <件>", "icon": "田", "note": "10:24", "href": "https://example.com/a?x=1&y=2"},
                                              {"text": "請求書"}]}]
        fragment = pagelib.page_fragment(blocks)
        self.assertEqual(fragment, (
            partslib.notice("保存 <済>", title="完了") + partslib.notice("残りわずか", tone="warn")
            + '<ol class="ui-stepper" aria-label="手順"><li data-state="done">入力<span class="ui-visually-hidden">（済）</span></li>'
            '<li aria-current="step">確認 &lt;b&gt;</li><li>完了</li></ol>'
            '<ul class="ui-list"><li><a class="ui-list-row" href="https://example.com/a?x=1&amp;y=2"><b aria-hidden="true">田</b>'
            '<span>見積もり &lt;件&gt;</span><small>10:24</small></a></li><li><div class="ui-list-row"><span>請求書</span></div></li></ul>'))
        self.assertEqual(fragment, pagelib.page_fence_html(json.dumps(blocks, ensure_ascii=False)))
        self.assertNotIn("<script", fragment)
        css = pagelib.page_fragment_css(fragment)
        for rule in (".ui-callout{", ".ui-stepper{", ".ui-list-row{", ".ui-visually-hidden"):
            self.assertIn(rule, css)
        self.assertNotIn(".ui-stepper{", pagelib.page_fragment_css("<p>plain</p>"))
        self.assertIn('<li aria-current="step">a</li><li>b</li>', pagelib.page_fragment([{"type": "stepper", "steps": ["a", "b"]}]))
        self.assertEqual(pagelib.page_fence_text(json.dumps(blocks, ensure_ascii=False)).rstrip("\n").split("\n"), [
            "ℹ️ 完了：保存 <済>", "", "⚠️ 残りわずか", "", "✓ 1 入力", "▶ 2 確認 <b>", "  3 完了", "",
            "田 見積もり <件> — 10:24 <https://example.com/a?x=1&y=2>", "• 請求書"])
        for bad in ({"type": "notice"}, {"type": "notice", "text": "t", "tone": "pink"}, {"type": "notice", "text": "t", "href": "x"},
                    {"type": "stepper", "steps": ["a"]}, {"type": "stepper", "steps": ["a"] * 9},
                    {"type": "stepper", "steps": ["a", "b"], "current": 0}, {"type": "stepper", "steps": ["a", "b"], "current": 4},
                    {"type": "stepper", "steps": ["a", 2]}, {"type": "stepper", "steps": ["a", "b"], "current": True},
                    {"type": "list", "items": []}, {"type": "list", "items": ["a"]}, {"type": "list", "items": [{"icon": "a"}]},
                    {"type": "list", "items": [{"text": "a", "href": "javascript:alert(1)"}]},
                    {"type": "list", "items": [{"text": "a", "onclick": "x"}]}):
            with self.subTest(block=bad):
                with self.assertRaises(ValueError):
                    pagelib.page_fragment([bad])

    # 🧱 the parts that began as ui-mock pictures: (block, its exact HTML, its terminal lines, CSS it needs)
    PARTS = {
        "checklist": ({"title": "公開 <前>", "items": [{"text": "鍵 <b>", "checked": True, "note": ".env"}, {"text": "ログ", "checked": "", "note": ""}]},
                      '<div class="ui-checklist"><p class="ui-checklist-head"><b>公開 &lt;前&gt;</b></p><ul class="ui-list" aria-label="公開 &lt;前&gt;">'
                      '<li><label class="ui-list-row"><input type="checkbox" checked><span>鍵 &lt;b&gt;</span><small>.env</small></label></li>'
                      '<li><label class="ui-list-row"><input type="checkbox"><span>ログ</span></label></li></ul></div>',
                      ["公開 <前> 1 / 2", "☑ 鍵 <b> — .env", "☐ ログ"], (".ui-checklist{", ".ui-list-row{")),
        "accordion": ({"id": "qa", "one": True, "items": [{"text": "Q <1>", "note": "A\n\n<i>B", "open": True},
                                                          {"text": "Q2", "note": "", "blocks": [{"type": "divider"}]}]},
                      '<div class="ui-accordion"><details name="ui-fold-qa" open><summary>Q &lt;1&gt;</summary><div><p>A</p><p>&lt;i&gt;B</p></div></details>'
                      '<details name="ui-fold-qa"><summary>Q2</summary><div><hr class="ui-rule"></div></details></div>',
                      ["▾ Q <1>", "  A", "  ", "  <i>B", "▾ Q2", "  " + "─" * 24], (".ui-accordion{",)),
        "gallery": ({"label": "工房 <\">", "items": [{"title": "紙 <b>", "note": "印刷", "art": "📄", "href": "#pdf?a&b"},
                                                    {"title": "絵", "note": "", "art": "", "src": "./a.png?x&y"}]},
                    '<section class="ui-gallery" tabindex="0" aria-label="工房 &lt;&quot;&gt;"><ul><li><a class="ui-gallery-card" href="#pdf?a&amp;b">'
                    '<span class="ui-gallery-art" aria-hidden="true">📄</span><b>紙 &lt;b&gt;</b><small>印刷</small></a></li><li><div class="ui-gallery-card">'
                    '<img src="./a.png?x&amp;y" alt="" loading="lazy" decoding="async"><b>絵</b></div></li></ul></section>',
                    ['工房 <">', "📄 紙 <b> — 印刷 <#pdf?a&b>", "• 絵"], (".ui-gallery{",)),
        "switch": ({"id": "deep", "label": "詳しく <b>", "note": "数式 <i>", "on": True, "blocks": [{"type": "text", "text": "v = d / t"}], "off": [{"type": "divider"}]},
                   '<div class="ui-toggle"><div class="ui-toggle-row"><label class="ui-switch" for="ui-switch-deep"><input class="ui-switch-input" type="checkbox" role="switch" '
                   'id="ui-switch-deep" name="ui-switch-deep" checked><span>詳しく &lt;b&gt;</span><span class="ui-switch-state" aria-hidden="true" data-on="オン" data-off="オフ"></span></label>'
                   '<small>数式 &lt;i&gt;</small></div><div class="ui-toggle-panel" data-ui-state="on"><p class="ui-toggle-state"><b>オン</b></p><p>v = d / t</p></div>'
                   '<div class="ui-toggle-panel" data-ui-state="off"><p class="ui-toggle-state"><b>オフ</b></p><hr class="ui-rule"></div></div>',
                   ["🔘 詳しく <b>：オン — 数式 <i>", "▸ オン", "  v = d / t", "▸ オフ", "  " + "─" * 24], (".ui-toggle-row{", ".ui-switch-input{", ":focus-visible")),
        "filter": ({"label": "工房 <\">", "tags": ["作る <b>", "音", "未公開"], "items": [{"text": "紙 <b>", "icon": "📄", "note": "印刷", "href": "#pdf?a&b", "tags": "作る <b>"},
                                                                              {"text": "作曲", "icon": "", "note": "", "value": 3, "href": "", "tags": "音|作る <b>"}, {"text": "他", "tags": ""}]},
                   '<div class="ui-filter"><p class="ui-filter-head"><b>工房 &lt;&quot;&gt;</b></p><div class="ui-filter-chips" role="group" aria-label="工房 &lt;&quot;&gt;">'
                   '<label><input type="checkbox" value="1">作る &lt;b&gt;</label><label><input type="checkbox" value="2">音</label><label><input type="checkbox" value="3" data-ui-none>未公開</label></div>'
                   '<ul class="ui-list" aria-label="工房 &lt;&quot;&gt;"><li data-ui-tags="1"><a class="ui-list-row" href="#pdf?a&amp;b"><b aria-hidden="true">📄</b><span>紙 &lt;b&gt;</span>'
                   '<small>印刷</small></a></li><li data-ui-tags="2 1"><div class="ui-list-row"><span>作曲</span><span class="ui-list-value">3</span></div></li>'
                   '<li data-ui-tags=""><div class="ui-list-row"><span>他</span></div></li></ul><p class="ui-filter-none"><span aria-hidden="true">🈳</span> 該当なし</p>'
                   '<p class="ui-filter-count"> / 3</p></div>',
                   ['🏷️ 工房 <">  [作る <b>] [音] [未公開]', "📄 紙 <b> — 印刷 <#pdf?a&b>  [作る <b>]", "• 作曲  3  [音]  [作る <b>]", "• 他"], (".ui-filter-chips{", ".ui-list-row{")),
        "dialog": ({"id": "about", "label": "詳しく <?>", "title": "説明 <b>", "note": "本文 <i>", "blocks": [{"type": "text", "text": "中"}]},
                   '<button type="button" class="ui-button" popovertarget="ui-dialog-about">詳しく &lt;?&gt;</button>'
                   '<div class="ui-dialog" id="ui-dialog-about" popover role="dialog" aria-labelledby="ui-dialog-about:title"><div class="ui-dialog-head">'
                   '<b id="ui-dialog-about:title">説明 &lt;b&gt;</b><button type="button" class="ui-button" autofocus popovertarget="ui-dialog-about" '
                   'popovertargetaction="hide" aria-label="閉じる">✕</button></div><p>本文 &lt;i&gt;</p>'
                   '<p>中</p></div>',
                   ["┌─ 🪟 説明 <b> " + "─" * 24 + "┐", "│ 本文 <i>", "│ 中", "└" + "─" * 38 + "┘"], (".ui-dialog{",)),
        "bubbles": ({"items": [{"text": "空き <は>?", "who": "A <b>", "side": "left", "reaction": ""},
                               {"text": "あります", "who": "", "side": "right", "reaction": "👍"}]},
                    '<ol class="ui-bubbles"><li><small>A &lt;b&gt;</small><p>空き &lt;は&gt;?</p></li><li data-ui-mine><small role="img" aria-label="自分">🙋</small><p>あります</p><span>👍</span></li></ol>',
                    ["A <b>：「空き <は>?」", "        🙋：「あります」👍"], (".ui-bubbles{",)),
        "divider": ({"text": "または <b>"}, '<p class="ui-rule"><span>または &lt;b&gt;</span></p>', ["── または <b> ──"], (".ui-rule{",)),
        "screen": ({"chrome": "phone", "title": "受信 <箱>", "note": "1 <件>", "blocks": [{"type": "divider"}]},
                   '<section class="ui-screen" data-ui-frame="phone" aria-label="受信 &lt;箱&gt;"><p class="ui-screen-bar"><span aria-hidden="true"></span>'
                   '<b>受信 &lt;箱&gt;</b></p><div class="ui-screen-body"><p>1 &lt;件&gt;</p><hr class="ui-rule"></div></section>',
                   ["┌─ 受信 <箱> " + "─" * 26 + "┐", "│ 1 <件>", "│ " + "─" * 24, "└" + "─" * 38 + "┘"], (".ui-screen{", ".ui-rule{")),
        "nav": ({"label": "道具 <\">", "look": "sticky", "items": [{"icon": "🏠", "label": "表紙 <b>", "href": "../?a&b", "here": ""},
                                                                  {"icon": "", "label": "紙", "href": "#paper", "here": True}, {"label": "絵", "href": "https://example.com/"}]},
                '<nav class="ui-navbar" aria-label="道具 &lt;&quot;&gt;" data-ui-look="sticky"><ul><li><a href="../?a&amp;b"><span aria-hidden="true">🏠</span><span>表紙 &lt;b&gt;</span></a></li>'
                '<li><a href="#paper" aria-current="page"><span>紙</span></a></li><li><a href="https://example.com/"><span>絵</span></a></li></ul></nav>',
                ['道具 <">', "  🏠 表紙 <b> <../?a&b>", "▶ 紙 <#paper>", "  絵 <https://example.com/>"], (".ui-navbar{", "[data-ui-look~=sticky]{position:sticky")),
        "menu": ({"id": "more", "label": "ほか <?>", "items": [{"icon": "📄", "text": "紙 <b>", "note": "印刷", "href": "#pdf?a&b"}, {"icon": "", "text": "絵", "note": "", "href": "./a"}]},
                 '<button type="button" class="ui-button" popovertarget="ui-menu-more">ほか &lt;?&gt;</button><nav class="ui-menu" id="ui-menu-more" popover aria-label="ほか &lt;?&gt;">'
                 '<ul class="ui-list"><li><a class="ui-list-row" href="#pdf?a&amp;b"><b aria-hidden="true">📄</b><span>紙 &lt;b&gt;</span><small>印刷</small></a></li>'
                 '<li><a class="ui-list-row" href="./a"><span>絵</span></a></li></ul></nav>',
                 ["▾ ほか <?>", "  📄 紙 <b> — 印刷 <#pdf?a&b>", "  • 絵 <./a>"], (".ui-menu{", ".ui-list-row{")),
        "pager": ({"prev": "1 <章>", "prev_href": "./1?a&b", "next": "3 章", "next_href": "#c3", "up": "目次", "up_href": "../"},
                  '<nav class="ui-series" aria-label="前後のページ"><a rel="prev" href="./1?a&amp;b"><small>← 前へ</small><b>1 &lt;章&gt;</b></a>'
                  '<a rel="next" href="#c3"><small>次へ →</small><b>3 章</b></a><a href="../"><small>↑ 上へ</small><b>目次</b></a></nav>',
                  ["← 前へ 1 <章> <./1?a&b>", "次へ → 3 章 <#c3>", "↑ 上へ 目次 <../>"], (".ui-series{",)),
        "search": ({"label": "論文 <件>", "action": "https://example.com/find", "name": "term", "placeholder": "例 \"x\"", "value": "a&b", "button": "探す <›>",
                    "hidden": [{"name": "lang", "value": "ja <\">"}, {"name": "all", "value": ""}]},
                   '<form class="ui-search" role="search" method="get" action="https://example.com/find" target="_blank" rel="noopener noreferrer">'
                   '<label><span>論文 &lt;件&gt;</span><input class="ui-input" type="search" name="term" value="a&amp;b" placeholder="例 &quot;x&quot;" required></label>'
                   '<small>↗ 入力した言葉を example.com へ送り、新しいタブで開きます</small><button class="ui-button">探す &lt;›&gt;</button>'
                   '<input type="hidden" name="lang" value="ja &lt;&quot;&gt;"><input type="hidden" name="all" value=""></form>',
                   ["🔍 論文 <件> <https://example.com/find?lang=ja+%3C%22%3E&all=&term=a%26b>"], (".ui-search{",)),
        "tally": ({"label": "注文 <\">", "unit": "円", "note": "税 <込>", "items": [
                       {"text": "弁当 <b>", "icon": "🍱", "note": "茶つき", "value": 680, "most": 2, "count": 2, "off": ""},
                       {"text": "割引", "icon": "", "note": "", "value": -50, "most": "", "count": 1, "off": ""}, {"text": "品切れ", "value": 0, "off": True}]},
                  '<form class="ui-tally" method="dialog" aria-label="注文 &lt;&quot;&gt;"><p><b>注文 &lt;&quot;&gt;</b></p><ul class="ui-list">'
                  '<li style="--v:680"><label class="ui-list-row"><b aria-hidden="true">🍱</b><span>弁当 &lt;b&gt;</span><small>茶つき</small><span class="ui-list-value">680 円</span>'
                  '<select autocomplete="off"><option>0</option><option>1</option><option selected>2</option></select></label></li>'
                  '<li style="--v:-50"><label class="ui-list-row"><input type="checkbox" autocomplete="off" checked><span>割引</span><span class="ui-list-value">-50 円</span></label></li>'
                  '<li><label class="ui-list-row"><input type="checkbox" autocomplete="off" disabled><span>品切れ</span><span class="ui-list-value">0 円</span></label></li></ul>'
                  '<p class="ui-tally-sum"><button type="reset" class="ui-button" aria-label="最初に戻す">↺</button><span>計 <i></i></span><b>合計 <i></i> 円</b></p><small>税 &lt;込&gt;</small></form>',
                  ['🧮 注文 <">', "[2] 🍱 弁当 <b> — 茶つき  680 円", "☑ 割引  -50 円", "× 品切れ  0 円", "計 3  合計 1310 円", "税 <込>"], (".ui-tally{", ".ui-list-row{")),
    }

    def test_a_tally_of_cells_and_of_shared_choices(self):
        seats = {"type": "tally", "id": "seat", "label": "席", "look": "cells", "columns": 3, "one": True, "items": [
            {"text": "A1"}, {"text": "", "count": ""}, {"text": "A2", "count": 1}, {"text": "B10", "off": True}]}
        fragment = pagelib.page_fragment([seats])
        self.assertIn('<ul class="ui-tally-cells" style="--n:3"><li><label><input type="radio" name="ui-tally-seat" autocomplete="off"><span>A1</span></label></li><li aria-hidden="true"></li>', fragment)
        self.assertNotIn("合計", fragment)                                                                               # nothing to add up without a value
        self.assertEqual(pagelib.page_fence_text(json.dumps([seats])).rstrip("\n").split("\n"), ["🧮 席", " A1       [A2]", "×B10", "計 1"])
        asked = {"type": "tally", "label": "答え", "choices": [{"text": "はい", "value": 2}, {"text": "少し", "value": 1}], "items": [{"text": "一", "count": 2}, {"text": "二"}]}
        fragment = pagelib.page_fragment([asked])
        self.assertIn('data-ui-answers style="--c1:2;--c2:1;"', fragment)
        self.assertIn('<span>一</span><select autocomplete="off"><option>—</option><option>はい</option><option selected>少し</option></select>', fragment)
        self.assertEqual(pagelib.page_fence_text(json.dumps([asked])).rstrip("\n").split("\n"), ["🧮 答え", "[少し] 一", "[—] 二", "計 1  合計 1"])

    def test_ui_mock_parts_are_static_blocks_on_the_page_and_in_a_terminal(self):
        self.assertLessEqual(set(self.PARTS), set(pagelib.PAGE_BLOCKS))
        for kind, (fields, markup, lines, rules) in self.PARTS.items():
            block = {"type": kind, **fields}
            text, before = json.dumps([block], ensure_ascii=False), json.dumps(block)
            with self.subTest(kind=kind):
                fragment = pagelib.page_fragment([block])
                self.assertEqual(fragment, markup)
                self.assertNotIn("<script", fragment)
                self.assertEqual(pagelib.page_fence_html(text), fragment)
                self.assertIn(fragment, pagelib.page_document({"schema": "pswb-page/1", "title": "部品", "blocks": [block]}))
                self.assertEqual(pagelib.page_fence_text(text, width=40).rstrip("\n").split("\n"), lines)
                self.assertEqual(json.dumps(block), before)
                css = pagelib.page_fragment_css(fragment)
                for rule in rules:
                    self.assertIn(rule, css)
        self.assertEqual(pagelib.page_fragment([{"type": "divider"}]), '<hr class="ui-rule">')
        self.assertIn('<span aria-hidden="true">●●●</span>', pagelib.page_fragment([{"type": "screen", "title": "窓"}]))       # a window by default
        # ✕ close: a real checkbox in the bar takes the screen off the page (CSS :has, no script); the terminal names it in the title
        closing = [{"type": "screen", "title": "明細 <1>", "close": True, "note": "合計"}]
        shown = pagelib.page_fragment(closing)
        self.assertIn('<b>明細 &lt;1&gt;</b><label class="ui-screen-close"><input type="checkbox" autocomplete="off" '
                      'aria-label="明細 &lt;1&gt; を閉じる"><span aria-hidden="true">✕</span></label></p>', shown)
        self.assertIn(".ui-screen:has(>.ui-screen-bar>.ui-screen-close:not([data-ui-close])>input:checked){display:none}", pagelib.page_fragment_css(shown))
        # ↩ close: fold keeps the bar and hides the body; the same box brings it back
        folded = pagelib.page_fragment([{"type": "screen", "title": "当番表", "close": "fold", "note": "月〜金"}])
        self.assertIn('<label class="ui-screen-close" data-ui-close="fold"><input type="checkbox" autocomplete="off" aria-label="当番表 をしまう">'
                      '<span aria-hidden="true">✕</span><span aria-hidden="true">↩</span></label>', folded)
        self.assertIn(".ui-screen-close[data-ui-close=fold]>input:checked)>.ui-screen-body{display:none}", pagelib.page_fragment_css(folded))
        self.assertNotIn("<script", shown)
        self.assertTrue(pagelib.page_fence_text(json.dumps(closing, ensure_ascii=False), width=40).startswith("┌─ 明細 <1> ✕ ─"))
        self.assertNotIn("ui-screen-close", pagelib.page_fragment([{"type": "screen", "title": "窓", "close": False}]))
        for bad in ("yes", 1, 0, None):
            with self.assertRaisesRegex(ValueError, "close is true, false or fold"):
                pagelib.page_fragment([{"type": "screen", "title": "窓", "close": bad}])
        for plain in ("<p>plain</p>", pagelib.page_fragment([{"type": "notice", "text": "t"}, {"type": "list", "items": [{"text": "a"}]}])):
            self.assertNotIn(sourceslib.css_source("parts.css"), pagelib.page_fragment_css(plain))                                      # only for the parts

    def test_ui_mock_parts_in_toon_read_as_the_same_json(self):
        source = """[8]:
  - type: checklist
    items[2]{text,checked,note}:
      鍵,true,.env
      ログ,"",""
  - type: gallery
    look: clear shadow
    items[2]{art,title,note,href}:
      📄,紙,"","#pdf"
      "",絵,色,""
  - type: breadcrumb
    items[2]{label,href}:
      表紙,"./"
      紙,""
  - type: bubbles
    items[2]{text,side}:
      はい,right
      いいえ,""
  - type: nav
    items[2]{icon,label,href,here}:
      🏠,表紙,"./",""
      "",ここ,"",true
  - type: menu
    id: m
    items[1]{icon,text,note,href}:
      📄,紙,"","#pdf"
  - type: pager
    prev: ""
    prev_href: ""
    next: 紙
    next_href: "#pdf"
  - type: search
    action: "https://example.com/"
    placeholder: ""
    hidden[1]{name,value}:
      hl,ja
"""
        blocks = [{"type": "checklist", "items": [{"text": "鍵", "checked": True, "note": ".env"}, {"text": "ログ"}]},
                  {"type": "gallery", "look": "clear shadow", "items": [{"art": "📄", "title": "紙", "href": "#pdf"}, {"title": "絵", "note": "色"}]},
                  {"type": "breadcrumb", "items": [{"label": "表紙", "href": "./"}, "紙"]}, {"type": "bubbles", "items": [{"text": "はい", "side": "right"}, {"text": "いいえ"}]},
                  {"type": "nav", "items": [{"icon": "🏠", "label": "表紙", "href": "./"}, {"label": "ここ", "here": True}]}, {"type": "menu", "id": "m", "items": [{"icon": "📄", "text": "紙", "href": "#pdf"}]},
                  {"type": "pager", "next": "紙", "next_href": "#pdf"}, {"type": "search", "action": "https://example.com/", "hidden": [{"name": "hl", "value": "ja"}]}]
        self.assertEqual(pagelib.page_fence_html(source), pagelib.page_fragment(blocks))                                             # an empty cell = a field left out
        self.assertEqual(pagelib.page_fence_text(source), pagelib.page_fence_text(json.dumps(blocks)))
        self.assertIn('<li><a aria-current="page"><span>ここ</span></a></li>', pagelib.page_fragment(blocks))                      # the one that is here needs no link
        self.assertIn('name="q" required', pagelib.page_fragment(blocks))
        self.assertIn('<button class="ui-button" aria-label="検索">🔍</button>', pagelib.page_fragment(blocks))

    def test_a_gallery_card_may_hold_blocks(self):
        held = [{"type": "accordion", "items": [{"text": "Q", "note": "A"}]}]
        cards = {"type": "gallery", "look": "wide", "items": [
            {"title": "道具 <b>", "note": "印", "art": "🧰", "href": "#a?b&c", "blocks": held}, {"title": "表", "blocks": held}, {"title": "空", "href": "#d", "blocks": ""}]}
        fragment, inner = pagelib.page_fragment([cards]), pagelib.page_fragment(held)
        self.assertEqual(fragment, '<section class="ui-gallery" tabindex="0" aria-label="一覧" data-ui-look="wide"><ul>'
                         '<li><div class="ui-gallery-card"><span class="ui-gallery-art" aria-hidden="true">🧰</span><b><a href="#a?b&amp;c">道具 &lt;b&gt;</a></b>'
                         f'<small>印</small><div>{inner}</div></div></li><li><div class="ui-gallery-card"><b>表</b><div>{inner}</div></div></li>'
                         '<li><a class="ui-gallery-card" href="#d"><b>空</b></a></li></ul></section>')                       # never a link round the parts
        self.assertEqual(pagelib.page_fence_text(json.dumps([cards])).rstrip("\n").split("\n"),
                         ["一覧", "🧰 道具 <b> — 印 <#a?b&c>", "  ▾ Q", "    A", "• 表", "  ▾ Q", "    A", "• 空 <#d>"])
        self.assertIn("[data-ui-look~=wide]>ul>li{flex-basis:min(480px,88%)}", pagelib.page_fragment_css(fragment))
        # 📏 the row is the containing block of what its cards hold: a part's visually hidden text (a stepper's ✓) is absolute, and
        # without this it sits outside the row's own scrolling and widens the whole page by the row's length
        self.assertIn(".ui-gallery{position:relative;margin:16px 0;overflow-x:auto;", pagelib.page_fragment_css(fragment))
        for bad in ("x", [{"type": "journal", "id": "j"}], [{"type": "nope"}]):
            with self.subTest(blocks=bad), self.assertRaises(ValueError):
                pagelib.page_fragment([{"type": "gallery", "items": [{"title": "t", "blocks": bad}]}])

    def test_a_filter_that_picks_one_has_an_all_chip_and_no_empty_state_it_cannot_reach(self):
        block = {"type": "filter", "one": True, "tags": ["春", "夏"], "items": [{"text": "桜", "tags": "春"}, {"text": "海", "tags": "夏"}]}
        fragment = pagelib.page_fragment([block])
        self.assertRegex(fragment, r'<div class="ui-filter-chips" role="radiogroup" aria-label="絞り込み"><label><input type="radio" name="(ui-filter-[0-9a-f]{8})" value="0" checked>すべて</label>'
                                   r'<label><input type="radio" name="\1" value="1">春</label><label><input type="radio" name="\1" value="2">夏</label></div>')
        self.assertNotIn("🈳", fragment)                                                                                   # every tag has a row
        self.assertIn('name="ui-filter-sea"', pagelib.page_fragment([{**block, "id": "sea"}]))
        self.assertIn("🈳", pagelib.page_fragment([{**block, "tags": ["春", "夏", "秋"]}]))
        css = pagelib.page_fragment_css(fragment)
        eight = {"type": "filter", "tags": list("abcdefgh"), "items": [{"text": t, "tags": t} for t in "abcdefgh"]}
        self.assertEqual(pagelib.page_fragment_css(pagelib.page_fragment([eight])), css)                                             # one fixed sheet: a host's CSP lists one hash
        for n in range(1, 9):
            self.assertIn(f"[data-ui-tags~='{n}']{{visibility:visible;block-size:auto;overflow:visible;counter-increment:ui-shown}}", css)
        self.assertNotIn("style=", pagelib.page_fragment([eight, {"type": "switch", "label": "s", "blocks": [eight]}]))

    def test_tabs_as_a_pull_down(self):
        tabs = {"type": "tabs", "id": "t", "tabs": [{"label": "紙 <\">", "blocks": [{"type": "text", "text": "中"}]}, {"label": "絵"}]}
        fragment, css = pagelib.page_fragment([{**tabs, "look": "select clear"}]), pagelib.tabs_css()
        self.assertEqual(fragment, '<div class="ui-tabs" data-ui-tabs data-ui-look="select clear"><label class="ui-tab-row"><span aria-hidden="true">🗂️</span>'
                         '<select id="ui-tabs-t" aria-label="表示の切り替え" autocomplete="off"><option>紙 &lt;&quot;&gt;</option><option>絵</option></select></label>'
                         '<div class="ui-tab-panel" data-ui-tab="紙 &lt;&quot;&gt;"><p>中</p></div><div class="ui-tab-panel" data-ui-tab="絵"></div></div>')
        self.assertIn(css, pagelib.page_fragment_css(fragment))
        self.assertIn("@supports selector(:has(*)){.ui-tab-panel{display:none}", css)                                      # no :has(): every panel is read
        self.assertRegex(css, r"@media print\{.*\.ui-tab-panel\[data-ui-tab\]\{display:block\}")                           # and on paper
        self.assertEqual(pagelib.page_fence_text(json.dumps([{**tabs, "look": "select"}])), pagelib.page_fence_text(json.dumps([tabs])))
        for count in (1, 9):
            with self.subTest(count=count), self.assertRaises(ValueError):
                pagelib.page_fragment([{"type": "tabs", "look": "select", "tabs": [{"label": "a"}] * count}])
        self.assertIn(".ui-accordion summary{padding:16px!important;list-style-position:inside;", sourceslib.css_source("parts.css"))   # ▶ keeps off the border in any host

    def test_look_dresses_the_box_like_blocks_only(self):
        rows, tabs = [{"text": "a"}], [{"label": "a"}, {"label": "b"}]
        boxes = [{"type": "card"}, {"type": "section", "title": "t"}, {"type": "details", "summary": "s"}, {"type": "accordion", "items": rows},
                 {"type": "list", "items": rows}, {"type": "checklist", "items": rows}, {"type": "gallery", "items": [{"title": "t"}]},
                 {"type": "dialog", "id": "d", "title": "t"}, {"type": "screen", "title": "t"}, {"type": "tabs", "id": "t", "tabs": tabs},
                 {"type": "switch", "id": "s", "label": "s", "off": [{"type": "divider"}]}, {"type": "filter", "tags": ["x"], "items": rows}]
        for block, look in [(b, "clear strong shadow") for b in boxes] + [
                ({"type": "tabs", "id": "t", "tabs": tabs}, "segments clear"), ({"type": "gallery", "items": [{"title": "t"}]}, "wide shadow"), ({"type": "links", "items": [{"href": "#a"}]}, "buttons"),
                ({"type": "nav", "items": [{"label": "a", "href": "#a"}]}, "sticky shadow")]:
            with self.subTest(block=block["type"], look=look):
                dressed = pagelib.page_fragment([{**block, "look": look}])
                self.assertEqual(dressed.count(f' data-ui-look="{look}"'), 1)
                self.assertEqual(dressed.replace(f' data-ui-look="{look}"', ""), pagelib.page_fragment([block]))
                self.assertEqual(pagelib.page_fragment([{**block, "look": ""}]), pagelib.page_fragment([block]))
                self.assertIn("[data-ui-look~=clear]", pagelib.page_fragment_css(dressed))
                for bad in ("pink", look + " " + look.split()[0], ["clear"], None):
                    with self.assertRaises(ValueError):
                        pagelib.page_fragment([{**block, "look": bad}])
        for block in ({"type": "card", "look": "segments"}, {"type": "list", "items": rows, "look": "buttons"}, {"type": "rating", "items": [{"label": "a", "value": 1}], "look": "clear"},
                      {"type": "divider", "look": "clear"}, {"type": "breadcrumb", "items": ["a", "b"], "look": "clear"}, {"type": "bubbles", "items": rows, "look": "clear"},
                      {"type": "list", "items": rows, "look": "sticky"}, {"type": "menu", "items": [{"text": "a", "href": "#a"}], "look": "clear"}):
            with self.subTest(refused=block), self.assertRaises(ValueError):
                pagelib.page_fragment([block])

    def test_card_action_and_blocks_that_name_themselves(self):
        card = {"type": "card", "title": "PDF", "text": "印刷", "note": "無料 <b>", "action": "開く <›>", "href": "#pdf"}
        fragment = pagelib.page_fragment([card])
        self.assertTrue(fragment.startswith('<section class="ui-card"><h3>PDF</h3><p>印刷</p><small class="ui-muted">無料 &lt;b&gt;</small>'))
        self.assertIn('<p class="ui-links" data-ui-look="buttons"><a href="#pdf">開く &lt;›&gt;</a></p>', fragment)
        self.assertEqual(pagelib.page_fence_text(json.dumps([card]), width=24).split("\n")[1:4], ["│ 印刷", "│ 無料 <b>", "│ [開く <›>] <#pdf>"])
        for kind, block, name in (("progress", {"label": "p", "value": 1}, r'id="(ui-progress-[0-9a-f]{8})"'), ("dialog", {"title": "t"}, r'id="(ui-dialog-[0-9a-f]{8})"'),
                                  ("menu", {"items": [{"text": "a", "href": "#x"}]}, r'id="(ui-menu-[0-9a-f]{8})"'),
                                  ("tabs", {"tabs": [{"label": "a"}, {"label": "b"}]}, r'name="(ui-tabs-[0-9a-f]{8})"'),
                                  ("accordion", {"one": True, "items": [{"text": "a"}]}, r'name="(ui-fold-[0-9a-f]{8})"'),
                                  ("switch", {"label": "a", "off": [{"type": "divider"}]}, r'id="(ui-switch-[0-9a-f]{8})"'),
                                  ("filter", {"one": True, "tags": ["x"], "items": [{"text": "a"}]}, r'name="(ui-filter-[0-9a-f]{8})"')):
            with self.subTest(kind=kind):                                                                                  # the same block, the same id
                one, two = (pagelib.page_fragment([{"type": kind, **block}]) for _ in range(2))
                self.assertEqual(one, two)
                self.assertRegex(one, name)
                changed = json.loads(json.dumps(block).replace('"p"', '"q"').replace('"t"', '"u"').replace('"a"', '"c"'))
                self.assertNotEqual(re.search(name, one)[1], re.search(name, pagelib.page_fragment([{"type": kind, **changed}]))[1])

    def test_a_menu_in_two_views_has_two_ids_and_closes_on_a_link_to_the_same_page(self):
        menu = {"type": "menu", "items": [{"text": "a", "href": "#x"}]}
        page = pagelib.page_document({"schema": "pswb-page/1", "title": "t", "blocks": [menu]})
        views = [{"source": f"tools/#{name}", "document": page} for name in ("a", "b")]
        parts = componentslib.component_parts("views", views)
        ids = re.findall(r'id="(ui-menu-[^"]+)"', parts["html"])
        self.assertEqual([key[-2:] for key in ids], ["-a", "-b"])
        self.assertEqual(re.findall(r'popovertarget="([^"]+)"', parts["html"]), ids)
        self.assertIn(sourceslib.js_source("sheet.js"), parts["js"])
        self.assertIn("""closest('[popover] a[href^="#"]')""", sourceslib.js_source("sheet.js"))
        plain = [{**view, "document": page.replace("ui-menu-", "other-")} for view in views[:1]]
        self.assertNotIn(sourceslib.js_source("sheet.js"), componentslib.component_parts("views", plain)["js"])

    def test_dialog_label_ids_cannot_collide_with_distinct_authored_ids(self):
        for ids in (("a", "b"), ("a", "a-title"), ("a-title", "a")):
            with self.subTest(ids=ids):
                blocks = [{"type": "dialog", "id": key, "title": f"説明 {n}"} for n, key in enumerate(ids)]
                fragment = pagelib.page_fragment(blocks)
                actual_ids = re.findall(r'\bid="([^"]+)"', fragment)
                self.assertEqual(len(actual_ids), 4)
                self.assertEqual(len(set(actual_ids)), 4)
                for n, key in enumerate(ids):
                    self.assertIn(f'popovertarget="ui-dialog-{key}"', fragment)
                    self.assertIn(f'aria-labelledby="ui-dialog-{key}:title"', fragment)
                    self.assertIn(f'<b id="ui-dialog-{key}:title">説明 {n}</b>', fragment)

    def test_ui_mock_parts_refuse_what_they_do_not_know(self):
        row, bad_link = {"text": "a"}, "javascript:alert(1)"
        many = {"list": 101, "checklist": 101, "accordion": 101, "bubbles": 101, "gallery": 101}
        cases = [{"type": kind, **fields, "onclick": "x"} for kind, (fields, *_) in self.PARTS.items()]                    # a field no block has
        for kind, count in many.items():
            item = {"title": "a"} if kind == "gallery" else row
            pagelib.page_fragment([{"type": kind, "items": [item] * (count - 1)}])                                              # the most it takes
            cases += [{"type": kind, "items": items} for items in ([], [item] * count, None, item, [3], [{**item, "onclick": "x"}], [{"note": "a"}], [dict.fromkeys(item, "")])]
            cases.append({"type": kind})
        cases += [{"type": "list", "items": [{**row, "href": bad_link}]},
                  {"type": "gallery", "items": [{"title": "a", "href": bad_link}]}, {"type": "gallery", "items": [{"title": "a", "src": "data:image/png;base64,AA"}]},
                  {"type": "gallery", "items": [{"title": "a", "art": "x" * 9}]},
                  {"type": "bubbles", "items": [{**row, "side": "up"}]}, {"type": "bubbles", "items": [{**row, "reaction": "x" * 9}]},
                  {"type": "checklist", "items": [{**row, "checked": 1}]}, {"type": "checklist", "items": [{**row, "checked": "true"}]}, {"type": "checklist", "title": "", "items": [row]},
                  {"type": "accordion", "items": [{**row, "open": "yes"}]}, {"type": "accordion", "one": 1, "items": [row]}, {"type": "accordion", "id": "A b", "one": True, "items": [row]},
                  *({"type": "switch", "label": "s", **bad} for bad in ({}, {"on": True}, {"blocks": [], "off": []}, {"off": "x"}, {"label": "", "off": [{"type": "divider"}]},
                                                                      {"on": 1, "off": [{"type": "divider"}]}, {"id": "A b", "off": [{"type": "divider"}]})),
                  *({"type": "filter", "tags": ["x", "y"], "items": [row], **bad} for bad in (
                      {"tags": []}, {"tags": None}, {"tags": list("abcdefghi")}, {"tags": ["x", "x"]}, {"tags": ["x|y"]}, {"tags": [" "]}, {"tags": [3]}, {"items": []}, {"items": ["a"]}, {"one": 1},
                      {"label": ""}, {"items": [{**row, "tags": "z"}]}, {"items": [{**row, "tags": "x|x"}]}, {"items": [{**row, "tags": "x|"}]}, {"items": [{**row, "tags": ["x"]}]},
                      {"items": [{**row, "href": bad_link}]}, {"one": True, "id": "A b"})),
                  {"type": "dialog"}, {"type": "dialog", "label": "l"}, {"type": "dialog", "title": " "}, {"type": "dialog", "title": "t", "id": "a_b"}, {"type": "dialog", "title": "t", "blocks": "x"},
                  *({"type": "tally", "items": [row], **bad} for bad in (
                      {"items": []}, {"items": ["a"]}, {"items": [{"value": 1}]}, {"items": [{**row, "value": 1.5}]}, {"items": [{**row, "value": True}]}, {"items": [{**row, "value": 10 ** 7}]},
                      {"items": [{**row, "most": 10}]}, {"items": [{**row, "count": 2}]}, {"items": [{**row, "off": True, "count": 1}]}, {"items": [{**row, "href": "#a"}]}, {"items": [row] * 121},
                      {"one": True, "items": [{**row, "count": 1}] * 2}, {"one": True, "items": [{**row, "most": 2}]}, {"look": "cells", "items": [{**row, "most": 2}]}, {"columns": 13},
                      {"choices": [{"text": "a", "value": 1}]}, {"choices": [{"text": "a"}, {"text": "b"}]}, {"choices": [{"text": "a", "value": 1}] * 2, "one": True},
                      {"choices": [{"text": "a", "value": 1}] * 2, "items": [{**row, "value": 1}]}, {"label": ""}, {"unit": 3}, {"look": "round"})),
                  {"type": "screen"}, {"type": "screen", "title": "t", "chrome": "tablet"}, {"type": "divider", "text": 3},
                  {"type": "card", "action": "go"}, {"type": "card", "href": "#a"}, {"type": "card", "action": "go", "href": bad_link}, {"type": "card", "action": "", "href": "#a"}]
        link, find = {"href": "#a"}, {"type": "search", "action": "https://example.com/"}
        cases += [{"type": "nav", "items": items} for items in (None, [], ["a"], [{"label": "a"}], [link], [{**link, "label": "a", "here": 1}], [{**link, "label": "a", "here": True}] * 2,
                                                                [{**link, "label": "a", "icon": "x" * 9}], [{"label": "a", "href": bad_link}], [{**link, "label": "a", "onclick": "x"}])]
        cases += [{"type": "menu", "items": items} for items in (None, [], [row], [link], [{**row, "href": bad_link}], [{**row, **link, "value": 1}])]
        cases += [{"type": "menu", "id": "a_b", "items": [{**row, **link}]}, {"type": "menu", "label": "", "items": [{**row, **link}]},
                  {"type": "pager"}, {"type": "pager", "prev": "a"}, {"type": "pager", "next_href": "#a"}, {"type": "pager", "up": "a", "up_href": "#a"},
                  {"type": "pager", "next": "a", "next_href": bad_link}, {"type": "pager", "next": "a", "next_href": "#a", "up": "b"},
                  {"type": "search"}, {**find, "action": "./find"}, {**find, "action": "http://example.com/"}, {**find, "action": "https://u:p@example.com/"}, {**find, "action": bad_link},
                  {**find, "action": "https://example.com/?a=1"}, {**find, "action": "https://example.com/#a"}, {**find, "name": 3}, {**find, "value": 3},
                  {**find, "hidden": "a"}, {**find, "hidden": [{"value": "a"}]}, {**find, "hidden": [{"name": "a", "value": 1}]}, {**find, "hidden": [{"name": "a"}] * 21}]
        for block in cases:
            with self.subTest(block=str(block)[:120]):
                with self.assertRaises(ValueError):
                    pagelib.page_fragment([block])
                with self.assertRaises(ValueError):
                    pagelib.page_fence_text(json.dumps([block]))
        for wrap in (lambda b: {"type": "gallery", "items": [{"title": "t", "blocks": b}]}, lambda b: {"type": "screen", "title": "t", "blocks": b}, lambda b: {"type": "dialog", "title": "t", "blocks": b},
                     lambda b: {"type": "accordion", "items": [{"text": "t", "blocks": b}]},
                     lambda b: {"type": "switch", "label": "t", "blocks": b}, lambda b: {"type": "switch", "label": "t", "off": b}):
            deep = [{"type": "rating", "items": [{"label": "a", "value": 1}]}]
            for _ in range(3):
                deep = [wrap(deep)]
            self.assertIn("★☆☆☆☆", pagelib.page_fragment(deep))
            with self.assertRaisesRegex(ValueError, "4 deep"):
                pagelib.page_fragment([wrap(deep)])
        with self.assertRaises(ValueError):                                                                                # no script-driven block inside a static part
            pagelib.page_fragment([{"type": "screen", "title": "t", "blocks": [{"type": "journal", "id": "j"}]}])

    def test_face_block_draws_the_round_face_with_what_it_wears(self):
        plain = pagelib.page_fragment([{"type": "face"}])
        self.assertEqual(plain, '<svg class="ui-face" viewBox="16 36 228 188" width="96" height="79" aria-hidden="true" focusable="false">'
                         + rf.round_face_shapes() + "</svg>")
        self.assertEqual(rf.round_face_shapes(wear=[]), rf.round_face_shapes())          # nothing worn: the drawing as it was
        worn = pagelib.page_fragment([{"type": "face", "wear": ["glasses", "hat"], "size": 160, "label": "案内 <役>",
                                  "colors": {"head": "#93c5fd", "glasses": "#be123c"}}])
        self.assertTrue(worn.startswith('<svg class="ui-face" viewBox="16 8 228 216" width="160" height="152" role="img" '
                                        'aria-label="案内 &lt;役&gt;" focusable="false">'))
        self.assertIn('r="88" fill="#93c5fd"', worn)
        self.assertIn('<g class="ui-face-wear" data-wear="glasses"><circle cx="98" cy="112" r="23" fill="none" stroke="#be123c"', worn)
        self.assertLess(worn.index('data-wear="glasses"'), worn.index('data-wear="hat"'))   # drawn in the order given, over the face
        self.assertLess(worn.index('class="ui-face-mouth"'), worn.index('data-wear="glasses"'))
        self.assertNotIn("<script", worn)
        hat = [item for item in rf.round_face_wear() if item["id"] == "hat"][0]
        body = hat["shapes"].replace("{c}", hat["default"])
        for name, opening in (("hat", f'<g class="ui-face-wear" data-wear="hat" transform="{hat["right"]}">'),         # small, upper right
                              ("hat-right", f'<g class="ui-face-wear" data-wear="hat" transform="{hat["right"]}">'),
                              ("hat-left", f'<g class="ui-face-wear" data-wear="hat" transform="translate(260 0) scale(-1 1) {hat["right"]}">'),
                              ("hat-eyes", f'<g class="ui-face-wear" data-wear="hat" transform="{hat["eyes"]}">'),   # pulled over the eyes
                              ("hat-full", '<g class="ui-face-wear" data-wear="hat">')):
            with self.subTest(wear=name):
                self.assertTrue(rf.round_face_shapes(wear=[name]).endswith(opening + body + "</g>"))
        self.assertIn('data-wear="ribbon">', rf.round_face_shapes(wear=["ribbon"]))        # already small on the right: no transform
        self.assertIn('viewBox="16 -16 228 240"', rf.round_face_html(wear=["hat-full"]))   # full size rises above the head
        self.assertIn('viewBox="16 36 228 188"', rf.round_face_html(wear=["hat-eyes", "glasses"]))
        self.assertEqual(rf.round_face_shapes(wear=["hat-left"], colors={"hat": "#065f46"}).count("#065f46"), 2)
        self.assertNotIn("{c}", "".join(rf.round_face_shapes(wear=[item["id"]]) for item in rf.round_face_wear()))
        self.assertEqual([item["id"] for item in rf.round_face_wear()], ["glasses", "sunglasses", "brows", "mustache", "beard", "tear", "sweat", "mask", "heart", "monocle", "bowtie", "headphones", "beret", "hat", "cap", "crown", "ribbon"])
        hairy = rf.round_face_html(wear=["brows", "mustache", "beard"], colors={"mustache": "#78350f"})
        self.assertIn('viewBox="16 36 228 188"', hairy)                                  # none of them rises above the head
        self.assertEqual([hairy.count(f'data-wear="{name}">') for name in ("brows", "mustache", "beard")], [1, 1, 1])
        self.assertIn('Z" fill="#78350f"/>', hairy)
        self.assertEqual(pagelib.page_fence_text('[{"type": "face", "wear": ["brows", "mustache", "beard"]}]').strip(), "😃🤨🥸🧔")
        with self.assertRaises(ValueError):
            rf.round_face_shapes(wear=["mustache-left"])                                 # only headwear takes a place
        self.assertEqual(pagelib.page_fence_text(json.dumps([{"type": "face", "wear": ["sunglasses", "cap"], "label": "案内役"}],
                                                       ensure_ascii=False)).strip(), "😃🕶️🧢 案内役")
        self.assertEqual(pagelib.page_fence_text('[{"type": "face", "wear": ["hat-eyes"]}]').strip(), "😃🎩")
        self.assertEqual(pagelib.page_fence_text('[{"type": "face"}]').strip(), "😃")
        for bad in ({"wear": ["scarf"]}, {"wear": ["hat", "hat"]}, {"wear": ["hat", "hat-left"]}, {"wear": ["glasses-left"]},
                    {"wear": ["hat-top"]}, {"wear": ["hat-"]}, {"wear": [3]}, {"wear": "hat"}, {"colors": {"hat": "#000000"}},
                    {"wear": ["hat"], "colors": {"hat": "black"}}, {"colors": ["#000000"]}, {"size": 16}, {"size": 300},
                    {"size": "96"}, {"href": "https://example.com"}):
            with self.subTest(block=bad):
                with self.assertRaises(ValueError):
                    pagelib.page_fragment([{"type": "face", **bad}])

    def test_face_block_takes_an_expression_or_eyes_and_mouth_or_an_emoji(self):
        looks, expressions = rf.round_face_looks(), rf.round_face_expressions()
        self.assertEqual(rf.round_face_shapes(expression="smile"), rf.round_face_shapes())      # its own look: the drawing as it was
        self.assertEqual(rf.round_face_shapes(eyes="open", mouth="smile"), rf.round_face_shapes())
        for name, (eyes, mouth, emoji) in expressions.items():
            with self.subTest(expression=name):
                self.assertIn(eyes, looks["eyes"])
                self.assertIn(mouth, looks["mouth"])
                drawn = rf.round_face_shapes(expression=name)
                self.assertEqual(drawn, rf.round_face_shapes(eyes=eyes, mouth=mouth))
                self.assertIsNone(re.search(r"\{[xem]", drawn))                                # every placeholder is filled
                self.assertEqual(pagelib.page_fence_text(json.dumps([{"type": "face", "expression": name}])).strip(), emoji)
        self.assertEqual(len({(eyes, mouth) for eyes, mouth, _ in expressions.values()}), len(expressions))
        self.assertEqual(len({rf.round_face_shapes(eyes=name) for name in looks["eyes"]}), len(looks["eyes"]))
        self.assertEqual(len({rf.round_face_shapes(mouth=name) for name in looks["mouth"]}), len(looks["mouth"]))
        happy = rf.round_face_shapes(expression="happy")
        self.assertIn('<g class="ui-face-eyes"><path d="M 84 118 Q 98 98 112 118" fill="none" stroke="#1f2937" stroke-width="5" '
                      'stroke-linecap="round"/><path d="M 148 118 Q 162 98 176 118"', happy)
        self.assertNotIn("ui-face-pupils", happy)
        wink = rf.round_face_shapes(eyes="wink")
        self.assertIn('class="ui-face-eye" cx="98"', wink)                                       # left open, right closed in a smile
        self.assertIn('<path d="M 148 118 Q 162 98 176 118"', wink)
        self.assertNotIn('class="ui-face-eye" cx="162"', wink)
        self.assertNotIn("ui-face-mouth", rf.round_face_shapes(mouth="none"))
        oval = rf.round_face_shapes(eyes="oval", mouth="none", cheeks="none", colors={"head": "#83deed", "eyes": "#172f40"})
        self.assertEqual(oval.count('<ellipse cx="98" cy="112" rx="8" ry="16" fill="#172f40"/>')
                         + oval.count('<ellipse cx="162" cy="112" rx="8" ry="16" fill="#172f40"/>'), 2)
        self.assertNotIn("ui-face-cheek", oval)
        self.assertNotIn("ui-face-mouth", oval)
        self.assertNotIn("ui-face-pupil", oval)
        self.assertEqual(rf.round_face_shapes(cheeks="round"), rf.round_face_shapes())
        old = {"type": "face", "shape": "blob", "style": "solid", "eyes": "oval", "mouth": "none", "cheeks": "none",
               "colors": {"head": "#83deed", "eyes": "#172f40"}}
        drawn = pagelib.page_fragment([old])
        self.assertIn('<g class="ui-face-light">', drawn)
        self.assertIn('<ellipse cx="98" cy="112" rx="8" ry="16" fill="#172f40"/>', drawn)
        self.assertNotIn("ui-face-cheek", drawn)
        self.assertEqual(pagelib.page_fence_text(json.dumps([old])).strip(), "😃")
        painted = rf.round_face_shapes(eyes="wide", mouth="frown", colors={"eyes": "#fde68a", "mouth": "#be123c"})
        self.assertIn('r="21" fill="#fde68a"', painted)
        self.assertIn('<path d="M 98 178 Q 130 156 162 178" fill="none" stroke="#be123c"', painted)
        block = {"type": "face", "expression": "sleepy", "mouth": "open", "wear": ["mask", "hat-left"], "label": "おやすみ"}
        self.assertIn(rf.round_face_shapes(eyes="closed", mouth="open", wear=["mask", "hat-left"]), pagelib.page_fragment([block]))
        self.assertEqual(pagelib.page_fence_text(json.dumps([block], ensure_ascii=False)).strip(), "😃😷🎩 おやすみ")   # no emoji is this look
        self.assertEqual(pagelib.page_fence_text('[{"type": "face", "eyes": "wide", "mouth": "open"}]').strip(), "😲")
        self.assertEqual([item["id"] for item in rf.round_face_wear()][:8],
                         ["glasses", "sunglasses", "brows", "mustache", "beard", "tear", "sweat", "mask"])
        emoji = pagelib.page_fragment([{"type": "face", "emoji": "😵‍💫", "size": 64, "label": "目が回る"}])
        self.assertEqual(emoji, '<span class="ui-face" role="img" aria-label="目が回る" style="display:inline-block;font-size:56px;'
                         'line-height:1">😵‍💫</span>')
        self.assertEqual(pagelib.page_fence_text(json.dumps([{"type": "face", "emoji": "🥳", "label": "祝"}], ensure_ascii=False)).strip(), "🥳 祝")
        with self.assertRaises(ValueError):
            rf.round_face_shapes(ids=True, expression="happy")                                   # the scripts drive the own look only
        with self.assertRaises(ValueError):
            rf.round_face_shapes(ids=True, cheeks="none")
        for bad in ({"expression": "angry"}, {"expression": 3}, {"eyes": "laser"}, {"mouth": "smile;x"}, {"eyes": ["open"]},
                    {"cheeks": "pink"}, {"cheeks": 1},
                    {"emoji": "abc"}, {"emoji": "<b>"}, {"emoji": "😀" * 9}, {"emoji": "🥳", "wear": ["hat"]},
                    {"emoji": "🥳", "expression": "happy"}, {"emoji": "🥳", "colors": {"head": "#000000"}}, {"emoji": 1}):
            with self.subTest(block=bad):
                with self.assertRaises(ValueError):
                    pagelib.page_fragment([{"type": "face", **bad}])

    def test_face_block_draws_the_emoji_the_round_face_knows(self):
        drawn, expressions, wearable = rf.round_face_emoji(), rf.round_face_expressions(), [item["id"] for item in rf.round_face_wear()]
        self.assertEqual(len(drawn), 28)
        self.assertEqual({expression for expression, _ in drawn.values()}, set(expressions))      # every expression has an emoji
        self.assertEqual({emoji for _, _, emoji in expressions.values()} - set(drawn), set())
        for emoji, (expression, wear) in drawn.items():
            with self.subTest(emoji=emoji):
                self.assertTrue(all(name.split("-")[0] in wearable for name in wear))
                self.assertEqual(rf.round_face_html(emoji=emoji), rf.round_face_html(expression=expression, wear=wear))
                self.assertEqual(pagelib.page_fence_text(json.dumps([{"type": "face", "emoji": emoji}])).strip(), emoji)
        self.assertEqual(drawn["😘"], ("kiss", ("heart",)))
        cry = rf.round_face_shapes(expression="cry")
        self.assertEqual(cry.count('fill="#38bdf8" opacity="0.85"'), 2)                          # a stream of tears under each eye
        self.assertIn('<g class="ui-face-mouth"><path d="M 104 190 Q 130 146 156 190 Z"', cry)
        self.assertEqual(pagelib.page_fragment([{"type": "face", "emoji": "😢", "wear": ["hat"], "colors": {"head": "#93c5fd"}}]),
                         rf.round_face_html(expression="sad", wear=["tear", "hat"], colors={"head": "#93c5fd"}))   # its wear, then the block's
        self.assertEqual(pagelib.page_fragment([{"type": "face", "emoji": "🙁", "mouth": "wavy"}]), rf.round_face_html(eyes="open", mouth="wavy"))
        self.assertIn("<span", pagelib.page_fragment([{"type": "face", "emoji": "🥳"}]))                # not drawn yet: shown as text
        self.assertFalse(hasattr(ui, "round_face_moods") or hasattr(ui, "round_face_mood"))       # the words live in TaxOntOy
        for bad in ({"mood": "悲しい"}, {"emoji": "😢", "expression": "sad"}, {"emoji": "🥳", "wear": ["hat"]},
                    {"emoji": "🥳", "eyes": "wide"}, {"emoji": "😢", "wear": ["tear"]}):
            with self.subTest(block=bad):
                with self.assertRaises(ValueError):
                    pagelib.page_fragment([{"type": "face", **bad}])

    def test_face_block_takes_another_outline_and_more_to_wear(self):
        heads = rf.round_face_heads()
        self.assertEqual(list(heads), ["round", "blob", "cloud", "flower", "square", "triangle", "diamond", "heart", "drop"])
        round_face = pagelib.page_fragment([{"type": "face"}])
        self.assertEqual(pagelib.page_fragment([{"type": "face", "shape": "round"}]), round_face)               # the circle stays the circle
        features = round_face[round_face.index('<circle class="ui-face-cheek"'):]
        for name, head in heads.items():
            if name == "round":
                continue
            with self.subTest(shape=name):
                face = pagelib.page_fragment([{"type": "face", "shape": name}])
                self.assertIn(f'<path class="ui-face-head" d="{head["path"]}" stroke-linejoin="round" fill="#fde68a"', face)
                self.assertNotIn("<circle class=\"ui-face-head\"", face)
                self.assertTrue(face.endswith(features))                                             # the same eyes, cheeks and mouth
                self.assertTrue(head["path"].startswith("M ") and head["path"].endswith(" Z"))
                numbers = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", re.sub(r"A \d+ \d+ 0 0 [01]", "", head["path"]))]
                self.assertTrue(all(16 <= n <= 244 for n in numbers), name)                           # inside the view box
                self.assertIn(f'viewBox="16 {head["top"]} 228 {224 - head["top"]}"', face)
        solid = pagelib.page_fragment([{"type": "face", "shape": "heart", "style": "solid", "colors": {"head": "#C084FC"}}])
        self.assertIn(f'<path class="ui-face-head" d="{heads["heart"]["path"]}" stroke-linejoin="round" fill="#', solid)
        self.assertEqual(solid.count(f'd="{heads["heart"]["path"]}"'), 3)                               # the outline and two steps of light
        worn = {item["id"]: item for item in rf.round_face_wear()}
        self.assertLessEqual({"monocle", "bowtie", "headphones", "beret"}, set(worn))
        dressed = pagelib.page_fragment([{"type": "face", "shape": "blob", "wear": ["beret", "monocle", "bowtie", "headphones"]}])
        for name in ("beret", "monocle", "bowtie", "headphones"):
            self.assertIn(f'class="ui-face-wear" data-wear="{name}"', dressed)
        self.assertIn('viewBox="16 8 228 236"', dressed)                                              # the beret above, the bow tie below
        self.assertIn('data-wear="beret" transform="translate(170 52) rotate(20) scale(.62)', dressed)
        self.assertIn('data-wear="beret" transform="translate(0 50)"', pagelib.page_fragment([{"type": "face", "wear": ["beret-eyes"]}]))
        self.assertIn('<g class="ui-face-wear" data-wear="beret"><path', pagelib.page_fragment([{"type": "face", "wear": ["beret-full"]}]))
        self.assertIn('viewBox="16 12 228 212"', pagelib.page_fragment([{"type": "face", "wear": ["beret-full"]}]))
        self.assertEqual(rf.round_face_kaomoji(wear=["monocle", "bowtie"]), "(・ω・)🧐🤵")
        for wrong in ({"shape": "star"}, {"shape": ""}, {"shape": 3}, {"shape": "heart", "style": "kaomoji"}):
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                pagelib.page_fragment([{"type": "face", **wrong}])
        with self.assertRaises(ValueError):
            rf.round_face_shapes(ids=True, shape="blob")

    def test_face_block_badge_and_kaomoji_colors_are_optional_extras(self):
        plain = pagelib.page_fragment([{"type": "face"}])
        self.assertEqual(pagelib.page_fragment([{"type": "face", "badge": ""}]), plain)                       # nothing asked, nothing added
        badged = pagelib.page_fragment([{"type": "face", "badge": "💤"}])
        mark = '<text class="ui-face-badge" x="204" y="212" font-size="72" text-anchor="middle">💤</text>'
        self.assertEqual(badged, plain[:-len("</svg>")] + mark + "</svg>")                              # the face itself is untouched
        self.assertIn('y="228"', pagelib.page_fragment([{"type": "face", "badge": "🔔", "style": "solid"}]))  # on the ground the shadow lies on
        self.assertIn('<span class="ui-face-badge"', pagelib.page_fragment([{"type": "face", "emoji": "🤖", "badge": "⭐"}]))
        text = pagelib.page_fragment([{"type": "face", "style": "kaomoji", "expression": "sleepy", "badge": "💤"}])
        self.assertTrue(text.endswith('<sup class="ui-face-badge" style="font-size:.75em">💤</sup></span>'))
        uncolored = pagelib.page_fragment([{"type": "face", "style": "kaomoji", "expression": "cry"}])
        self.assertIn(">(TДT)</span>", uncolored)
        colored = pagelib.page_fragment([{"type": "face", "style": "kaomoji", "expression": "cry",
                                     "colors": {"head": "#E0E7FF", "eyes": "#2563EB", "mouth": "#1E3A8A"}}])
        self.assertIn(";background:#E0E7FF;padding:.25em .5em;border-radius:1em", colored)
        self.assertIn('(<span style="color:#2563EB">T</span><span style="color:#1E3A8A">Д</span><span style="color:#2563EB">T</span>)', colored)
        self.assertEqual(re.sub(r"<[^>]+>", "", colored), re.sub(r"<[^>]+>", "", uncolored))            # the same text either way

    def test_face_block_styles_a_solid_ball_and_a_kaomoji(self):
        self.assertEqual(rf.round_face_shapes(style="flat"), rf.round_face_shapes())             # the drawing as it was
        solid = pagelib.page_fragment([{"type": "face", "style": "solid", "expression": "happy", "wear": ["hat"], "colors": {"head": "#93C5FD"}}])
        self.assertTrue(solid.startswith('<svg class="ui-face" viewBox="16 8 228 232" width="96" height="98" aria-hidden="true"'))  # room for the shadow
        self.assertNotIn(" id=", solid)                                                          # nothing to share with another face on the page
        self.assertNotIn("url(#", solid)
        self.assertIn('<circle cx="130" cy="130" r="88" fill="#93C5FD" transform="translate(108 100) scale(.9) translate(-108 -100)"/>', solid)
        self.assertEqual(solid.count('<circle cx="130" cy="130" r="88" fill="#'), 2)                 # the head's own color, then a lighter one
        self.assertIn('<g class="ui-face-light">', solid)
        self.assertEqual((solid.count('class="ui-face-shadow"'), solid.count('class="ui-face-shine"')), (1, 1))
        self.assertLess(solid.index('class="ui-face-shine"'), solid.index('class="ui-face-eyes"'))   # the shine lies under the features
        flat = rf.round_face_shapes(expression="happy", wear=["hat"], colors={"head": "#93C5FD"})
        self.assertEqual(solid[solid.index('<circle class="ui-face-cheek"'):], flat[flat.index('<circle class="ui-face-cheek"'):] + "</svg>")
        stops = re.findall(r'<circle [^>]*cx="130" cy="130" r="88" fill="(#[0-9a-fA-F]{6})"', solid)   # the rim, the head's color, the light
        self.assertEqual(len(stops), 3)
        tones = [sum(int(stop[at:at + 2], 16) for at in (1, 3, 5)) for stop in stops]
        self.assertEqual(tones, sorted(tones))
        kaomoji = {name: rf.round_face_kaomoji(expression=name) for name in rf.round_face_expressions()}
        self.assertEqual(len(set(kaomoji.values())), len(kaomoji))                               # every expression has its own
        self.assertEqual([kaomoji[name] for name in ("smile", "happy", "wink", "cry", "smirk")],
                         ["(・ω・)", "(＾▽＾)", "(・ω＜)", "(TДT)", "(￢ー￢)"])
        for eyes in rf.round_face_looks()["eyes"]:
            for mouth in rf.round_face_looks()["mouth"]:
                text = rf.round_face_kaomoji(eyes=eyes, mouth=mouth)
                self.assertEqual((text[0], text[-1], len(text)), ("(", ")", 5), text)
        self.assertEqual(rf.round_face_kaomoji(expression="happy", wear=["sweat"]), "(＾▽＾;)")
        self.assertEqual(rf.round_face_kaomoji(expression="sad", wear=["tear"]), "(・へ・｡)")
        self.assertEqual(rf.round_face_kaomoji(expression="kiss", wear=["heart"]), "(・3＜)♡")
        self.assertEqual(rf.round_face_kaomoji(expression="smirk", wear=["glasses", "hat-left"]), "(￢ー￢)👓🎩")
        block = {"type": "face", "style": "kaomoji", "expression": "cry", "size": 128, "label": "号 <泣>"}
        self.assertEqual(pagelib.page_fragment([block]), '<span class="ui-face" role="img" aria-label="号 &lt;泣&gt;" style="display:inline-block;'
                         'font-size:32px;line-height:1;white-space:nowrap">(TДT)</span>')
        self.assertEqual(pagelib.page_fence_text(json.dumps([block], ensure_ascii=False)).strip(), "(TДT) 号 <泣>")
        self.assertIn("(＾▽＾;)", pagelib.page_fragment([{"type": "face", "style": "kaomoji", "emoji": "😅"}]))       # a drawn emoji: its look and wear
        self.assertEqual(pagelib.page_fence_text('[{"type": "face", "style": "kaomoji", "emoji": "😅"}]').strip(), "(＾▽＾;)")
        self.assertEqual(pagelib.page_fence_text('[{"type": "face", "style": "solid", "expression": "happy"}]').strip(), "😄")
        with self.assertRaises(ValueError):
            rf.round_face_shapes(ids=True, style="solid")
        for bad in ({"style": "3d"}, {"style": 1}, {"style": "kaomoji", "colors": {"cheeks": "#000000"}}, {"style": "kaomoji", "colors": {"head": "red"}}, {"badge": "zz"}, {"badge": "💤💤"}, {"badge": 1}, {"style": "kaomoji", "wear": ["scarf"]},
                    {"style": "kaomoji", "emoji": "🥳", "wear": ["hat"]}):
            with self.subTest(block=bad):
                with self.assertRaises(ValueError):
                    pagelib.page_fragment([{"type": "face", **bad}])


class PageTextTests(unittest.TestCase):
    """🖥️ The same pswb-blocks fence as terminal text, checked by page_fragment first."""

    def test_static_blocks_read_as_plain_text(self):
        blocks = [
            {"type": "heading", "text": "記録", "level": 1},
            {"type": "card", "title": "カード", "blocks": [{"type": "kv", "rows": [["担当", "myon"], ["件数", 3]]}]},
            {"type": "table", "headers": ["名前", "値"], "rows": [["α", 1]]},
            {"type": "links", "items": [{"label": "GitHub", "href": "https://github.com/"}]},
            {"type": "badges", "items": ["新", {"text": "CI", "status": "pass"}]},
            {"type": "progress", "id": "p1", "label": "進み", "value": 3, "maximum": 10},
            {"type": "details", "summary": "詳しく", "blocks": [{"type": "output", "text": "ok"}]},
            {"type": "revision", "old": "1.0", "new": "1.1"},
        ]
        text = pagelib.page_fence_text(json.dumps(blocks, ensure_ascii=False), width=40)
        for expected in ("記録\n════", "┌─ カード ", "│ 担当  myon", "│ 名前 │ 値 │", "│ α    │ 1  │",
                         "🔗 GitHub <https://github.com/>", "[新] ✅ [CI]", "進み ▕██████░░░░░░░░░░░░░░▏ 3 / 10",
                         "▾ 詳しく\n    ok", "✏️ 旧: 1.0 → 新: 1.1"):
            self.assertIn(expected, text)
        self.assertNotIn("<", text.replace("<https://github.com/>", ""))
        self.assertNotIn("\x1b", text)

    def test_tables_are_ascii_artists_with_emoji_rows_closed(self):
        from pswlib.ascii_artist import _cell_width
        block = {"type": "table", "headers": ["コマンド", "説明・オプション"],
                 "rows": [["render", "ページを描く ⚙️ --out --theme"], ["check", "検査する"], ["🖼️ image", "画像"]]}
        lines = pagelib.page_fence_text(json.dumps([block], ensure_ascii=False), width=80).splitlines()
        self.assertEqual(lines[1], "│ コマンド │       説明・オプション        │")   # headers centred
        self.assertIn("│ render   │ ページを描く ⚙️ --out --theme │", lines)
        self.assertEqual(len({_cell_width(line) for line in lines}), 1, lines)   # every right border lines up

    def test_the_page_checks_come_first(self):
        for bad in ('[{"type": "raw_html", "text": "x"}]', '[{"type": "runbook"}]', "{", '[{"type": "text"}]'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                pagelib.page_fence_text(bad)
        with self.assertRaises(ValueError):
            pagelib.page_fence_text("[]", width=8)

    def test_a_gallery_without_blocks_stands_where_no_more_blocks_may_nest(self):
        """🖼 The depth limit counts blocks inside a card, not the card: a plain gallery sits four deep, one holding blocks does not."""
        def deep(item):
            block = {"type": "gallery", "items": [item]}
            for _ in range(3):
                block = {"type": "card", "blocks": [block]}
            return pagelib.page_fragment([block])
        self.assertIn('class="ui-gallery"', deep({"title": "a"}))
        with self.assertRaisesRegex(ValueError, "4 deep"):
            deep({"title": "a", "blocks": [{"type": "text", "text": "x"}]})


if __name__ == "__main__":
    unittest.main()
