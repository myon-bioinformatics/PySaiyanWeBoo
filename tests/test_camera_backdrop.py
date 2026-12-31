"""📷 The camera backdrop: host stage over a local-only camera, WebXR probed, never entered."""
import re
import unittest

from pswlib.camera_backdrop import camera_backdrop_html
from pswlib.sources import js_source
from support import node26, node_js


def script_of(page):
    scripts = re.findall(r"<script>(.*?)</script>", page, re.S)
    assert len(scripts) == 1
    return scripts[0]


class CameraBackdropTests(unittest.TestCase):
    def test_stage_video_and_toggle_are_drawn(self):
        page = camera_backdrop_html(stage_html='<div id="model-view"></div>',
                                    words={"on": "📷 <カメラ>"})
        self.assertIn('id="camera-backdrop"', page)
        self.assertIn("<video muted autoplay playsinline hidden", page)
        self.assertLess(page.index("<video"), page.index('id="model-view"'))   # video behind the host stage
        self.assertIn('aria-pressed="false">📷 &lt;カメラ&gt;</button>', page)
        self.assertIn('role="status" aria-live="polite"', page)
        self.assertIn("object-fit:cover", page)

    def test_script_stays_local_and_only_probes_webxr(self):
        script = script_of(camera_backdrop_html(facing="user"))
        source = js_source("camera-session.js")
        self.assertIn(source.replace("export function cameraSession", "function cameraSession", 1), script)
        self.assertEqual(script.count("getUserMedia({"), 1)
        self.assertIn('getUserMedia({audio:false,video:{facingMode:{ideal:facing}', source)
        self.assertIn('"user"', script)
        self.assertIn("track.stop()", source)
        for event in ("pagehide","visibilitychange","ui-view-loading","ui-chrome-view","ended"):
            self.assertIn(f'"{event}"', source)
        self.assertIn('video.hidden=!visible',source)
        self.assertIn('mine!==token',source)
        chrome=js_source("chrome.js")
        self.assertEqual(chrome.count("getUserMedia({"),1)
        self.assertIn("cameraSession({root:spell",chrome)
        self.assertNotIn("spellShow(spell,video)",chrome)
        self.assertIn("canvas.width=0;canvas.height=0",chrome)
        self.assertIn('isSessionSupported?.("immersive-ar")', script)
        for forbidden in ("requestSession", "fetch(", "MediaRecorder", "localStorage", "sendBeacon", "drawImage", "getImageData", "WebSocket"):
            self.assertNotIn(forbidden, script)

    @unittest.skipUnless(node26(), "Node 26 for the script syntax check")
    def test_script_is_valid_javascript(self):
        # The IIFE touches document at once, so syntax-check it without running it.
        script = script_of(camera_backdrop_html())
        node_js(f"new Function({script!r}); console.log('ok')")

    @unittest.skipUnless(node26(), "Node 26 for shared point adapter")
    def test_tracker_adapter_uses_the_existing_hand_transaction(self):
        code = js_source("hand.js").replace("export ", "") + r"""
const assert=require("node:assert/strict"), calls=[];
const tool={grab:p=>{calls.push(["grab",p.x]);return p.x<100},move:p=>calls.push(["move",p.x]),drop:p=>calls.push(["drop",p.x]),cancel:()=>calls.push(["cancel"]),spread:()=>{}};
const one=hand(tool), api=trackedHand(one,{project:p=>({x:p.x*320,y:p.y*320})});
const sample=(timestamp,holding,x=.2,confidence=1)=>api.sample({timestamp,holding,x,y:.3,confidence});
sample(0,true);assert.deepEqual(calls,[]);
api.start();sample(1,true);sample(2,true);assert.deepEqual(calls,[]);
sample(3,false);sample(4,false);sample(5,true);sample(6,true);sample(7,true,.4);
sample(8,false,.4);assert.equal(one.held,true);sample(9,false,.4);
assert.deepEqual(calls.splice(0),[["grab",64],["move",128],["move",128],["drop",128]]);
sample(10,true);sample(11,true);sample(12,true,.3,.1);sample(13,true);sample(14,true);
assert.deepEqual(calls.splice(0),[["grab",64],["cancel"]]);
sample(15,false);sample(16,false);sample(17,true);sample(18,true);api.tick(500);sample(501,false);
assert.deepEqual(calls.splice(0),[["grab",64],["cancel"]]);
sample(502,false);sample(503,true);sample(504,true);api.stop();
assert.deepEqual(calls.splice(0),[["grab",64],["cancel"]]);
sample(505,false);assert.deepEqual(calls,[]);
api.start();sample(506,false,.9);sample(507,false,.9);sample(508,true,.9);sample(509,true,.9);
assert.deepEqual(calls.splice(0),[["grab",288]]);assert.equal(one.held,false);
one.down(1,{x:10,y:10},510);api.stop();assert.equal(one.held,true);one.cancel();
assert.deepEqual(calls.splice(0),[["grab",10],["cancel"]]);
api.start();sample(511,false);sample(512,false);sample(513,true);sample(514,true);sample(515,true,.9);
assert.deepEqual(calls.splice(0),[["grab",64],["cancel"]]);assert.equal(one.held,false);
const malformed=trackedHand(one,{project:()=>{throw Error("bad calibration")}});malformed.start();
malformed.sample({timestamp:1,confidence:1,holding:false,x:.2,y:.3});
assert.deepEqual(calls,[]);
assert.throws(()=>trackedHand(one,{project:p=>p,maximumJump:0}),TypeError);
"""
        node_js(code)

    def test_refuses_broken_specs(self):
        for kwargs in ({"element_id": "x<style>"}, {"element_id": ""}, {"facing": "sideways"},
                       {"words": {"nope": "x"}}, {"words": {"on": "  "}}, {"stage_html": 3}):
            with self.assertRaises(ValueError, msg=repr(kwargs)):
                camera_backdrop_html(**kwargs)


if __name__ == "__main__":
    unittest.main()
