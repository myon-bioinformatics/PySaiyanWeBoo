"""🎞️ Media: module mounting, pinned assets, gif.js, and shared image codecs."""

import base64
import hashlib
import io
import json
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pytest
from PIL import Image, ImageSequence

import pysaiyanweboo
from pswlib import gif as giflib  # #710: split out of pysaiyanweboo.py
from pswlib import bundles as bundleslib  # #710: split out of pysaiyanweboo.py
from pswlib import parts as partslib  # #710: split out of pysaiyanweboo.py
from pswlib import sources as sourceslib  # #710: split out of pysaiyanweboo.py
from pswlib import shared as sharedlib  # #710: split out of pysaiyanweboo.py
from pswlib import page as pagelib  # 📄 #710: page documents live in pswlib/page.py
from pswlib import guide as guidelib  # 📘 #710: guide sites live in pswlib/guide.py
import pysaiyanweboo as ui
from pswlib.browser import mount_html
from pswlib.shared import classic_script
from support import node26, node_js
from pswlib import studio   # 🖌️ #717: the studio lives in pswlib/studio.py
from pswlib import image_tools   # 🖼️ #717: the image tools live in pswlib/image_tools.py
from pswlib import pixel_grid   # 🟦 #711 Phase 3: the pixel grid lives in pswlib/pixel_grid.py

ROOT = Path(__file__).resolve().parents[1]


# ═══ 📦 browser module composition ══════════════════════════════════════════════════════════════════


class BrowserScriptTests(unittest.TestCase):
    def test_rendering_does_not_acquire_the_module(self):
        with patch('urllib.request.urlopen', side_effect=AssertionError('render must not fetch')):
            fragment = mount_html('div', id='chart', module='./assets/plotly.js',
                                  entry='renderFigure', args=[{'data': [{'type': 'bar', 'y': [1]}]}])
            document = pagelib.render_document(trusted_html=fragment)
        head, body = document.split('</head>', 1)
        self.assertNotIn('<script', head)
        self.assertIn('import * as provider from "./assets/plotly.js"', body)
        self.assertIn('provider["renderFigure"]', body)
        self.assertNotIn('window.Plotly', document)

    def test_classic_script_rejects_script_end_tag(self):
        with self.assertRaises(ValueError):
            classic_script("</script>")

    def test_module_document_without_optional_packages(self):
        code = (
            "from pswlib.browser import mount_html; from pswlib.page import render_document; "
            "spec={'data':[{'type':'scatter','x':[1],'y':[2]}], 'layout':{'title':'</script>日本語'}}; "
            "print(render_document(trusted_html=mount_html('div', id='chart', "
            "module='./assets/plotly.js', entry='renderFigure', args=[spec], "
            "attrs={'class':'ui-panel'}, nonce='test-nonce')), end='')"
        )
        run = subprocess.run([sys.executable, "-S", "-c", code], text=True, capture_output=True, cwd=ROOT)
        self.assertEqual(run.returncode, 0, run.stderr)
        head, rest = run.stdout.split("</head>", 1)
        self.assertNotIn('<script', head)
        self.assertIn('class="ui-panel" id="chart"', rest)
        self.assertIn('<script type="module" nonce="test-nonce">', rest)
        self.assertIn('provider["renderFigure"]', rest)
        self.assertIn('&lt;/script&gt;', rest)
        self.assertNotIn('</script>日本語', rest)


class Response(io.BytesIO):
    status = 200


# ═══ 📌 pinned assets ═════════════════════════════════════════════════════════════════════════════════════
# Generic pinned-asset verification (SHA-256 hex or SRI) for pinned scripts.

RAW = b'console.log("pinned");\n'


