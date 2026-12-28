"""🧭 breadcrumb and ⭐ rating page blocks, and the stepper / list extensions (step notes, all done, a row's trailing value)."""
import json
import re, unittest

import pysaiyanweboo as ui
from pswlib import sources as sourceslib  # #710: split out of pysaiyanweboo.py
from pswlib import page as pagelib  # 📄 #710: page documents live in pswlib/page.py
import pswlib   # 🏷 a source checkout finds the held ironlib (vendor/ironlib) through pswlib
from ironlib import json_structure


def text_lines(blocks):
    return pagelib.page_fence_text(json.dumps(blocks, ensure_ascii=False)).rstrip("\n").split("\n")


class BreadcrumbRatingBlockTests(unittest.TestCase):
    def assert_refused(self, bad, message):
        with self.subTest(block=bad):
            with self.assertRaises(ValueError) as caught:
                pagelib.page_fragment([bad])
            self.assertIn(message, str(caught.exception))
            with self.assertRaises(ValueError):          # the terminal accepts exactly what the page does
                pagelib.page_fence_text(json.dumps([bad]))

    def test_both_blocks_are_static_page_blocks(self):
        for kind in ("breadcrumb", "rating"):
            self.assertIn(kind, pagelib.PAGE_BLOCKS)
            self.assertIn(kind, pagelib._STATIC_PAGE_BLOCKS)
            self.assertIn(kind, pagelib._PAGE_BLOCK_FIELDS)
        self.assertEqual(pagelib._PAGE_BLOCK_FIELDS["breadcrumb"], {"type", "items", "label"})
        self.assertEqual(pagelib._PAGE_BLOCK_FIELDS["rating"], {"type", "items", "maximum"})
        self.assertEqual(set(pagelib._PAGE_BLOCK_FIELDS), set(pagelib.PAGE_BLOCKS))

    def test_breadcrumb_is_a_nav_whose_last_item_is_the_page(self):
        block = {"type": "breadcrumb", "items": [{"label": "ホーム", "href": "../"}, "道具 <b>",
                                                 {"label": "A&B", "href": "https://example.com/a?x=1&y=2"},
                                                 {"label": "計算", "href": "calc.html"}]}
        fragment = pagelib.page_fragment([block])
        self.assertEqual(fragment, (
            '<nav class="ui-breadcrumb" aria-label="パンくずリスト"><ol><li><a href="../">ホーム</a></li><li>道具 &lt;b&gt;</li>'
            '<li><a href="https://example.com/a?x=1&amp;y=2">A&amp;B</a></li><li aria-current="page">計算</li></ol></nav>'))
        self.assertEqual(fragment.count("aria-current"), 1)
        self.assertNotIn("calc.html", fragment)          # the page itself is never a link
        self.assertNotIn("<script", fragment)
        self.assertEqual(fragment, pagelib.page_fence_html(json.dumps([block], ensure_ascii=False)))
        self.assertEqual(fragment, pagelib.page_fence_html(json_structure.dump_toon([block])))
        named = pagelib.page_fragment([{"type": "breadcrumb", "items": ["a", "b"], "label": 'Trail "<x>"'}])
        self.assertEqual(named, '<nav class="ui-breadcrumb" aria-label="Trail &quot;&lt;x&gt;&quot;"><ol><li>a</li>'
                                '<li aria-current="page">b</li></ol></nav>')
        css = pagelib.page_fragment_css(fragment)
        self.assertIn(".ui-breadcrumb ol{", css)
        self.assertNotIn(".ui-breadcrumb", pagelib.page_fragment_css("<p>plain</p>"))
        page = pagelib.page_document({"schema": pagelib.PAGE_SCHEMA, "title": "t", "blocks": [block]})
        self.assertIn(fragment, page)

    def test_breadcrumb_in_a_terminal(self):
        self.assertEqual(text_lines([{"type": "breadcrumb", "items": ["A", {"label": "B"}, "C"]}]), ["A › B › C"])
        self.assertEqual(text_lines([{"type": "breadcrumb", "label": "道", "items": [
            {"label": "ホーム", "href": "../"}, "道具 <b>", {"label": "計算", "href": "calc.html"}]}]), ["ホーム <../> › 道具 <b> › 計算"])

    def test_breadcrumb_refuses_bad_input(self):
        for bad, message in (
                ({"type": "breadcrumb"}, "breadcrumb has 2..8 items"),
                ({"type": "breadcrumb", "items": "a"}, "breadcrumb has 2..8 items"),
                ({"type": "breadcrumb", "items": ["a"]}, "breadcrumb has 2..8 items"),
                ({"type": "breadcrumb", "items": ["a"] * 9}, "breadcrumb has 2..8 items"),
                ({"type": "breadcrumb", "items": ["a", 2]}, "invalid breadcrumb label"),
                ({"type": "breadcrumb", "items": ["a", " "]}, "invalid breadcrumb label"),
                ({"type": "breadcrumb", "items": ["a", "b" * 101]}, "invalid breadcrumb label"),
                ({"type": "breadcrumb", "items": ["a", {"href": "x"}]}, "invalid breadcrumb label"),
                ({"type": "breadcrumb", "items": [{"label": "a", "onclick": "x"}, "b"]}, "a breadcrumb item is text or has label and optional href"),
                ({"type": "breadcrumb", "items": [{"label": "a", "href": "javascript:alert(1)"}, "b"]}, "external links must be HTTPS"),
                ({"type": "breadcrumb", "items": [{"label": "a", "href": "a b"}, "b"]}, "whitespace"),
                ({"type": "breadcrumb", "items": ["a", {"label": "b", "href": "http://example.com/"}]}, "external links must be HTTPS"),
                ({"type": "breadcrumb", "items": ["a", "b"], "label": ""}, "invalid breadcrumb label"),
                ({"type": "breadcrumb", "items": ["a", "b"], "label": 1}, "invalid breadcrumb label"),
                ({"type": "breadcrumb", "items": ["a", "b"], "current": 1}, "breadcrumb: unknown field ['current']")):
            self.assert_refused(bad, message)

    def test_rating_is_a_meter_with_the_value_as_text(self):
        block = {"type": "rating", "items": [{"label": "使いやすさ <b>", "value": 3.5, "note": "慣れ & 練習"},
                                             {"label": "速さ", "value": 5}, {"label": "静かさ", "value": 0}, {"label": "軽さ", "value": 2.0}]}
        fragment = pagelib.page_fragment([block])
        self.assertEqual(fragment, (
            '<ul class="ui-rating">'
            '<li><label><span>使いやすさ &lt;b&gt;</span><meter min="0" max="5" value="3.5">3.5 / 5</meter></label>'
            '<b aria-hidden="true">★★★☆☆</b><data value="3.5">3.5 / 5</data><small>慣れ &amp; 練習</small></li>'
            '<li><label><span>速さ</span><meter min="0" max="5" value="5">5 / 5</meter></label>'
            '<b aria-hidden="true">★★★★★</b><data value="5">5 / 5</data></li>'
            '<li><label><span>静かさ</span><meter min="0" max="5" value="0">0 / 5</meter></label>'
            '<b aria-hidden="true">☆☆☆☆☆</b><data value="0">0 / 5</data></li>'
            '<li><label><span>軽さ</span><meter min="0" max="5" value="2">2 / 5</meter></label>'
            '<b aria-hidden="true">★★☆☆☆</b><data value="2">2 / 5</data></li></ul>'))
        self.assertNotIn("<script", fragment)
        self.assertEqual(fragment, pagelib.page_fence_html(json.dumps([block], ensure_ascii=False)))
        self.assertEqual(fragment, pagelib.page_fence_html(json_structure.dump_toon([block])))
        ten = pagelib.page_fragment([{"type": "rating", "maximum": 10, "items": [{"label": "a", "value": 9.5}]}])
        self.assertIn('<meter min="0" max="10" value="9.5">9.5 / 10</meter>', ten)
        self.assertIn("★" * 9 + "☆</b>", ten)
        css = pagelib.page_fragment_css(fragment)
        self.assertIn(".ui-rating{", css)
        self.assertNotIn(".ui-rating", pagelib.page_fragment_css("<p>plain</p>"))
        self.assertIn(fragment, pagelib.page_document({"schema": pagelib.PAGE_SCHEMA, "title": "t", "blocks": [block]}))

    def test_rating_in_a_terminal_is_aligned(self):
        self.assertEqual(text_lines([{"type": "rating", "items": [
            {"label": "使いやすさ", "value": 3.5, "note": "慣れが要る"}, {"label": "速さ", "value": 5}, {"label": "軽さ", "value": 3.0}]}]),
            ["★★★☆☆ 3.5/5  使いやすさ — 慣れが要る", "★★★★★ 5/5    速さ", "★★★☆☆ 3/5    軽さ"])
        self.assertEqual(text_lines([{"type": "rating", "maximum": 3, "items": [{"label": "a", "value": 0.5}]}]), ["☆☆☆ 0.5/3  a"])

    def test_rating_refuses_bad_input(self):
        ok = {"label": "a", "value": 1}
        for bad, message in (
                ({"type": "rating"}, "rating has 1..10 items"),
                ({"type": "rating", "items": []}, "rating has 1..10 items"),
                ({"type": "rating", "items": [ok] * 11}, "rating has 1..10 items"),
                ({"type": "rating", "items": {"a": 1}}, "rating has 1..10 items"),
                ({"type": "rating", "items": ["a"]}, "a rating item has label, value and optional note"),
                ({"type": "rating", "items": [{**ok, "href": "x"}]}, "a rating item has label, value and optional note"),
                ({"type": "rating", "items": [{"value": 1}]}, "invalid rating label"),
                ({"type": "rating", "items": [{"label": "", "value": 1}]}, "invalid rating label"),
                ({"type": "rating", "items": [{**ok, "note": 1}]}, "invalid rating note"),
                ({"type": "rating", "items": [{"label": "a"}]}, "rating value is 0..5 in steps of 0.5"),
                ({"type": "rating", "items": [{"label": "a", "value": "3"}]}, "rating value is 0..5 in steps of 0.5"),
                ({"type": "rating", "items": [{"label": "a", "value": True}]}, "rating value is 0..5 in steps of 0.5"),
                ({"type": "rating", "items": [{"label": "a", "value": -0.5}]}, "rating value is 0..5 in steps of 0.5"),
                ({"type": "rating", "items": [{"label": "a", "value": 5.5}]}, "rating value is 0..5 in steps of 0.5"),
                ({"type": "rating", "items": [{"label": "a", "value": 3.25}]}, "rating value is 0..5 in steps of 0.5"),
                ({"type": "rating", "items": [{"label": "a", "value": 4}], "maximum": 3}, "rating value is 0..3 in steps of 0.5"),
                ({"type": "rating", "items": [ok], "maximum": 2}, "rating maximum is an integer 3..10"),
                ({"type": "rating", "items": [ok], "maximum": 11}, "rating maximum is an integer 3..10"),
                ({"type": "rating", "items": [ok], "maximum": 5.0}, "rating maximum is an integer 3..10"),
                ({"type": "rating", "items": [ok], "maximum": True}, "rating maximum is an integer 3..10"),
                ({"type": "rating", "items": [ok], "label": "x"}, "rating: unknown field ['label']")):
            self.assert_refused(bad, message)
        for value in (float("nan"), float("inf")):       # not JSON: the Python caller's side
            with self.assertRaises(ValueError):
                pagelib.page_fragment([{"type": "rating", "items": [{"label": "a", "value": value}]}])


