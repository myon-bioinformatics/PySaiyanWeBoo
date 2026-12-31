"""☎️ The rotary dial: finger hole to stopper commits on release, early release/cancel restores."""
import re
import unittest

from pswlib.rotary_dial import (
    RotaryDial,
    rotary_clamp_rotation,
    rotary_dial_html,
    rotary_hole_angle,
    rotary_pointer_delta,
    rotary_symbol_at_angle,
    rotary_travel,
)
from support import node26, node_js


def script_of(page):
    scripts = re.findall(r"<script>(.*?)</script>", page, re.S)
    assert len(scripts) == 1
    return scripts[0]


class RotaryDialLogicTests(unittest.TestCase):
    def test_travel_grows_and_holes_sit_before_the_stopper(self):
        travels = [rotary_travel(symbol) for symbol in "1234567890"]
        self.assertEqual(travels, sorted(travels))
        self.assertLess(travels[0], travels[-1])          # 1 is the short trip, 0 the long one
        for symbol in "1234567890":
            self.assertAlmostEqual(rotary_hole_angle(symbol) + rotary_travel(symbol), 140.0)

    def test_rotation_clamps_at_rest_and_stopper(self):
        self.assertEqual(rotary_clamp_rotation("5", -40), 0.0)                    # never backwards
        self.assertEqual(rotary_clamp_rotation("5", 9999), rotary_travel("5"))    # never past stopper
        self.assertEqual(rotary_clamp_rotation("5", 30), 30.0)

    def test_pointer_delta_is_the_shortest_signed_turn(self):
        self.assertEqual(rotary_pointer_delta(350, 10), 20.0)    # clockwise across the top
        self.assertEqual(rotary_pointer_delta(10, 350), -20.0)
        self.assertEqual(rotary_pointer_delta(0, 180), 180.0)

    def test_symbol_at_angle_is_a_coarse_hole_pick(self):
        for symbol in "1234567890":
            self.assertEqual(rotary_symbol_at_angle(rotary_hole_angle(symbol) + 5), symbol)
        self.assertIsNone(rotary_symbol_at_angle(140))            # the stopper is not a hole

    def test_commit_only_on_stopper_then_release(self):
        dial = RotaryDial()
        dial.begin("3")
        dial.drag_to(rotary_travel("3") - 7)
        self.assertFalse(dial.at_stopper)
        self.assertIsNone(dial.release())                         # released early: nothing entered
        self.assertEqual((dial.value, dial.active, dial.rotation), ("", None, 0.0))
        dial.begin("3")
        dial.drag_by(9999)                                        # overshoot clamps at the stopper
        self.assertTrue(dial.at_stopper)
        self.assertEqual(dial.value, "")                          # not committed until release
        self.assertEqual(dial.release(), "3")
        self.assertEqual((dial.value, dial.active, dial.rotation), ("3", None, 0.0))

    def test_successive_angles_accumulate_across_the_wrap(self):
        dial = RotaryDial()
        for symbol in "1234567890":
            dial.begin(symbol)
            travel = rotary_travel(symbol)
            initial = rotary_hole_angle(symbol)
            previous = initial
            for step in range(1, 13):
                angle = (initial + (travel - 4) * step / 12 + 180) % 360 - 180
                dial.drag_by(rotary_pointer_delta(previous, angle))
                previous = angle
            self.assertAlmostEqual(dial.rotation, travel - 4)
            self.assertTrue(dial.at_stopper)
            self.assertEqual(dial.release(), symbol)
        self.assertEqual(dial.value, "1234567890")

    def test_cancel_restores_the_committed_value(self):
        dial = RotaryDial(value="42")
        dial.begin("9")
        dial.drag_to(rotary_travel("9"))
        dial.cancel()
        self.assertEqual((dial.value, dial.active, dial.rotation), ("42", None, 0.0))

    def test_text_path_edits_the_same_value(self):
        dial = RotaryDial()
        dial.begin("1")
        dial.drag_to(rotary_travel("1"))
        dial.release()
        self.assertEqual(dial.type_text("20"), "120")             # precise text, same state
        self.assertEqual(dial.backspace(), "12")
        self.assertEqual(dial.clear(), "")
        with self.assertRaises(ValueError):
            dial.type_text("12a")

    def test_other_symbol_sets_reuse_the_same_dial(self):
        dial = RotaryDial(symbols="ABCDEF")
        dial.begin("F")
        dial.drag_to(rotary_travel("F", "ABCDEF"))
        self.assertEqual(dial.release(), "F")
        self.assertEqual(rotary_symbol_at_angle(rotary_hole_angle("A", "ABCDEF"), "ABCDEF"), "A")

    def test_refuses_broken_specs(self):
        for make in (lambda: RotaryDial(symbols="1"), lambda: RotaryDial(symbols="112"),
                     lambda: RotaryDial(value="12a"), lambda: RotaryDial().begin("x"),
                     lambda: RotaryDial().drag_to(10), lambda: rotary_travel("x"),
                     lambda: rotary_clamp_rotation("1", float("nan"))):
            with self.assertRaises(ValueError):
                make()


