"""✂️ 🌫️ Image layers: crop and blur (pswlib.studio and its twin image-effects.js; the workbench's slides hand the layer to Ironmate's core as it is).

crop: the part of the original the box shows, fractions 0..1; blur: a Gaussian blur's standard deviation in scene pixels, 0..64.
The order is crop → mosaic → blur. Neither rewrites ``src``."""
from __future__ import annotations

import base64
import json
import random
import re
import unittest

from support import node26, node_js

import pswlib.studio as studio
import pswlib.workbench as wb
import pysaiyanweboo
from pswlib import sources as sourceslib  # #710: split out of pysaiyanweboo.py


def png(width: int, height: int, pixel=lambda x, y: (x * 16 % 256, y * 16 % 256, 128, 255)) -> str:
    rgba = bytes(v for y in range(height) for x in range(width) for v in pixel(x, y))
    return "data:image/png;base64," + base64.b64encode(studio.studio_png_encode(width, height, rgba)).decode("ascii")


def image(**fields) -> dict:
    return {**studio.studio_image_layer(png(8, 4), 8, 4, "photo"), **fields}


def scene(*layers) -> dict:
    return {**studio.studio_blank(), "layers": list(layers)}


def cases(seed: int = 20261226, count: int = 40) -> list[dict]:
    """Seeded layers: crops on and off the pixel grid, turned boxes, blurs, mosaics, one colour."""
    rng = random.Random(seed)
    out = []
    for i in range(count):
        x, y = rng.choice((0, 0.125, 0.07, rng.random() * 0.8)), rng.choice((0, 0.25, rng.random() * 0.8))
        layer = image(id=f"層 {i}", x=rng.randint(-64, 640), y=rng.randint(-64, 320), w=rng.choice((64, 200, 333.5)), h=rng.choice((48, 120.25)),
                      rotation=rng.choice((0, 0, 15, -90, 37.5)), sampling=rng.choice(("pixelated", "smooth")),
                      crop={"x": x, "y": y, "w": rng.choice((1 - x, (1 - x) / 2, 0.01)), "h": rng.choice((1 - y, (1 - y) * rng.random() or 0.5))})
        if i % 3:
            layer["blur"] = rng.choice((0, 8, 16, 2.5, 64))
        if i % 4 == 0:
            layer.update(cell=rng.choice((2, 3)), levels=rng.choice((4, 256)))
        if i % 5 == 0:
            layer.update(mono=True, fill="#112233")
        if i % 7 == 0:
            del layer["crop"]
        out.append(layer)
    return out


