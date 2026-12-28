"""Generic object-part color controls and grid slot helpers."""
from __future__ import annotations

import unittest

from pswlib.object_part_colors import (
    apply_grid_slot_color,
    normalize_object_parts,
    object_part_color_controls_html,
    object_part_colors_bind_call,
    object_part_colors_client_js,
    pixel_grid_parts,
    pixel_grid_with_part_colors,
    reset_all_grid_slots,
    reset_grid_slot,
    snapshot_grid_slot_colors,
)
from pswlib.sensory_face import (
    SENSORY_FACE_PART_SCOPE,
    render_sensory_face_page,
)
import json
import random
import shutil
import subprocess
from unittest import mock

import pysaiyanweboo as ui
from pswlib import sources as sourceslib  # #710: split out of pysaiyanweboo.py
from pswlib import studio   # 🖌️ #717: the studio lives in pswlib/studio.py
from pswlib import pixel_grid   # 🟦 #711 Phase 3: the pixel grid lives in pswlib/pixel_grid.py
from pswlib import round_face   # 🙂 #711 Phase 3: the round face lives in pswlib/round_face.py
from pswlib import chrome as chromelib  # 🧰 #710: the page chrome lives in pswlib/chrome.py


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
        face_html = object_part_color_controls_html(scope=face_scope, parts=round_face.round_face_parts(), object_label="感覚丸顔")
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
            scope=face_scope, parts=round_face.round_face_parts(),
        ))

    def test_sensory_face_wires_generic_controls(self):
        options = dict(
            compare_waveforms=mock.Mock(return_value={"l2_distance": 0.0, "cosine_similarity": 1.0, "peak_shift": 0}),
            series_figure=mock.Mock(return_value={"data": [], "layout": {}}),
            renderer="./plotly.js",
            module_base=".",
        )
        html = render_sensory_face_page(**options)
        scope = SENSORY_FACE_PART_SCOPE
        for suffix in ("part", "part-color", "reset-part", "reset-parts"):
            self.assertIn(f'id="{scope}-{suffix}"', html)
        self.assertNotIn('id="face-part-color"', html)
        self.assertIn("function bindObjectPartColors", html)
        self.assertIn('fill="#fde68a"', html)
        for part in round_face.round_face_parts():
            self.assertIn(f'value="{part["id"]}"', html)
        self.assertIn('aria-label="感覚丸顔の部位の色"', html)

    def test_grid_slot_helpers_preserve_pixel_indices(self):
        colors = [f"#{'%02x' % i}{'%02x' % i}{'%02x' % i}ff" for i in range(7)]
        baseline = snapshot_grid_slot_colors(colors)
        changed = apply_grid_slot_color(colors, 3, "#ff00aa")
        self.assertEqual(changed[3], "#ff00aaff")
        self.assertEqual(changed[0], colors[0])
        self.assertEqual([p["id"] for p in pixel_grid_parts({"colors": colors})], [str(i) for i in range(1, 7)] if colors[0].endswith("00") else [str(i) for i in range(7)])
        partial = reset_grid_slot(changed, baseline, 3)
        self.assertEqual(partial[3], baseline[3])
        self.assertEqual(reset_all_grid_slots(baseline), baseline)


    def test_a_part_without_targets_is_painted_by_its_consumer(self):
        (part,) = normalize_object_parts(({"id": "3", "label": "翼", "default": "#24806F"},))
        self.assertEqual((part["targets"], part["paint"], part["default"]), ((), None, "#24806f"))
        with self.assertRaises(TypeError):
            normalize_object_parts(({"id": "a", "label": "A", "paint": "fill", "default": "#000000"},))
        with self.assertRaises(ValueError):
            normalize_object_parts(({"id": "a", "label": "A", "targets": ("x",), "default": "#000000"},))


