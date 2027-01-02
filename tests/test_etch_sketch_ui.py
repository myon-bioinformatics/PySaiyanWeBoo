"""Source-level tests of the shared two-dial HTML renderer."""

from html.parser import HTMLParser
import json
import unittest

from pswlib.shared import UI_FONT
from pswlib.etch_sketch_ui import etch_sketch_html


class Fragment(HTMLParser):
    def __init__(self):
        super().__init__()
        self.elements = []

    def handle_starttag(self, tag, attrs):
        self.elements.append((tag, dict(attrs)))


class EtchSketchTests(unittest.TestCase):
    def test_opt_in_design_keeps_canvas_sensor_and_dials_fixed(self):
        words = {"shake": "🫨 振る", "sensor": "📳 センサー"}
        default = etch_sketch_html(words=words)
        self.assertEqual(default, etch_sketch_html(words=words, design=False))
        self.assertNotIn("data-ui-design-workspace", default)
        designed = etch_sketch_html(words=words, design=True)
        self.assertEqual(default.split("<script>", 1)[1], designed.split("<script>", 1)[1])
        fragment = Fragment()
        fragment.feed(designed)
        regions = {attrs["data-ui-design-region"]: attrs for _, attrs in fragment.elements
                   if "data-ui-design-region" in attrs}
        self.assertEqual(list(regions), ["head", "stage", "controls"])
        self.assertTrue(all("data-ui-design-live" in attrs and "data-ui-design-movable" not in attrs
                            for attrs in regions.values()))
        self.assertEqual([attrs["data-ui-design-words"] for _, attrs in fragment.elements
                          if "data-ui-design-words" in attrs], ["振る", "センサー"])
        with self.assertRaises(ValueError):
            etch_sketch_html(design="true")


    def test_rendered_config_and_controls(self):
        fragment = Fragment()
        fragment.feed(etch_sketch_html(element_id="dial-fixture", width=320, height=180))
        section, = (attrs for tag, attrs in fragment.elements if tag == "section")
        canvas, = (attrs for tag, attrs in fragment.elements if tag == "canvas")
        settings = json.loads(section["data-etch-config"])
        self.assertEqual(section["id"], "dial-fixture")
        self.assertEqual((settings["width"], settings["height"]), (320, 180))
        self.assertEqual((canvas["width"], canvas["height"]), ("320", "180"))
        dials = [attrs for _, attrs in fragment.elements if "data-axis" in attrs]
        self.assertEqual([attrs["data-axis"] for attrs in dials], ["x", "y"])
        self.assertEqual([attrs["tabindex"] for attrs in dials], ["0", "0"])
        self.assertEqual([attrs["aria-valuemin"] for attrs in dials], ["0", "0"])
        self.assertEqual([attrs["aria-valuemax"] for attrs in dials], ["320", "180"])
        self.assertEqual([attrs["aria-valuenow"] for attrs in dials], ["160", "90"])
        self.assertEqual(dials[1]["aria-orientation"], "vertical")
        self.assertEqual(canvas["role"], "img")
        self.assertEqual(canvas["aria-label"], "Virtual Etch A Sketch")
        motion, = (attrs for tag, attrs in fragment.elements if tag == "button" and "es-motion" in attrs.get("class", ""))
        self.assertEqual(motion["aria-pressed"], "false")

    def test_title_remains_text(self):
        self.assertIn("<strong>&lt;fixture&gt;</strong>",
                      etch_sketch_html(title="<fixture>"))

    def test_defaults_keep_the_english_words_and_the_shared_font(self):
        page = etch_sketch_html()
        self.assertIn(f"font-family:{UI_FONT};", page)
        self.assertIn('<canvas class="es-canvas" width="400" height="300" role="img" aria-label="Virtual Etch A Sketch">', page)
        for said in (">Shake<", ">Sensor<", ">X<", ">Y<", '"Horizontal dial"', '"Vertical dial"'):
            self.assertEqual(page.count(said), 1, said)
        self.assertEqual(page, etch_sketch_html(font=UI_FONT, words={"shake": "Shake"}))

    def test_font_and_words_are_set_and_escaped(self):
        words = {"shake": "🫨 振る<b>", "sensor": "📳 センサー", "dial_x": "↔️", "dial_y": "↕️",
                 "horizontal": '横 "dial"', "vertical": "縦 & dial"}
        page = etch_sketch_html(font="'MS Gothic',monospace", words=words, width=480, height=320)
        self.assertIn("font-family:'MS Gothic',monospace;", page)
        self.assertNotIn(UI_FONT, page)
        for said in (">🫨 振る&lt;b&gt;<", ">📳 センサー<", ">↔️<", ">↕️<",
                     'aria-label="横 &quot;dial&quot;"', 'aria-label="縦 &amp; dial"'):
            self.assertEqual(page.count(said), 1, said)
        for english in ("Shake<", "Sensor<", ">X<", ">Y<", "Horizontal dial", "Vertical dial", "<b>"):
            self.assertNotIn(english, page)

    def test_host_heading_and_sensor_hint_do_not_rewrite_provider_markup(self):
        title = '工房 <title> & "名前"'
        hint = '端末を振る <sensor> & "許可"'
        for design in (False, True):
            with self.subTest(design=design):
                baseline = etch_sketch_html(title=title, design=design)
                self.assertEqual(baseline, etch_sketch_html(title=title, design=design, show_title=True))
                for show_title in (True, False):
                    page = etch_sketch_html(title=title, design=design, show_title=show_title,
                                            words={"sensor_hint": hint})
                    fragment = Fragment()
                    fragment.feed(page)
                    section, = (attrs for tag, attrs in fragment.elements if tag == "section")
                    sensor, = (attrs for tag, attrs in fragment.elements
                               if tag == "button" and "es-motion" in attrs.get("class", "").split())
                    self.assertEqual(sensor["title"], hint)
                    self.assertEqual("aria-label" in section, not show_title)
                    if not show_title:
                        self.assertEqual(section["aria-label"], title)
                    self.assertEqual("<strong>" in page, show_title)
                    self.assertIn(".es-head{display:flex;justify-content:"
                                  + ("space-between" if show_title else "flex-end"), page)
                    self.assertEqual(baseline.split("<script>", 1)[1], page.split("<script>", 1)[1])
        for options in ({"show_title": "false"}, {"show_title": 0}, {"words": {"sensor_hint": ""}},
                        {"words": {"sensor_hint": 1}}, {"words": {"unexpected": "text"}}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                etch_sketch_html(**options)

    def test_invalid_input_is_rejected(self):
        for options in ({"element_id": ""}, {"element_id": "dial\n"}, {"width": 0}, {"px_per_rad": float("nan")},
                        {"font": ""}, {"font": "x}</style><script>"}, {"font": "a;color:red"},
                        {"words": {"shake": ""}}, {"words": {"shout": "📣"}}, {"words": {"sensor": 1}}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                etch_sketch_html(**options)


def test_sensor_activation_is_single_and_pauses_off_screen():
    from support import node26, node_js, pytest
    if not node26():
        pytest.skip("Node 26+ is required")
    page = etch_sketch_html(element_id="sensor-fixture", width=8, height=8)
    fragment = Fragment()
    fragment.feed(page)
    config = next(attrs["data-etch-config"] for tag, attrs in fragment.elements if tag == "section")
    script = page.split("<script>", 1)[1].split("</script>", 1)[0]
    node_js(r"""
const assert = require('node:assert/strict');
const vm = require('node:vm');
function events(target = {}) {
  const callbacks = new Map();
  return Object.assign(target, {
    addEventListener(type, fn) {
      if (!callbacks.has(type)) callbacks.set(type, []);
      callbacks.get(type).push(fn);
    },
    emit(type, data) { return (callbacks.get(type) || []).map(fn => fn(data)); },
    listeners(type) { return (callbacks.get(type) || []).length; },
  });
}
let paints = 0;
const canvas = {getContext: () => ({save(){}, restore(){}, drawImage(){ paints++; }})};
const powder = {getContext: () => ({createImageData: () => ({data: new Uint8Array(4)}), putImageData(){}})};
const motionAttrs = {'aria-pressed':'false'};
const motion = events({setAttribute(name,value){ motionAttrs[name] = value; }}), dial = events(), shake = events();
let offRoute = false;
const root = events({dataset:{etchConfig: CONFIG}, isConnected:true,
  closest: () => offRoute ? {} : null,
  querySelector: selector => ({
    '.es-canvas': canvas, '.es-motion': motion, '.es-shake': shake,
  })[selector] || dial,
});
const window = events(), document = events({hidden:false,
  getElementById: () => root, createElement: () => powder,
});
let requests = 0, settle;
vm.runInNewContext(SCRIPT, {window, document, DeviceMotionEvent:{requestPermission(){
  requests++;
  return new Promise(resolve => { settle = resolve; });
}}});
const sample = x => window.emit('devicemotion', {accelerationIncludingGravity:{x,y:0,z:0}});
(async () => {
  const [denied] = motion.emit('click');
  const [pendingClick] = motion.emit('click');
  assert.equal(requests, 1);
  settle('denied');
  await Promise.all([denied, pendingClick]);
  assert.equal(window.listeners('devicemotion'), 0);
  assert.equal(motionAttrs['aria-pressed'], 'false');
  const [granted] = motion.emit('click');
  settle('granted');
  await granted;
  const [repeat] = motion.emit('click');
  assert.equal(requests, 2);
  await repeat;
  assert.equal(window.listeners('devicemotion'), 1);
  assert.equal(motionAttrs['aria-pressed'], 'true');
  assert.equal(motionAttrs['aria-disabled'], 'true');
  const baseline = paints;
  sample(0); sample(30);
  assert.equal(paints, baseline + 1);
  offRoute = true;
  window.emit('hashchange');
  sample(0); sample(30);
  assert.equal(paints, baseline + 1);
  offRoute = false;
  window.emit('hashchange');
  sample(0);
  assert.equal(paints, baseline + 1);
  sample(30);
  assert.equal(paints, baseline + 2);
  document.hidden = true;
  document.emit('visibilitychange');
  sample(0);
  document.hidden = false;
  document.emit('visibilitychange');
  sample(0);
  assert.equal(paints, baseline + 2);
  shake.emit('click');
  assert.equal(paints, baseline + 3);
})().catch(error => { console.error(error); process.exitCode = 1; });
""".replace("CONFIG", json.dumps(config)).replace("SCRIPT", json.dumps(script)))

    def test_style_braces_balance_so_button_rule_survives(self):
        import re
        for design in (False, True):
            css = re.search(r"<style>(.*?)</style>", etch_sketch_html(design=design), re.S).group(1)
            self.assertEqual(css.count("{"), css.count("}"))
            self.assertIn(".es-btn{", css)

