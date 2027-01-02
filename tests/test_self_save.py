import unittest

from pswlib.self_save import (embed_state, extract_state, replace_state,
                              self_save_html, self_save_script,
                              self_save_state)

HTML = "<!DOCTYPE html>\n<html><body><h1>文書</h1></body></html>\n"


class SelfSaveTest(unittest.TestCase):
    def test_embed_extract_round_trip(self):
        saved = embed_state(HTML, {"title": "題", "items": [1, 2]})
        self.assertEqual(extract_state(saved),
                         {"title": "題", "items": [1, 2]})
        self.assertIsNone(extract_state(HTML))

    def test_replace_is_idempotent(self):
        once = embed_state(HTML, {"count": 1})
        twice = replace_state(once, {"count": 2})
        self.assertEqual(twice.count("data-self-save-state"), 1)
        self.assertEqual(extract_state(twice), {"count": 2})

    def test_script_breakout_is_escaped(self):
        saved = embed_state(HTML, {"text": "</script><script>alert(1)"})
        self.assertNotIn("</script><script>alert", saved)
        self.assertEqual(extract_state(saved)["text"],
                         "</script><script>alert(1)")

    def test_disabled_state_reasons(self):
        self.assertFalse(self_save_state("clean")["can_save"])
        self.assertTrue(self_save_state("dirty")["can_save"])
        download_only = self_save_state("dirty", write_back=False)
        self.assertFalse(download_only["can_save"])
        self.assertTrue(download_only["can_download"])
        self.assertIn("ダウンロード", download_only["reason"])
        self.assertTrue(self_save_state("saving")["busy"])
        with self.assertRaises(ValueError):
            self_save_state("unknown")

    def test_html_starts_disabled_and_script_branches(self):
        html = self_save_html()
        self.assertEqual(html.count("disabled"), 2)
        self.assertIn("aria-describedby", html)
        self.assertIn("変更がないため保存は不要です", html)
        script = self_save_script()
        self.assertIn("showSaveFilePicker", script)
        self.assertIn("ui-self-save-request", script)
        self.assertIn("createWritable", script)
        self.assertIn("URL.createObjectURL", script)


if __name__ == "__main__":
    unittest.main()
