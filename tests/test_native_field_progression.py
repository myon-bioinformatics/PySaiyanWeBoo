"""Native soft-keyboard progression for Python and Rich Markdown."""
import json
import unittest

import pysaiyanweboo as ui
from pswlib import parts as partslib  # #710: split out of pysaiyanweboo.py
from pswlib import forms as formslib  # 📝 #710: form controls and small parts live in pswlib/forms.py
from pswlib import page as pagelib  # 📄 #710: page documents live in pswlib/page.py


class FieldProgression(unittest.TestCase):
    def test_native_field_opt_in(self):
        ordinary = formslib.input_field(id="ordinary", label="Ordinary")
        self.assertNotIn("enterkeyhint", ordinary)
        self.assertIn(' enterkeyhint="next"', formslib.input_enterkeyhint("next"))
        with self.assertRaises(ValueError):
            formslib.input_enterkeyhint('next" onclick="bad')

    def test_rich_markdown_params_use_native_order(self):
        fields = [
            {"id": "song-bpm", "label": "BPM", "type": "number", "value": 120},
            {"id": "song-order", "label": "Order", "value": "A B"},
        ]
        source = json.dumps([{"type": "params", "fields": fields}])
        html = pagelib.page_fence_html(source)
        self.assertLess(html.index('id="song-bpm"'), html.index('id="song-order"'))
        self.assertIn('value="120" enterkeyhint="next"', html)
        self.assertIn('value="A B" enterkeyhint="done"', html)
        self.assertNotIn("tabindex", html)
        self.assertNotIn("<script", html)
        terminal = pagelib.page_fence_text(source)
        self.assertLess(terminal.index("BPM: 120"), terminal.index("Order: A B"))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            pagelib.page_fence_html(json.dumps([{"type": "params", "fields": [fields[0]] * 2}]))

    def test_numeric_and_control_character_validation(self):
        for value in (True, float("nan"), float("inf"), "abc", "1e309", "+1", "\x1b[31m"):
            field = {"id": "bpm", "label": "BPM", "type": "number", "value": value}
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    partslib.parameter_controls_html(fields=[field])
                with self.assertRaises(ValueError):
                    pagelib.page_fence_text(json.dumps([{"type": "params", "fields": [field]}]))
