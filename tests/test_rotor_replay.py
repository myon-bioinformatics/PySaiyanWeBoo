"""Rotation UI consumes given samples; the Web Animation clock is native."""
import copy
import json
import unittest

from pswlib.rotor_replay import rotor_replay_html
from test_pyramid_sort_wave import Fragment
from support import node26, node_js


def rows(damped):
    return [
        {"time_s": 0, "angle_rad": 0, "omega_rad_s": 3, "kinetic_energy_j": 4, "energy_lost_j": 0, "loss_power_w": int(damped)},
        {"time_s": 1, "angle_rad": 2 if damped else 3, "omega_rad_s": 1 if damped else 3,
         "kinetic_energy_j": 1 if damped else 4, "energy_lost_j": 3 if damped else 0, "loss_power_w": int(damped)},
        {"time_s": 2, "angle_rad": 3 if damped else 6, "omega_rad_s": 0.5 if damped else 3,
         "kinetic_energy_j": 0.5 if damped else 4, "energy_lost_j": 3.5 if damped else 0, "loss_power_w": int(damped)},
    ]


def fixture():
    return {"schema": "aoi-rotor-replay/1", "models": [
        {"assumptions": {"id": name, "inertia_kg_m2": 1},
         "cases": [{"id": case, "inertia_kg_m2": 1, "drag_b": int(case != "ideal"), "duration_s": 2,
                    "energy0_j": 4, "rows": rows(case != "ideal")} for case in ("ideal", "near", "damped", "fast")]}
        for name in ("ball", "spinner", "custom")]}


def parts(page):
    frag = Fragment()
    frag.feed(page)
    record, = (text for attrs, text in frag.scripts if "data-rotor-record" in attrs)
    script, = (text for attrs, text in frag.scripts if not attrs)
    return frag, json.loads(record), script