class PixelGridPartsTests(unittest.TestCase):
    GRID = {"schema": "ironmate-pixel-grid/1", "width": 3, "height": 1,
            "colors": ["#00000000", "#21313aff", "#24806f80"], "parts": [None, "輪郭", ""], "pixels": [[0, 1, 2]]}

    def test_parts_are_the_grids_own_names_and_slots_that_show(self):
        parts = pixel_grid_parts(self.GRID)
        self.assertEqual([(p["id"], p["label"], p["default"]) for p in parts], [("1", "輪郭", "#21313a"), ("2", "色 2", "#24806f")])
        self.assertEqual(pixel_grid.pixel_grid_validate(self.GRID)["parts"], [None, "輪郭", ""])
        for bad in ([None, "輪郭"], "輪郭", [None, 1, ""]):
            with self.assertRaises(ValueError):
                pixel_grid_parts({**self.GRID, "parts": bad})
            with self.assertRaises(studio.StudioError):
                pixel_grid.pixel_grid_validate({**self.GRID, "parts": bad})
        self.assertNotIn("parts", pixel_grid.pixel_grid_header(self.GRID))      # names are free text: never in the PNG's header

    def test_changed_parts_recolor_the_palette_and_never_a_pixel(self):
        self.assertEqual(pixel_grid_with_part_colors(self.GRID, {}), self.GRID)
        for seed in range(5):
            rng = random.Random(seed)
            changed = {key: "#%06x" % rng.randrange(1 << 24) for key in rng.sample(["1", "2"], rng.randint(1, 2))}
            out = pixel_grid_with_part_colors(self.GRID, changed)
            self.assertEqual(out["pixels"], self.GRID["pixels"])
            self.assertEqual(out["resampling"], "edited")
            for key, color in changed.items():
                self.assertEqual(out["colors"][int(key)], color + self.GRID["colors"][int(key)][7:])   # alpha kept
            self.assertEqual(pixel_grid.pixel_grid_validate(out)["parts"], self.GRID["parts"])
        with self.assertRaises(ValueError):
            pixel_grid_with_part_colors(self.GRID, {"0": "#ffffff"})      # the transparent slot is not a part


