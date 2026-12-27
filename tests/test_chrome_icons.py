"""Omakase is presentation for common controls, never a world/door's data identity."""
from html.parser import HTMLParser
from xml.etree import ElementTree
from pswlib import chrome_icons as icons
import pysaiyanweboo as ui


def test_pinned_inline_shapes_are_inert_and_keep_glyph_identity():
    for glyph, name in icons._MARKS.items():
        original = ElementTree.fromstring(icons._SVG[name])
        assert original.attrib["viewBox"] == "0 0 24 24"
        assert original.attrib["width"] == original.attrib["height"] == "24"
        assert original.attrib["aria-hidden"] == "true"
        assert all(n.tag.rsplit("}", 1)[-1] in {"svg", "path", "rect", "circle", "line", "ellipse", "polyline", "polygon", "g"} for n in original.iter())
        assert all(not key.startswith("on") and "href" not in key and "url(" not in val for n in original.iter() for key, val in n.attrib.items())
        rendered = icons.icon_html(glyph)
        assert f'data-ui-chrome-icon="{name}"' in rendered and f'<span hidden aria-hidden="true">{glyph}</span>' in rendered
    assert icons.icon_html("⚙️") == icons.icon_html("⚙").replace(">⚙</span>", ">⚙️</span>")
    assert icons.icon_html("🐉") == "🐉"
    assert icons.icon_html("🎲") == "🎲"
    assert "Copyright (c) 2026 UV Foundry LLC" in icons.license_html()


def test_icon_scope_names_and_original_door_options():
    class Probe(HTMLParser):
        def __init__(self, text):
            super().__init__()
            self.icons = []
            self.feed(text)
        def handle_starttag(self, tag, attrs):
            attr = dict(attrs)
            if tag == "svg" and "data-ui-chrome-icon" in attr:
                self.icons.append(attr["data-ui-chrome-icon"])
    spec = {"home": "/", "tools": {
        "🔗": {"label": "Links", "links": [{"label": "Reference", "href": "https://example.com/"}]},
        "📚": {"label": "Library", "slot": "side", "href": "#library"},
        "🎲": {"label": "Toy", "slot": "side", "href": "#toy"},
    }}
    default = ui.chrome_html(spec)
    assert Probe(default).icons == [] and ">🔗</summary>" in default
    assert default == ui.chrome_html(spec, svg_icons=False)
    chrome = ui.chrome_html(spec, svg_icons=True)
    assert Probe(chrome).icons.count("link") == 1
    assert Probe(chrome).icons.count("home") == 1
    assert Probe(chrome).icons.count("book-open") == 1
    assert 'href="#library" aria-label="Library" title="Library"' in chrome
    assert 'href="#toy" aria-label="Toy" title="Toy">🎲</a>' in chrome
    assert '<span hidden aria-hidden="true">🔗</span>' in chrome
    assert 'Copyright (c) 2026 UV Foundry LLC' in chrome
    door = {"schema": ui.DOOR_SCHEMA, "k": 0, "pages": [
        {"emoji": "🏠", "label": "Tools", "href": "/"},
        {"emoji": "🐉", "label": "World", "href": "/#world"},
    ]}
    links = [{"emoji": "🔗", "label": "Link", "href": "https://example.com/"}]
    default_foot = ui.door_html(door, foot=True, links=links)
    assert Probe(default_foot).icons == [] and ">🔗</a>" in default_foot
    assert default_foot == ui.door_html(door, foot=True, links=links, svg_icons=False)
    foot = ui.door_html(door, foot=True, links=links, svg_icons=True)
    assert Probe(foot).icons == ["log-out", "link"]
    assert Probe(ui.door_html(door)).icons == []
    assert '<option value="/#world">🐉 World</option>' in foot
    assert 'Copyright (c) 2026 UV Foundry LLC' in foot
    assert '<span hidden aria-hidden="true">🔗</span>' in foot
