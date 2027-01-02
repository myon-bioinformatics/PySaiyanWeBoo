import io
import unittest
import zipfile

from pswlib.file_convert import (convert_document, file_convert_html,
                                 file_convert_script, file_convert_state,
                                 output_filename)

SPEC = {"title": "記事まとめ", "author": "著者", "lang": "ja",
        "chapters": [{"title": "第一章", "text": "本文です。\n\n次の段落です。"},
                     {"title": "第二章", "text": "<タグ>は逃がします。"}]}


class FileConvertTest(unittest.TestCase):
    def test_epub_package_shape(self):
        result = convert_document(SPEC, "epub")
        self.assertEqual(result["mime"], "application/epub+zip")
        self.assertTrue(result["filename"].endswith(".epub"))
        with zipfile.ZipFile(io.BytesIO(result["data"])) as archive:
            names = archive.namelist()
            self.assertEqual(names[0], "mimetype")
            self.assertEqual(archive.getinfo("mimetype").compress_type,
                             zipfile.ZIP_STORED)
            self.assertEqual(archive.read("mimetype"),
                             b"application/epub+zip")
            self.assertIn("META-INF/container.xml", names)
            opf = archive.read("OEBPS/book.opf").decode()
            self.assertIn("記事まとめ", opf)
            chapter = archive.read("OEBPS/chap2.xhtml").decode()
            self.assertIn("&lt;タグ&gt;", chapter)

    def test_other_outputs_and_unsupported(self):
        self.assertIn("# 記事まとめ",
                      convert_document(SPEC, "markdown")["data"].decode())
        self.assertIn("<h1>記事まとめ</h1>",
                      convert_document(SPEC, "html")["data"].decode())
        self.assertIn("第一章",
                      convert_document(SPEC, "text")["data"].decode())
        with self.assertRaises(ValueError):
            convert_document(SPEC, "pdf")
        with self.assertRaises(ValueError):
            output_filename("題", "toon")

    def test_disabled_state_reasons(self):
        self.assertFalse(file_convert_state("no-input")["can_convert"])
        self.assertIn("入力", file_convert_state("no-input")["reason"])
        self.assertTrue(file_convert_state("ready-input")["can_convert"])
        converting = file_convert_state("converting")
        self.assertTrue(converting["busy"])
        self.assertFalse(converting["can_download"])
        converted = file_convert_state("converted")
        self.assertTrue(converted["can_download"])
        self.assertTrue(converted["can_share"])
        self.assertFalse(
            file_convert_state("ready-input", output_format="pdf")
            ["can_convert"])

    def test_html_starts_disabled_with_reason(self):
        html = file_convert_html(outputs=("epub", "pdf"))
        self.assertEqual(html.count("disabled"), 4)  # 3 buttons + pdf option
        self.assertIn("aria-describedby", html)
        self.assertIn("入力ファイルを選ぶと変換できます", html)
        self.assertIn("accept=", html)
        script = file_convert_script()
        self.assertIn("ui-file-convert", script)
        self.assertIn("download.disabled", script)


if __name__ == "__main__":
    unittest.main()
