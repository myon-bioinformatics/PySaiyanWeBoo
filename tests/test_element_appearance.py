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