class CropBlurModelTests(unittest.TestCase):
    def refused(self, message: str, **fields) -> None:
        with self.assertRaises(studio.StudioError) as caught:
            studio.studio_validate(scene(image(**fields)))
        self.assertEqual(str(caught.exception), message)

    def test_a_layer_without_them_is_drawn_as_before(self):
        layer = image()
        self.assertEqual(studio.studio_image_effects(layer), {"crop": None, "blur": 0})
        self.assertIn(f'<image href="{layer["src"]}" width="700" height="350" preserveAspectRatio="none" image-rendering="pixelated"/></g>', studio.studio_layer_svg(layer))
        for same in (image(blur=0), image(crop={"x": 0, "y": 0, "w": 1, "h": 1})):   # no blur, the whole picture: nothing to draw differently
            self.assertEqual(studio.studio_layer_svg(same), studio.studio_layer_svg(layer))

    def test_crop_is_fractions_of_the_original_inside_it(self):
        for crop in ({"x": 0, "y": 0, "w": 1, "h": 1}, {"x": 0.25, "y": 0.5, "w": 0.75, "h": 0.5}, {"x": 0.07, "y": 0, "w": 0.93, "h": 0.001}, {"x": 0.999, "y": 0, "w": 0.001, "h": 1, "note": "kept"}):
            with self.subTest(crop=crop):
                self.assertEqual(studio.studio_validate(scene(image(crop=crop)))["layers"][0]["crop"], crop)
        for crop in (None, [], [0, 0, 1, 1], "0 0 1 1", {}, {"x": 0, "y": 0, "w": 1}, {"x": 0, "y": 0, "w": 0, "h": 1}, {"x": 0, "y": 0, "w": 1, "h": 0}, {"x": -0.1, "y": 0, "w": 1, "h": 1},
                     {"x": 0.5, "y": 0, "w": 0.6, "h": 1}, {"x": 0, "y": 0.5, "w": 1, "h": 0.51}, {"x": 0, "y": 0, "w": 1.5, "h": 1}, {"x": "0", "y": 0, "w": 1, "h": 1},
                     {"x": True, "y": 0, "w": 1, "h": 1}, {"x": float("nan"), "y": 0, "w": 1, "h": 1}):
            with self.subTest(crop=crop):
                self.refused("切り抜きの指定が不正です", crop=crop)

    def test_blur_is_zero_to_sixty_four_scene_pixels(self):
        for blur in (0, 0.5, 8, 64):
            self.assertEqual(studio.studio_validate(scene(image(blur=blur)))["layers"][0]["blur"], blur)
        for blur in (-1, 64.5, "8", None, True, float("inf"), [8]):
            with self.subTest(blur=blur):
                self.refused("ぼかしの指定が不正です", blur=blur)

    def test_only_image_layers_are_checked(self):
        shape = studio.studio_place("rect", "box", 10, 10) | {"crop": "anything", "blur": 999}
        self.assertEqual(studio.studio_validate(scene(shape))["layers"][0]["blur"], 999)

    def test_crop_is_a_nested_svg_over_the_untouched_original(self):
        layer = image(w=300, h=100, crop={"x": 0.25, "y": 0.5, "w": 0.5, "h": 0.25}, sampling="smooth")
        body = studio.studio_layer_svg(layer)
        self.assertIn(f'<svg width="300" height="100" viewBox="0.25 0.5 0.5 0.25" preserveAspectRatio="none"><image href="{layer["src"]}" width="1" height="1" '
                      'preserveAspectRatio="none" image-rendering="auto"/></svg></g>', body)
        self.assertNotIn("filter", body)
        self.assertNotIn("clipPath", body)

    def test_blur_is_a_gaussian_filter_clipped_to_the_box(self):
        layer = image(id="a b", w=300, h=100, blur=8)
        body = studio.studio_layer_svg(layer)
        name = "61-20-62"
        self.assertIn(f'<defs><clipPath id="box-{name}"><rect width="300" height="100"/></clipPath>'
                      f'<filter id="blur-{name}" filterUnits="userSpaceOnUse" x="-24" y="-24" width="348" height="148" color-interpolation-filters="sRGB">'
                      f'<feGaussianBlur stdDeviation="8"/></filter></defs><g clip-path="url(#box-{name})"><g filter="url(#blur-{name})"><image ', body)
        self.assertTrue(body.endswith("</g></g></g>"))
        # the clip is outside the filter: what the blur spreads past the box is cut, and both sit inside the layer's own place and angle
        self.assertLess(body.index("clip-path="), body.index("filter="))
        self.assertLess(body.index("transform="), body.index("clip-path="))

    def test_crop_then_blur_then_one_colour(self):
        layer = image(w=300, h=100, crop={"x": 0.5, "y": 0, "w": 0.5, "h": 1}, blur=16, mono=True, fill="#112233")
        body = studio.studio_layer_svg(layer)
        order = [body.index(part) for part in ("<mask ", "clip-path=", "filter=", "<svg ", "<image ", 'mask="url(')]
        self.assertEqual(order, sorted(order))   # the mask holds the clipped, blurred, cropped picture

    def test_mosaic_is_made_inside_the_crop(self):
        # 8 x 4: left half black, right half white, one red pixel at the right edge. Cropped from the third column, the 4-pixel cells start there: columns 2-5, then 6-7.
        src = png(8, 4, lambda x, y: (255, 0, 0, 255) if (x, y) == (7, 0) else (0, 0, 0, 255) if x < 4 else (255, 255, 255, 255))
        layer = image(src=src, cell=4, levels=256, crop={"x": 0.25, "y": 0, "w": 0.75, "h": 1})
        self.assertEqual(studio.studio_crop_rect(layer, 8, 4), (2, 0, 6, 4))
        made = studio.studio_image_source(scene(layer))(layer)
        width, height, rgba = studio.studio_png_decode(base64.b64decode(made.split(",", 1)[1]))
        self.assertEqual((width, height), (8, 4))   # the picture keeps its size: the SVG crop still addresses it by fractions
        pixel = lambda x, y: tuple(rgba[(y * 8 + x) * 4:(y * 8 + x) * 4 + 4])
        self.assertEqual({pixel(x, y) for x in (0, 1) for y in range(4)}, {(0, 0, 0, 255)})   # outside the crop: as it was
        self.assertEqual({pixel(x, y) for x in range(2, 6) for y in range(4)}, {(128, 128, 128, 255)})   # half black, half white
        self.assertEqual({pixel(x, y) for x in (6, 7) for y in range(4)}, {(255, 223, 223, 255)})   # 7 white + 1 red
        uncropped = {**layer}
        del uncropped["crop"]
        _, _, whole = studio.studio_png_decode(base64.b64decode(studio.studio_image_source(scene(uncropped))(uncropped).split(",", 1)[1]))
        self.assertNotEqual(whole, rgba)
        rendered = studio.studio_render(scene({**layer, "blur": 8}))
        self.assertIn(made, rendered)
        self.assertLess(rendered.index("feGaussianBlur"), rendered.index('viewBox="0.25 0 0.75 1"'))   # blur wraps the cropped mosaic: crop → mosaic → blur

    def test_crop_rect_takes_every_touched_pixel(self):
        for crop, width, height, expected in (({"x": 0.1, "y": 0.1, "w": 0.2, "h": 0.2}, 10, 10, (1, 1, 3, 3)), ({"x": 0.999, "y": 0, "w": 0.001, "h": 1}, 8, 4, (7, 0, 1, 4)),
                                              ({"x": 0.3, "y": 0.3, "w": 0.01, "h": 0.01}, 8, 4, (2, 1, 1, 1)), ({"x": 0, "y": 0, "w": 1, "h": 1}, 8, 4, (0, 0, 8, 4))):
            self.assertEqual(studio.studio_crop_rect(image(crop=crop), width, height), expected)

    def test_the_box_follows_the_crop_and_the_picture_stays(self):
        layer = image(x=100, y=50, w=400, h=200)
        half = studio.studio_crop_layer(layer, {"x": 0.5, "y": 0.25, "w": 0.5, "h": 0.5})
        self.assertEqual((half["x"], half["y"], half["w"], half["h"]), (300, 100, 200, 100))   # same scale (50 px per 1/8), the right middle part where it was
        self.assertEqual(half["w"] / half["h"] / (0.5 / 0.5), layer["w"] / layer["h"])   # proportions kept
        self.assertNotIn("crop", layer)
        again = studio.studio_crop_layer(half, {"x": 0.75, "y": 0.25, "w": 0.25, "h": 0.5})
        self.assertEqual((again["x"], again["y"], again["w"], again["h"]), (400, 100, 100, 100))
        for back in (studio.studio_crop_layer(again, None), studio.studio_crop_layer(again, {"x": 0, "y": 0, "w": 1, "h": 1})):
            self.assertEqual(back, layer)   # ↩️ the whole picture again, no crop field left
        with self.assertRaisesRegex(studio.StudioError, "切り抜き"):
            studio.studio_crop_layer(layer, {"x": 0.5, "y": 0, "w": 0, "h": 1})

    def test_a_turned_box_keeps_its_picture_in_place(self):
        # a quarter turn: the picture's right half is the lower half on the scene, so the box moves down, not right
        layer = image(x=0, y=0, w=400, h=200, rotation=90)
        half = studio.studio_crop_layer(layer, {"x": 0.5, "y": 0, "w": 0.5, "h": 1})
        centre = (half["x"] + half["w"] / 2, half["y"] + half["h"] / 2)
        self.assertAlmostEqual(centre[0], 200)
        self.assertAlmostEqual(centre[1], 200)
        self.assertEqual((half["w"], half["h"]), (200, 200))

    def test_history_and_workspace_keep_crop_and_blur(self):
        layer = image(crop={"x": 0.125, "y": 0.25, "w": 0.5, "h": 0.75}, blur=2.5)
        history = studio.StudioHistory(scene(image()))
        history.commit(scene(layer))
        copy = {**studio.studio_clone(layer), "id": "copy", "x": layer["x"] + 24}
        history.commit(scene(layer, copy))   # a duplicate carries both
        restored = studio.studio_workspace_history(studio.studio_workspace_text(history))
        self.assertEqual(restored.items, history.items)
        self.assertEqual([entry.get("blur") for entry in restored.current["layers"]], [2.5, 2.5])
        self.assertEqual(restored.current["layers"][1]["crop"], layer["crop"])
        self.assertNotIn("crop", restored.undo() and restored.undo()["layers"][0])
        self.assertEqual(restored.redo()["layers"][0]["crop"], layer["crop"])
        text = studio.js_json(studio.studio_validate(scene(layer)), 2)   # the scene file
        self.assertEqual(studio.studio_validate(studio.studio_parse(text)), scene(layer))
        broken = json.loads(studio.studio_workspace_text(history))
        broken["items"][1]["layers"][0]["crop"]["w"] = 2
        with self.assertRaisesRegex(studio.StudioError, "切り抜き"):
            studio.studio_workspace_history(json.dumps(broken))


