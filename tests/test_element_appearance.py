"""Shared element appearance for tracks, layers, and studio consumers."""
from __future__ import annotations

import unittest

from pswlib.element_appearance import (
    DEFAULT_APPEARANCE,
    apply_appearance,
    apply_appearance_to_studio_layer,
    appearance_from_studio_layer,
    element_appearance_client_js,
    element_appearance_controls_html,
    normalize_element,
    normalize_elements,
    reset_element_appearance,
    studio_layer_appearance_hooks_js,
    studio_inspector_html,
)


class ElementAppearanceTests(unittest.TestCase):
    def test_appearance_record_merges_defaults(self):
        el = normalize_element({"id": "t1", "appearance": {"color": "#aabbcc"}})
        self.assertEqual(el["appearance"]["font"], DEFAULT_APPEARANCE["font"])
        self.assertEqual(el["appearance"]["color"], "#aabbcc")

    def test_track_fixture_shares_layer_contract(self):
        tracks = normalize_elements((
            {"id": "melody", "label": "Melody", "appearance": {"color": "#ff00aa", "size": 24}},
            {"id": "bass", "label": "Bass", "appearance": {"color": "#112233"}},
        ))
        html = element_appearance_controls_html(scope="mix-track", object_label="トラック", elements=tracks)
        self.assertIn('id="mix-track-element"', html)
        self.assertIn('bindObjectElementAppearance', element_appearance_client_js())
        baseline = tracks[0]
        changed = apply_appearance(tracks[0], {"size": 32})
        self.assertEqual(changed["appearance"]["size"], 32)
        restored = reset_element_appearance(changed, baseline)
        self.assertEqual(restored["appearance"], baseline["appearance"])

    def test_compact_inspector_uses_native_picker_and_disclosure(self):
        controls = element_appearance_controls_html(
            scope="tbl", object_label="表", elements=[{"id": "main", "label": "<表>"}],
            font_options=[("Meiryo", "ゴシック"), ("serif", "明朝")], reset_all=False,
        )
        html = studio_inspector_html(
            scope="tbl", label="設定 <中間>", appearance_html=controls,
            intermediate_html='<pre hidden id="matrix-data"></pre>',
        )
        self.assertTrue(html.startswith('<details data-studio-inspector="tbl"><summary>⋯ 設定 &lt;中間&gt;</summary>'))
        self.assertIn('type="color"', html)
        self.assertIn('<option value="main">&lt;表&gt;</option>', html)
        self.assertIn('<option value="serif">明朝</option>', html)
        self.assertIn('id="tbl-reset-appearance"', html)
        self.assertNotIn('id="tbl-reset-appearances"', html)
        self.assertIn('<pre hidden id="matrix-data"></pre>', html)
        with self.assertRaises(ValueError):
            studio_inspector_html(scope="tbl")

    def test_studio_layer_bridge(self):
        layer = {"kind": "text", "fill": "#336699", "font": "sans", "fontSize": 40}
        app = appearance_from_studio_layer(layer)
        self.assertEqual(app["color"], "#336699")
        self.assertEqual(app["font"], "Meiryo")
        self.assertEqual(app["size"], 40)
        mutable = dict(layer)
        apply_appearance_to_studio_layer(mutable, {"color": "#aabbcc", "font": "mono", "size": 18})
        self.assertEqual(mutable["fill"], "#AABBCC")
        self.assertEqual(mutable["font"], "mono")
        self.assertEqual(mutable["fontSize"], 18)

    def test_named_studio_layer_fonts_round_trip(self):
        for font in ("sans-serif", "serif", "Times New Roman"):
            with self.subTest(font=font):
                layer = {"kind": "text", "fill": "#336699", "fontSize": 40, "font": font}
                appearance = appearance_from_studio_layer(layer)
                self.assertEqual(appearance["font"], font)
                apply_appearance_to_studio_layer(layer, appearance)
                self.assertEqual(layer["font"], font)

    def test_workbench_hooks_reference_shared_binder(self):
        hooks = studio_layer_appearance_hooks_js(scope="slides-layer")
        self.assertIn("bindObjectElementAppearance", hooks)
        self.assertIn("readStudioLayerAppearance", hooks)
        slides = element_appearance_controls_html(
            scope="slides-layer", linked_selection=True, object_label="レイヤー",
        )
        self.assertIn('data-object-appearance-scope="slides-layer"', slides)
        self.assertNotIn("slides-layer-element", slides)


if __name__ == "__main__":
    unittest.main()