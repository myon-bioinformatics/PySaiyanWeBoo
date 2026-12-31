"""The shared camera is detached and hidden; no live video rendering."""
import unittest

from pswlib.sources import js_source
from support import node26, node_js


class CameraSessionTests(unittest.TestCase):
    def test_script_is_shared_and_keeps_raw_camera_out_of_dom(self):
        source=js_source("camera-session.js")
        chrome=js_source("chrome.js")
        self.assertIn(source.replace("export function cameraSession","function cameraSession",1).split("\n",1)[1].strip(),chrome)
        self.assertEqual(chrome.count("getUserMedia({"),1)
        self.assertIn('getUserMedia({audio:false,video:{facingMode:{ideal:facing}',source)
        self.assertIn('video.hidden=true',source)
        self.assertIn('!video.isConnected',source)
        self.assertIn("track.stop()",source)
        for event in ("pagehide","visibilitychange","ui-view-loading","ui-chrome-view","ended"):
            self.assertIn(f'"{event}"',source)
        self.assertIn('mine!==token',source)
        self.assertIn("cameraSession({root:spell",chrome)
        self.assertNotIn("spellShow(spell,video)",chrome)
        self.assertIn("canvas.width=0;canvas.height=0",chrome)
        for forbidden in ("requestSession","fetch(","MediaRecorder","localStorage","sendBeacon","drawImage","getImageData","WebSocket","appendChild(","prepend("):
            self.assertNotIn(forbidden,source)
        self.assertNotIn("video.hidden=false",source)

    @unittest.skipUnless(node26(),"Node 26 for syntax and invalid options")
    def test_refuses_visible_camera_and_invalid_options(self):
        script=js_source("camera-session.js").replace("export function","function",1)
        node_js(script+"""
const assert=require('node:assert/strict'),root={ownerDocument:{}};
for(const value of [{root,visible:true},{root,video:{}},{root,facing:'other'},{root,width:0},{root,changed:0}])
 assert.throws(()=>cameraSession(value),TypeError);
""")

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



if __name__ == "__main__":
    unittest.main()
