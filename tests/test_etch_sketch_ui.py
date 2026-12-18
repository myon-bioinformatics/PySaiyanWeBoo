"""Source-level tests of the shared two-dial HTML renderer."""

from html.parser import HTMLParser
import json
import unittest

from pswlib.etch_sketch_ui import etch_sketch_html


class Fragment(HTMLParser):
    def __init__(self):
        super().__init__()
        self.elements = []

    def handle_starttag(self, tag, attrs):
        self.elements.append((tag, dict(attrs)))


class EtchSketchTests(unittest.TestCase):
    def test_rendered_config_and_controls(self):
        fragment = Fragment()
        fragment.feed(etch_sketch_html(element_id="dial-fixture", width=320, height=180))
        section, = (attrs for tag, attrs in fragment.elements if tag == "section")
        canvas, = (attrs for tag, attrs in fragment.elements if tag == "canvas")
        settings = json.loads(section["data-etch-config"])
        self.assertEqual(section["id"], "dial-fixture")
        self.assertEqual((settings["width"], settings["height"]), (320, 180))
        self.assertEqual((canvas["width"], canvas["height"]), ("320", "180"))
        self.assertEqual([attrs["data-axis"] for _, attrs in fragment.elements
                          if "data-axis" in attrs], ["x", "y"])

    def test_title_remains_text(self):
        self.assertIn("<strong>&lt;fixture&gt;</strong>",
                      etch_sketch_html(title="<fixture>"))

    def test_invalid_input_is_rejected(self):
        for options in ({"element_id": ""}, {"width": 0}, {"px_per_rad": float("nan")}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                etch_sketch_html(**options)
