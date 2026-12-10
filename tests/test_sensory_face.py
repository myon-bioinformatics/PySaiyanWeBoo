"""Unit tests for pswlib.sensory_face."""

from __future__ import annotations

import math
import unittest

from pswlib.sensory_face import SENSES, default_sense_waveforms, render_sensory_face_page


class SensoryFaceTests(unittest.TestCase):
    def test_renders_all_six_senses_and_round_face_svg(self) -> None:
        html = render_sensory_face_page()
        for sense in SENSES:
            self.assertIn(f'data-sense-btn="{sense["id"]}"', html)
        self.assertIn('id="sensory-face"', html)
        self.assertIn('id="pupil-left"', html)
        self.assertIn('id="pupil-right"', html)
        self.assertIn('id="sense-ripple-outer"', html)
        self.assertIn('id="wave-canvas"', html)

    def test_title_is_escaped_and_invalid_inputs_rejected(self) -> None:
        html = render_sensory_face_page(title='<script>alert(1)</script>')
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html)
        self.assertNotIn("<script>alert(1)</script>", html)

        with self.assertRaises(ValueError):
            render_sensory_face_page(title="   ")
        with self.assertRaises(ValueError):
            render_sensory_face_page(initial_sense="telepathy")

        bad_waves = default_sense_waveforms()
        bad_waves["taste"]["observed"][0] = math.nan
        with self.assertRaises(ValueError):
            render_sensory_face_page(waveforms=bad_waves)


if __name__ == "__main__":
    unittest.main()
