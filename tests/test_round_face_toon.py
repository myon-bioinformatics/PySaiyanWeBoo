"""🙂 丸顔編集工房: the TOON round-trip and the editor surface."""
import pytest

from pswlib.round_face import parse_round_face_toon, round_face_editor_html, round_face_toon


def test_toon_round_trip_keeps_the_face():
    text = round_face_toon(expression="wink", wear=["glasses", "hat-left"], colors={"head": "#93c5fd"},
                           size=128, label="案内役", shape="blob", style="solid")
    assert text.startswith("blocks[1]:\n  - type: face\n")
    assert parse_round_face_toon(text) == {"wear": ("glasses", "hat-left"), "colors": {"head": "#93c5fd"},
                                           "expression": "wink", "shape": "blob", "style": "solid",
                                           "size": 128, "label": "案内役"}


def test_toon_omits_defaults_and_refuses_unknown_lines():
    assert round_face_toon() == "blocks[1]:\n  - type: face\n"
    with pytest.raises(ValueError):
        parse_round_face_toon("blocks[1]:\n  - type: face\n    bogus: x\n")
    with pytest.raises(ValueError):
        parse_round_face_toon("blocks[1]:\n  - type: face\n    expression: nope\n")


def test_editor_keeps_controls_and_toon_together():
    html = round_face_editor_html()
    for marker in ("data-face-preview", "data-face-toon", "data-face-copy", "data-face-wear=\"glasses\"",
                   "data-face-color=\"head\"", "blocks[1]:"):
        assert marker in html
