"""Shared element appearance for tracks, layers, and studio consumers."""
from __future__ import annotations

import json
import random
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import pysaiyanweboo as ui
from pswlib import object_part_colors as objectpartslib  # #710: split out of pysaiyanweboo.py
from pswlib import sources as sourceslib  # #710: split out of pysaiyanweboo.py
from pswlib import shared as sharedlib  # #710: split out of pysaiyanweboo.py
from pswlib import theme as themelib  # 🎨 #710: themes and presets live in pswlib/theme.py
from pswlib import workbench as wb
from pswlib.element_appearance import (
    DEFAULT_APPEARANCE,
    TRACK_COLORS,
    default_appearance,
    explicit_appearance,
    resolve_appearance,
    apply_appearance,
    apply_appearance_to_studio_layer,
    appearance_from_studio_layer,
    element_appearance_client_js,
    element_appearance_controls_html,
    normalize_element,
    normalize_elements,
    reset_element_appearance,
    studio_layer_appearance_hooks_js,
    studio_inspector_html,
)


class ElementAppearanceTests(unittest.TestCase):
    def test_appearance_record_merges_defaults(self):
        el = normalize_element({"id": "t1", "appearance": {"color": "#aabbcc"}})
        self.assertEqual(el["appearance"]["font"], DEFAULT_APPEARANCE["font"])
        self.assertEqual(el["appearance"]["color"], "#aabbcc")

    def test_track_fixture_shares_layer_contract(self):
        tracks = normalize_elements((
            {"id": "melody", "label": "Melody", "appearance": {"color": "#ff00aa", "size": 24}},
            {"id": "bass", "label": "Bass", "appearance": {"color": "#112233"}},
        ))
        html = element_appearance_controls_html(scope="mix-track", object_label="トラック", elements=tracks)
        self.assertIn('id="mix-track-element"', html)
        self.assertIn('bindObjectElementAppearance', element_appearance_client_js())
        baseline = tracks[0]
        changed = apply_appearance(tracks[0], {"size": 32})
        self.assertEqual(changed["appearance"]["size"], 32)
        restored = reset_element_appearance(changed, baseline)
        self.assertEqual(restored["appearance"], baseline["appearance"])

    def test_compact_inspector_uses_native_picker_and_disclosure(self):
        controls = element_appearance_controls_html(
            scope="tbl", object_label="表", elements=[{"id": "main", "label": "<表>"}],
            font_options=[("Meiryo", "ゴシック"), ("Yu Mincho", "明朝")], reset_all=False,
        )
        html = studio_inspector_html(
            scope="tbl", label="設定 <中間>", appearance_html=controls,
            intermediate_html='<pre hidden id="matrix-data"></pre>',
        )
        self.assertTrue(html.startswith('<details data-studio-inspector="tbl"><summary>⋯ 設定 &lt;中間&gt;</summary>'))
        self.assertIn('type="color"', html)
        self.assertIn('<option value="main">&lt;表&gt;</option>', html)
        self.assertIn('<option value="Yu Mincho">明朝</option>', html)
        self.assertIn('id="tbl-reset-appearance"', html)
        self.assertNotIn('id="tbl-reset-appearances"', html)
        self.assertIn('<pre hidden id="matrix-data"></pre>', html)
        with self.assertRaises(ValueError):
            studio_inspector_html(scope="tbl")

    def test_studio_layer_bridge(self):
        layer = {"kind": "text", "fill": "#336699", "font": "sans", "fontSize": 40}
        app = appearance_from_studio_layer(layer)
        self.assertEqual(app["color"], "#336699")
        self.assertEqual(app["font"], "Meiryo")
        self.assertEqual(app["size"], 40)
        mutable = dict(layer)
        apply_appearance_to_studio_layer(mutable, {"color": "#aabbcc", "font": "mono", "size": 18})
        self.assertEqual(mutable["fill"], "#AABBCC")
        self.assertEqual(mutable["font"], "mono")
        self.assertEqual(mutable["fontSize"], 18)

    def test_workbench_hooks_reference_shared_binder(self):
        hooks = studio_layer_appearance_hooks_js(scope="slides-layer")
        self.assertIn("bindObjectElementAppearance", hooks)
        self.assertIn("readStudioLayerAppearance", hooks)
        slides = element_appearance_controls_html(
            scope="slides-layer", linked_selection=True, object_label="レイヤー",
        )
        self.assertIn('data-object-appearance-scope="slides-layer"', slides)
        self.assertNotIn("slides-layer-element", slides)

    def test_imports_in_a_room_without_pysaiyanweboo(self):
        """🐍 A Pyodide room ships pswlib/element_appearance.py beside vendor/ironlib/html_structure.py only (the Portfolio's 🎵 and 📝 bundles),
        so importing it must not need the 2 MB pysaiyanweboo.py; its id and colour checks stay pysaiyanweboo's own."""
        import pswlib.element_appearance as appearance
        root = Path(appearance.__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as room:
            (Path(room) / "pswlib").mkdir()
            for name in ("__init__.py", "element_appearance.py"):
                shutil.copy(root / "pswlib" / name, Path(room) / "pswlib" / name)
            (Path(room) / "ironlib").mkdir()                      # 🏷 Ironmate's module, under its own name beside pswlib
            shutil.copy(root / "vendor/ironlib/html_structure.py", Path(room) / "ironlib/html_structure.py")
            script = ("import sys; from pathlib import Path\n"
                      "sys.path.insert(0, str(Path.cwd()))\n"
                      "sys.modules['pysaiyanweboo'] = None\n"
                      "import pswlib.element_appearance as appearance\n"
                      "import ironlib.html_structure as html\n"
                      "for module in (appearance, html):\n"
                      "    assert Path(module.__file__).resolve() == Path.cwd() / (module.__name__.replace('.', '/') + '.py')\n"
                      "print(appearance.normalize_element({'id': 'track-1', 'appearance': {'color': '#AA0000'}})['id'])")
            done = subprocess.run([sys.executable, "-I", "-c", script], cwd=room, capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.strip(), "track-1")
        self.assertEqual(appearance._HEX6.pattern, sharedlib._PART_HEX6.pattern)
        for scope in ("track-1", "a", "x" * 64, "1track", "track\n", "", "x" * 65, None):
            for check in (appearance._validate_scope, objectpartslib._validate_part_scope):
                try:
                    check(scope, "element.id")
                except ValueError as error:
                    outcome = str(error)
                else:
                    outcome = "ok"
                if check is appearance._validate_scope:
                    mine = outcome
            self.assertEqual(mine, outcome, scope)


if __name__ == "__main__":
    unittest.main()

class InheritedAppearanceTests(unittest.TestCase):
    """🌐 An element's own fields over its parent's over the defaults; an original keeps only what was set (Python and JS agree)."""

    def test_unset_fields_inherit_the_parent_then_the_defaults(self):
        self.assertEqual(resolve_appearance(None, None, default_appearance(1)), {"color": TRACK_COLORS[1], "font": "Meiryo", "size": 14})
        self.assertEqual(resolve_appearance({"size": 20}, {"font": "Yu Gothic", "color": "#000000"}, default_appearance(1)),
                         {"color": "#000000", "font": "Yu Gothic", "size": 20})
        self.assertEqual(resolve_appearance({"color": "#AABBCC"}, {"color": "#000000"})["color"], "#aabbcc")
        self.assertEqual(default_appearance(len(TRACK_COLORS) + 2, size=36), {"color": TRACK_COLORS[2], "font": "Meiryo", "size": 36})

    def test_an_original_keeps_only_what_it_sets_and_refuses_bad_fields(self):
        self.assertEqual(explicit_appearance(None), {})
        self.assertEqual(explicit_appearance({}), {})
        self.assertEqual(explicit_appearance({"font": " メイリオ "}), {"font": "メイリオ"})
        for bad in ({"color": "#bad"}, {"size": 7}, {"size": 97}, {"size": 14.5}, {"size": True}, {"font": ""}, {"font": "a;b"},
                    {"weight": 600}, {"bold": 1}, {"italic": "true"}, ["#000000"]):
            with self.assertRaises(ValueError, msg=bad):
                explicit_appearance(bad)

    def test_bold_and_italic_are_switches_kept_only_when_set(self):
        """𝐁 𝐼 have no default: unset stays out of the original and the record; false undoes a parent's true."""
        self.assertEqual(explicit_appearance({"bold": True, "italic": False}), {"bold": True, "italic": False})
        self.assertNotIn("bold", resolve_appearance(None, None, default_appearance(0)))
        self.assertEqual(resolve_appearance({"bold": False}, {"bold": True, "italic": True}, default_appearance(0)),
                         {**default_appearance(0), "bold": False, "italic": True})
        self.assertEqual(normalize_element({"id": "t", "appearance": {"italic": True}})["appearance"],
                         {**DEFAULT_APPEARANCE, "italic": True})
        self.assertTrue(apply_appearance({"id": "t"}, {"bold": True})["appearance"]["bold"])
        with self.assertRaises(ValueError):
            normalize_element({"id": "t", "appearance": {"bold": "yes"}})

    def test_the_module_resolves_like_python(self):
        """element-appearance.js gives the same records as the Python twin for random own / parent mixes."""
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed")
        rng = random.Random(8)
        cases = []
        for _ in range(24):
            pick = lambda: {k: v for k, v in (("color", "#%06x" % rng.randrange(1 << 24)), ("font", rng.choice(("Meiryo", "Yu Gothic"))),
                                              ("size", rng.randrange(8, 97)), ("bold", rng.random() < .5),
                                              ("italic", rng.random() < .5)) if rng.random() < .5}
            cases.append([pick(), pick(), rng.randrange(40)])
        expected = [[resolve_appearance(own, parent, default_appearance(i)), explicit_appearance(own) or None] for own, parent, i in cases]
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "element-appearance.mjs").write_text(sourceslib.js_source("element-appearance.js"), encoding="utf-8")
            script = (f"import * as A from {json.dumps(str(Path(tmp, 'element-appearance.mjs')))};"
                      f"const colors = {json.dumps(list(TRACK_COLORS))};"
                      f"console.log(JSON.stringify({json.dumps(cases)}.map(([own, parent, i]) =>"
                      " [A.resolveAppearance(own, parent, A.defaultAppearance(i, colors)), A.keptAppearance(own) ?? null])));"
                      "console.log(A.appearanceFontCss({size: 36, font: 'Yu Gothic'}));"
                      "console.log(A.appearanceFontCss({size: 36, font: 'Yu Gothic', bold: true, italic: true}));"
                      "console.log(A.appearanceFontCss({size: 36, font: 'Yu Gothic', bold: false}, {weight: '700'}));")
            out = subprocess.run([node, "--input-type=module", "-e", script], capture_output=True, text=True, check=True).stdout.splitlines()
        self.assertEqual(json.loads(out[0]), expected)
        self.assertEqual(out[1], f"600 36px Yu Gothic,{sharedlib.UI_FONT}")       # 🔤 the shared UI font follows the chosen one
        self.assertEqual(out[2], f"italic 700 36px Yu Gothic,{sharedlib.UI_FONT}")   # 𝐁 𝐼 set
        self.assertEqual(out[3], f"400 36px Yu Gothic,{sharedlib.UI_FONT}")          # 𝐁 false over the caller's usual weight

    def test_studio_appearance_row_reads_in_any_font_on_8px_steps(self):
        """🎨 #748: the shared track-appearance row draws B / I as plain <b> / <i> (mathematical letters such as U+1D401 showed
        as tofu), its 🌐 track choice is a .ui-input like the other fields, and a .ui-studio-row keeps 48px controls with a
        48px colour swatch that never stretches into a bar (#746's 556px #paint-color)."""
        import re
        source = sourceslib.js_source("element-appearance.js")
        row = source[source.index("export function bindStudioTrackAppearance"):]
        self.assertFalse(re.search("[\U0001D400-\U0001D7FF]", row))
        self.assertIn('mark("b", "B"), switches.bold', row)
        self.assertIn('mark("i", "I"), switches.italic', row)
        self.assertIn('slot.className = "ui-input"', row)
        studio = sourceslib._CSS["studio.css"]
        self.assertIn(".ui-studio-row .ui-input:not([type=color]){flex:1 1 192px", studio)
        self.assertIn(".ui-studio-row input[type=color]{flex:none;inline-size:48px;block-size:48px", studio)
        self.assertIn(".ui-studio-row :is(.ui-button,.ui-input,select){min-height:48px", studio)
        self.assertTrue(all(int(px) % 8 == 0 for px in re.findall(r"(\d+)px", studio)), "pixel sizes are multiples of 8")
        self.assertIn("padding:8px;border-radius:var(--ui-radius)}textarea.ui-input,.ui-elements textarea{field-sizing:content;inline-size:100%;min-inline-size:0;box-sizing:border-box;min-block-size:calc(2lh + 18px);max-block-size:32rem;overflow-y:auto;resize:vertical}.ui-button,.ui-elements button{cursor:pointer}", sourceslib._CSS["components.css"])

    def test_track_appearance_row_shows_only_the_fields_a_track_overrides(self):
        """🎨 A track row leaves inherited font and size blank, with the inherited value as the placeholder, and leaves inherited bold
        and italic indeterminate. 🌐 still shows the defaults. Typing a font keeps only that override; clearing it inherits again.
        Setting a track's colour, bold, or italic clears the inherited mark on that control."""
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed")
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "element-appearance.mjs").write_text(sourceslib.js_source("element-appearance.js"), encoding="utf-8")
            script = f"""
import * as A from {json.dumps(str(Path(tmp, "element-appearance.mjs")))};
const nodes = [];
function el(tag) {{
  const node = {{
    tag, children: [], attrs: {{}}, dataset: {{}}, className: "", value: "", checked: false, indeterminate: false,
    placeholder: "", title: "", spellcheck: false, type: "", min: "", max: "", step: "", textContent: "",
    append(...kids) {{ this.children.push(...kids); }},
    setAttribute(key, value) {{ this.attrs[key] = String(value); }},
    replaceChildren(...kids) {{ this.children = kids; this.value = ""; }},
  }};
  nodes.push(node);
  return node;
}}
globalThis.document = {{ createElement: el }};
globalThis.Option = class {{ constructor(text, value) {{ this.text = text; this.value = value; }} }};
const host = el("div");
const own = new Map([["melody", {{}}]]);
let parent = {{ font: "serif", size: 16 }};
const words = {{
  studio_track_choose: "トラック", studio_appearance_all: "全体", studio_appearance_color: "色",
  studio_appearance_font: "フォント", studio_appearance_size: "サイズ", studio_appearance_bold: "太字",
  studio_appearance_italic: "斜体", studio_appearance_reset: "戻す", studio_appearance_inherit: "引き継ぐ",
}};
A.bindStudioTrackAppearance({{
  words, host,
  listTracks: () => [{{ id: "melody", label: "メロディ" }}],
  readOwn: id => own.get(id), writeOwn: (id, record) => own.set(id, record),
  readParent: () => parent, writeParent: record => {{ parent = record; }},
  baseOf: () => ({{ color: "#2563eb", font: "Meiryo", size: 14 }}),
  onChange: () => {{}},
}});
const row = host.children[0];
const control = label => row.children.flatMap(item => item.children).find(item => item?.attrs?.["aria-label"] === label);
const slot = row.children[0].children.find(item => item.tag === "select");
const snapshot = () => ({{
  font: control("フォント").value, fontPlaceholder: control("フォント").placeholder,
  size: control("サイズ").value, sizePlaceholder: control("サイズ").placeholder,
  bold: control("太字").checked, boldMixed: control("太字").indeterminate, boldTitle: control("太字").title,
  italic: control("斜体").checked, italicMixed: control("斜体").indeterminate, italicTitle: control("斜体").title,
  colorInherited: control("色").dataset.inherited === "", colorTitle: control("色").title,
  own: own.get("melody"),
}});
const global = snapshot();
slot.value = "melody";
slot.onchange();
const inherited = snapshot();
control("フォント").value = "sans-serif";
control("フォント").oninput();
control("フォント").onchange();
const overridden = snapshot();
control("フォント").value = "";
control("フォント").oninput();
control("フォント").onchange();
const cleared = snapshot();
control("サイズ").value = "1";
control("サイズ").oninput();
const partialSize = {{ value: control("サイズ").value, own: own.get("melody") }};
control("サイズ").value = "16";
control("サイズ").oninput();
control("サイズ").onchange();
control("フォント").value = "Noto ";
control("フォント").oninput();
const spaced = control("フォント").value;
control("フォント").value = "Noto Sans";
control("フォント").oninput();
control("フォント").onchange();
const typed = snapshot();
control("色").value = "#ff00aa";
control("色").oninput();
const colorSet = snapshot();
control("太字").checked = true;
control("太字").onchange();
const boldSet = snapshot();
control("斜体").checked = true;
control("斜体").onchange();
console.log(JSON.stringify({{ global, inherited, overridden, cleared, partialSize, spaced, typed, colorSet, boldSet, italicSet: snapshot() }}));
"""
            out = subprocess.run([node, "--input-type=module", "-e", script], capture_output=True, text=True, check=True).stdout
        seen = json.loads(out)
        self.assertEqual(seen["global"]["font"], "serif")
        self.assertEqual(seen["global"]["size"], "16")
        self.assertFalse(seen["global"]["boldMixed"])
        self.assertEqual(seen["inherited"], {
            "font": "", "fontPlaceholder": "serif", "size": "", "sizePlaceholder": "16",
            "bold": False, "boldMixed": True, "boldTitle": "引き継ぐ",
            "italic": False, "italicMixed": True, "italicTitle": "引き継ぐ",
            "colorInherited": True, "colorTitle": "引き継ぐ", "own": {},
        })
        self.assertEqual(seen["overridden"]["font"], "sans-serif")
        self.assertEqual(seen["overridden"]["fontPlaceholder"], "")
        self.assertEqual(seen["overridden"]["own"], {"font": "sans-serif"})
        self.assertEqual(seen["cleared"]["font"], "")
        self.assertEqual(seen["cleared"]["fontPlaceholder"], "serif")
        self.assertEqual(seen["cleared"]["own"], {})
        self.assertEqual(seen["partialSize"], {"value": "1", "own": {}})
        self.assertEqual(seen["spaced"], "Noto ")
        self.assertEqual(seen["typed"]["size"], "16")
        self.assertEqual(seen["typed"]["font"], "Noto Sans")
        self.assertEqual(seen["typed"]["own"], {"font": "Noto Sans", "size": 16})
        self.assertFalse(seen["colorSet"]["colorInherited"])
        self.assertEqual(seen["colorSet"]["colorTitle"], "")
        self.assertEqual(seen["colorSet"]["own"], {"font": "Noto Sans", "size": 16, "color": "#ff00aa"})
        self.assertTrue(seen["boldSet"]["bold"])
        self.assertFalse(seen["boldSet"]["boldMixed"])
        self.assertEqual(seen["boldSet"]["boldTitle"], "")
        self.assertTrue(seen["boldSet"]["italicMixed"])
        self.assertEqual(seen["boldSet"]["own"], {"font": "Noto Sans", "size": 16, "color": "#ff00aa", "bold": True})
        self.assertTrue(seen["italicSet"]["italic"])
        self.assertFalse(seen["italicSet"]["italicMixed"])
        self.assertEqual(seen["italicSet"]["italicTitle"], "")
        self.assertFalse(seen["italicSet"]["boldMixed"])
        self.assertEqual(seen["italicSet"]["own"], {"font": "Noto Sans", "size": 16, "color": "#ff00aa", "bold": True, "italic": True})

    def test_object_appearance_row_and_dot_art_controls_are_48px(self):
        """📏 #763: the object appearance row (📝 #rich-markdown-appearance-color was 44px) and 👾 the dot-art panel's controls
        (#ink-color 50×27, buttons stretched to 69.2px) stand 48px tall, on 8px steps."""
        import re
        from pswlib.element_appearance import element_appearance_controls_css
        row = element_appearance_controls_css(host_selector="#host")
        self.assertIn('input[type="color"] { box-sizing: border-box; width: 48px; height: 48px;', row)
        self.assertIn("min-height: 48px;", row)
        self.assertTrue(all(int(px) % 8 == 0 for px in re.findall(r"(?:gap|height|width|margin): (\d+)px", row)), "box sizes are multiples of 8")
        sheet = wb.workbench_css()
        self.assertIn("#pixel-editor :is(button,select,input[type=number]){box-sizing:border-box;block-size:48px}", sheet)
        self.assertIn("#pixel-editor input[type=color]{box-sizing:border-box;inline-size:48px;block-size:48px", sheet)

    def test_painted_timeline_clips_keep_aa_text_in_every_theme(self):
        """🔤 A clip painted its track colour (#2563eb by default) gets black or white text that reaches WCAG AA 4.5:1 on that
        colour, whatever the theme: --ui-fg alone fell to 4.38:1 on the dark default and 3.06:1 on the light one."""
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed")
        rng = random.Random(4)
        colors = [*TRACK_COLORS, "#ffffff", "#000000", "#777777", *("#%06x" % rng.randrange(1 << 24) for _ in range(48))]
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "element-appearance.mjs").write_text(sourceslib.js_source("element-appearance.js"), encoding="utf-8")
            script = (f"import * as A from {json.dumps(str(Path(tmp, 'element-appearance.mjs')))};"
                      "globalThis.CSS = {escape: s => s};"
                      "const clips = [{style: {}}, {style: {}}];"
                      "const host = {querySelector: q => q.includes('\"melody\"') ? {querySelectorAll: () => clips} : null};"
                      "A.paintTimelineAppearances(host, [{id: 'melody', appearance: {color: '#2563eb'}}, {id: 'gone', appearance: {color: '#ffffff'}}]);"
                      "console.log(JSON.stringify(clips.map(c => c.style)));"
                      f"console.log(JSON.stringify({json.dumps(colors)}.map(A.readableTextColor)));")
            out = subprocess.run([node, "--input-type=module", "-e", script], capture_output=True, text=True, check=True).stdout.splitlines()
        self.assertEqual(json.loads(out[0]), [{"background": "#2563eb", "color": "#ffffff"}] * 2)
        texts = json.loads(out[1])
        for background, text in zip(colors, texts):
            self.assertIn(text, ("#ffffff", "#000000"))
            self.assertGreaterEqual(sharedlib.contrast_ratio(text, background), 4.5, background)
        # 🌗 why not --ui-fg: some theme's own text misses AA on the default clip colour
        self.assertTrue(any(sharedlib.contrast_ratio(t["--ui-fg"], "#2563eb") < 4.5 for t in themelib.theme_palettes().values()))
