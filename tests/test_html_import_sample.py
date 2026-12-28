"""Regression checks for the HTML import sample-first experience."""

import unittest

import pysaiyanweboo as ui
from pswlib import html_import   # 📄 #710: the HTML import tool lives in pswlib/html_import.py


class HTMLImportSampleTests(unittest.TestCase):
    def test_sample_is_visible_without_network_access(self):
        files = html_import.html_import_files()
        page = files["index.html"].decode("utf-8")
        script = files["extract.mjs"].decode("utf-8")
        self.assertIn('value="https://example.org/page"', page)
        self.assertIn('id="sample"', page)
        self.assertIn("<details><summary>安全性と使い方</summary>", page)
        self.assertIn("HTMLから本文・見出し・リンクを抽出します。", page)
        self.assertLess(page.index('id="source-url"'), page.index('id="html-input"'))
        self.assertIn("const sampleHTML=", script)
        self.assertIn("restoreSample();", script)
        self.assertIn("load(sampleHTML,'sample',null", script)
        self.assertIn("sourceLink.update()", script)
        self.assertIn("++revision;loaded=null;clearResult()", script)
        self.assertIn('href="./guide.html"', script)
        self.assertIn("connect-src 'none'", page)
        self.assertIn("base-uri 'none'", page)
        self.assertNotIn("localStorage", script)
        self.assertNotIn("fetch(", script)


if __name__ == "__main__":
    unittest.main()