class RotaryDialHtmlTests(unittest.TestCase):
    def test_holes_stopper_field_and_live_status_are_drawn(self):
        page = rotary_dial_html(value="42", words={"label": "☎️ <ダイヤル>"})
        self.assertIn('id="rotary-dial"', page)
        self.assertIn('aria-label="☎️ &lt;ダイヤル&gt;"', page)
        self.assertEqual(page.count("data-rotary-hole="), 10)
        self.assertIn('data-rotary-hole="0"', page)
        self.assertIn("ui-rotary-dial-stopper", page)
        self.assertIn('data-rotary-value value="42"', page)
        self.assertIn('role="status" aria-live="polite"', page)
        self.assertIn("prefers-reduced-motion", page)
        self.assertIn('inputmode="text"', rotary_dial_html(symbols="ABCDEF"))

    def test_shared_retained_dials_emit_sheet_once(self):
        phone = rotary_dial_html(element_id="phone")
        safe = rotary_dial_html(element_id="safe", symbols="ABCDEF")
        shared = rotary_dial_html(element_id="safe", symbols="ABCDEF", include_style=False)
        start, end = safe.index("<style>"), safe.index("</style>") + len("</style>")
        self.assertEqual(shared, safe[:start] + safe[end:])
        self.assertEqual((phone + shared).count("<style>"), 1)
        self.assertEqual(script_of(shared), script_of(safe))
        for value in (None, 0, "false"):
            with self.assertRaises(ValueError):
                rotary_dial_html(include_style=value)

    def test_script_commits_on_release_and_never_dials(self):
        script = script_of(rotary_dial_html())
        self.assertIn('addEventListener("pointerup"', script)
        self.assertIn('addEventListener("pointercancel"', script)
        self.assertIn('addEventListener("lostpointercapture"', script)
        self.assertIn("travels[active]", script)                  # clamp + stopper check share travels
        self.assertIn('"ui-rotary-dial"', script)
        self.assertIn("event.detail === 0", script)               # keyboard Enter/Space path
        for forbidden in ("tel:", "fetch(", "getUserMedia", "localStorage", "location"):
            self.assertNotIn(forbidden, script)

    @unittest.skipUnless(node26(), "Node 26 for the script syntax check")
    def test_script_is_valid_javascript(self):
        script = script_of(rotary_dial_html())
        node_js(f"new Function({script!r}); console.log('ok')")

    def test_refuses_broken_specs(self):
        for kwargs in ({"element_id": "x<style>"}, {"symbols": "11"}, {"value": "12a"},
                       {"words": {"nope": "x"}}, {"words": {"label": "  "}}):
            with self.assertRaises(ValueError, msg=repr(kwargs)):
                rotary_dial_html(**kwargs)


if __name__ == "__main__":
    unittest.main()