class GazeFacePartsTests(unittest.TestCase):
    def test_the_chrome_offers_the_faces_parts_in_settings(self):
        html = chromelib.add_site_chrome("<!doctype html><html lang=ja><head><title>t</title></head><body><main><h1>t</h1></main></body></html>",
                                                                             [{"label": "🏠 ホーム", "href": "./"}])
        self.assertEqual(html.count("<div class=\"ui-world-lang\" data-chrome-face"), 1)
        for part in round_face.round_face_parts():
            self.assertIn(f'value="{part["id"]}"', html)
        self.assertRegex(html, r'id="[\w-]+-face-part-color"')
        css = round_face.GAZE_AVATAR_CSS
        for part in round_face.round_face_parts():                                     # one drawing: 🫧 paints the same parts as the sensory face
            self.assertIn(f"{part['paint']}:var(--ui-gaze-{part['id']},{part['default']})", css)
        avatar = round_face.gaze_avatar_html()
        self.assertIn(round_face.round_face_shapes(_gaze=True), avatar)
        self.assertIn('data-chrome-face-style', html)
        self.assertIn('class="ui-gaze-solid"', avatar)
        self.assertEqual(avatar.count('class="ui-face-eyes"'), 1)
        self.assertNotIn(' id="', avatar)                                        # many 🫧 on a page: classes, no ids
        self.assertNotIn("ui-gaze-face", css + round_face.GAZE_AVATAR_JS)              # the CSS-drawn face is gone
        self.assertIn("function bindObjectPartColors", sourceslib._JS["chrome.js"])
        row = html[html.index('<div class="ui-world-lang" data-chrome-face'):]
        row = row[:row.index("</div></div>")]
        self.assertIn('aria-label="既定に戻す" title="既定に戻す">🧽</button>', row)        # compact: icons, the words are names
        self.assertIn('aria-label="すべて既定に" title="すべて既定に">🧽🧽</button>', row)
        self.assertNotIn(">部位<", row)


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class BinderInNodeTests(unittest.TestCase):
    """The binder on a stand-in page: only changed parts are kept, painted and handed back; 🧽 puts one or every part back."""

    def run_node(self, body: str) -> object:
        fake = r"""
const els={};const el=id=>els[id]||(els[id]={id,value:'',on:{},addEventListener(t,f){this.on[t]=f},setAttribute(a,v){this[a]=v},getAttribute(a){return this[a]}});
const root={querySelector:s=>el(s.match(/id="(.+)"/)[1])};globalThis.document={getElementById:el};
"""
        out = subprocess.run(["node", "-e", fake + object_part_colors_client_js() + body], capture_output=True, text=True, check=True)
        return json.loads(out.stdout)

    def test_part_names_ignore_prototype_properties(self):
        ids = ("partA", "constructor", "toString", "hasOwnProperty", "valueOf",
               "isPrototypeOf", "propertyIsEnumerable", "toLocaleString")
        parts = normalize_object_parts(tuple(
            {"id": name, "label": name, "default": "#21313a"} for name in ids
        ))
        got = self.run_node("const ids=" + json.dumps([p["id"] for p in parts]) + r"""
const assert = require('node:assert/strict');
let count = 0;
for (const id of ids) {
  for (const saved of [{}, Object.create({[id]:'#ffffff'})]) {
    const painted=[], told=[];
    el('d-part').value=id;
    const api=bindObjectPartColors('d',[{id,default:'#21313a'}],{
      root,saved,paint:(p,h)=>painted.push(h),onChange:c=>told.push(c)
    });
    assert.equal(el('d-part-color').value,'#21313a',id);
    assert.equal(painted.at(-1),null,id);
    assert.deepEqual(api.changed(),{},id);
    api.load({[id]:'#ABCDEF'});
    assert.deepEqual(api.changed(),{[id]:'#abcdef'},id);
    assert.equal(el('d-part-color').value,'#abcdef',id);
    assert.equal(painted.at(-1),'#abcdef',id);
    el('d-reset-part').on.click();
    assert.equal(el('d-part-color').value,'#21313a',id);
    assert.equal(painted.at(-1),null,id);
    assert.deepEqual(api.changed(),{},id);
    api.set(id,'#123456');
    el('d-reset-parts').on.click();
    assert.deepEqual(api.changed(),{},id);
    assert.equal(painted.at(-1),null,id);
    assert.deepEqual(told.at(-1),{},id);
    count++;
  }
}
console.log(JSON.stringify(count));
""")
        self.assertEqual(got, len(ids) * 2)

    def test_only_changed_parts_are_kept(self):
        parts = object_part_colors_parts_json_for_test()
        got = self.run_node(f"""
const parts={parts},painted=[],told=[];
el('d-part').value='1';
const api=bindObjectPartColors('d',parts,{{root,saved:{{'2':'#ABCDEF','9':'#000000'}},paint:(p,h)=>painted.push([p.id,h]),onChange:c=>told.push(c)}});
const start=api.changed(),first=el('d-part-color').value;
el('d-part-color').value='#ff0000';el('d-part-color').on.input();
el('d-part-color').value='#21313a';el('d-part-color').on.input();   // the default again: not kept
el('d-part-color').value='#00ff00';el('d-part-color').on.input();
el('d-reset-part').on.click();
el('d-part').value='2';el('d-part').on.change();const second=el('d-part-color').value;
el('d-reset-parts').on.click();
const end=api.changed();api.load({{'1':'#123456'}});
console.log(JSON.stringify({{start,first,second,told,painted:painted.slice(0,2),end,loaded:api.changed(),shown:el('d-part-color').value}}));
""")
        self.assertEqual(got["start"], {"2": "#abcdef"})                 # a saved color of no part is dropped
        self.assertEqual(got["first"], "#21313a")
        self.assertEqual(got["second"], "#abcdef")
        self.assertEqual(got["painted"], [["1", None], ["2", "#abcdef"]])
        self.assertEqual(got["told"], [{"1": "#ff0000", "2": "#abcdef"}, {"2": "#abcdef"}, {"1": "#00ff00", "2": "#abcdef"},
                                       {"2": "#abcdef"}, {}])
        self.assertEqual(got["end"], {})
        self.assertEqual((got["loaded"], got["shown"], len(got["told"])), ({"1": "#123456"}, "#24806f", 5))   # load: 2 shown as its default, no onChange


def object_part_colors_parts_json_for_test() -> str:
    from pswlib.object_part_colors import object_part_colors_parts_json
    return object_part_colors_parts_json(pixel_grid_parts({"colors": ["#00000000", "#21313aff", "#24806fff"]}))


if __name__ == "__main__":
    unittest.main()