class StepperAndListExtensionTests(unittest.TestCase):
    def test_a_stepper_of_text_steps_is_unchanged(self):
        block = {"type": "stepper", "steps": ["入力", "確認 <b>", "完了"], "current": 2}
        old = ('<ol class="ui-stepper" aria-label="手順"><li data-state="done">入力<span class="ui-visually-hidden">（済）</span></li>'
               '<li aria-current="step">確認 &lt;b&gt;</li><li>完了</li></ol>')
        self.assertEqual(pagelib.page_fragment([block]), old)
        self.assertEqual(text_lines([block]), ["✓ 1 入力", "▶ 2 確認 <b>", "  3 完了"])
        self.assertEqual(pagelib.page_fragment([{**block, "steps": [{"label": "入力"}, "確認 <b>", {"label": "完了"}]}]), old)   # a label alone is the text
        self.assertEqual(pagelib.page_fragment([{"type": "stepper", "steps": ["a", "b"]}]),
                         '<ol class="ui-stepper" aria-label="手順"><li aria-current="step">a</li><li>b</li></ol>')

    def test_a_step_takes_a_note(self):
        block = {"type": "stepper", "steps": [{"label": "入力", "note": "2分 <目安>"}, {"label": "確認", "note": "上長"}, "完了"], "current": 2}
        fragment = pagelib.page_fragment([block])
        self.assertEqual(fragment, (
            '<ol class="ui-stepper" aria-label="手順"><li data-state="done">入力<span class="ui-visually-hidden">（済）</span>'
            '<small>2分 &lt;目安&gt;</small></li><li aria-current="step">確認<small>上長</small></li><li>完了</li></ol>'))
        self.assertEqual(fragment, pagelib.page_fence_html(json_structure.dump_toon([block])))
        self.assertIn(".ui-stepper li>small{", pagelib.page_fragment_css(fragment))
        self.assertEqual(text_lines([block]), ["✓ 1 入力 — 2分 <目安>", "▶ 2 確認 — 上長", "  3 完了"])

    def test_a_timeline_is_the_same_steps_with_times(self):
        block = {"type": "stepper", "look": "timeline", "current": 2, "steps": [{"label": "受付", "time": "9:10", "note": "窓口"}, {"label": "配達 <中>", "time": "12:40"}, "到着"]}
        fragment = pagelib.page_fragment([block])
        self.assertEqual(fragment, (
            '<ol class="ui-stepper" aria-label="手順" data-ui-look="timeline"><li data-state="done"><span>9:10</span> 受付<span class="ui-visually-hidden">（済）</span><small>窓口</small></li>'
            '<li aria-current="step"><span>12:40</span> 配達 &lt;中&gt;</li><li>到着</li></ol>'))
        self.assertIn(".ui-stepper[data-ui-look=timeline]{", pagelib.page_fragment_css(fragment))
        self.assertEqual(text_lines([block]), ["✓ 1 9:10 受付 — 窓口", "▶ 2 12:40 配達 <中>", "  3 到着"])
        self.assertEqual(pagelib.page_fragment([{"type": "stepper", "look": "timeline", "steps": ["a"] * 30}]).count("<li"), 30)
        for bad in ({"look": "tall"}, {"look": "timeline", "steps": ["a"] * 31}, {"steps": [{"label": "a", "time": "9:10"}, "b"]}):
            with self.subTest(bad=str(bad)[:60]), self.assertRaises(ValueError):
                pagelib.page_fragment([{"type": "stepper", "steps": ["a", "b"], **bad}])

    def test_a_timeline_without_current_is_a_plan_and_marks_no_step(self):
        for given in ({}, {"current": 0}):
            block = {"type": "stepper", "look": "timeline", "steps": [{"label": "出発", "time": "9:00"}, "到着"], **given}
            fragment = pagelib.page_fragment([block])
            self.assertNotIn("aria-current", fragment)
            self.assertNotIn("data-state", fragment)
            self.assertNotIn("▶", "".join(text_lines([block])))

    def test_current_one_past_the_last_step_means_all_done(self):
        block = {"type": "stepper", "steps": ["a", {"label": "b", "note": "n"}], "current": 3}
        fragment = pagelib.page_fragment([block])
        self.assertEqual(fragment, (
            '<ol class="ui-stepper" aria-label="手順"><li data-state="done">a<span class="ui-visually-hidden">（済）</span></li>'
            '<li data-state="done">b<span class="ui-visually-hidden">（済）</span><small>n</small></li></ol>'))
        self.assertNotIn("aria-current", fragment)
        self.assertEqual(text_lines([block]), ["✓ 1 a", "✓ 2 b — n"])

    def test_stepper_refuses_bad_input(self):
        for bad, message in (
                ({"type": "stepper", "steps": ["a"]}, "stepper has 2..8 steps"),
                ({"type": "stepper", "steps": ["a"] * 9}, "stepper has 2..8 steps"),
                ({"type": "stepper", "steps": ["a", "b"], "current": 0}, "stepper current is a step number from 1"),
                ({"type": "stepper", "steps": ["a", "b"], "current": 4}, "stepper current is a step number from 1"),
                ({"type": "stepper", "steps": ["a", "b"], "current": True}, "stepper current is a step number from 1"),
                ({"type": "stepper", "steps": ["a", 2]}, "invalid step"),
                ({"type": "stepper", "steps": ["a", {"note": "n"}]}, "invalid step"),
                ({"type": "stepper", "steps": ["a", {"label": ""}]}, "invalid step"),
                ({"type": "stepper", "steps": ["a", {"label": "b", "note": 1}]}, "invalid step note"),
                ({"type": "stepper", "steps": ["a", {"label": "b", "note": "n" * 101}]}, "invalid step note"),
                ({"type": "stepper", "steps": ["a", {"label": "b", "href": "x"}]}, "a step is text or has label and optional note")):
            with self.subTest(block=bad):
                with self.assertRaises(ValueError) as caught:
                    pagelib.page_fragment([bad])
                self.assertIn(message, str(caught.exception))

    def test_a_list_without_values_is_unchanged(self):
        block = {"type": "list", "items": [{"text": "見積もり <件>", "icon": "田", "note": "10:24", "href": "https://example.com/a?x=1&y=2"},
                                           {"text": "請求書"}]}
        self.assertEqual(pagelib.page_fragment([block]), (
            '<ul class="ui-list"><li><a class="ui-list-row" href="https://example.com/a?x=1&amp;y=2"><b aria-hidden="true">田</b>'
            '<span>見積もり &lt;件&gt;</span><small>10:24</small></a></li><li><div class="ui-list-row"><span>請求書</span></div></li></ul>'))
        self.assertEqual(text_lines([block]), ["田 見積もり <件> — 10:24 <https://example.com/a?x=1&y=2>", "• 請求書"])

    def test_a_list_row_takes_a_trailing_value(self):
        block = {"type": "list", "items": [{"text": "見積もり", "icon": "田", "note": "10:24", "value": "¥1,200 <税込>", "href": "a.html"},
                                           {"text": "件数", "value": 3}, {"text": "割合", "value": 0.5}]}
        fragment = pagelib.page_fragment([block])
        self.assertEqual(fragment, (
            '<ul class="ui-list"><li><a class="ui-list-row" href="a.html"><b aria-hidden="true">田</b><span>見積もり</span>'
            '<small>10:24</small><span class="ui-list-value">¥1,200 &lt;税込&gt;</span></a></li>'
            '<li><div class="ui-list-row"><span>件数</span><span class="ui-list-value">3</span></div></li>'
            '<li><div class="ui-list-row"><span>割合</span><span class="ui-list-value">0.5</span></div></li></ul>'))
        self.assertEqual(fragment, pagelib.page_fence_html(json_structure.dump_toon([block])))
        self.assertIn(".ui-list-row>.ui-list-value{", pagelib.page_fragment_css(fragment))
        self.assertEqual(text_lines([block]), ["田 見積もり — 10:24  ¥1,200 <税込> <a.html>", "• 件数  3", "• 割合  0.5"])

    def test_list_value_refuses_bad_input(self):
        for value, message in (("v" * 41, "invalid list value"),
                               (None, "invalid list value"), (True, "invalid list value"), (["a"], "invalid list value"),
                               (float("inf"), "list value number must be finite"), (float("nan"), "list value number must be finite")):
            with self.subTest(value=value):
                with self.assertRaises(ValueError) as caught:
                    pagelib.page_fragment([{"type": "list", "items": [{"text": "a", "value": value}]}])
                self.assertIn(message, str(caught.exception))
        self.assertEqual(pagelib.page_fragment([{"type": "list", "items": [{"text": "a", "value": ""}]}]),          # an empty cell is a field left out
                         pagelib.page_fragment([{"type": "list", "items": [{"text": "a"}]}]))
        with self.assertRaises(ValueError) as caught:
            pagelib.page_fragment([{"type": "list", "items": [{"text": "a", "onclick": "x"}]}])
        self.assertIn("a list item has text and optional icon, note, value and href", str(caught.exception))

    def test_new_rules_keep_records_css_in_multiples_of_eight(self):
        css = sourceslib.css_source("records.css")
        for rule in (".ui-breadcrumb ol{", ".ui-rating{", ".ui-rating meter{", ".ui-list-row>.ui-list-value{", ".ui-stepper li>small{"):
            self.assertEqual(css.count(rule), 1)
        self.assertTrue(all(int(px) % 8 == 0 for px in re.findall(r"(\d+)px", css)))


if __name__ == "__main__":
    unittest.main()