class PinnedAssetTests(unittest.TestCase):
    def test_sri_and_hex_pins_accept_exact_bytes(self):
        for algorithm in ('sha256', 'sha384', 'sha512'):
            pin = bundleslib.sri(RAW, algorithm)
            self.assertTrue(pin.startswith(algorithm + '-'))
            self.assertIs(bundleslib.verify_pinned_asset(RAW, pin), RAW)
        self.assertEqual(bundleslib.sri(RAW), 'sha384-' + base64.b64encode(hashlib.sha384(RAW).digest()).decode())
        self.assertIs(bundleslib.verify_pinned_asset(RAW, hashlib.sha256(RAW).hexdigest()), RAW)

    def test_mismatch_empty_size_and_type_fail_closed(self):
        with self.assertRaisesRegex(RuntimeError, r'^lib SHA-384 mismatch: '):
            bundleslib.verify_pinned_asset(RAW + b' ', bundleslib.sri(RAW), label='lib')
        with self.assertRaisesRegex(RuntimeError, r'SHA-256 mismatch: [0-9a-f]{64}$'):
            bundleslib.verify_pinned_asset(RAW + b' ', hashlib.sha256(RAW).hexdigest())
        with self.assertRaisesRegex(RuntimeError, 'empty body'):
            bundleslib.verify_pinned_asset(b'', bundleslib.sri(RAW))
        with self.assertRaisesRegex(RuntimeError, '4 byte limit'):
            bundleslib.verify_pinned_asset(RAW, bundleslib.sri(RAW), max_bytes=4)
        with self.assertRaises(TypeError):
            bundleslib.verify_pinned_asset(RAW.decode(), bundleslib.sri(RAW))
        for pin in ('md5-abc', 'sha384-', 'sha256-' + base64.b64encode(b'short').decode(), 'A' * 64, None):
            with self.subTest(pin=pin), self.assertRaises(ValueError):
                bundleslib.verify_pinned_asset(RAW, pin)
        for limit in (0, True, 1.5):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                bundleslib.verify_pinned_asset(RAW, bundleslib.sri(RAW), max_bytes=limit)
        with self.assertRaises(TypeError):
            bundleslib.sri('text')
        with self.assertRaises(ValueError):
            bundleslib.sri(RAW, 'md5')

    def test_fetch_pinned_asset(self):
        pin = bundleslib.sri(RAW)
        with patch('urllib.request.urlopen', return_value=Response(RAW)) as opener:
            self.assertEqual(bundleslib.fetch_pinned_asset('https://cdn.example/lib.js', pin, timeout=5), RAW)
        self.assertEqual(opener.call_args.args[0].full_url, 'https://cdn.example/lib.js')
        self.assertEqual(opener.call_args.kwargs['timeout'], 5)
        with patch('urllib.request.urlopen', return_value=Response(b'other')):
            with self.assertRaisesRegex(RuntimeError, r'^https://cdn.example/lib.js SHA-384 mismatch'):
                bundleslib.fetch_pinned_asset('https://cdn.example/lib.js', pin)
        for url, kwargs in (('http://cdn.example/lib.js', {}), ('https://cdn.example/lib.js', {'timeout': 0})):
            with self.subTest(url=url), self.assertRaises(ValueError):
                bundleslib.fetch_pinned_asset(url, pin, **kwargs)
        with self.assertRaises(ValueError):
            bundleslib.fetch_pinned_asset('https://cdn.example/lib.js', 'nope')

    def test_fetch_rejects_invalid_limits_before_network(self):
        for limit in (-2, -1, 0, True, 1.5, None):
            with self.subTest(limit=limit), patch('urllib.request.urlopen') as opener:
                with self.assertRaisesRegex(ValueError, 'positive integer'):
                    bundleslib.fetch_pinned_asset('https://cdn.example/lib.js', bundleslib.sri(RAW), max_bytes=limit)
                opener.assert_not_called()

    def test_cli_prints_sri_and_hex(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / 'lib.js'
        path.write_bytes(RAW)
        out = io.StringIO()
        with patch('sys.stdout', out):
            self.assertEqual(ui.main(['--sri', str(path)]), 0)
        self.assertEqual(out.getvalue(), f'{bundleslib.sri(RAW)}\nsha256 {hashlib.sha256(RAW).hexdigest()}\n')
        with patch('sys.stderr', io.StringIO()), self.assertRaises(SystemExit):
            ui.main(['--sri', str(path) + '.missing'])


def test_shared_js_rounding():
    import math

    assert sharedlib._math_round(math.nextafter(0.5, 0.0)) == 0
    assert sharedlib._math_round(0.5) == 1
    assert sharedlib._math_round(-1.5) == -1


# ═══ 🖼️ office xml ═══════════════════════════════════════════════════════════════════════════════════

def test_python_source_does_not_assemble_office_xml():
    """No Office XML in pysaiyanweboo.py: 🐍 the studio's deck goes through Ironmate's ``page_ooxml.deck_pptx`` (vendored in pswlib/)."""
    source = (ROOT / "pysaiyanweboo.py").read_text(encoding="utf-8") + (ROOT / "pswlib" / "slide_deck.py").read_text(encoding="utf-8")   # 📽️ #710: slide decks live in pswlib/slide_deck.py
    for marker in ("p:spTree", "a:xfrm", "[Content_Types]", "ppt/slides"):
        assert marker not in source
    assert "page_ooxml.deck_pptx(" in source


# ═══ 🎞️ gif ══════════════════════════════════════════════════════════════════════════════════════════════
# gif.js: the encoder in Node, its GIFs read back in Python (the blocks walked here, the pixels decoded by Pillow); the recorder page Python builds for a browser driver.


def walk(data: bytes) -> dict:
    """The blocks of a GIF89a with one global table: the screen, loop and comment, and each frame's rectangle, delay (cs), disposal, transparency and LZW code size."""
    assert data[:6] == b"GIF89a"
    width, height, packed = struct.unpack_from("<HHB", data, 6)
    assert packed & 0x80, "global colour table"
    out, gce, p = {"W": width, "H": height, "loop": None, "comment": None, "frames": []}, None, 13 + (2 << (packed & 7)) * 3

    def blocks():
        nonlocal p
        parts = []
        while data[p]:
            parts.append(data[p + 1:p + 1 + data[p]])
            p += 1 + data[p]
        p += 1
        return parts

    while (b := data[p]) != 0x3B:
        p += 1
        if b == 0x21:
            label = data[p]
            p += 1
            parts = blocks()
            if label == 0xF9:
                gce = {"disposal": parts[0][0] >> 2 & 7, "transparent": bool(parts[0][0] & 1), "delay": parts[0][1] | parts[0][2] << 8}
            elif label == 0xFF and parts[0] == b"NETSCAPE2.0":
                out["loop"] = parts[1][1] | parts[1][2] << 8
            elif label == 0xFE:
                out["comment"] = b"".join(parts).decode("latin-1")
            continue
        assert b == 0x2C, "image descriptor"
        x, y, w, h, flags = struct.unpack_from("<HHHHB", data, p)
        assert flags & 0xC0 == 0 and w > 0 and h > 0 and x + w <= width and y + h <= height, "no local table, not interlaced, inside the screen"
        out["frames"].append({"rect": [x, y, w, h], "min": data[p + 9], **(gce or {"disposal": 0, "transparent": False, "delay": 0})})
        start = p + 9
        p += 10
        blocks()
        check_lzw(data[start:p], w * h)
        gce = None
    return out


def pictures(data: bytes) -> list[bytes]:
    """Every frame as Pillow composes it, as RGB bytes."""
    with Image.open(io.BytesIO(data)) as image:
        return [frame.convert("RGB").tobytes() for frame in ImageSequence.Iterator(image)]


def check_lzw(block: bytes, count: int) -> None:
    """Check framing, codes, EOI and pixel count; Pillow alone decodes the pixels.

    Pillow can stop after enough pixels even when EOI is missing. Track only
    dictionary entry lengths to preserve the old decoder's strict checks.
    """
    assert block and 2 <= block[0] <= 8, "LZW minimum code size"
    data, p = bytearray(), 1
    while True:
        assert p < len(block), "LZW sub-block terminator"
        n = block[p]
        p += 1
        if not n:
            break
        assert p + n <= len(block), "truncated LZW sub-block"
        data.extend(block[p:p + n])
        p += n
    assert p == len(block), "trailing LZW bytes"
    clear, bit, produced, previous = 1 << block[0], 0, 0, None
    lengths, size = [1] * clear + [0, 0], block[0] + 1
    while True:
        assert bit + size <= len(data) * 8, "LZW stream ended without EOI"
        code = sum(((data[(bit + i) // 8] >> ((bit + i) % 8)) & 1) << i for i in range(size))
        bit += size
        if code == clear:
            lengths, size, previous = [1] * clear + [0, 0], block[0] + 1, None
            continue
        if code == clear + 1:
            assert produced == count, "LZW pixel count"
            return
        assert code < len(lengths) or code == len(lengths) and previous is not None, "invalid LZW code"
        length = lengths[code] if code < len(lengths) else previous + 1
        produced += length
        assert produced <= count, "LZW pixel count"
        if previous is not None and len(lengths) < 4096:
            lengths.append(previous + 1)
        previous = length
        if len(lengths) == 1 << size and size < 12:
            size += 1


def lzw_indices(block: bytes, count: int) -> list[int]:
    """Pillow's reading of an LZW image block (code size byte, sub-blocks, terminator) put in a one-frame GIF with a 2**size, non-grey table."""
    check_lzw(block, count)
    size = block[0]
    width = next(d for d in range(min(count, 65535), 0, -1) if count % d == 0 and count // d <= 65535)
    table = bytes(v for i in range(1 << size) for v in (i & 255, 255 - (i & 255), 128))
    data = (b"GIF89a" + struct.pack("<HHBBB", width, count // width, 0x80 | ((1 << size).bit_length() - 2), 0, 0) + table
            + b"\x2c" + struct.pack("<HHHHB", 0, 0, width, count // width, 0) + block + b"\x3b")
    with Image.open(io.BytesIO(data)) as image:
        assert image.mode == "P"
        return list(image.tobytes())


def rgb(width: int, height: int, color) -> bytearray:
    return bytearray(bytes(color) * (width * height))


def paint(image: bytearray, width: int, xs: range, ys: range, color) -> bytearray:
    for y in ys:
        for x in xs:
            image[(y * width + x) * 3:(y * width + x) * 3 + 3] = bytes(color)
    return image


@pytest.fixture(scope="module")
def encoded():
    # Node only encodes: each case prints its GIF (base64) and the encoder's report; Python judges what came out.
    gif_js = r"""const G=require('./js/gif.js');
let seed=7;const rand=()=>((seed=(Math.imul(seed,1103515245)+12345)>>>0)>>>8)/16777216;
const b64=bytes=>Buffer.from(bytes).toString('base64'),gif=r=>({bytes:b64(r.bytes),report:r.report});
const solid=(w,h,c)=>{const a=new Uint8Array(w*h*4);for(let i=0;i<a.length;i+=4){a[i]=c[0];a[i+1]=c[1];a[i+2]=c[2];a[i+3]=255}return a};
const error=f=>{try{f();return null}catch(e){return e.message}};
const out={};
// LZW: noise (many clears), one long run (table fills with growing strings), the smallest code size, one pixel.
out.lzw=[['noise',8,Array.from({length:150000},()=>rand()*256|0)],['run',8,new Array(200000).fill(0)],['two-bit',2,Array.from({length:50000},()=>rand()*4|0)],['one',3,[5]]]
 .map(([name,min,values])=>({name,min,values:b64(Uint8Array.from(values)),block:b64(G.lzw(Uint8Array.from(values),min))}));
// Exact colours, a merged repeat, a delta frame with transparency, delays that keep the timeline.
{const W=40,H=30,a=solid(W,H,[236,240,244]);
 for(let y=0;y<10;y++)for(let x=0;x<20;x++){const p=(y*W+x)*4;a[p]=28;a[p+1]=92;a[p+2]=32}
 const c=a.slice();for(let y=12;y<17;y++)for(let x=25;x<30;x++){const p=(y*W+x)*4;c[p]=200;c[p+1]=20;c[p+2]=24}
 const e=new G.Encoder({width:W,height:H}),added=[e.add({data:a},1000),e.add({data:a.slice()},500)];
 e.add({data:c},33);e.add({data:a},33);e.add({data:c},1034);
 const r=e.encode({comment:'pysaiyanweboo gif.js test'});
 out.timeline={added,...gif(r),again:b64(e.encode({comment:'pysaiyanweboo gif.js test'}).bytes)===b64(r.bytes)}}
// More colours than a palette holds.
{const W=64,H=64,a=new Uint8Array(W*H*4);
 for(let y=0;y<H;y++)for(let x=0;x<W;x++){const p=(y*W+x)*4;if(y<16){a[p]=250;a[p+1]=250;a[p+2]=250}else{a[p]=x*4;a[p+1]=y*4;a[p+2]=(x*y)&255}a[p+3]=255}
 const e=new G.Encoder({width:W,height:H});e.add({data:a},100);out.palette=gif(e.encode())}
// A byte budget: fewer colours first, then a burst loses inner frames.
{const W=48,H=48,e=new G.Encoder({width:W,height:H});e.add({data:solid(W,H,[255,255,255])},500);
 for(let k=0;k<9;k++){const f=new Uint8Array(W*H*4);for(let i=0;i<f.length;i+=4){f[i]=rand()*256;f[i+1]=rand()*256;f[i+2]=rand()*256;f[i+3]=255}e.add({data:f},100,{group:1})}
 const free=e.encode();out.budget={free:gif(free),tight:gif(e.encode({maxBytes:Math.round(free.report.bytes/4)})),impossible:e.encode({maxBytes:100}).report}}
// Distinct RGB values in one 6-bit bucket.
{const e=new G.Encoder({width:2,height:1}),a=Uint8Array.from([100,100,100,255,101,102,103,255]),b=Uint8Array.from([101,102,103,255,101,102,103,255]);
 const added=[e.add(a,100),e.add(b,200),e.add(b,300)];out.bucket={added,...gif(e.encode())}}
// 255 distinct colours take the exact path; the 256th the bounded quantizer.
out.colors=[255,256].map(count=>{const a=new Uint8Array(count*4);for(let i=0;i<count;i++)a.set([i,100,101,255],i*4);
 const e=new G.Encoder({width:count,height:1});e.add(a,100);return{count,...gif(e.encode()),reduced:e.encode({colors:2}).report}});
// Long holds, merged holds and the 1 cs remainder, even over budget.
out.holds=[655350,655360,700000,1310710].map(total=>{const e=new G.Encoder({width:1,height:1}),a=solid(1,1,[101,102,103]);e.add(a,total/2);e.add(a,total/2);return{total,...gif(e.encode({maxBytes:1}))}});
{const e=new G.Encoder({width:1,height:1});e.add(solid(1,1,[0,0,0]),Infinity);out.errors={infinite:error(()=>e.encode()),empty:error(()=>new G.Encoder({width:2,height:2}).encode())}}
out.base64=G.toBase64(G.fromBase64('R0lGODlh'));
console.log(JSON.stringify(out));"""
    node26() or pytest.skip("run_node requires Node 26+")
    return json.loads(node_js(gif_js).stdout)


def unpack(case):
    data = base64.b64decode(case["bytes"])
    return walk(data), pictures(data)


def test_lzw_blocks_decode_to_their_indices(encoded):
    for case in encoded["lzw"]:
        values, block = base64.b64decode(case["values"]), base64.b64decode(case["block"])
        assert block[0] == case["min"], case["name"]
        assert lzw_indices(block, len(values)) == list(values), case["name"]


@pytest.mark.parametrize(("block", "count", "message"), [
    (b"\x02\x01\x04\x00", 1, "without EOI"),
    (b"\x02\x02\x44", 1, "truncated LZW sub-block"),
    (b"\x02\x02\x44\x01", 1, "sub-block terminator"),
    (b"\x02\x02\x7c\x01\x00", 1, "invalid LZW code"),
    (b"\x02\x02\x44\x01\x00", 2, "pixel count"),
])
def test_corrupt_lzw_is_rejected(block, count, message):
    with pytest.raises(AssertionError, match=message):
        lzw_indices(block, count)


def test_exact_colours_merged_repeats_delta_frames_and_the_timeline(encoded):
    t = encoded["timeline"]
    g, frames = unpack(t)
    a = paint(rgb(40, 30, (236, 240, 244)), 40, range(20), range(10), (28, 92, 32))
    c = paint(bytearray(a), 40, range(25, 30), range(12, 17), (200, 20, 24))
    assert t["added"] == [True, False]                                    # looks the same: the first frame lasts longer
    assert (g["W"], g["H"], g["loop"], g["comment"]) == (40, 30, 0, "pysaiyanweboo gif.js test")
    assert [f["delay"] for f in g["frames"]] == [150, 3, 4, 103]          # rounded on the timeline: 1533 → 153, 1566 → 157
    assert sum(f["delay"] for f in g["frames"]) == round((1000 + 500 + 33 + 33 + 1034) / 10)
    assert frames == [bytes(a), bytes(c), bytes(a), bytes(c)]
    assert g["frames"][1]["rect"] == [25, 12, 5, 5]
    assert all(f["disposal"] == 1 for f in g["frames"]) and not g["frames"][0]["transparent"]
    assert (t["report"]["colors"], t["report"]["merged"], t["report"]["frames"]) == (3, 1, 4)
    assert g["frames"][0]["min"] == 2                                     # 3 colours + transparent slot: 2-bit codes
    assert t["again"]                                                     # same frames, same bytes


def test_more_colours_than_a_palette_holds(encoded):
    p = encoded["palette"]
    want = bytes(v for y in range(64) for x in range(64) for v in ((250, 250, 250) if y < 16 else (x * 4, y * 4, (x * y) & 255)))
    got = unpack(p)[1][0]
    assert p["report"]["colors"] <= 255 < p["report"]["buckets"]
    errors = [abs(u - v) for u, v in zip(got, want)]
    assert sum(errors) / len(errors) < 7.5 and max(errors) < 48          # Pillow 12 MEDIANCUT here: 7.5 / 52
    assert got[:3] == bytes((250, 250, 250))


def test_a_byte_budget_drops_colours_then_inner_frames(encoded):
    b = encoded["budget"]
    free, tight = b["free"]["report"], b["tight"]["report"]
    assert tight["colors"] < free["colors"] and tight["thin"] > 0 and tight["frames"] < free["frames"]
    assert tight["bytes"] < free["bytes"] and tight["attempts"] > 1
    assert sum(f["delay"] for f in unpack(b["tight"])[0]["frames"]) == 140   # dropped frames give their time to the kept ones
    assert len(unpack(b["free"])[1]) == 10
    impossible = b["impossible"]
    assert impossible["overBudget"] and impossible["colors"] == 16 and impossible["thin"] == 3


def test_distinct_values_in_one_bucket_survive_both_deltas(encoded):
    d = encoded["bucket"]
    g, frames = unpack(d)
    assert d["added"] == [True, True, False] and d["report"]["colors"] == 2
    assert frames == [bytes((100, 100, 100, 101, 102, 103)), bytes((101, 102, 103, 101, 102, 103))]
    assert [f["delay"] for f in g["frames"]] == [10, 50]
    assert [g["frames"][1]["rect"][0], g["frames"][1]["rect"][2]] == [0, 1]


def test_255_colours_are_exact_and_the_256th_is_quantized(encoded):
    for case in encoded["colors"]:
        if case["count"] == 255:
            assert unpack(case)[1][0] == bytes(v for i in range(255) for v in (i, 100, 101))
        assert case["report"]["colors"] <= 255 and case["reduced"]["colors"] <= 2


def test_long_and_merged_holds_keep_the_total_time(encoded):
    for case in encoded["holds"]:
        g, frames = unpack(case)
        assert case["report"]["overBudget"] and case["report"]["frames"] == len(g["frames"])
        assert sum(f["delay"] for f in g["frames"]) == case["total"] // 10
        assert all(2 <= f["delay"] <= 65535 for f in g["frames"]) and set(frames) == {bytes((101, 102, 103))}


def test_errors_and_base64(encoded):
    assert "duration must be finite" in encoded["errors"]["infinite"]
    assert "no frames" in encoded["errors"]["empty"]
    assert encoded["base64"] == "R0lGODlh"


def test_recorder_page_is_one_blank_self_contained_page():
    page = giflib.gif_recorder_document()
    assert page.startswith("<!doctype html>") and "<main></main>" in page and "root.UiGif = api" in page
    assert "<link" not in page and "src=" not in page and "https://" not in page      # nothing to fetch
    assert "gif.js" in sourceslib.js_modules() and sourceslib.js_source("gif.js").startswith("/* gif.js")
    source = sourceslib.js_source("gif.js")
    assert "MIN_DELAY_CS = 2" in source and "createImageBitmap" in source and "NETSCAPE2.0" in source


def test_gif_frame_order_plays_forward_backward_or_there_and_back_and_gif_js_agrees():
    """🔁 gif_frame_order (#269 idea B) and gif.js's frameOrder give the same indices; pingpong never shows an end twice in a row."""
    assert giflib.gif_frame_order(4) == [0, 1, 2, 3] and giflib.gif_frame_order(4, "reverse") == [3, 2, 1, 0]
    assert giflib.gif_frame_order(4, "pingpong") == [0, 1, 2, 3, 2, 1]
    assert [giflib.gif_frame_order(n, "pingpong") for n in (0, 1, 2, 3)] == [[], [0], [0, 1], [0, 1, 2, 1]]
    for bad in ((-1, "forward"), (2.0, "forward"), (True, "forward"), (2, "backward")):
        with pytest.raises(ValueError):
            giflib.gif_frame_order(*bad)
    cases = [[n, order] for n in range(6) for order in giflib.GIF_ORDERS]
    script = r"""const G=require('./js/gif.js');const cases=JSON.parse(process.argv[2]);
const error=f=>{try{f();return null}catch(e){return e.message}};
console.log(JSON.stringify({got:cases.map(([n,o])=>G.frameOrder(n,o)),plain:G.frameOrder(3),
 errors:[error(()=>G.frameOrder(-1)),error(()=>G.frameOrder(1.5)),error(()=>G.frameOrder(2,'backward'))],
 presets:Object.keys(G.POINTERS),callout:G.POINTERS.callout.asset('<a&"b>').svg,tip:G.POINTERS.callout.asset('<a&"b>').hotspot,wide:G.POINTERS.callout.asset('x'.repeat(50)).svg,empty:G.POINTERS.callout.asset().svg,
 finger:G.POINTERS.finger.asset(),arrow:G.POINTERS.arrow.asset().svg.slice(0,63)}))"""
    node26() or pytest.skip("run_node requires Node 26+")
    out = json.loads(node_js(script, json.dumps(cases)).stdout)
    assert out["got"] == [giflib.gif_frame_order(n, order) for n, order in cases] and out["plain"] == [0, 1, 2]
    assert out["errors"] == ["frameOrder needs a frame count", "frameOrder needs a frame count", "unknown frame order: backward"]
    assert out["presets"] == ["finger", "arrow", "callout"]                                  # presets are data of one overlay
    assert '>&lt;a&amp;&quot;b&gt;</text>' in out["callout"] and 'width="132"' in out["callout"]   # the words are escaped and size the box
    assert out["finger"] == {"text": "👆", "hotspot": [0.4, 0]} and out["arrow"] == '<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" '
    assert out["tip"] == [2 / 132, 62 / 64]                                                  # the tail's tip, however wide the box
    assert 'width="744"' in out["wide"] and out["empty"].startswith('<svg xmlns="http://www.w3.org/2000/svg" width="64"')   # 40 characters at most


def test_gif_input_reader_checks_timeline_bounds_and_releases_native_frames():
    node26() or pytest.skip("run_node requires Node 26+")
    script = r"""const G=require('./js/gif.js'), assert=require('node:assert/strict');
const b=new Blob([Uint8Array.from([71,73,70,56,57,97,2,0,3,0,0,0,0])]);
let closed=0, framesClosed=0, visits=[];
class Decoder {
  static async isTypeSupported(type){assert.equal(type,'image/gif');return true}
  constructor(o){assert.equal(o.preferAnimation,true);this.completed=Promise.resolve();this.tracks={ready:Promise.resolve(),selectedTrack:{frameCount:3}}}
  async decode({frameIndex,completeFramesOnly}){assert.equal(completeFramesOnly,true);return {complete:true,image:{displayWidth:2,displayHeight:3,duration:[100000,250000,400000][frameIndex],close(){framesClosed++}}}}
  close(){closed++}
}
globalThis.ImageDecoder=Decoder;
assert.deepEqual(await G.readGifFrames(b,({index,durationMs})=>visits.push([index,durationMs])),{width:2,height:3,frameCount:3});
assert.deepEqual(visits,[[0,100],[1,250],[2,400]]);assert.equal(closed,1);assert.equal(framesClosed,3);
await assert.rejects(()=>G.readGifFrames(b,()=>assert.fail(),{maxFrames:2}),/frame or decoded pixel limit/);
await assert.rejects(()=>G.readGifFrames(b,()=>assert.fail(),{maxPixels:5}),/decoded pixel limit/);
await assert.rejects(()=>G.readGifFrames(b,()=>assert.fail(),{maxBytes:12}),/byte limit/);
await assert.rejects(()=>G.readGifFrames(b,()=>assert.fail(),{maxFrames:Infinity}),/invalid GIF input limits/);
await assert.rejects(()=>G.readGifFrames(new Blob(['GIF89a']),()=>assert.fail()),/invalid GIF header/);
await assert.rejects(()=>G.readGifFrames(b,()=>{throw Error('visitor failed')}),/visitor failed/);
assert.equal(closed,3);assert.equal(framesClosed,4);
globalThis.ImageDecoder=undefined;
await assert.rejects(()=>G.readGifFrames(b,()=>assert.fail()),/not supported/);
"""
    node_js(script)


def test_gif_maker_is_markup_gif_js_binds_and_its_options_are_checked():
    html = giflib.gif_maker_html(id="k", sizes=("320x240", "480x360"), delays=(400, 600), filename="a.gif")
    assert 'class="ui-grid" data-ui-gif-workspace' in html
    assert html.index("data-ui-gif-controls") < html.index('data-ui-gif="files"') < html.index("data-ui-gif-result")
    assert html.index("data-ui-gif-result") < html.index('data-ui-gif="make"') < html.index('data-ui-gif="preview"')
    for role in ("files", "size", "delay", "names", "smear", "order", "pointer", "pointer-x", "pointer-y", "pointer-label", "pointer-file", "make", "save", "status", "preview"):
        assert f'id="k-{role}" data-ui-gif="{role}"' in html
    assert 'id="gif-smear" data-ui-gif="smear" type="checkbox" checked' in giflib.gif_maker_html(smear=True)
    assert '<option value="forward" selected>▶ 順再生</option><option value="reverse">◀ 逆再生</option><option value="pingpong">🔁 往復</option>' in html
    assert '<option value="none" selected>なし</option><option value="finger">👆 指</option>' in html and 'data-ui-gif-pointer-empty="🖼' in html
    assert '<option value="pingpong" selected>' in giflib.gif_maker_html(order="pingpong")
    assert '<option value="480x360" selected>480×360 px</option>' in html and 'download="a.gif"' in html
    assert "<script" not in html                                                        # the page brings gif.js once
    page = giflib.gif_maker_document(title="🎞 T")
    assert "function bindMaker" in page and page.count("<div class=\"ui-gif-maker\" data-ui-gif-maker") == 1 and "<h1 class=\"ui-title\">🎞 T</h1>" in page
    for bad in ({"size": "100x100"}, {"sizes": ("4x4x4",), "size": "4x4x4"}, {"delay": 5}, {"delays": (5,), "delay": 5}, {"order": "backward"}, {"smear": "yes"}):
        with pytest.raises(ValueError):
            giflib.gif_maker_html(**bad)


def test_gif_maker_text_labels_preserve_native_control_contract():
    import re
    plain = giflib.gif_maker_html()
    labelled = giflib.gif_maker_html(text_labels=True)
    assert plain == giflib.gif_maker_html(text_labels=False)
    for label, role in (("📂 画像", "files"), ("📐 サイズ", "size"), ("⏱ 間隔", "delay"),
                        ("🔁 再生順", "order"), ("👆 ポインタ", "pointer"), ("X 横位置", "pointer-x"),
                        ("Y 縦位置", "pointer-y"), ("💬 吹き出し", "pointer-label"), ("🖼 ポインタ画像", "pointer-file")):
        assert re.search(r"<label[^>]*>" + re.escape(label) + r' <(?:input|select) id="gif-' + role + '"', labelled)
    contracts = lambda source: re.findall(r'id="gif-([a-z-]+)" data-ui-gif="([a-z-]+)"', source)
    assert contracts(plain) == contracts(labelled)
    assert re.findall(r'<option[^>]*>[^<]*</option>', plain) == re.findall(r'<option[^>]*>[^<]*</option>', labelled)
    assert re.findall(r'data-chrome-io="[^"]+"', plain) == re.findall(r'data-chrome-io="[^"]+"', labelled)
    assert "<script" not in labelled
    assert labelled in giflib.gif_maker_document(text_labels=True)
    for value in (None, 1, "yes"):
        with pytest.raises(ValueError):
            giflib.gif_maker_html(text_labels=value)


def test_gif_js_smear_rgba_blends_shifted_frames_in_node(tmp_path):
    js_dir = tmp_path / "js"
    js_dir.mkdir()
    (js_dir / "gif.js").write_text(sourceslib.js_source("gif.js"), encoding="utf-8")
    script = (
        "const G=require('./js/gif.js');"
        "const w=8,h=2,a=new Uint8ClampedArray(w*h*4),b=new Uint8ClampedArray(w*h*4);"
        "a[0]=200;a[3]=255;b[7*4]=200;b[7*4+3]=255;"
        "const s=G.smearRgba(a,b,w,h);"
        "if(!(s instanceof Uint8ClampedArray)||s.length!==a.length)throw new Error('bad len');"
        "if(s[3*4]<=0||s[4*4]<=0)throw new Error('missing smear trail');"
        "console.log('ok');"
    )
    out = subprocess.run(["node", "-e", script], cwd=tmp_path, check=True, capture_output=True, text=True)
    assert out.stdout.strip() == "ok"


def test_gif_maker_smear_preserves_encoded_timeline(tmp_path):
    js_dir = tmp_path / "js"
    js_dir.mkdir()
    (js_dir / "gif.js").write_text(sourceslib.js_source("gif.js"), encoding="utf-8")
    script = r"""
const G = require('./js/gif.js');
const width = 8, height = 1;
const solid = Uint8ClampedArray.from({length: width * 4}, (_, i) => i % 4 === 3 ? 255 : 0);
const left = solid.slice(), right = solid.slice();
left[0] = right[28] = 200;
const encode = (images, smeared, ms=600, order='forward') => Buffer.from(G.encodeMakerFrames(
  images.map(data => ({data: {data}, delay: ms})), {width, height, order, delay: 600, smeared}
).bytes).toString('base64');
console.log(JSON.stringify({
  flat: [encode([solid, solid], false), encode([solid, solid], true)],
  stationary: [encode([left, left], false), encode([left, left.slice()], true)],
  movement: [encode([left, right], false), encode([left, right], true)],
  short: [encode([left, right], false, 25), encode([left, right], true, 25)],
  reverse: [encode([left, right], false, 600, 'reverse'), encode([left, right], true, 600, 'reverse')],
  pingpong: encode([left, right, solid], true, 600, 'pingpong'),
}));
"""
    result = subprocess.run(["node", "-e", script], cwd=tmp_path, check=True, capture_output=True, text=True)
    cases = json.loads(result.stdout)

    def delays(data):
        return [f["delay"] for f in walk(base64.b64decode(data))["frames"]]

    for unchanged in ("flat", "stationary", "short"):
        plain, smear = cases[unchanged]
        assert plain == smear
    assert delays(cases["flat"][1]) == delays(cases["stationary"][1]) == [120]
    for moving in ("movement", "reverse"):
        plain, smear = cases[moving]
        assert delays(plain) == [60, 60]
        assert delays(smear) == [52, 8, 60]  # next original still begins at 60 cs
        original = pictures(base64.b64decode(plain))
        rendered = pictures(base64.b64decode(smear))
        assert [rendered[0], rendered[-1]] == original
    assert delays(cases["pingpong"]) == [52, 8, 52, 8, 52, 8, 60]


def test_home_label_names_the_shortcut_and_replaces_icons_once():
    page = '<head><title>A very long title</title><meta name="application-name" content="old"><link rel="icon" href="a.ico"></head>'
    once = sharedlib.home_label(page, "🎞 GIF", icon="../f.png", touch_icon="../t.png")
    assert sharedlib.home_label(once, "🎞 GIF", icon="../f.png", touch_icon="../t.png") == once     # idempotent
    assert once.count("application-name") == 1 and "old" not in once and "a.ico" not in once
    assert '</title><meta name="apple-mobile-web-app-title" content="🎞 GIF">' in once
    assert '<link rel="apple-touch-icon" type="image/png" href="../t.png">' in once
    with pytest.raises(ValueError):
        sharedlib.home_label("<p>no head</p>", "x")


def test_pixel_grid_rgba_reuses_exact_palette_bytes_for_preview_and_png():
    grid = {"schema": pixel_grid.PIXEL_GRID_SCHEMA, "width": 2, "height": 2,
            "colors": ["#AABBCC00", "#12345680", "#010203FF"], "pixels": [[0, 1], [2, 0]]}
    pixels = bytes.fromhex("AABBCC0012345680010203FFAABBCC00")
    assert pixel_grid.pixel_grid_rgba(grid) == pixels
    expected = b"".join((b"".join(bytes.fromhex(grid["colors"][i][1:]) * 2 for i in row)) * 2
                        for row in grid["pixels"])
    assert pixel_grid.pixel_grid_rgba(grid, 2) == expected
    assert pixel_grid.pixel_grid_rgba(grid, 2, scanlines=True) == b"".join(
        b"\x00" + expected[i:i+16] for i in range(0, len(expected), 16))
    assert studio.studio_png_decode(pixel_grid.pixel_grid_png(grid, 2)) == (4, 4, expected)
    assert grid["pixels"] == [[0, 1], [2, 0]]
    for scale in (0, 65, True, 1.5):
        with pytest.raises(ValueError):
            pixel_grid.pixel_grid_rgba(grid, scale)
    with pytest.raises(ValueError):
        pixel_grid.pixel_grid_rgba(grid, scanlines=1)
    node26() or pytest.skip("run_node requires Node 26+")
    script = r"""const P=require('./js/pixel-grid.js'),g=JSON.parse(process.argv[2]);
const error=f=>{try{f();return false}catch(e){return true}};
console.log(JSON.stringify({plain:Array.from(P.pixelGridRGBA(g)),scaled:Array.from(P.pixelGridRGBA(g,2)),
 scan:Array.from(P.pixelGridRGBA(g,2,true)),bad:[error(()=>P.pixelGridRGBA(g,17)),error(()=>P.pixelGridRGBA(g,1,1))]}))"""
    out = json.loads(node_js(script, json.dumps(grid)).stdout)
    assert bytes(out["plain"]) == pixels
    assert bytes(out["scaled"]) == expected
    assert bytes(out["scan"]) == pixel_grid.pixel_grid_rgba(grid, 2, scanlines=True)
    assert out["bad"] == [True, True]


def test_page_spells_keep_the_browser_alphabet_and_space_policy():
    from pswlib import cacherecycle as cache

    raw = bytes(range(256))
    for kind in (64, 128, 4096, "kana"):
        chars = partslib._spell_kinds(kind) if kind == "kana" else kind
        with patch.object(cache, "spell", wraps=cache.spell) as write, patch.object(cache, "unspell", wraps=cache.unspell) as read:
            text = partslib.spell_text(raw, kind)
            assert partslib.spell_bytes("　 " + text, kind) == raw
            assert write.call_count == read.call_count == 1
        assert cache.spell(raw, chars) == text
        assert cache.unspell(text, chars) == raw
        with pytest.raises(ValueError, match="じゅもん"):
            partslib.spell_bytes("\u00a0" + text, kind)
    with pytest.raises(ValueError, match="kinds"):
        partslib.spell_text(raw, "abcd")


def test_image_digest_uses_shared_codecs_and_btk_sampling():
    from pswlib import cacherecycle as cache, rgba

    pixels = bytes((255, 0, 0, 0, 0, 0, 255, 255)) * 2
    source = (2, 2, pixels)
    expected = cache.png_encode(*source)
    with patch.object(cache, "png_encode", wraps=cache.png_encode) as encode:
        png = studio.studio_png_encode(*source)
        assert png == expected
        encode.assert_called_once_with(*source)
    with patch.object(cache, "png_decode", wraps=cache.png_decode) as decode:
        assert studio.studio_png_decode(png) == source
        decode.assert_called_once_with(png, max_pixels=4_194_304)
    with patch.object(cache, "resize_pixels", wraps=cache.resize_pixels) as resize:
        assert studio.studio_png_decode(guidelib.home_screen_icon(png, 1)) == (1, 1, bytes([255]) * 4)
        resize.assert_called_once_with(*source, 1, opaque=True, nearest=True)
    with patch.object(rgba, "tile", wraps=rgba.tile) as tile, patch.object(rgba, "metrics", wraps=rgba.metrics) as metrics:
        thumbnail = image_tools.image_thumbnail(source, 1, 2)
        assert thumbnail == (1, 2, bytes((128, 0, 128, 128)) + bytes([255]) * 4)
        assert image_tools.image_error(thumbnail, thumbnail)["exact_rgba_pixels"] == 2
        assert tile.call_count == metrics.call_count == 1
    for data in (pixels, bytearray(pixels)):
        original = bytes(data)
        image = (2, 2, data)
        for height, expected_pixels in ((1, pixels[:8]), (2, pixels), (3, pixels + b"\xff" * 8)):
            assert image_tools.image_thumbnail(image, 2, height) == (2, height, expected_pixels)
        transparent = (1, 1, bytes((255, 0, 0, 0)))
        other = (1, 1, bytes((0, 255, 0, 0)))
        assert image_tools.image_error(transparent, other) == {"rgb_mae": 0.0, "rgb_rmse": 0.0, "alpha_mae": 0.0,
                                                     "exact_rgba_pixels": 0, "pixels": 1}
        assert bytes(data) == original
    assert image_tools.image_thumbnail(source, 2, 2)[2] is pixels
    mutable = bytearray(pixels)
    snapshot = image_tools.image_thumbnail((2, 2, mutable), 2, 2)[2]
    mutable[0] ^= 255
    assert type(snapshot) is bytes and snapshot == pixels
    for invalid in (pixels[:-1], pixels + b"\x00"):
        with pytest.raises(ValueError):
            image_tools.image_thumbnail((2, 2, invalid), 2, 2)
    with pytest.raises(ValueError):
        image_tools.image_thumbnail((2, 2, pixels[:-1]), 1, 1)
    with pytest.raises(ValueError):
        image_tools.image_error(source, (1, 4, pixels))



# 🟦 #711 Phase 3 review: the reachable paths of pswlib/pixel_grid.py that no test ran, and the pixel-grid fill of _JSModules.


def _sym(rows):
    return [[1 if c == "#" else 0 for c in row] for row in rows]


def _widths(widths):
    size = max(widths) + 4
    grid = [[0] * size for _ in range(size)]
    top = (size - len(widths)) // 2
    for i, w in enumerate(widths):
        left = (size - w) // 2
        grid[top + i][left:left + w] = [1] * w
    return grid


def _png(width, height, mode="RGBA", **save):
    import io
    from PIL import Image
    out = io.BytesIO()
    Image.new(mode, (width, height), 1 if mode == "P" else (200, 30, 30, 255)[:len(mode)]).save(out, "PNG", **save)
    return out.getvalue()


def test_base64_bytes_for_chars_refuses_what_is_not_a_nonnegative_int():
    for bad in (-1, 1.5, True, "8", None):
        with pytest.raises(ValueError, match="nonnegative integer"):
            pixel_grid.base64_bytes_for_chars(bad)
    assert pixel_grid.base64_bytes_for_chars(0) == 0
    assert pixel_grid.base64_bytes_for_chars(8) == 6
    assert pixel_grid.base64_bytes_for_chars(8, True) == 0          # the data URI prefix takes more than 8 characters


def test_pixel_grid_validate_and_resize_accept_256_cells_a_side():
    grid = {"schema": pixel_grid.PIXEL_GRID_SCHEMA, "width": 256, "height": 1, "colors": ["#00000000", "#ff0000ff"],
            "pixels": [[i % 2 for i in range(256)]]}
    assert pixel_grid.pixel_grid_validate(grid)["width"] == 256
    wide = pixel_grid.pixel_grid_resize({**grid, "width": 2, "pixels": [[0, 1]]}, 256, 256)
    assert (wide["width"], wide["height"], len(wide["pixels"][0])) == (256, 256, 256)
    for bad in ({**grid, "width": 257, "pixels": [[0] * 257]},):
        with pytest.raises(studio.StudioError):
            pixel_grid.pixel_grid_validate(bad)
    with pytest.raises(studio.StudioError):
        pixel_grid.pixel_grid_resize(grid, 257, 1)


def test_procedural_mask_builders_stop_after_their_variants():
    assert pixel_grid._pg_triangle(16, 1) is None                  # the triangle has one variant
    for build in (pixel_grid._pg_diamond, pixel_grid._pg_circle, pixel_grid._pg_rock):
        assert build(16, 9) is not None and build(16, 10) is None
    assert pixel_grid._pg_center([[0, 0], [0, 0]]) == [[0, 0], [0, 0]]   # an empty grid stays as it is


def test_procedural_silhouette_gives_up_when_no_variant_is_clean(monkeypatch):
    monkeypatch.setattr(pixel_grid, "pixel_grid_mask_problem", lambda name, grid: "jagged edge")
    with pytest.raises(ValueError, match="triangle cannot be drawn cleanly at size 16: jagged edge"):
        pixel_grid.pixel_grid_silhouette("triangle", 16)          # variant 1 is None: the triangle stops there
    with pytest.raises(ValueError, match="cloud cannot be drawn cleanly at size 16: jagged edge"):
        pixel_grid.pixel_grid_silhouette("cloud", 16)             # the cloud tries all 60 variants
    with pytest.raises(ValueError, match="unknown mask"):
        pixel_grid.pixel_grid_silhouette("star", 16)


@pytest.mark.parametrize("name, rows, reason", [
    ("cloud", ["....."] * 5, "empty"),
    ("cloud", ["..#.."] * 5, "no transparent margin"),
    ("cloud", [".......", "..#.#..", "...#...", "..#.#..", "......."], "not 4-connected"),
    ("cloud", [".......", "..##...", "..###..", "...##..", "......."], "not left-right symmetric"),
    ("circle", [".......", "..###..", ".#####.", ".#####.", "..###..", "..###..", "......."], "not top-bottom symmetric"),
    ("triangle", [".......", "..###..", ".##.##.", ".#####.", "..###..", "......."], "column has a gap"),
    ("triangle", [".......", ".##.##.", ".#####.", ".#####.", "..###..", "......."], "row has a gap"),
    ("triangle", ["........", "...##...", "...##...", "..####..", ".######.", "........"], "jagged edge"),
    ("triangle", None, "jagged edge"),
])
def test_pixel_grid_mask_problem_names_each_refusal(name, rows, reason):
    grid = _widths([2, 4, 10, 12, 14]) if rows is None else _sym(rows)   # None: steps of 1 then 3, a jump more than twice the last
    assert pixel_grid.pixel_grid_mask_problem(name, grid) == reason


def test_pixel_grid_mask_problem_checks_each_mask_shape():
    drawn = {mask: pixel_grid.pixel_grid_silhouette(mask, 24 if mask == "cloud" else 16) for mask in pixel_grid.PIXEL_GRID_MASKS}
    assert pixel_grid.pixel_grid_mask_problem("triangle", drawn["diamond"]) == "not a triangle"
    assert pixel_grid.pixel_grid_mask_problem("diamond", drawn["circle"]) == "not a diamond"
    assert pixel_grid.pixel_grid_mask_problem("circle", drawn["diamond"]) == "not round"
    assert pixel_grid.pixel_grid_mask_problem("rock", drawn["circle"]) == "not a rock"
    assert pixel_grid.pixel_grid_mask_problem("cloud", drawn["circle"]) == "not a cloud"
    for mask, grid in drawn.items():
        assert pixel_grid.pixel_grid_mask_problem(mask, grid) is None


def test_pixel_grid_render_refuses_unknown_palette_and_draws_highlight():
    with pytest.raises(ValueError, match="unknown palette or effect"):
        pixel_grid.pixel_grid_render("cloud", "C99", "normal", 16)
    with pytest.raises(ValueError, match="unknown palette or effect"):
        pixel_grid.pixel_grid_render("cloud", "C01", "glow", 16)
    art = pixel_grid.pixel_grid_render("cloud", "C01", "highlight", 16)
    assert 3 in {v for row in art["pixels"] for v in row} and art["effect"] == "highlight"


def test_photo_grid_convert_refuses_bad_arguments_and_large_inputs():
    png = _png(8, 8)
    for kwargs, message in ((dict(size=7), "size must be"), (dict(fit="stretch"), "fit must be"),
                            (dict(palette="ZZ"), "unknown palette"), (dict(colors=0), "colors must be"),
                            (dict(colors=17), "colors must be")):
        with pytest.raises(ValueError, match=message):
            pixel_grid.photo_grid_convert(png, **{"size": 8, **kwargs})
    with pytest.raises(ValueError, match="input exceeds 10 bytes"):
        pixel_grid.photo_grid_convert(png, size=8, max_bytes=10)
    big = _png(40, 40)
    with pytest.raises(ValueError, match="image has 1600 pixels; limit is 100"):
        pixel_grid.photo_grid_convert(big, size=8, max_pixels=100)


def test_photo_grid_convert_reads_png_pillow_reads_and_other_formats():
    import base64
    import io
    from PIL import Image
    palette_png = _png(12, 10, "P")                                # not 8-bit RGBA: the stdlib reader refuses, Pillow reads it
    with pytest.raises(ValueError):
        studio.studio_png_decode(palette_png)
    assert pixel_grid.photo_grid_convert(palette_png, size=8)["source"] == {"width": 12, "height": 10}
    for fmt in ("JPEG", "WEBP"):
        out = io.BytesIO()
        Image.new("RGB", (20, 12), (10, 200, 30)).save(out, fmt)
        assert pixel_grid.photo_grid_convert(out.getvalue(), size=8)["source"] == {"width": 20, "height": 12}
        with pytest.raises(ValueError, match="image has 240 pixels; limit is 10"):
            pixel_grid.photo_grid_convert(out.getvalue(), size=8, max_pixels=10)
    with pytest.raises(ValueError, match="unrecognized or unsupported image format"):
        pixel_grid._pg_decode_image_rows(b"GIF89a" + bytes(30), 1000)
    with pytest.raises(ValueError, match="unsupported image"):
        pixel_grid.photo_grid_convert(base64.b64encode(b"GIF89a" + bytes(30)).decode(), size=8)


def test_photo_grid_convert_says_when_pillow_is_needed(monkeypatch):
    import io
    from PIL import Image
    out = io.BytesIO()
    Image.new("RGB", (20, 12), (10, 200, 30)).save(out, "JPEG")
    monkeypatch.setitem(sys.modules, "PIL", None)                  # the optional Pillow is missing
    with pytest.raises(ValueError, match="needs the optional Pillow package"):
        pixel_grid.photo_grid_convert(out.getvalue(), size=8)


def test_median_cut_splits_at_half_the_weight_and_photo_grid_quantizes():
    assert pixel_grid._pg_median_cut([((0, 0, 0), 10), ((50, 0, 0), 1), ((100, 0, 0), 1)], 2) == [(0, 0, 0), (75, 0, 0)]
    assert pixel_grid._pg_median_cut([((7, 7, 7), 3)], 4) == [(7, 7, 7)]   # one color cannot split
    png = pixel_grid.pixel_grid_png(pixel_grid.pixel_grid_render("cloud", "C01", "outline", 16), 2)
    for colors in (1, 2, 16):
        art = pixel_grid.photo_grid_convert(png, size=16, colors=colors)
        assert art["quantize"] == "median_cut" and len(art["colors"]) <= colors + 1


def _run_fresh(body):
    """A new interpreter, so no earlier read has filled pixel-grid.js."""
    code = "\n".join([
        "import json, pysaiyanweboo as u",
        "from pswlib import sources as sourceslib",
        "from pswlib import pixel_grid",
        "want = 'export const PIXEL_GRID_SCHEMA=' + json.dumps(pixel_grid.PIXEL_GRID_SCHEMA) + ';'",
        "assert '__PIXEL_GRID_SCHEMA__' in dict.get(sourceslib._JS, 'pixel-grid.js')",
        body,
    ])
    done = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr


def test_js_modules_writes_the_pixel_grid_schema_in():
    _run_fresh("modules = sourceslib.js_modules()\n"
               "assert want in modules['pixel-grid.js'] and '__PIXEL_GRID_SCHEMA__' not in modules['pixel-grid.js']")


def test_js_getitem_writes_the_pixel_grid_schema_in():
    _run_fresh("direct = sourceslib._JS['pixel-grid.js']\n"
               "assert want in direct and '__PIXEL_GRID_SCHEMA__' not in direct\n"
               "assert sourceslib._JS.get('pixel-grid.js') == direct and dict.items(sourceslib._JS) is not None")


def test_js_modules_keeps_its_docstring():
    assert sourceslib.js_modules.__doc__.startswith("Every browser module by file name")
