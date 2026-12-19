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

    def test_defaults_keep_the_english_words_and_system_font(self):
        page = etch_sketch_html()
        self.assertIn("font-family:system-ui,sans-serif;", page)
        self.assertIn('<canvas class="es-canvas" width="400" height="300">', page)
        for said in (">Shake<", ">Sensor<", ">X<", ">Y<", '"Horizontal dial"', '"Vertical dial"'):
            self.assertEqual(page.count(said), 1, said)
        self.assertEqual(page, etch_sketch_html(font="system-ui,sans-serif", words={"shake": "Shake"}))

    def test_font_and_words_are_set_and_escaped(self):
        words = {"shake": "🫨 振る<b>", "sensor": "📳 センサー", "dial_x": "↔️", "dial_y": "↕️",
                 "horizontal": '横 "dial"', "vertical": "縦 & dial"}
        page = etch_sketch_html(font="Meiryo,メイリオ,sans-serif", words=words, width=480, height=320)
        self.assertIn("font-family:Meiryo,メイリオ,sans-serif;", page)
        self.assertNotIn("system-ui", page)
        for said in (">🫨 振る&lt;b&gt;<", ">📳 センサー<", ">↔️<", ">↕️<",
                     'aria-label="横 &quot;dial&quot;"', 'aria-label="縦 &amp; dial"'):
            self.assertEqual(page.count(said), 1, said)
        for english in ("Shake<", "Sensor<", ">X<", ">Y<", "Horizontal dial", "Vertical dial", "<b>"):
            self.assertNotIn(english, page)

    def test_invalid_input_is_rejected(self):
        for options in ({"element_id": ""}, {"width": 0}, {"px_per_rad": float("nan")},
                        {"font": ""}, {"font": "x}</style><script>"}, {"font": "a;color:red"},
                        {"words": {"shake": ""}}, {"words": {"shout": "📣"}}, {"words": {"sensor": 1}}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                etch_sketch_html(**options)
