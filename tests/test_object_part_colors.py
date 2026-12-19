"""Generic object-part color controls and grid slot helpers."""
from __future__ import annotations

import unittest

from pswlib.object_part_colors import (
    apply_grid_slot_color,
    grid_slot_part_labels,
    normalize_object_parts,
    object_part_color_controls_html,
    object_part_colors_bind_call,
    object_part_colors_client_js,
    reset_all_grid_slots,
    reset_grid_slot,
    snapshot_grid_slot_colors,
)
from pswlib.sensory_face import (
    SENSORY_FACE_PART_SCOPE,
    render_sensory_face_page,
    sensory_face_object_parts,
)
from unittest import mock


class ObjectPartColorsTests(unittest.TestCase):
    def test_normalize_object_parts_accepts_targets_and_paint(self):
        parts = normalize_object_parts((
            {"id": "a", "label": "A", "targets": ("el-a",), "paint": "fill", "default": "#aabbcc"},
            {"id": "b", "label": "B", "nodes": ("el-b1", "el-b2"), "attribute": "stroke", "default": "#112233"},
        ))
        self.assertEqual(parts[0]["targets"], ("el-a",))
        self.assertEqual(parts[1]["paint"], "stroke")
        self.assertEqual(parts[1]["targets"], ("el-b1", "el-b2"))

    def test_controls_and_bind_share_scope_prefixed_ids(self):
        scope = "demo-badge"
        html = object_part_color_controls_html(
            scope=scope,
            parts=({"id": "rim", "label": "縁", "targets": ("badge-rim",), "paint": "stroke", "default": "#334455"},),
            object_label="デモバッジ",
        )
        for suffix in ("part", "part-color", "reset-part", "reset-parts"):
            self.assertIn(f'id="{scope}-{suffix}"', html)
        self.assertIn('class="object-part-colors"', html)
        self.assertIn('data-object-part-scope="demo-badge"', html)
        client = object_part_colors_client_js()
        bind = object_part_colors_bind_call(scope=scope, parts=(
            {"id": "rim", "label": "縁", "targets": ("badge-rim",), "paint": "stroke", "default": "#334455"},
        ))
        self.assertIn("function bindObjectPartColors", client)
        self.assertIn("bindObjectPartColors(\"demo-badge\"", bind)

    def test_second_object_uses_same_picker_path_as_sensory_face(self):
        """Another object's parts use the same DOM helper contract as the round-face consumer."""
        face_scope = SENSORY_FACE_PART_SCOPE
        demo_scope = "demo-badge"
        face_html = object_part_color_controls_html(scope=face_scope, parts=sensory_face_object_parts(), object_label="感覚丸顔")
        demo_html = object_part_color_controls_html(
            scope=demo_scope,
            parts=({"id": "body", "label": "本体", "targets": ("badge-body",), "paint": "fill", "default": "#fedcba"},),
            object_label="デモバッジ",
        )
        for html, scope in ((face_html, face_scope), (demo_html, demo_scope)):
            self.assertIn("object-part-colors", html)
            self.assertIn(f"{scope}-part-color", html)
            self.assertIn(f"{scope}-reset-parts", html)
        self.assertIn("bindObjectPartColors", object_part_colors_client_js())
        self.assertIn('bindObjectPartColors("sensory-face"', object_part_colors_bind_call(
            scope=face_scope, parts=sensory_face_object_parts(),
        ))

    def test_sensory_face_wires_generic_controls(self):
        options = dict(
            compare_waveforms=mock.Mock(return_value={"l2_distance": 0.0, "cosine_similarity": 1.0, "peak_shift": 0}),
            series_figure=mock.Mock(return_value={"data": [], "layout": {}}),
            renderer="./plotly.min.mjs",
        )
        html = render_sensory_face_page(**options)
        scope = SENSORY_FACE_PART_SCOPE
        for suffix in ("part", "part-color", "reset-part", "reset-parts"):
            self.assertIn(f'id="{scope}-{suffix}"', html)
        self.assertNotIn('id="face-part-color"', html)
        self.assertIn("function bindObjectPartColors", html)
        self.assertIn('fill="#fde68a"', html)
        for part in sensory_face_object_parts():
            self.assertIn(f'value="{part["id"]}"', html)
        self.assertIn('aria-label="感覚丸顔のパーツ色"', html)

    def test_grid_slot_helpers_preserve_pixel_indices(self):
        colors = [f"#{'%02x' % i}{'%02x' % i}{'%02x' % i}ff" for i in range(7)]
        baseline = snapshot_grid_slot_colors(colors)
        changed = apply_grid_slot_color(colors, 3, "#ff00aa")
        self.assertEqual(changed[3], "#ff00aaff")
        self.assertEqual(changed[0], colors[0])
        self.assertEqual(len(grid_slot_part_labels(colors)), 7)
        partial = reset_grid_slot(changed, baseline, 3)
        self.assertEqual(partial[3], baseline[3])
        self.assertEqual(reset_all_grid_slots(baseline), baseline)


if __name__ == "__main__":
    unittest.main()