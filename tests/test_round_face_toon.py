"""🙂 丸顔編集工房: the TOON round-trip and the editor surface."""
import pytest

from pswlib.round_face import ROUND_FACE_EDITOR_JS, parse_round_face_toon, round_face_editor_html, round_face_toon
from ironlib.json_structure import parse_toon


def test_toon_round_trip_keeps_the_face():
    text = round_face_toon(expression="wink", wear=["glasses", "hat-left"], colors={"head": "#93c5fd"},
                           size=128, label="案内役", shape="blob", style="solid")
    assert parse_toon(text)["blocks"][0]["type"] == "face"
    assert parse_round_face_toon(text) == {"wear": ("glasses", "hat-left"), "colors": {"head": "#93c5fd"},
                                           "expression": "wink", "shape": "blob", "style": "solid",
                                           "size": 128, "label": "案内役"}


def test_toon_omits_defaults_and_refuses_unknown_lines():
    assert round_face_toon() == "blocks[1]{type}:\n  face\n"
    with pytest.raises(ValueError):
        parse_round_face_toon("blocks[1]:\n  - type: face\n    bogus: x\n")
    with pytest.raises(ValueError):
        parse_round_face_toon("blocks[1]:\n  - type: face\n    expression: nope\n")


def test_editor_keeps_controls_and_toon_together():
    html = round_face_editor_html()
    for key in ("expression", "eyes", "mouth", "cheeks"):
        assert f'data-face-edit="{key}"><option value="" selected>(default)</option>' in html
    assert round_face_toon() == "blocks[1]{type}:\n  face\n"
    for marker in ("data-face-preview", "data-face-toon", "data-face-copy", "data-face-wear=\"glasses\"",
                   "data-face-color=\"head\"", "blocks[1]{type}:"):
        assert marker in html


@pytest.mark.parametrize("label", ("true", "0123", "null", '引用 "A", B: C', "案内役"))
def test_canonical_codec_preserves_label(label):
    text = round_face_toon(label=label)
    assert parse_toon(text)["blocks"][0]["label"] == label
    assert parse_round_face_toon(text)["label"] == label


@pytest.mark.parametrize("text", (
    "blocks[1]:\n  - type: face\n    wear[2]: glasses\n",
    "blocks[1]:\n  - type: face\n    label: a\n    label: b\n",
    "blocks[1]:\n  - type: face\n    colors:\n      head: \"#123456\"\n      head: \"#654321\"\n",
    "type: face\n",
    "blocks[1]:\n  - type: face\n    size: true\n",
    "blocks[1]:\n  - type: face\n    label: true\n",
))
def test_canonical_codec_and_face_schema_reject_bad_input(text):
    with pytest.raises(ValueError):
        parse_round_face_toon(text)


def test_browser_uses_existing_toon_host_not_local_codec():
    assert "CustomEvent('ui-toon'" in ROUND_FACE_EDITOR_JS
    assert "await ask('parse', toon.value)" in ROUND_FACE_EDITOR_JS
    assert "await ask('dump', data)" in ROUND_FACE_EDITOR_JS
    assert "own !== revision" in ROUND_FACE_EDITOR_JS
    assert "function write(face)" not in ROUND_FACE_EDITOR_JS


