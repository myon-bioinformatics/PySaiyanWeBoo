import pytest

from pswlib.corner_shape import corner_shape_css, corner_shape_validate


def test_fallback_radius_outside_supports():
    css = corner_shape_css()
    head, _, tail = css.partition("@supports")
    assert "border-radius:var(--ui-corner-radius,.75rem)" in head
    assert "corner-shape" not in head
    assert "corner-shape:squircle" in tail
    assert "--ui-corner-radius-squircle,1.5rem" in tail


def test_separate_radii():
    css = corner_shape_css({"selector": "#card", "radius": "8px",
                            "squircle_radius": "16px"})
    assert "#card{border-radius:var(--ui-corner-radius,8px)}" in css
    assert "--ui-corner-radius-squircle,16px" in css


def test_validate_rejects_bad_input():
    for spec in ({"radius": "1rem; color:red"}, {"selector": "div span"},
                 {"squircle_radius": "large"}, {"unknown": 1}):
        with pytest.raises(ValueError):
            corner_shape_validate(spec)
