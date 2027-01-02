"""The shared camera is detached and hidden; no live video rendering."""
import re
import unittest

from pswlib.sources import js_source
from support import node26, node_js


class CameraSessionTests(unittest.TestCase):
    @unittest.skipUnless(node26(),"Node 26 for opt-in pen, scroll and passive cursor")
    def test_gesture_modes_use_existing_pen_transaction_and_scope_scroll(self):
        node_js(js_source("hand.js").replace("export ", "") + r"""

const assert=require("node:assert/strict");
let tests=0;function check(f){f();tests++}
function fixture(){const calls=[],tool={grab(p){calls.push(["grab",p.x,p.y]);return true},move(p){calls.push(["move",p.x,p.y])},drop(p){calls.push(["drop",p.x,p.y])},cancel(){calls.push(["cancel"])}};let active=true,t=0;
 const api=gestureHand(hand(tool),{project:p=>({x:p.x*100,y:p.y*100}),active:()=>active,scroll:p=>calls.push(["scroll",p.dy])});
 const s=(mode,x=.4,y=.5,finger=8,confidence=.9,dt=33)=>api.sample({timestamp:t+=dt,confidence,mode,finger,x,y});
 const ready=()=>{s("neutral");s("neutral")};api.start();return {calls,api,s,ready,off(){active=false},get t(){return t}}}
function draw(a,f=8){a.ready();a.s("pen",.4,.5,f);a.s("pen",.41,.51,f);a.s("pen",.42,.52,f)}
for(const finger of [8,12])check(()=>{let a=fixture();draw(a,finger);a.s("neutral",.8,.8);a.s("scroll",.8,.8);assert.deepEqual(a.calls.map(c=>c[0]),["grab","move","move","drop"]);assert.deepEqual(a.calls.at(-1).slice(1),[42,52]);a.s("scroll");a.s("scroll");a.s("scroll",.4,.55);assert.equal(a.calls.length,4)})
for(const finger of [8,12,16,20])check(()=>{const a=fixture();a.ready();a.s("scroll",.4,.5,finger);a.s("scroll",.4,.51,finger);a.s("scroll",.4,.55,finger);assert.deepEqual(a.calls.map(c=>c[0]),["scroll"]);assert.ok(Math.abs(a.calls[0][1]-.04)<1e-8)})
check(()=>{let a=fixture();draw(a);a.api.tick(a.t+33);assert.equal(a.calls.at(-1)[0],"cancel");let old=a.calls.length;a.s("pen");a.s("pen");assert.equal(a.calls.length,old)})
check(()=>{let a=fixture();draw(a);a.s("pen",.42,.52,12);assert.equal(a.calls.at(-1)[0],"cancel")})
check(()=>{let a=fixture();draw(a);a.s("pen",.42,.52,8,.6);assert.equal(a.calls.at(-1)[0],"cancel")})
check(()=>{let a=fixture();draw(a);a.off();a.s("pen");assert.equal(a.calls.at(-1)[0],"cancel")})
check(()=>{let a=fixture();draw(a);a.s("pen",.42,.52,8,.9,0);assert.equal(a.calls.at(-1)[0],"cancel")})
check(()=>{let a=fixture();draw(a);a.s("pen",.42,.52,8,.9,500);assert.equal(a.calls.at(-1)[0],"cancel")})
check(()=>{let a=fixture();draw(a);a.s("pen",.9,.99);assert.equal(a.calls.at(-1)[0],"cancel")})
check(()=>{let a=fixture();draw(a);a.api.stop();assert.equal(a.calls.at(-1)[0],"cancel");a.s("pen");assert.equal(a.calls.at(-1)[0],"cancel")})
check(()=>{let a=fixture();a.ready();a.s("scroll");a.s("scroll");a.s("pen");assert.equal(a.calls.length,0);a.s("pen");a.s("pen");assert.equal(a.calls.length,0)})
check(()=>{let a=fixture();a.ready();a.s("scroll");a.s("scroll");a.api.tick(a.t+33);a.s("scroll");a.s("scroll");a.s("scroll",.4,.6);assert.equal(a.calls.length,0)})
check(()=>{let a=fixture();a.s("scroll");a.s("scroll");a.s("scroll",.4,.61);assert.equal(a.calls.length,0)})
check(()=>{let a=fixture();draw(a);a.s("neutral");a.s("pen");assert.equal(a.calls.at(-1)[0],"cancel")})
console.log(tests+" transaction cases passed")


function pose(extended=[],pinched=null){const p=Array.from({length:21},()=>({x:.5,y:.8}));p[0]={x:.5,y:.83};p[4]={x:.08,y:.76};for(let j=0;j<4;j++){const k=8+4*j,x=.32+j*.11;p[k-3]={x,y:.61};p[k-2]={x,y:.48};p[k-1]={x,y:.46};p[k]={x,y:extended.includes(k)?.24:.70}}
 if(pinched!==null)p[4]={x:p[pinched].x+.01,y:p[pinched].y+.01};return p}
function kind(p,extra={}){return gestureSample(p,{mirror:false,...extra})}
check(()=>{assert.equal(kind(pose([8],8)).mode,"pen");assert.equal(kind(pose([8],8)).finger,8)})
check(()=>{assert.equal(kind(pose([12],12)).mode,"pen");assert.equal(kind(pose([12],12)).finger,12)})
for(const f of [8,12,16,20])check(()=>{let p=kind(pose([f]));assert.equal(p.mode,"scroll");assert.equal(p.finger,f)})
check(()=>{assert.equal(kind(pose()).mode,"neutral")})
check(()=>{assert.equal(kind(pose([8,12])).mode,"neutral")})
check(()=>{let p=pose([8],8);assert.ok(Math.abs(kind(p).x+gestureSample(p,{mirror:true}).x-1)<1e-8)})
check(()=>{let p=pose([8,12]);p[4]={x:.375,y:.24};assert.equal(kind(p),null)})
check(()=>{let p=pose([8],8),a=kind(p);p[4]={x:p[8].x-.15,y:p[8].y};assert.equal(kind(p,{previous:a}).mode,"pen");assert.equal(kind(p),null);p[4]={x:.08,y:.76};assert.equal(kind(p,{previous:a}).mode,"neutral")})
check(()=>{let p=pose([8],8),a=kind(p);assert.equal(kind(pose([12],12),{previous:a}),null)})
check(()=>{let p=pose([8]);p[9].x=NaN;assert.equal(kind(p),null)})
check(()=>{let p=pose([8]);p[8].x=1.1;assert.equal(kind(p),null)})
check(()=>{assert.equal(kind(pose([8]),{aspect:0}),null)})
console.log(tests+" total transaction/classifier cases passed")


const node=()=>({attrs:{},children:[],style:{},isConnected:true,hidden:false,closest:()=>null,setAttribute(k,v){this.attrs[k]=v},removeAttribute(k){delete this.attrs[k]},append(x){this.children.push(x)},replaceChildren(...x){this.children=x}});
const o=node(),doc={hidden:false,createElementNS:node};o.ownerDocument=doc;let active=true;const changes=[];
const c=trackingCursor(o,{active:()=>active,project:p=>({x:p.x*100,y:p.y*100}),changed:s=>changes.push(s)});
assert.equal(o.hidden,true);const shape=o.children[0].children[0],states=new Set();
for(const p of [{holding:true},{holding:false},{mode:"scroll"},{mode:"neutral"}]){const state=c.show({...p,x:.5,y:.4});assert.equal(o.hidden,false);assert.equal(o.style.left,"50px");assert.equal(o.style.top,"40px");assert.equal(o.style.pointerEvents,"none");assert.equal(shape.attrs.stroke,"currentColor");assert.equal(o.attrs["aria-hidden"],"true");states.add(shape.attrs.d);assert.equal(state,c.state)}
assert.equal(states.size,4);c.show({mode:"neutral",x:.55,y:.4});assert.deepEqual(changes,["pinch","release","scroll","neutral"]);active=false;assert.equal(c.show({holding:true,x:.4,y:.4}),null);assert.equal(o.hidden,true);c.clear();assert.deepEqual(changes,["pinch","release","scroll","neutral",null]);active=true;c.show({holding:true,x:.4,y:.4});c.clear();assert.equal(o.hidden,true);doc.hidden=true;assert.equal(c.show({holding:true,x:.4,y:.4}),null);doc.hidden=false;o.isConnected=false;assert.equal(c.show({holding:true,x:.4,y:.4}),null);
console.log("4 distinct currentColor paths and loss/route/hidden/detached suppression passed")

""")

    @unittest.skipUnless(node26(),"Node 26 for opt-in hand camera identity")
    def test_opt_in_gestures_keep_canonical_camera_identity_and_cancellation(self):
        code = js_source("hand.js").replace("export ", "") + r"""

const assert=require("node:assert/strict"),fakes=[];
const performance={now:()=>clock},document={};let clock=0;
const setTimeout=run=>{fakes.push(run);return fakes.length},clearTimeout=()=>{};
let live=false,tell;
const cameraSession=options=>{tell=options.changed;return{async start(){live=true;tell("live");return true},stop(){if(live){live=false;tell("idle")}},dispose(){},
 get state(){return live?"live":"idle"},get source(){return live?{videoWidth:640,videoHeight:480}:null}}};

""" + re.sub(r"^import .*$", "", js_source("marker-camera.js"), flags=re.M).replace("export ", "") + r"""

function pose(extended=[],pinched=null){const p=Array.from({length:21},()=>({x:.5,y:.8}));p[0]={x:.5,y:.83};p[4]={x:.08,y:.76};for(let j=0;j<4;j++){const k=8+4*j,x=.32+j*.11;p[k-3]={x,y:.61};p[k-2]={x,y:.48};p[k-1]={x,y:.46};p[k]={x,y:extended.includes(k)?.24:.70}}
 if(pinched!==null)p[4]={x:p[pinched].x+.01,y:p[pinched].y+.01};return p}

let frame=null;const calls=[],marks=[],tool={grab(p){calls.push("grab");return true},move(){calls.push("move")},drop(){calls.push("drop")},cancel(){calls.push("cancel")}};
const adapter=gestureHand(hand(tool),{project:p=>({x:p.x*100,y:p.y*100}),active:()=>true,scroll:p=>calls.push("scroll")});
const det=(...rows)=>({landmarks:rows.map(row=>row[1]),handedness:rows.map(row=>[{categoryName:row[0],score:row[2]??.9}])});
const eye=handCamera({root:{ownerDocument:document},detect:()=>frame,tracker:adapter,gestures:true,mirror:false,seen:p=>marks.push(p?.mode??null)});
const step=(f)=>{frame=f;clock+=33;fakes.pop()();fakes.length=Math.min(fakes.length,1)};
const left=p=>det(["Left",p]),neutral=()=>left(pose()),pinch=(f)=>left(pose([f],f));
(async()=>{
 frame=neutral();assert.equal(await eye.start(),true);step(neutral());step(pinch(8));step(pinch(8));assert.deepEqual(calls,["grab"]);step(det(["Right",pose()]));assert.equal(calls.at(-1),"cancel");assert.equal(marks.at(-1),null);
 step(pinch(12));step(pinch(12));assert.equal(calls.filter(x=>x==="grab").length,1);
 step(neutral());step(neutral());step(pinch(12));step(pinch(12));assert.equal(calls.filter(x=>x==="grab").length,2);
 step(neutral());step(neutral());assert.equal(calls.at(-1),"drop");
 step(neutral());step(neutral());step(left(pose([8])));step(left(pose([8])));let p=pose([8]);p[8].y=.20;step(left(p));assert.equal(calls.at(-1),"scroll");
 step(det(["Left",pose([8])],["Right",pose([8])]));assert.equal(marks.at(-1),null);
 eye.stop();assert.equal(eye.state,"idle");assert.throws(()=>handCamera({root:{ownerDocument:document},detect:()=>null,tracker:[adapter,adapter],gestures:true}),TypeError);
 console.log("camera identity + opt-in synthetic path passed");
})().catch(error=>{console.error(error);process.exit(1)});

"""
        node_js(code)

    def test_script_is_shared_and_keeps_raw_camera_out_of_dom(self):
        source=js_source("camera-session.js")
        chrome=js_source("chrome.js")
        self.assertIn(source.replace("export function cameraSession","function cameraSession",1).split("\n",1)[1].strip(),chrome)
        self.assertEqual(chrome.count("getUserMedia({"),1)
        self.assertIn('getUserMedia({audio:false,video:{facingMode:strictFacing?{exact:facing}:{ideal:facing}',source)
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

    @unittest.skipUnless(node26(), "Node 26 for raw QR frame lifetime")
    def test_camera_scan_clears_raw_frame_before_async_validation(self):
        import json
        chrome=js_source("chrome.js")
        sample=chrome.split("if(video.videoWidth){",1)[1].split("// A decoded candidate",1)[0]
        node_js("const SOURCE="+json.dumps(sample)+";\n"+r"""
const assert=require('node:assert/strict');
const scan=new Function('kit','video','canvas','framePixels',SOURCE+'\nreturn text;');
for(const mode of ['code','blank','read error','frame error']){
 const canvas={width:0,height:0},video={videoWidth:640,videoHeight:480};
 let reads=0,frames=0;
 const pixels=(source,w,h,out)=>{assert.equal(source,video);assert.equal(out,canvas);frames++;out.width=w;out.height=h;
  if(mode==='frame error')throw Error('frame error');return {width:w,height:h};};
 const kit={readQR(frame){reads++;assert.deepEqual(frame,{width:640,height:480});assert.equal(canvas.width,640);
  if(mode==='read error')throw Error('read error');return mode==='code'?'decoded':null;}};
 if(mode.endsWith('error'))assert.throws(()=>scan(kit,video,canvas,pixels),new RegExp(mode));
 else assert.equal(scan(kit,video,canvas,pixels),mode==='code'?'decoded':null);
 assert.deepEqual([canvas.width,canvas.height],[0,0]);
 assert.equal(frames,1);assert.equal(reads,mode==='frame error'?0:1);
}
""")

    @unittest.skipUnless(node26(),"Node 26 for syntax and invalid options")
    def test_refuses_visible_camera_and_invalid_options(self):
        script=js_source("camera-session.js").replace("export function","function",1)
        node_js(script+"""
const assert=require('node:assert/strict'),root={ownerDocument:{}};
for(const value of [{root,visible:true},{root,video:{}},{root,facing:'other'},{root,width:0},{root,changed:0},{root,strictFacing:'true'},{root,strictFacing:null}])
 assert.throws(()=>cameraSession(value),TypeError);
""")

    @unittest.skipUnless(node26(),"Node 26 for exact camera facing and lifecycle")
    def test_explicit_camera_facing_never_uses_another_or_unknown_side(self):
        """The real shared owner and hand adapter, a synthetic MediaStream boundary only."""
        camera = js_source("camera-session.js").replace("export ", "")
        marker = re.sub(r"^import .*$", "", js_source("marker-camera.js"), flags=re.M).replace("export ", "")
        node_js(camera + marker + r"""
const assert=require("node:assert/strict");
global.MutationObserver=class{observe(){}disconnect(){}};
const deferred=()=>{let resolve;const promise=new Promise(r=>resolve=r);return {promise,resolve}};
const makeTrack=(reported,kind="video",readyState="live")=>{
 let stops=0;
 const t=Object.assign(new EventTarget(),{kind,readyState,reported,stop(){stops++;this.readyState="ended"}});Object.defineProperty(t,"stops",{get:()=>stops});
 if(reported!=="missing-method")t.getSettings=()=>t.reported==="throw"?(()=>{throw Error("not readable")})():t.reported==="null"?null:t.reported==="missing-field"?{}:{facingMode:t.reported};
 return t;
};
function fixture(tracks,{waiting,playGate}={}){
 const videoTracks=tracks.filter(t=>t.kind==="video"),audioTracks=tracks.filter(t=>t.kind==="audio");
 const stream={getTracks:()=>tracks,getVideoTracks:()=>videoTracks,getAudioTracks:()=>audioTracks};
 const changes=[],requests=[];let plays=0,attaches=0;
 const video={isConnected:false,videoWidth:640,videoHeight:480,setAttribute(){},pause(){},async play(){plays++;if(playGate)await playGate.promise},set srcObject(v){if(v===stream)attaches++;this.value=v},get srcObject(){return this.value}};
 const doc=Object.assign(new EventTarget(),{hidden:false,createElement:()=>video});
 doc.defaultView=Object.assign(new EventTarget(),{CustomEvent,navigator:{mediaDevices:{async getUserMedia(req){requests.push(req);if(waiting)await waiting.promise;return stream}}}});
 const root={ownerDocument:doc,isConnected:true,closest(){return null},parentElement:null};
 return {root,doc,video,stream,tracks,changes,requests,count:()=>({plays,attaches}),changed:s=>changes.push(s)};
}
const assertStopped=f=>{assert(f.tracks.every(t=>t.stops===1));assert.equal(f.video.srcObject,null)};
(async()=>{
 let count=0;
 for(const [wanted,reports,strict,ok] of [
 ["environment",["environment"],true,true],["user",["user"],true,true],["environment",["user"],true,false],["user",["environment"],true,false],
 ["environment",["missing-method"],true,false],["environment",["missing-field"],true,false],["environment",["null"],true,false],
 ["environment",["throw"],true,false],["environment",["left"],true,false],["environment",["environment","user"],true,false],
 ["environment",["environment","environment"],true,true],["environment",["environment","throw"],true,false],
 ["environment",["user"],undefined,true],["environment",["missing-method"],false,true]]){
   const f=fixture(reports.map(r=>makeTrack(r))),cam=cameraSession({root:f.root,facing:wanted,changed:f.changed,...(strict===undefined?{}:{strictFacing:strict})});
   assert.equal(await cam.start(),ok);assert.equal(Boolean(cam.source),ok);assert.equal(cam.state,ok?"live":"unavailable");
   assert.deepEqual(f.count(),{plays:Number(ok),attaches:Number(ok)});
   assert.deepEqual(f.requests,[{audio:false,video:{facingMode:strict?{exact:wanted}:{ideal:wanted}}}]);
   if(!ok){assertStopped(f);assert(!f.changes.includes("live"))}
   cam.dispose();assertStopped(f);count++;
 }
 for(const tracks of [[makeTrack("environment","video","ended")],[makeTrack("environment"),makeTrack("environment","audio")],[]]){
  const f=fixture(tracks),cam=cameraSession({root:f.root,facing:"environment",strictFacing:true,changed:f.changed});
  assert.equal(await cam.start(),false);assert.deepEqual(f.count(),{plays:0,attaches:0});assertStopped(f);assert(!f.changes.includes("live"));cam.dispose();count++;
 }
 const waiting=deferred(),f=fixture([makeTrack("environment")],{waiting}),cam=cameraSession({root:f.root,facing:"environment",strictFacing:true,changed:f.changed});
 const late=cam.start();cam.stop();waiting.resolve();assert.equal(await late,false);assertStopped(f);assert.deepEqual(f.count(),{plays:0,attaches:0});assert(!f.changes.includes("live"));cam.dispose();count++;
 const playGate=deferred(),g=fixture([makeTrack("environment")],{playGate}),playCam=cameraSession({root:g.root,facing:"environment",strictFacing:true,changed:g.changed});
 const playing=playCam.start();await new Promise(setImmediate);assert.deepEqual(g.count(),{plays:1,attaches:1});g.tracks[0].reported="user";playGate.resolve();assert.equal(await playing,false);assertStopped(g);assert(!g.changes.includes("live"));playCam.dispose();count++;
 const hold=deferred(),j=fixture([makeTrack("environment")],{playGate:hold}),staleCam=cameraSession({root:j.root,facing:"environment",strictFacing:true,changed:j.changed});
 const afterStop=staleCam.start();await new Promise(setImmediate);staleCam.stop();hold.resolve();assert.equal(await afterStop,false);assertStopped(j);assert(!j.changes.includes("live"));staleCam.dispose();count++;
 const k=fixture([makeTrack("environment")]),liveCam=cameraSession({root:k.root,facing:"environment",strictFacing:true,changed:k.changed});
 assert.equal(await liveCam.start(),true);k.tracks[0].reported="throw";assert.equal(liveCam.source,null);assert.equal(liveCam.state,"unavailable");assertStopped(k);liveCam.dispose();count++;
 for(const [reported,wanted,ok] of [["environment","environment",true],["user","environment",false],["user","user",true],["missing-field","user",false]]){
   let starts=0,reads=0;
   const a=fixture([makeTrack(reported)]),tracker={start(){starts++},stop(){},sample(){},tick(){}};
   const eye=handCamera({root:a.root,mirror:wanted==="user",strictFacing:true,changed:a.changed,detect(){reads++;return null},tracker});
   assert.equal(await eye.start(),ok);assert.deepEqual(a.requests[0].video.facingMode,{exact:wanted});
   assert.equal(starts,Number(ok));assert.equal(reads,Number(ok));eye.dispose();assertStopped(a);count++;
 }
 console.log(count+" strict/soft camera and hand adapter cases; all accepted/rejected, no opposite retry, stale/changed facing released once");
})().catch(e=>{console.error(e);process.exitCode=1});
""")

    @unittest.skipUnless(node26(), "Node 26 for explicit masked hand preview")
    def test_optional_hand_preview_is_masked_and_never_reuses_detector_video(self):
        script=re.sub(r"^import .*$", "", js_source("marker-camera.js"), flags=re.M).replace("export ", "")
        node_js(r"""
const assert=require("node:assert/strict");
let watcher;
global.MutationObserver=class{constructor(cb){watcher=cb}observe(){}disconnect(){}};
const setTimeout=()=>1,clearTimeout=()=>{};
let live=false,tell,starts=0,source={isConnected:false,hidden:true,videoWidth:320,videoHeight:240,srcObject:{}};
const cameraSession=options=>{tell=options.changed;return {async start(){starts++;live=true;tell("live");return true},
 stop(){if(live){live=false;tell("idle")}},dispose(){this.stop()},get state(){return live?"live":"idle"},
 get source(){return live?source:null}}};
""" + script + r"""
const root={isConnected:true,closest:()=>null};
let release,delay=false,listener,reads=0,controls=[];
const mount={hidden:false,isConnected:true,children:[],contains:()=>false,append(v){this.children.push(v);v.parentElement=this;}};
const button={tagName:"BUTTON",type:"button",isConnected:true,attrs:{},setAttribute(k,v){this.attrs[k]=v},addEventListener(_,fn){listener=fn}};
const doc={hidden:false,createElement(tag){assert.equal(tag,"video");return {style:{},hidden:false,srcObject:null,parentElement:null,
 setAttribute(){},pause(){},load(){},remove(){mount.children=mount.children.filter(v=>v!==this);this.parentElement=null},
 play(){return delay?new Promise(resolve=>{release=resolve}):Promise.resolve()}}}};
root.ownerDocument=mount.ownerDocument=button.ownerDocument=doc;root.contains=e=>e===button||e===mount;
const tracker={start(){controls.push("start")},stop(){controls.push("stop")},tick(){return true},sample(){return true}};
const eye=handCamera({root,tracker,preview:{button,mount},detect(input){assert.equal(input,source);assert(input.hidden&&!input.isConnected);reads++;return null}});
const masked=on=>{assert.equal(button.attrs["aria-pressed"],"true");assert.equal(button.disabled,!on);assert(mount.hidden);assert.equal(mount.children.length,0)};
const click=(trusted=true)=>listener({isTrusted:trusted});
(async()=>{
 masked(false);assert.equal(starts,0);await click();masked(false);
 assert(await eye.start());masked(true);assert.equal(starts,1);assert.equal(reads,1);
 await click(false);masked(true);
 await click();assert.equal(button.attrs["aria-pressed"],"false");assert.equal(mount.hidden,false);assert.equal(mount.children.length,1);
 const shown=mount.children[0];assert.notEqual(shown,source);assert.equal(shown.srcObject,source.srcObject);
 await click();masked(true);assert.equal(shown.srcObject,null);assert.equal(shown.parentElement,null);assert.equal(eye.state,"live");assert.equal(starts,1);
 delay=true;const pending=click();assert(mount.hidden);const stale=mount.children[0];eye.stop();masked(false);assert.equal(stale.srcObject,null);release();await pending;masked(false);
 delay=false;assert(await eye.start());masked(true);await click();const removed=mount.children[0];mount.isConnected=false;watcher();masked(false);assert.equal(removed.srcObject,null);assert.equal(eye.state,"live");
 mount.isConnected=true;eye.stop();masked(false);assert(await eye.start());masked(true);await click();const final=mount.children[0];eye.dispose();masked(false);assert.equal(final.srcObject,null);assert.equal(eye.state,"idle");
 assert.throws(()=>handCamera({root,tracker,detect(){},preview:{button,mount,unexpected:true}}),TypeError);
 console.log("explicit masked preview, separate source, stale play, removed mount, stop/dispose and invalid options passed");
})().catch(e=>{console.error(e);process.exitCode=1});
""")


    def test_marker_sampler_reuses_camera_owner_and_qr_frame_extraction(self):
        source=js_source("marker-camera.js")
        chrome=js_source("chrome.js")
        self.assertIn('import {cameraSession} from "./camera-session.js"', source)
        self.assertIn(source[source.index("export function framePixels"):source.index("// The trusted")].strip().replace("export ", "", 1), chrome)
        self.assertNotIn("spellPixels", chrome)
        self.assertIn("canvas.width=0;canvas.height=0", source)
        self.assertIn("locate(framePixels", source)
        self.assertIn('import {pinchSample} from "./hand.js"', source)
        for forbidden in ("getUserMedia(", "fetch(", "sendBeacon", "localStorage", "MediaRecorder", "appendChild", "prepend("):
            self.assertNotIn(forbidden, source)

    @unittest.skipUnless(node26(), "Node 26 for shared detector loader lifecycle")
    def test_local_hand_detector_has_an_explicit_owned_lifetime(self):
        # Actual shared module, not a copy. The VM import hook stands in only for
        # the fixed local MediaPipe ESM; no model downloads or camera permission.
        import json
        script = "const SOURCE=" + json.dumps(js_source("marker-camera.js")) + ";\n" + r"""

const vm=require('node:vm'),assert=require('node:assert/strict');
let permissions=0,owners=0;
const context=vm.createContext({URL,DOMException,document:{baseURI:'https://example.test/tools/'},location:{origin:'https://example.test'},navigator:{mediaDevices:{getUserMedia(){permissions++}}}});
const loads=[],creates=[],closed=[];let failImport=true,delayImport=false,delayCreate=false,failClose=false,imports=[],createsPending=[];
const fake=new vm.SyntheticModule(['HandLandmarker'],function(){this.setExport('HandLandmarker',{async createFromOptions(files,opts){
 const id=creates.length;creates.push([files,opts]);if(delayCreate)await new Promise(resolve=>createsPending.push(resolve));
 return {files,opts,id,close(){closed.push(id);if(failClose)throw Error('fixture close failure')}};
}})},{context});
const emptyCamera=new vm.SyntheticModule(['cameraSession'],function(){this.setExport('cameraSession',()=>{owners++})},{context});
const emptyHand=new vm.SyntheticModule(['pinchSample','gestureSample'],function(){this.setExport('pinchSample',()=>{});this.setExport('gestureSample',()=>{})},{context});
const source=new vm.SourceTextModule(SOURCE,{context,importModuleDynamically:async spec=>{
 loads.push(spec);if(failImport){failImport=false;throw Error('fixture import failed')}
 if(delayImport)await new Promise(resolve=>imports.push(resolve));
 if(fake.status==='unlinked')await fake.link(()=>{});if(fake.status!=='evaluated')await fake.evaluate();return fake.namespace;
}});
(async()=>{
 await source.link(spec=>spec.includes('camera-session')?emptyCamera:emptyHand);await source.evaluate();
 const load=source.namespace.localHandDetector,fresh=()=>new AbortController(),tick=()=>new Promise(resolve=>setImmediate(resolve));
 for(const bad of ['https://external.test/assets/','https://user@example.test/assets/','./assets','./assets/?q=1','./assets/#x','file:///tmp/'])await assert.rejects(load(bad,{signal:fresh().signal}),{name:'TypeError'});
 await assert.rejects(load('./assets/',{signal:fresh().signal,numHands:3}),{name:'TypeError'});
 await assert.rejects(load('./assets/'),{name:'TypeError'});
 const pre=fresh();pre.abort();await assert.rejects(load('./assets/',{signal:pre.signal}),{name:'AbortError'});assert.equal(loads.length,0);
 await assert.rejects(load('./vendor/hand-landmarker/',{signal:fresh().signal,numHands:2}),/fixture import failed/);
 const a=fresh(),b=fresh();const model=await load('./vendor/hand-landmarker/',{signal:a.signal,numHands:2});
 const second=await load('https://example.test/tools/vendor/hand-landmarker/',{signal:b.signal,numHands:2});
 assert.notEqual(model,second);assert.equal(loads.length,2);assert.equal(creates.length,2);
 const base='https://example.test/tools/vendor/hand-landmarker/';
 assert.equal(loads[1],base+'vision_bundle.mjs');
 assert.equal(model.files.wasmLoaderPath,base+'vision_wasm_internal.js');assert.equal(model.files.wasmBinaryPath,base+'vision_wasm_internal.wasm');
 assert.equal(model.opts.baseOptions.modelAssetPath,base+'hand_landmarker.task');assert.equal(model.opts.baseOptions.delegate,'CPU');assert.equal(model.opts.runningMode,'VIDEO');assert.equal(model.opts.numHands,2);
 a.abort();a.abort();failClose=true;b.abort();b.abort();await tick();assert.deepEqual(closed,[0,1]);
 delayImport=true;const pendingImport=fresh(),afterImport=load('./other/',{signal:pendingImport.signal});
 await tick();assert.equal(imports.length,1);pendingImport.abort();imports.shift()();await assert.rejects(afterImport,{name:'AbortError'});
 assert.equal(creates.length,2);assert.equal(loads.length,3);delayImport=false;
 delayCreate=true;const late=fresh(),promise=load('./vendor/hand-landmarker/',{signal:late.signal});
 await tick();assert.equal(createsPending.length,1);late.abort();createsPending.shift()();await assert.rejects(promise,{name:'AbortError'});await tick();
 assert.deepEqual(closed,[0,1,2]);assert.equal(creates[2][1].numHands,1);assert.equal(loads.length,3);assert.equal(permissions,0);assert.equal(owners,0);
 console.log('Exact loader lifecycle positive and negative: no camera permission, module only cached, fresh detectors, import/create aborts, throwing close contained, exactly once.');
})().catch(error=>{console.error(error);process.exitCode=1})

"""
        node_js("const {spawnSync}=require('node:child_process');"
                "const child=spawnSync(process.execPath,['--experimental-vm-modules','-e'," + json.dumps(script)
                + "],{encoding:'utf8',timeout:30000});"
                "require('node:assert/strict').equal(child.status,0,child.stderr||String(child.error));"
                "console.log(child.stdout);")

    @unittest.skipUnless(node26(), "Node 26 for shared held-motion detector")
    def test_held_shake_reversal_ignores_noise_release_and_loss(self):
        code = js_source("hand.js").replace("export ", "") + r"""
const assert=require("node:assert/strict");
const detector=shakeMotion(), rings=[];
const tool={grab:()=>true,move(){},motion(p,t){if(detector.sample(p,t))rings.push(t)},spread(){detector.reset()},drop(){detector.reset()},cancel(){detector.reset()}};
const one=hand(tool), at=x=>({x,y:.5});
one.down("p",at(.5),0);
for(let k=1;k<=8;k++)one.move("p",at(.5+(k%2?.015:-.015)),k*20);
assert.deepEqual(rings,[]);
one.move("p",at(.62),180);one.move("p",at(.5),240);assert.deepEqual(rings,[240]);
one.move("p",at(.62),300);one.move("p",at(.5),390);assert.deepEqual(rings,[240,390]);
one.up("p",at(.62),400);assert.deepEqual(rings,[240,390]);
one.down("p",at(.5),500);one.move("p",at(.62),600);one.cancel();one.down("q",at(.5),700);
one.move("q",at(.62),800);one.move("q",at(.5),1300);assert.deepEqual(rings,[240,390]);one.cancel();
// Existing tracked hand requires stable open/closed samples. Final open move remains a normal pose update, but is not a shake.
const api=trackedHand(one,{project:p=>p}),sample=(timestamp,holding,x=.5,confidence=1)=>api.sample({timestamp,holding,x,y:.5,confidence});
api.start();sample(1400,false);sample(1440,false);sample(1480,true);sample(1520,true);sample(1580,true,.62);
sample(1640,false,.5);sample(1680,false,.5);assert.deepEqual(rings,[240,390]);assert.equal(one.held,false);
sample(1720,true);sample(1760,true);sample(1820,true,.62);sample(1880,true,.5);assert.deepEqual(rings,[240,390,1880]);
sample(1940,true,.62,.2);assert.equal(one.held,false);sample(2000,true,.5);assert.deepEqual(rings,[240,390,1880]);
api.stop();one.down("z",at(.5),2100,{turning:true});one.move("z",at(.62),2160);one.move("z",at(.5),2220);one.up("z",at(.5),2240);assert.deepEqual(rings,[240,390,1880]);
one.down("a",at(.5),2300);one.move("a",at(.62),2340);one.down("b",at(.3),2380);one.move("b",at(.2),2420);one.up("b",at(.2),2460);one.move("a",at(.5),2500);one.up("a",at(.5),2540);assert.deepEqual(rings,[240,390,1880]);
for(const bad of [{excursion:0},{maximumJump:.01},{reversal:2},{maximumGap:0}])assert.throws(()=>shakeMotion(bad),TypeError);
const d=shakeMotion();assert.equal(d.sample(at(.5),0),false);assert.equal(d.sample(at(.62),100),false);assert.equal(d.sample(at(.5),90),false);assert.equal(d.sample({x:NaN,y:0},110),false);assert.equal(d.sample(at(.5),120),false);assert.equal(d.sample(at(1.2),140),false);assert.equal(d.sample(at(.5),150),false);
assert.equal(d.sample(at(.62),300),false);assert.equal(d.sample(at(.5),200),false);assert.equal(d.sample(at(.62),210),false);assert.equal(d.sample(at(.5),220),false);assert.equal(d.sample(at(.5),350),false);assert.equal(d.sample(at(.62),400),false);assert.equal(d.sample(at(.5),450),true);
"""
        node_js(code)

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

    @unittest.skipUnless(node26(), "Node 26 for shared point adapter")
    def test_a_bare_hand_pinches_carries_and_lets_go(self):
        """✋ A detector's 21 points, whatever the size, place and tilt of the hand: closed fingers take, an open hand lets go, a missed frame is forgiven, a lost hand puts it back."""
        camera = js_source("marker-camera.js")
        code = js_source("hand.js").replace("export ", "") + r"""
const assert=require("node:assert/strict"),fakes=[];
const performance={now:()=>clock},document={};let clock=0;
const setTimeout=run=>{fakes.push(run);return fakes.length},clearTimeout=()=>{};
let live=false,tell;
const cameraSession=options=>{tell=options.changed;return{async start(){live=true;tell("live");return true},stop(){if(live){live=false;tell("idle")}},dispose(){},
 get state(){return live?"live":"idle"},get source(){return live?{videoWidth:640,videoHeight:480}:null}}};
""" + re.sub(r"^import .*$", "", camera, flags=re.M).replace("export ", "") + r"""
// a hand as seen by the camera: wrist, palm and the two tips ``grip`` palms apart, turned and sized by chance
const pose=(x,y,grip,size,tilt)=>{const at=(a,b)=>({x:x+(a*Math.cos(tilt)-b*Math.sin(tilt))*size*.75,y:y+(a*Math.sin(tilt)+b*Math.cos(tilt))*size});
 const points=Array.from({length:21},()=>at(0,.5));points[0]=at(0,1.4);points[9]=at(0,.4);points[5]=at(-.3,.4);points[17]=at(.3,.4);points[4]=at(-grip/2,0);points[8]=at(grip/2,0);return points};
let seed=7;const random=()=>(seed=seed*16807%2147483647)/2147483647;
for(let n=0;n<300;n++){const size=.08+.3*random(),tilt=6.3*random(),x=.3+.4*random(),y=.3+.4*random(),ask=(grip,holding)=>pinchSample(pose(x,y,grip,size,tilt),{aspect:4/3,holding});
 const shut=ask(.2,false);assert(Math.abs(shut.x-(1-x))<1e-9&&Math.abs(shut.y-y)<1e-9);
 assert.deepEqual([shut.holding,ask(.4,false).holding,ask(.4,true).holding,ask(.6,true).holding],[true,false,true,false]);
 assert.equal(pinchSample(pose(x,y,.2,size,tilt),{aspect:4/3,mirror:false}).x.toFixed(6),x.toFixed(6))}
for(const bad of [undefined,[],Array(21).fill({x:.5,y:.5}),Array(21).fill({x:NaN,y:0})])assert.equal(pinchSample(bad),null);
// 👌 the thumb on another finger is a sign, never a grip; with the index finger there as well it is the ordinary grip
const sign=(k,x,y,grip,index,size,tilt)=>{const points=pose(x,y,index,size,tilt),[thumb,tip]=[points[4],points[8]],part=grip/index;
 points[k]={x:thumb.x+(tip.x-thumb.x)*part,y:thumb.y+(tip.y-thumb.y)*part};return points};
for(let n=0;n<300;n++){const size=.08+.3*random(),tilt=6.3*random(),x=.3+.4*random(),y=.3+.4*random(),k=random()<.5?12:16;
 const ask=(grip,index,before={})=>{const {holding,other}=pinchSample(sign(k,x,y,grip,index,size,tilt),{aspect:4/3,...before});return [holding,other]};
 assert.deepEqual(ask(.2,.9),[false,k]);assert.deepEqual(ask(.2,.25),[true,0]);assert.deepEqual(ask(.3,.4),[false,0]);   // not clearly off it: neither
 assert.deepEqual(ask(.4,.9),[false,0]);assert.deepEqual(ask(.4,.9,{other:k}),[false,k]);assert.deepEqual(ask(.6,.95,{other:k}),[false,0]);   // it opens later than it closes
 assert.deepEqual(ask(.2,.45,{holding:true}),[true,0]);   // what is held stays held until the index finger leaves it
 const points=sign(k,x,y,.2,.9,size,tilt),got=pinchSample(points,{aspect:4/3,mirror:false});assert(Math.hypot(got.x-(points[4].x+points[k].x)/2,got.y-(points[4].y+points[k].y)/2)<1e-9)}

const calls=[],marks=[],tool={grab:p=>{calls.push("grab");return true},move:p=>calls.push(Math.round(p.x)),drop:()=>calls.push("drop"),cancel:()=>calls.push("cancel"),spread(){}};
let hand21=null,fail=false;
const tracker=trackedHand(hand(tool),{project:p=>({x:p.x*100,y:p.y*100})});
const detection=(...hands)=>({landmarks:hands.map(h=>h[1]),handedness:hands.map(h=>[{categoryName:h[0],score:h[2]??.9}])});
const eye=handCamera({root:{ownerDocument:document},detect(source){if(fail)throw Error("detector");return Array.isArray(hand21)?detection(["Left",hand21]):hand21},tracker,seen:p=>marks.push(p&&p.holding)});
const step=(points,ms=40)=>{hand21=points;clock+=ms;const run=fakes.pop();fakes.length=0;run()},open=x=>pose(x,.5,.8,.2,0),shut=x=>pose(x,.5,.2,.2,0);
(async()=>{
 hand21=open(.5);assert.equal(await eye.start(),true);
 for(const points of [open(.5),sign(12,.5,.5,.2,.9,.2,0),sign(12,.45,.5,.4,.9,.2,0),sign(12,.5,.5,.2,.9,.2,0),open(.5)])step(points);
 assert.deepEqual(calls.splice(0),[]);   // the sign takes nothing, however long it is made
 step(open(.5));step(shut(.5));step(shut(.5));assert.deepEqual(calls.splice(0),["grab"]);
 step(shut(.4));step(null);step(shut(.3));assert.deepEqual(calls.splice(0),[60,70]);   // mirrored: to the left in the picture is to the person's right
 step(open(.3));step(open(.3));assert.deepEqual(calls.splice(0),[70,"drop"]);
 assert.deepEqual(marks.slice(-3),[true,false,false]);assert(marks.includes(null));
 step(shut(.3));step(shut(.3));calls.length=0;for(let n=0;n<9;n++)step(null);assert.deepEqual(calls.splice(0),["cancel"]);   // gone for longer than a blink
 step(shut(.3));step(shut(.3));assert.deepEqual(calls,[]);   // and a closed hand that comes back takes nothing until it has opened
 step(open(.3));step(open(.3));step(shut(.3));step(shut(.3));assert.deepEqual(calls.splice(0),["grab"]);
 eye.stop();assert.deepEqual(calls.splice(0),["cancel"]);assert.equal(eye.state,"idle");
 // The detector's order is not the tracked hand. A nearby foreign open hand
 // in either a two-result frame or the only result must never commit a drop.
 const grab=async()=>{hand21=open(.5);await eye.start();step(open(.5));step(shut(.5));step(shut(.5));assert.deepEqual(calls.splice(0),["grab"])};
 await grab();
 step(detection(["Right",open(.8)],["Left",shut(.5)]));
 step(detection(["Left",shut(.4)],["Right",open(.8)]));
 assert.deepEqual(calls.splice(0),[50,60]);  // array reordering, same held identity
 step(detection(["Right",open(.44)],["Left",shut(.4)]));
 step(detection(["Left",shut(.4)],["Right",open(.44)]));
 assert.deepEqual(calls,[]);assert.deepEqual(marks.slice(-2),[null,null]);  // crossing/occlusion is loss, not an open gesture
 step(detection(["Left",shut(.35)]));assert.deepEqual(calls.splice(0),[65]);
 step(detection(["Right",open(.8)],["Left",open(.35)]));step(detection(["Left",open(.35)],["Right",open(.8)]));
 assert.deepEqual(calls.splice(0),[65,"drop"]); // two real opens of the tracked hand
 eye.stop();await grab();
 step(detection(["Right",open(.54)]));step(detection(["Right",open(.54)]));assert.deepEqual(calls,[]);
 for(let n=0;n<6;n++)step(detection(["Right",open(.54)]));
 assert.deepEqual(calls.splice(0),["cancel"]); // one-result substitution, existing loss threshold
 step(detection(["Right",shut(.54)]));step(detection(["Right",shut(.54)]));assert.deepEqual(calls,[]);
 step(detection(["Right",open(.54)]));step(detection(["Right",open(.54)]));
 step(detection(["Right",shut(.54)]));step(detection(["Right",shut(.54)]));assert.deepEqual(calls.splice(0),["grab"]);
 eye.stop();assert.deepEqual(calls.splice(0),["cancel"]);
 await grab();
 step(detection(["Left",open(.5)],["Left",shut(.53)]));step(detection(["Left",open(.5)],["Left",shut(.53)]));
 const malformed=open(.53);malformed[4]={x:NaN,y:.5};
 step(detection(["Left",open(.5)],["Right",malformed]));step(detection(["Left",open(.5)],["Right",malformed]));assert.deepEqual(calls,[]);
 step(detection(["Left",open(.5),.5]));step(detection([undefined,open(.5)]));assert.deepEqual(calls,[]);
 for(let n=0;n<2;n++)step(detection([undefined,open(.5)]));
 assert.deepEqual(calls.splice(0),["cancel"]); // ambiguous/low-confidence/unlabelled cannot release or rearm
 step(detection([undefined,open(.5)]));step(detection([undefined,shut(.5)]));step(detection([undefined,shut(.5)]));assert.deepEqual(calls,[]);
 eye.stop();
 // Canonical tracker cancellation (including stricter host jumps) resets the
 // camera's local pinch hysteresis; a closed hand cannot rearm itself.
 const tight=trackedHand(hand(tool),{project:p=>({x:p.x*100,y:p.y*100}),maximumJump:.05});
 const tightEye=handCamera({root:{ownerDocument:document},detect:()=>detection(["Left",hand21]),tracker:tight,seen:p=>marks.push(p&&p.holding)});
 hand21=open(.5);await tightEye.start();step(open(.5));step(shut(.5));step(shut(.5));assert.deepEqual(calls.splice(0),["grab"]);
 step(shut(.4));assert.deepEqual(calls.splice(0),["cancel"]);assert.equal(marks.at(-1),null);
 step(pose(.4,.5,.4,.2,0));assert.equal(marks.at(-1),false);assert.deepEqual(calls,[]);
 tightEye.stop();
 // 🙌 Two hands on one tool: the second is the first one's second finger, whatever the detector's order; either may hold first.
 const turns=[],both=hand({...tool,spread:({scale,turn})=>turns.push([+scale.toFixed(2),Math.round(turn)])}),spots=[];
 const pair=["left","right"].map(()=>trackedHand(both,{project:p=>({x:p.x*400,y:p.y*300}),joins:true}));
 const wide=handCamera({root:{ownerDocument:document},detect:()=>hand21,tracker:pair,seen:(p,n)=>{spots[n]=p&&p.holding}});
 const at=(x,y,grip)=>pose(x,y,grip,.2,0),two=(...hands)=>{const list=hands.map(([side,x,y,grip])=>[side,at(x,y,grip)]);return detection(...random()<.5?list:list.reverse())};
 const again=(points,times=2)=>{for(let n=0;n<times;n++)step(points())};
 hand21=two(["Left",.6,.5,.8]);await wide.start();
 again(()=>two(["Left",.6,.5,.8],["Right",.4,.5,.8]));assert.deepEqual([calls.splice(0),spots],[[],[false,false]]);
 again(()=>two(["Left",.6,.5,.2],["Right",.4,.5,.8]));assert.deepEqual(calls.splice(0),["grab"]);   // one holds, the open one does nothing
 again(()=>two(["Left",.6,.5,.2],["Right",.4,.5,.2]));assert.deepEqual([calls.filter(one=>one==="grab"),both.held],[[],true]);calls.length=0;
 step(two(["Left",.7,.5,.2],["Right",.3,.5,.2]));assert.deepEqual(turns.at(-1),[2,0]);assert.deepEqual(calls,[]);   // twice as far apart
 step(two(["Left",.54,.5,.2],["Right",.44,.5,.2]));assert.deepEqual(turns.at(-1),[.5,0]);   // side by side, closer than a stranger may come
 step(two(["Left",.6,.5,.2],["Right",.5,.5-.4/3,.2]));assert.equal(Math.abs(turns.at(-1)[1]),45);
 step(two(["Left",.7,.5,.2],["Right",.3,.5,.2]));
 again(()=>two(["Left",.7,.5,.2]),9);assert.deepEqual([calls,both.held,spots],[[],true,[true,null]]);   // the second hand is gone: the first still holds, the size stays
 again(()=>two(["Left",.7,.5,.8]));assert.deepEqual(calls.splice(0),["drop"]);
 again(()=>two(["Right",.3,.5,.8]),9);again(()=>two(["Right",.3,.5,.2]));assert.deepEqual(calls.splice(0),["grab"]);   // the other hand first
 again(()=>two(["Left",.7,.5,.8],["Right",.3,.5,.2]));again(()=>two(["Left",.7,.5,.2],["Right",.3,.5,.2]));calls.length=0;
 step(two(["Left",.6,.5,.2],["Right",.4,.5,.2]));assert.deepEqual(turns.at(-1),[.5,0]);
 again(()=>two(),9);assert.deepEqual([calls.splice(0),both.held],[["cancel"],false]);   // both gone: it goes back
 again(()=>two(["Left",.7,.5,.2],["Right",.3,.5,.2]));assert.deepEqual(calls,[]);
 again(()=>two(["Left",.7,.5,.8],["Right",.3,.5,.8]));again(()=>two(["Left",.7,.5,.2],["Right",.3,.5,.8]));assert.deepEqual(calls.splice(0),["grab"]);
 both.cancel();assert.deepEqual(calls.splice(0),["cancel"]);step(two(["Left",.7,.5,.2],["Right",.3,.5,.2]));assert.deepEqual(calls,[]);   // ended from outside: nothing is held on
 wide.stop();assert.throws(()=>handCamera({root:{ownerDocument:document},detect(){},tracker:[...pair,pair[0]]}),TypeError);
 hand21=open(.5);await eye.start();fail=true;step(open(.5));assert.equal(eye.state,"idle");   // a detector that breaks turns the camera off
 assert.throws(()=>handCamera({root:{ownerDocument:document},detect(){}}),TypeError);
})().catch(error=>{console.error(error);process.exit(1)});
"""
        node_js(code)

    @unittest.skipUnless(node26(), "Node 26 for shared point adapter")
    def test_tracking_loss_does_not_rewind_sample_freshness(self):
        code = js_source("hand.js").replace("export ", "") + r"""
const assert=require("node:assert/strict"),calls=[];
const one=hand({grab:p=>(calls.push(["grab",p.x]),true),move:p=>calls.push(["move",p.x]),
  drop:p=>calls.push(["drop",p.x]),cancel:()=>calls.push(["cancel"])});
const api=trackedHand(one,{project:p=>({x:(1-p.x)*100,y:p.y*100})}); // mirrored source
const sample=(timestamp,holding)=>api.sample({timestamp,holding,x:.2,y:.3,confidence:1});
const grab=at=>{sample(at,false);sample(at+1,false);sample(at+2,true);sample(at+3,true)};
const release=at=>{sample(at,false);sample(at+1,false)};
const cycle=at=>{grab(at);release(at+4)};
const verify=expected=>assert.deepEqual(calls.splice(0),expected);
const complete=[["grab",80],["move",80],["drop",80]];
const cancelled=[["grab",80],["cancel"]];
api.start();grab(100);api.tick(500);verify(cancelled);
cycle(1);cycle(480);verify([]); // delayed samples cannot rearm after loss
cycle(501);verify(complete);    // fresh input at the mirrored point still works
for(const malformed of [1,NaN,Infinity]){
 api.start();grab(100);sample(malformed,false);verify(cancelled);
 cycle(2);verify([]);cycle(104);verify(complete);
}
api.start();grab(100);api.tick(90);verify(cancelled);cycle(91);verify([]);cycle(104);verify(complete);
api.start();grab(100);sample(500,false);verify(cancelled);cycle(1);verify([]);cycle(501);verify(complete);
api.start();cycle(1);verify(complete); // only a fresh explicit listening/tracking session resets the clock
api.stop();
"""
        node_js(code)

    @unittest.skipUnless(node26(), "Node 26 for shared point adapter")
    def test_armed_open_sweep_uses_one_reversible_action_and_rejects_noise(self):
        code = js_source("hand.js").replace("export ", "") + r"""
const assert=require("node:assert/strict");
const absent=()=>{throw Error("open sweep must not grab/drop")};
const one=hand({grab:absent,move:absent,drop:absent,cancel:absent});
for(const size of [320,1280]){
 let selected=true,stowed=false,count=0;
 const api=trackedHand(one,{project:p=>({x:p.x*size,y:p.y*size})});
 const arm=()=>api.armSweep({hit:p=>Math.hypot(p.x/size-.3,p.y/size-.5)<.07,
   active:()=>selected&&!stowed,complete:()=>{stowed=true;count++}});
 const send=(t,x=.3,y=.5,confidence=1,holding=false)=>api.sample({timestamp:t,x,y,confidence,holding});
 const begin=()=>{api.start();stowed=false;selected=true;assert(arm());assert(api.sweepArmed)};
 const dwell=()=>{send(1);send(45,.31);send(95)};
 const right=()=>{send(150,.40);send(210,.53);send(270,.60)};
 assert.equal(arm(),false);api.start(); selected=false;assert.equal(arm(),false);
 api.start();selected=true;dwell();right();assert.equal(count,0);
 begin();dwell();right();assert.equal(count,1);assert(stowed);assert(!api.sweepArmed);
 send(330,.8);send(390,.9);assert.equal(count,1); // one shot
 begin();dwell();send(150,.20);send(210,.09);send(270,.04);assert.equal(count,2);
 begin();dwell();send(150,.3,.39);send(210,.3,.27);send(270,.3,.20);assert.equal(count,3);
 const baseline=count;
 // No dwell, wrong target, small jitter, slow move, reversal, loss, jumps, selected target changes.
 begin();send(1,.1);send(45,.3);send(95,.4);send(155,.55);send(215,.7);
 begin();send(1,.1);send(95,.1);send(155,.12);send(215,.24);
 begin();dwell();send(150,.32);send(210,.28);send(270,.31);
 begin();dwell();send(250,.38);send(450,.45);send(640,.55);send(700,.59);
 begin();dwell();send(150,.43);send(210,.31);send(270,.47);send(330,.59);
 begin();dwell();send(150,.40,.5,.1);right();
 begin();dwell();api.tick(500);send(501,.45);send(560,.6);
 begin();dwell();send(150,.8);send(210,.9);
 begin();dwell();send(95,.42);send(210,.53);send(270,.6);
 begin();dwell();selected=false;right();selected=true;
 begin();dwell();send(150,.4,.5,1,true);send(210,.53);send(270,.6);
 begin();dwell();api.stop();right();
 begin();dwell();api.disarmSweep();right();assert(!api.sweepArmed);
 begin();selected=false;assert.equal(arm(),false);assert(!api.sweepArmed);
 begin();assert(api.armSweep({hit:()=>{throw Error("stale")},active:()=>true,complete:absent}));send(1);assert(!api.sweepArmed);
 assert.equal(count,baseline);
 // Exact paired-marker geometry is not a fabricated landmark probability; ordinary samples without confidence still reject.
 begin();api.sampleMarker(1,{x:.3,y:.5});api.sampleMarker(95,{x:.3,y:.5});
 api.sampleMarker(150,{x:.4,y:.5});api.sampleMarker(210,{x:.53,y:.5});
 api.sampleMarker(270,{x:.6,y:.5});assert.equal(count,baseline+1);
 begin();api.sampleMarker(1,{x:.3,y:.5});api.sampleMarker(95,{x:.3,y:.5});api.sampleMarker(150,null);
 api.sampleMarker(210,{x:.53,y:.5});api.sampleMarker(270,{x:.6,y:.5});assert.equal(count,baseline+1);
 begin();api.sample({timestamp:1,holding:false,x:.3,y:.5});
 assert(!api.sweepArmed);
}
"""
        node_js(code)

    @unittest.skipUnless(node26(), "Node 26 for tracked handwriting stroke")
    def test_tracked_stroke_reuses_handwriting_capture_and_cancel_discards_only_it(self):
        # PSWB #885: tracked points draw through the existing pad; lost tracking
        # restores the canvas to before the tentative stroke, drop keeps ink
        # for the same explicit read/confirm path. Synthetic input only.
        code = (js_source("hand.js").replace("export ", "")
                + js_source("handwriting.js").replace("export ", "") + r"""
const assert=require("node:assert/strict");
const node=()=>({children:[],dataset:{},value:"",textContent:"",disabled:false,handlers:{},
  addEventListener(kind,fn){this.handlers[kind]=fn},setAttribute(){},
  replaceChildren(){this.children=[]},append(child){this.children.push(child)}});
const ctx={pixels:"",beginPath(){},moveTo(x,y){this.from=[x,y]},lineTo(x,y){this.to=[x,y]},
  stroke(){this.pixels+=`${this.from}>${this.to};`},clearRect(){this.pixels=""},
  getImageData(x,y,w,h){const data=new Uint8ClampedArray(w*h*4);if(this.pixels)data[3]=255;
    return{data,state:this.pixels}},
  putImageData(image){this.pixels=image.state}};
const pad={...node(),width:100,height:50,getContext:()=>ctx,
  getBoundingClientRect:()=>({left:0,top:0,width:100,height:50}),
  setPointerCapture(){},hasPointerCapture:()=>false,releasePointerCapture(){}};
const parts={"[data-hand-pad]":pad};for(const name of ["target","selection","draft","status","read","confirm","all","clear"])
  parts[`[data-hand-${name}]`]=node();
globalThis.document={activeElement:null,createElement:()=>node()};
const input={...node(),value:"12",selectionStart:0,selectionEnd:0,maxLength:-1,
  setSelectionRange(start,end){this.selectionStart=start;this.selectionEnd=end}};
const bound=bindHandwriting({querySelector:s=>parts[s]},input,async()=>({text:"3"}));
const tool=bound.strokeTool;
assert.equal(tool.grab({x:-1,y:5}),false);
assert.equal(tool.grab({x:10,y:10}),true);tool.move({x:20,y:12});tool.drop();
const kept=ctx.pixels;assert.ok(kept.includes("10,10"));
assert.equal(tool.grab({x:30,y:30}),true);tool.move({x:40,y:40});
pad.handlers.pointerdown({button:0,pointerId:1,clientX:5,clientY:5,preventDefault(){}});
tool.cancel();assert.equal(ctx.pixels,kept);  // only the tentative stroke is discarded
tool.move({x:50,y:50});assert.equal(ctx.pixels,kept);
// The full trackedHand path (confidence/freshness/stable) drives the same tool.
const api=trackedHand(hand(tool),{project:p=>({x:p.x*100,y:p.y*50})});api.start();
const sample=(timestamp,holding,x=.6,y=.6)=>api.sample({timestamp,holding,x,y,confidence:1});
sample(1,false);sample(2,false);sample(3,true);sample(4,true);sample(5,true,.7,.7);
sample(6,false,.7,.7);sample(7,false,.7,.7);api.stop();
assert.ok(ctx.pixels.length>kept.length);
// Ink kept by drop reaches the existing explicit recognition + confirmation.
await parts["[data-hand-read]"].handlers.click();
assert.equal(parts["[data-hand-draft]"].value,"3");
assert.equal(parts["[data-hand-confirm]"].disabled,false);
bound.dispose();
""")
        node_js(code)


if __name__ == "__main__":
    unittest.main()
