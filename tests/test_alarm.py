"""⏰ pswlib.alarm: ブラウザ内アラーム＋画像ポップアップの契約。"""
import unittest

from pswlib.alarm import alarm_html, format_countdown


class AlarmTest(unittest.TestCase):
    def test_defaults_ten_minutes_cancel_and_limits(self):
        html = alarm_html()
        self.assertIn('value="10"', html)
        self.assertIn("data-alarm-cancel disabled", html)
        self.assertIn("タブを閉じると鳴りません", html)
        self.assertIn("裏タブでは遅れて鳴る", html)

    def test_sheet_markup_snooze_and_escaping(self):
        html = alarm_html(title="<b>起きて</b>", message="a & b", snooze_minutes=3)
        self.assertIn('class="ui-sheet"', html)
        self.assertIn("ui-sheet-head", html)
        self.assertIn("ui-sheet-body", html)
        self.assertIn("💤 3分スヌーズ", html)
        self.assertIn('method="dialog"', html)
        self.assertIn("&lt;b&gt;起きて&lt;/b&gt;", html)
        self.assertIn("a &amp; b", html)
        self.assertNotIn("<b>起きて</b>", html)

    def test_image_shown_on_fire_and_preloaded_on_set(self):
        html = alarm_html(image_src="cat.gif", image_alt="猫")
        self.assertIn('alt="猫"', html)
        self.assertNotIn('<img data-alarm-image src=', html)  # 発火時に初めて src
        self.assertIn("image.src = config.imageSrc", html)
        self.assertIn("preload.src = config.imageSrc", html)
        data = alarm_html(image_src="data:image/gif;base64,R0lGODlhAQABAAAAACw=")
        self.assertIn("data:image/gif;base64,", data)

    def test_image_scheme_rejected_and_size_capped(self):
        for bad in ("javascript:alert(1)", "//evil.example/x.gif", "data:text/html;base64,PHNjcmlwdD4="):
            with self.assertRaises(ValueError):
                alarm_html(image_src=bad)
        with self.assertRaises(ValueError):
            alarm_html(image_src="data:image/gif;base64," + "A" * 2_000_001)

    def test_sound_off_by_default_and_notify_only_on_explicit_click(self):
        self.assertNotIn("data-alarm-sound", alarm_html())
        self.assertNotIn("data-alarm-notify", alarm_html())
        # 🔊 音は共有 sfx.js の単独所有（#602）: module_base なしでは鳴らせない
        with self.assertRaises(ValueError):
            alarm_html(sound=True)
        html = alarm_html(sound=True, notify=True, module_base=".")
        self.assertIn("data-alarm-sound", html)
        self.assertNotIn("data-alarm-sound checked", html)
        self.assertIn('import {Sfx} from "./js/sfx.js"', html)
        self.assertIn("sfx.tone(", html)
        self.assertNotIn("AudioContext", html)
        self.assertNotIn("createOscillator", html)
        self.assertIn('addEventListener("change"', html)
        self.assertIn("Notification.requestPermission()", html)
        self.assertIn('Notification.permission === "granted"', html)

    def test_invalid_input(self):
        for kwargs in ({"minutes": 0}, {"minutes": 1441}, {"minutes": True},
                       {"snooze_minutes": 0}, {"title": " "}, {"id": "1bad"},
                       {"sound": "yes"}, {"module_base": "."},
                       {"sound": True, "module_base": "https://evil.example"}):
            with self.assertRaises(ValueError, msg=str(kwargs)):
                alarm_html(**kwargs)

    def test_format_countdown(self):
        self.assertEqual(format_countdown(0), "0:00")
        self.assertEqual(format_countdown(600), "10:00")
        self.assertEqual(format_countdown(3723), "1:02:03")
        with self.assertRaises(ValueError):
            format_countdown(-1)


if __name__ == "__main__":
    unittest.main()