class CropBlurPageTests(unittest.TestCase):
    def test_the_image_studio_has_the_controls_and_its_script_reads_them(self):
        html, script = studio.imagestudio_html(), sourceslib._JS["imagestudio.js"]
        for name in ("blur", "blurout", "cropx", "cropy", "cropw", "croph", "cropreset"):
            self.assertEqual(html.count(f'data-is="{name}"'), 1, name)
        self.assertIn('<input type="range" data-is="blur" min="0" max="64" value="0" disabled>', html)
        self.assertIn("el.cropreset.onclick", script)
        self.assertIn(sourceslib._JS["image-effects.js"], script)   # one source, joined in

    def test_the_workbench_inspector_offers_them_for_images(self):
        groups, _, after = wb.workbench_toolbar()
        fields = dict(re.findall(r'data-property="(\w+)" data-kinds="([a-z ]*)"', after["detail"]))
        self.assertEqual({key: fields[key] for key in ("blur", "cropx", "cropy", "cropw", "croph", "crop")}, dict.fromkeys(("blur", "cropx", "cropy", "cropw", "croph", "crop"), "image"))
        self.assertIn('<label>🌫️ ぼかし px<input type="number" data-property="blur" data-kinds="image" min="0" max="64" step="any"></label>', after["detail"])
        self.assertIn('<button type="button" data-property="crop" data-kinds="image">↩️ 切り抜きを戻す</button>', after["detail"])
        self.assertLess(after["detail"].index('data-property="cell"'), after["detail"].index('data-property="blur"'))

    def test_the_workbench_hands_the_core_the_layer_as_it_is(self):
        script = wb.workbench_static_assets()["studio.js"].decode()
        shared = re.sub(r"^export ", "", sourceslib._JS["image-effects.js"], flags=re.M)
        self.assertIn(shared, script)   # the same functions as the image studio (the inspector's imageCropped)
        slides = script[script.index("const C = window.StudioCore,"):]
        # Ironmate's core checks crop and blur itself (validate) and draws them (svg, scenePng, layerPng): nothing is baked or stripped here
        self.assertEqual(slides.count("D.validate("), 3)
        for call in ("C.svg(s, source)", "C.scenePng(s, await slideSource(s))", "C.svg(scene, await slideSource(scene))", "C.svg(s, await slideSource(s))"):
            self.assertIn(call, slides)
        # the mosaic is counted inside the crop, by the core; a blur or a crop alone needs no picture made here
        self.assertIn("C.mosaicSource(img, cell, levels, crop)", slides)
        self.assertIn('needsMosaic = (l) => l.kind === "image" && (l.cell !== 1 || l.levels !== 256);', slides)
        # 📽 PPTX: the core draws the picture as it looks (cropped, mosaicked, blurred) from the layer itself
        self.assertIn("D.layerPng(l, () => (needsMosaic(l) ? sources.get(mosaicKey(l)) : l.src))", slides)
        for gone in ("bake", "flat(s", "flat(scene", "bare(", "checked(", "lastBaked", "toDataURL", "E.imageSVG", "E.imageEffects", "E.imageCropRect"):
            self.assertNotIn(gone, slides)

    @unittest.skipUnless(node26(), "Node 26+ is required")
    def test_javascript_agrees_with_python(self):
        layers = cases()
        good = [scene(layer) for layer in layers]
        bad = [scene(image(**fields)) for fields in ({"crop": None}, {"crop": []}, {"crop": {"x": 0, "y": 0, "w": 1}}, {"crop": {"x": 0.5, "y": 0, "w": 0.6, "h": 1}}, {"crop": {"x": 0, "y": 0, "w": 0, "h": 1}},
                                                      {"crop": {"x": "0", "y": 0, "w": 1, "h": 1}}, {"blur": -1}, {"blur": 65}, {"blur": "8"}, {"blur": None}, {"blur": True})]

        def refusal(doc):
            try:
                studio.studio_validate(doc)
            except studio.StudioError as error:
                return str(error)
            return None
        rng = random.Random(7)
        moves = [(layer, rng.choice((None, {"x": 0.25, "y": 0.125, "w": 0.5, "h": 0.5}, {"x": 0, "y": 0.5, "w": 1 / 3, "h": 0.5}))) for layer in layers]
        expected = {"svg": [studio.studio_svg(doc) for doc in good], "refusals": [refusal(doc) for doc in bad],
                    "rects": [list(studio.studio_crop_rect(layer, width, height)) for layer in layers for width, height in ((8, 4), (333, 77), (1, 1))],
                    "moves": [studio.studio_crop_layer(layer, crop) for layer, crop in moves],
                    "workspace": studio.studio_workspace_text(studio.StudioHistory(good[1]))}
        script = """
import assert from "node:assert/strict";
globalThis.document={ querySelector:()=>null };
const S=await import("./js/imagestudio.js");
const {good,bad,layers,moves,expected}=JSON.parse(process.argv[2]);
assert.deepEqual(good.map(doc=>S.svg(doc)),expected.svg);
assert.deepEqual(good.map(doc=>S.validate(doc)),good);
assert.deepEqual(bad.map(doc=>{try{S.validate(doc);return null}catch(error){assert(error instanceof S.StudioError);return error.message}}),expected.refusals);
assert.deepEqual(layers.flatMap(l=>[[8,4],[333,77],[1,1]].map(([w,h])=>S.imageCropRect(l,w,h))),expected.rects);
assert.deepEqual(moves.map(([l,crop])=>S.imageCropped(l,crop,S.cos,S.sin)),expected.moves);
assert.equal(S.workspaceText(new S.History(good[1])),expected.workspace);
"""
        self.assertTrue(all(expected["refusals"]))
        node_js(script, json.dumps({"good": good, "bad": bad, "layers": layers, "moves": moves, "expected": expected}))


if __name__ == "__main__":
    unittest.main()
