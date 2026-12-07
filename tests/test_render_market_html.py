"""HTML authoring: pure serialization and the existing pinned BlueProbe lane."""
import os
from pathlib import Path
import unittest

from pswlib import html as h


class HtmlAuthoringTests(unittest.TestCase):
    def test_any_author_tag_and_nested_fragments(self):
        fragment = h.tag("my-tool", h.tag("h2", "A < B & 日本語"),
                         h.tag("br"), h.tag("span", 0),
                         attrs={"id": 'a"&<', "hidden": True,
                                "disabled": False, "title": None,
                                "aria-pressed": "false"})
        self.assertEqual(fragment, '<my-tool id="a&quot;&amp;&lt;" hidden aria-pressed="false">'
                         '<h2>A &lt; B &amp; 日本語</h2><br><span>0</span></my-tool>')
        self.assertEqual(h.tag("svg", h.tag("linearGradient")),
                         "<svg><linearGradient></linearGradient></svg>")
        self.assertEqual(h.tag("div", "<b>x</b>"), "<div>&lt;b&gt;x&lt;/b&gt;</div>")
        self.assertEqual(h.tag("div", h.trusted_html("<b>x</b>")), "<div><b>x</b></div>")
        self.assertEqual(h.tag("img", attrs={"src": "a.png", "alt": ""}), '<img src="a.png" alt="">')
        self.assertEqual(h.tag("textarea", "</textarea>"), "<textarea>&lt;/textarea&gt;</textarea>")

    def test_reject_malformed_boundaries_and_implicit_raw_content(self):
        for name in ("", "a b", "<p", "a/", "1div", "plaintext", "div\n"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                h.tag(name)
        for attrs in ({'onload="x"': "x"}, {"ID": "x", "id": "y"}):
            with self.subTest(attrs=attrs), self.assertRaises(ValueError):
                h.tag("div", attrs=attrs)
        for name in ("img", "SCRIPT", "style", "iframe"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                h.tag(name, "text")
        for name in ("title", "textarea"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                h.tag(name, h.tag("b", "text"))
        with self.assertRaises(TypeError):
            h.tag("div", ["not a fragment"])
        with self.assertRaises(TypeError):
            h.tag("div", attrs={"data-x": []})

    def test_browser_mount_is_only_html_and_explicit_module_connection(self):
        from pswlib import browser

        text = '</script><script>bad()</script> 日本語'
        body = browser.mount_html("custom-widget", h.tag("p", text), id="widget",
                                  module="assets/tool.mjs", entry="default",
                                  args=[text, {"value": 42}], nonce="test-nonce")
        self.assertIn('<custom-widget id="widget" data-pswb-args=', body)
        self.assertIn('&lt;/script&gt;', body)
        self.assertIn('<script type="module" nonce="test-nonce">', body)
        self.assertIn('import * as provider from "./assets/tool.mjs";', body)
        self.assertIn('provider["default"](root, ...JSON.parse(', body)
        self.assertEqual(body.count("</script>"), 1)
        self.assertEqual(h.tag("section", body), "<section>" + body + "</section>")
        for options in ({"module": "https://example.test/tool.js"}, {"module": "//remote/tool.js"},
                        {"entry": ""}, {"id": "bad id"}, {"args": [float("nan")]},
                        {"attrs": {"ID": "other"}}, {"attrs": {"data-pswb-args": "[]"}}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                browser.mount_html("div", **({"id": "widget", "module": "./tool.js",
                                             "entry": "mount"} | options))

    @unittest.skipUnless(os.environ.get("RENDER_MARKET_SOURCE_ROOT"), "pinned providers not staged")
    def test_blueprobe_observes_generated_tags_and_text(self):
        from support import cli_args

        root = Path(__file__).resolve().parents[1]
        staged = Path(os.environ["RENDER_MARKET_SOURCE_ROOT"]).resolve()
        code = r'''
import json
import sys
from pathlib import Path
root, staged = map(Path, sys.argv[1:])
sys.path[:0] = [str(root), str(staged / "BlueProbe")]
import blueprobe as bp
from pswlib import browser, html as h, tonejs
assert Path(bp.__file__).resolve() == staged / "BlueProbe/blueprobe.py"
assert Path(h.__file__).resolve() == root / "pswlib/html.py"
text = '日本語 < & " </custom-widget><script>bad()</script>'
for name in ("custom-widget", "another-widget", "article"):
    fragment = h.tag(name, h.tag("h2", text), h.tag("input", attrs={"disabled": True}),
                     h.tag("a", "開く", attrs={"href": "./tools/#music"}), attrs={"id": "tool"})
    tree = bp.HtmlTree(fragment)
    node, = tree.css(name + "#tool")
    heading, = tree.css("#tool > h2")
    control, = tree.css("#tool > input[disabled]")
    link, = tree.css("#tool > a")
    assert heading.text() == text
    assert [child.tag for child in node.iter()] == ["h2", "input", "a"]
    assert control.attributes["disabled"] is None
    assert link.attributes["href"] == "./tools/#music"
    assert not tree.css("script")
    assert not bp.HtmlTree(fragment.replace("id=\"tool\"", "id=\"renamed\"", 1)).css("#tool")
plan = tonejs.score(tonejs.note("C4", 250000), tonejs.note(440, 212500, start_us=500000))
player = tonejs.player_html(plan, id="score-one", module_base="./pswb", tone_module="./tone.js",
                            title="<score>", oscillator="triangle")
tree = bp.HtmlTree(player)
section, = tree.css("section#score-one")
assert json.loads(section.attributes["data-tone-plan"]) == plan
assert "<score>" in section.text()
assert len(tree.css("#score-one button[data-tone-play]")) == 1
assert len(tree.css("#score-one button[data-tone-stop]")) == 1
assert len(tree.css("#score-one [data-tone-status]")) == 1
assert len(tree.css("script")) == 1
body = browser.mount_html("custom-widget", h.tag("p", text), id="mount",
                          module="./tool.mjs", entry="init", args=[text, {"count": 3}])
tree = bp.HtmlTree(body)
root, = tree.css("custom-widget#mount")
assert root.text() == text
assert json.loads(root.attributes["data-pswb-args"]) == [text, {"count": 3}]
script, = tree.css("script")
assert script.attributes["type"] == "module"
assert './tool.mjs' in script.text()
'''
        compile(code, "<html-authoring-blueprobe>", "exec")
        result = cli_args.run_cli("-c", code, str(root), str(staged),
                                  python_options=("-I", "-S"), cwd=root, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