def test_header_face_preference_is_explicit_scoped_and_keeps_home():
    from pswlib.chrome import add_site_chrome, chrome_html
    from pswlib.page import page_document
    from pswlib.sources import js_source
    from pswlib.round_face import ROUND_FACE_MODEL_JS

    spec = {"home": "/home", "favicon": "/favicon.svg"}
    plain = chrome_html(spec)
    assert "data-header-face" not in plain and "data-face-preference" not in plain
    assert "data-chrome-face-style" in plain  # unscoped sites do not have a canonical editor
    scoped = chrome_html({**spec, "face_preference": "myon-portfolio"})
    assert '<a class="ui-world-home" href="/home"' in scoped
    assert '<img class="ui-world-favicon" src="/favicon.svg" width="24" height="24" alt="">' in scoped
    assert 'data-header-face hidden aria-hidden="true" focusable="false"' in scoped
    assert 'data-face-preference="myon-portfolio"' in scoped
    assert 'data-chrome-face-style' not in scoped and 'data-chrome-face ' not in scoped
    assert scoped.index('<a class="ui-world-home"') < scoped.index('<nav class="ui-world-tools">')
    assert scoped.count('<a class="ui-world-home"') == 1
    page = page_document({"schema": "pswb-page/1", "title": "Scoped", "blocks": [{"type": "heading", "text": "Scope"}]})
    framed = add_site_chrome(page, [{"label": "Home", "href": "/home"}],
                             site={**spec, "face_preference": "myon-portfolio"})
    assert framed.count('data-face-preference="myon-portfolio"') == 1
    assert framed.count('<svg class="ui-world-favicon" data-header-face') == 1
    assert '<button type="button" class="ui-gaze"' not in framed
    assert "document.querySelectorAll('.ui-gaze')" not in framed
    assert 'data-t="blink"' not in framed
    assert '<select data-chrome-face-style' not in framed and '<div class="ui-world-lang" data-chrome-face ' not in framed
    assert "data-face-preference-reset" not in round_face_editor_html().split("<script>", 1)[0]
    assert "data-face-preference-reset" in round_face_editor_html(preference_scope="myon-portfolio").split("<script>", 1)[0]
    for invalid in ("", "../test", 'a" onclick="x', True, "x" * 41):
        with pytest.raises(ValueError):
            chrome_html({**spec, "face_preference": invalid})
        with pytest.raises(ValueError):
            round_face_editor_html(preference_scope=invalid)
    with pytest.raises(ValueError):
        chrome_html({"home": "/home", "face_preference": "myon-portfolio"})
    source = js_source("chrome.js")
    assert ROUND_FACE_MODEL_JS in source and ROUND_FACE_MODEL_JS in ROUND_FACE_EDITOR_JS
    assert source.count("function keeper(") == 1 and source.count("const CHROME_LANGS=") == 1
    assert source.count("function validateRoundFace(") == 1


def test_shared_style_tables_cover_canonical_looks_and_solid_geometry():
    from pswlib.round_face import round_face_editor_tables, round_face_kaomoji, round_face_shapes

    tables = round_face_editor_tables()
    assert set(tables["looks"]["eyes"]) == set(tables["kaomoji"]["eyes"])
    assert set(tables["looks"]["mouth"]) == set(tables["kaomoji"]["mouths"])
    for eye, pair in tables["kaomoji"]["eyes"].items():
        for mouth, glyph in tables["kaomoji"]["mouths"].items():
            assert round_face_kaomoji(eyes=eye, mouth=mouth) == "(" + pair[0] + glyph + pair[1] + ")"
    assert round_face_kaomoji(wear=["glasses", "heart", "sweat", "tear"]) == "(・ω・｡;)♡👓"
    for marker in ("ui-face-shadow", "ui-face-light", "ui-face-shine"):
        assert marker in tables["solid"] and marker in round_face_shapes(style="solid")
        assert marker not in round_face_shapes(style="flat")
    for spec in ({"shape": "blob"}, {"colors": {"cheeks": "#abcdef"}}):
        with pytest.raises(ValueError):
            round_face_toon(style="kaomoji", **spec)


def test_appearance_history_is_explicit_and_keeps_manuscript_fields_private():
    from pswlib.sources import _js_take

    plain = round_face_editor_html()
    ready = round_face_editor_html(appearance_history=True)
    assert " data-face-history>" not in plain and "function historyClass(" not in plain
    assert ready.count('data-chrome-history=') == 6
    assert ready.count("function historyClass(") == 1
    assert _js_take("input.js", "historyClass") in ready
    assert ready.count(" data-chrome-private") == 3
    assert "data-face-copy" in ready
