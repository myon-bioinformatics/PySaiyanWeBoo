"""Source-level tests of the Python-assembled pyramid sort wave renderer."""

from html.parser import HTMLParser
import json
import unittest

from pswlib.pyramid_sort_wave import ALGORITHMS, pyramid_sort_wave_html


class Fragment(HTMLParser):
    def __init__(self):
        super().__init__()
        self.elements = []

    def handle_starttag(self, tag, attrs):
        self.elements.append((tag, dict(attrs)))


class PyramidSortWaveTests(unittest.TestCase):
    def test_rendered_config_and_controls(self):
        html = pyramid_sort_wave_html(element_id="pyramid-fixture", bars=120)
        fragment = Fragment()
        fragment.feed(html)
        section, = (attrs for tag, attrs in fragment.elements
                    if attrs.get("class") == "pyramid-sort-wave")
        canvas, = (attrs for tag, attrs in fragment.elements if tag == "canvas")
        settings = json.loads(section["data-pyramid-config"])
        self.assertEqual(section["id"], "pyramid-fixture")
        self.assertEqual(settings, {"bars": 120})
        self.assertEqual((canvas["width"], canvas["height"]), ("420", "440"))
        for attr in ("data-psw-algo", "data-psw-play", "data-psw-next",
                     "data-psw-wave", "data-psw-speed"):
            self.assertEqual(
                sum(attr in attrs for _, attrs in fragment.elements), 1, attr)
        self.assertIn("120 bars", html)
        for name in ALGORITHMS:
            self.assertIn(name, html)
        self.assertEqual(len(ALGORITHMS), 9)

    def test_title_remains_text(self):
        self.assertIn('aria-label="&lt;fixture&gt;"',
                      pyramid_sort_wave_html(title="<fixture>"))

    def test_invalid_input_is_rejected(self):
        for options in ({"element_id": ""}, {"bars": 1}, {"bars": True}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                pyramid_sort_wave_html(**options)