class RotorReplayTests(unittest.TestCase):
    def test_records_and_labels_are_escaped(self):
        record = fixture()
        p = rotor_replay_html(record=record, title="<fixture>", words={"ball": "</script>"})
        frag, data, script = parts(p)
        self.assertIn('aria-label="&lt;fixture&gt;"', p)
        self.assertIn("&lt;/script&gt;", p)
        self.assertEqual(data["words"]["ball"], "</script>")
        self.assertEqual(data["data"]["ball"]["ideal"]["rows"], record["models"][0]["cases"][0]["rows"])
        for forbidden in ("requestAnimationFrame", "setTimeout", "setInterval", "fetch(", "Math.exp"):
            self.assertNotIn(forbidden, script)
        self.assertIn("art.animate", script)
        self.assertEqual(p.count('data-ui-operation-bar role="group"'), 1)
        self.assertEqual(p.count("data-rotor-play"), 1)
        self.assertEqual(p.count("data-rotor-restart"), 1)
        self.assertIn("floatControls(playing)", script)
        self.assertEqual(script.count("function bindOperationBar"), 1)
        self.assertIn('value="golden"', p)
        self.assertIn("120", p)
        self.assertIn("Golden ratio changes the artwork only", p)
        designed = rotor_replay_html(record=record, title="host", show_title=False, design=True)
        self.assertNotIn("<strong>host</strong>", designed)
        self.assertIn("<details data-rotor-appearance>", designed)
        self.assertLess(designed.index("data-rotor-play"), designed.index("data-rotor-art>"))
        self.assertEqual([attrs["data-ui-design-region"] for _, attrs in parts(designed)[0].elements
                          if "data-ui-design-region" in attrs], ["head", "controls", "stage"])

    def test_rejects_broken_source(self):
        for change in (
            lambda d: d.update(schema="other"),
            lambda d: d["models"][1].update(assumptions={"id": "ball", "inertia_kg_m2": 1}),
            lambda d: d["models"][0]["cases"][0].update(drag_b=1),
            lambda d: d["models"][0]["cases"][0]["rows"][1].update(time_s=0),
            lambda d: d["models"][0]["cases"][0]["rows"][1].update(angle_rad=float("nan")),
            lambda d: d["models"][0]["cases"][0]["rows"][1].update(energy_lost_j=-1),
            lambda d: d["models"][0]["cases"][0]["rows"].pop(),
        ):
            data = copy.deepcopy(fixture()); change(data)
            with self.subTest(change=change), self.assertRaises(ValueError):
                rotor_replay_html(record=data)
        with self.assertRaises(ValueError):
            rotor_replay_html(record=fixture(), element_id="x<style>")

    @unittest.skipUnless(node26(), "Node 26 for the deterministic native-animation adapter")
    def test_selection_scrub_pause_end_and_local_image(self):
        _, data, script = parts(rotor_replay_html(record=fixture()))
        node_js(r"""
import assert from "node:assert/strict";
const events = {};
const element = (value = "") => ({value, hidden:false, handlers:{}, attrs:{}, style:{},
  addEventListener(k,f) { this.handlers[k]=f; }, setAttribute(k,v){this.attrs[k]=v;},
  toggleAttribute(k,v){if(v)this.attrs[k]="";else delete this.attrs[k];},
  removeAttribute(k){delete this.attrs[k];delete this[k];}, textContent:""});
const e=Object.fromEntries(["record","art","shape","drag","step","play","restart","custom","file","image",
  "status","ball","spinner","golden","golden-note","text","inertia","drag_b","time","angle","omega","energy","loss","power"].map(k=>[k,element()]));
e.shape.value="ball"; e.drag.value="ideal";e.custom.value="★";
e.record.textContent=process.argv[2]; const host={hidden:false}; const root={isConnected:true,closest(){return host;},dataset:{},querySelector(s){
  return e[s.match(/data-rotor-(?:value=")?([\w_-]+)"?\]/)[1]];}};
globalThis.document={getElementById:()=>root,addEventListener:(k,f)=>events[k]=f};
globalThis.window={addEventListener:(k,f)=>events[k]=f};
const revoked=[];globalThis.URL={createObjectURL:()=>"blob:local",revokeObjectURL:x=>revoked.push(x)};
globalThis.Image=class {naturalWidth=16;naturalHeight=16; async decode(){}};
let animation, calls=0;
e.art.animate=(frames, options)=>{calls++; animation={frames,options,currentTime:0,playState:"running",cancel(){this.playState="idle"},
  pause(){this.playState="paused"},play(){this.playState="running"}};return animation};
Function(process.argv[3])();
assert.equal(e.shape.value,"ball"); assert.equal(animation.playState,"paused");
assert.equal(animation.options.iterations,1); assert.equal(animation.options.duration,2000);
assert.deepEqual(animation.frames.map(x=>[x.offset,x.transform]),[[0,"rotate(0rad)"],[.5,"rotate(3rad)"],[1,"rotate(6rad)"]]);
e.play.handlers.click(); assert.equal(e.play.attrs["aria-pressed"],"true");
animation.currentTime=1100; e.play.handlers.click();assert.equal(e.angle.textContent,"3");assert.equal(animation.currentTime,1000);
e.shape.value="custom"; e.shape.handlers.change(); const ordinary = JSON.stringify(animation.frames);
e.shape.value="golden"; e.shape.handlers.change(); assert.equal(JSON.stringify(animation.frames), ordinary);
assert.equal(e["golden-note"].hidden,false); assert.equal(e.golden.attrs.hidden,undefined);
e.shape.value="ball"; e.shape.handlers.change(); assert.equal(e["golden-note"].hidden,true);
e.drag.value="damped"; e.drag.handlers.change(); assert.equal(calls,5);assert.equal(e.angle.textContent,"0");
e.step.value="2";e.step.handlers.input();assert.equal(e.angle.textContent,"3");assert.equal(e.loss.textContent,"3.5");
e.play.handlers.click();assert.equal(e.angle.textContent,"0");
animation.currentTime=2000;animation.playState="finished";animation.onfinish();assert.equal(root.dataset.rotorSample,"2");
e.restart.handlers.click(); assert.equal(root.dataset.rotorSample,"0");
e.shape.value="spinner";e.shape.handlers.change();assert.ok("hidden" in e.ball.attrs);assert.ok(!("hidden" in e.spinner.attrs));
e.custom.value="<b>猫</b>";e.custom.handlers.input();assert.equal(e.shape.value,"custom");assert.equal(e.text.textContent,"<b>猫</b>");
e.file.files=[{type:"image/svg+xml",size:10}];await e.file.handlers.change();assert.match(e.status.textContent,/Image unavailable/);
e.file.files=[{type:"image/png",size:10}];await e.file.handlers.change();assert.equal(e.image.src,"blob:local");assert.equal(e.image.hidden,false);
e.play.handlers.click();animation.currentTime=1100;events["ui-chrome-view"]();
assert.equal(animation.playState,"running");assert.equal(e.play.attrs["aria-pressed"],"true");
root.isConnected=false;events["ui-chrome-view"]();
assert.equal(animation.playState,"paused");assert.equal(animation.currentTime,1000);
assert.equal(root.dataset.rotorSample,"1");assert.equal(e.play.attrs["aria-pressed"],"false");
assert.equal(e.image.src,"blob:local");assert.deepEqual(revoked,[]);
root.isConnected=true;events["ui-chrome-view"]();
assert.equal(animation.playState,"paused");e.play.handlers.click();assert.equal(animation.playState,"running");
host.hidden=true;events["ui-chrome-view"]();assert.equal(animation.playState,"paused");host.hidden=false;
assert.equal(e.image.src,"blob:local");assert.deepEqual(revoked,[]);
e.custom.value="●";e.custom.handlers.input();assert.deepEqual(revoked,["blob:local"]);
assert.equal(e.image.hidden,true);
e.play.handlers.click();animation.currentTime=1500;events["ui-view-loading"]();assert.equal(animation.playState,"paused");
""", json.dumps(data), script)


if __name__ == "__main__":
    unittest.main()
