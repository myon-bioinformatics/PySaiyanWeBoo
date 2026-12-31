"""Source-level unit tests for the MagSafe interactive UI component (#846)."""

from __future__ import annotations

from html.parser import HTMLParser
import json
import unittest

from pswlib.magsafe_ui import magsafe_ui_html, magsafe_pose_html
from pswlib.shared import UI_FONT


class _Parser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.elements: list[tuple[str, dict[str, str | None]]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.elements.append((tag, dict(attrs)))


class MagSafeUiTests(unittest.TestCase):
    def test_structure_accessibility_and_lifecycle_contracts(self) -> None:
        html = magsafe_ui_html(element_id="ms-test", title="MagSafe <Demo>")
        self.assertIn("MagSafe &lt;Demo&gt;", html)
        self.assertIn(f"font-family:{UI_FONT};", html)
        self.assertIn("touch-action:none", html)
        self.assertIn("prefers-reduced-motion", html)
        self.assertIn("cancelAnimationFrame", html)
        self.assertIn("setPointerCapture", html)
        self.assertIn("IntersectionObserver", html)
        self.assertIn("window.PSWMagSafe", html)
        self.assertIn('role="alert"', html)

        parsed = _Parser()
        parsed.feed(html)
        section = next(attrs for tag, attrs in parsed.elements if tag == "section")
        self.assertEqual(section["id"], "ms-test")
        cfg = json.loads(section["data-magsafe-config"] or "{}")
        self.assertEqual(cfg["id"], "ms-test")
        self.assertEqual(set(cfg["presets"]), {"near", "outside", "snapped"})

        svg = next(attrs for tag, attrs in parsed.elements if tag == "svg")
        self.assertEqual(svg.get("role"), "img")
        self.assertTrue((svg.get("aria-label") or "").strip())

        for tag, attrs in parsed.elements:
            if tag in ("circle", "rect", "path", "polyline", "line"):
                if attrs.get("stroke"):
                    self.assertEqual(attrs.get("fill"), "none", f"{tag} {attrs} must set fill='none'")

        params = [attrs.get("data-magsafe-param") for _, attrs in parsed.elements if "data-magsafe-param" in attrs]
        self.assertEqual(params, ["strength", "initial_angle", "damping"])
        kpis = [attrs.get("data-magsafe-kpi") for _, attrs in parsed.elements if "data-magsafe-kpi" in attrs]
        self.assertEqual(kpis, ["offset_mm", "angle_deg", "potential_u"])

    def test_no_duplicated_physics_solvers_in_emitted_js(self) -> None:
        html = magsafe_ui_html()
        script = html.split("<script>", 1)[1].split("</script>", 1)[0]
        for forbidden in ("rk4", "verlet", "Math.exp", "effective_potential", "magnetic_potential"):
            self.assertNotIn(forbidden, script)

    def test_custom_curves_and_design_regions(self) -> None:
        curves = {"schema": "render.curve/1", "model": "magsafe", "curves": []}
        html = magsafe_ui_html(curves=curves, design=True, show_title=False)
        self.assertIn("data-ui-design-workspace", html)
        parsed = _Parser()
        parsed.feed(html)
        section = next(attrs for tag, attrs in parsed.elements if tag == "section")
        cfg = json.loads(section["data-magsafe-config"] or "{}")
        self.assertEqual(cfg["curves"]["schema"], "render.curve/1")

    def test_controlled_pose_is_the_same_ring_without_a_second_model(self) -> None:
        base, controlled = _Parser(), _Parser()
        base.feed(magsafe_ui_html())
        controlled.feed(magsafe_pose_html(label="角度 <位置>", offset_mm=-30, angle_deg=90, offset_limit_mm=30))
        # Exact same target and movable geometry; only the parent's pose projection changes.
        for key in ("ms-ring-outer", "ms-ring-inner", "ms-align-target", "ms-magnet-outer", "ms-magnet-inner", "ms-align-bar"):
            self.assertEqual([a for _, a in base.elements if a.get("class") == key],
                             [a for _, a in controlled.elements if a.get("class") == key])
        shape = next(a for _, a in controlled.elements if "data-magsafe-movable" in a)
        self.assertEqual(shape["transform"], "translate(-30 0) rotate(-90)")
        svg = next(a for tag, a in controlled.elements if tag == "svg")
        self.assertEqual(svg["aria-label"], "角度 <位置>")
        self.assertEqual(svg["viewbox"], "-64.5 -43.5 129 87")
        self.assertTrue(all(tag not in {"script", "input", "button"} for tag, _ in controlled.elements))
        self.assertTrue(all("data-magsafe-root" not in a and "data-magsafe-state" not in a for _, a in controlled.elements))
        for r, angle, limit in ((31, 0, 30), (0, float("nan"), 30), (0, 0, 0), (True, 0, 30), (0, 0, float("inf")), (0, 0, 1e308), (10**400, 0, 30)):
            with self.subTest(r=r, angle=angle, limit=limit), self.assertRaises(ValueError):
                magsafe_pose_html(label="位置", offset_mm=r, angle_deg=angle, offset_limit_mm=limit)

    def test_invalid_inputs_rejected(self) -> None:
        with self.assertRaises(ValueError):
            magsafe_ui_html(outer_radius_mm=20.0, inner_radius_mm=20.0)
        with self.assertRaises(ValueError):
            magsafe_ui_html(capture_radius_mm=0.0)
        with self.assertRaises(ValueError):
            magsafe_ui_html(design="true")  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            magsafe_ui_html(show_title=1)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            magsafe_ui_html(curves={"schema": "wrong/1", "curves": []})
        with self.assertRaises(ValueError):
            magsafe_ui_html(samples=[(0.0, 1.0, 1.0)])
        with self.assertRaises(ValueError):
            magsafe_ui_html(samples=[(2.0, 1.0, 1.0), (1.0, 0.5, 0.5)])
        with self.assertRaises(ValueError):
            magsafe_ui_html(words={"unknown": "x"})


if __name__ == "__main__":
    unittest.main()
