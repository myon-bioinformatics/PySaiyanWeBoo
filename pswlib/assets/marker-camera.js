/* What an explicit camera is read for: an explicitly paired local marker, or a bare hand. cameraSession remains the only camera owner. */
import {cameraSession} from "./camera-session.js";
import {pinchSample} from "./hand.js";
import {gestureSample} from "./hand.js";

// The fixed MAKIMONO delivery is requested only by an explicit consumer press.
// The module import can be shared, but a fresh VIDEO detector belongs to each
// activation (the caller stops the camera before aborting its detector signal).
const localHandModules=new Map();
export async function localHandDetector(baseURL,{numHands=1,signal}={}){
  const base=new URL(baseURL,document.baseURI);
  if(![1,2].includes(numHands)||typeof signal?.aborted!=="boolean"||typeof signal.addEventListener!=="function"||!["http:","https:"].includes(base.protocol)||base.origin!==location.origin||base.username||base.password||base.search||base.hash||!base.pathname.endsWith("/"))
    throw TypeError("local hand detector assets");
  const check=()=>{if(signal.aborted)throw new DOMException("Hand detector stopped","AbortError");};
  check();
  const key=base.href,at=name=>new URL(name,base).href;
  if(!localHandModules.has(key)){
    const ready=import(at("vision_bundle.mjs")).catch(error=>{localHandModules.delete(key);throw error;});
    localHandModules.set(key,ready);
  }
  const {HandLandmarker}=await localHandModules.get(key);
  check();
  const detector=await HandLandmarker.createFromOptions(
    {wasmLoaderPath:at("vision_wasm_internal.js"),wasmBinaryPath:at("vision_wasm_internal.wasm")},
    {baseOptions:{modelAssetPath:at("hand_landmarker.task"),delegate:"CPU"},runningMode:"VIDEO",numHands});
  let closed=false;
  // Cleanup happens from an abort event too; a throwing backend must not leak
  // an unhandled event error or leave this detector reusable.
  const close=()=>{if(!closed){closed=true;try{detector.close();}catch{}}};
  if(signal.aborted){close();check();}
  try{signal.addEventListener("abort",close,{once:true});}catch(error){close();throw error;}
  return detector;
}

export function framePixels(source,width,height,canvas=document.createElement("canvas")){
  canvas.width=Math.round(width);canvas.height=Math.round(height);
  const ctx=canvas.getContext("2d",{willReadFrequently:true});
  ctx.fillStyle="#fff";ctx.fillRect(0,0,canvas.width,canvas.height);
  ctx.drawImage(source,0,0,canvas.width,canvas.height);
  return ctx.getImageData(0,0,canvas.width,canvas.height);
}

// The trusted synchronous locator returns normalized {x,y} or null, never a decoded manuscript or a frame.
// The caller owns pairing, the selected target, and the actual operation. No permission request occurs on construction.
export function markerCamera({root,view,locate,point,active=()=>true,changed=()=>{}}){
  if(!root?.ownerDocument||![locate,point,active,changed].every(fn=>typeof fn==="function"))throw TypeError("marker camera options");
  const canvas=root.ownerDocument.createElement("canvas"),forget=()=>{canvas.width=0;canvas.height=0;};
  return sampledCamera({root,view,facing:"environment",active,changed,every:80,forget,read(source,timestamp,current){
    const scale=Math.min(1,640/Math.max(source.videoWidth,source.videoHeight));
    const p=locate(framePixels(source,Math.max(1,source.videoWidth*scale),Math.max(1,source.videoHeight*scale),canvas));
    // Do not keep raw pixels after a synchronous sample, even between frames.
    canvas.width=0;canvas.height=0;
    if(current())point(timestamp,p&&[p.x,p.y].every(n=>Number.isFinite(n)&&n>=0&&n<=1)?{x:p.x,y:p.y}:null);
  }});
}

// ✋ A bare hand before the camera works the same tool as a finger. detect(source,timestamp) supplies aligned landmarks
// and reliable Left/Right handedness categories; tracker is trackedHand(...). Only points leave here, never a frame.
// Palm continuity is deliberately conservative; the result-array index is not an identity.
// With a list of two trackers (trackedHand with joins) each keeps to its own side, so the second hand is the first one's second finger.
function handCandidates(got,aspect,mirror,holding,gestures,previous){
  if(!Array.isArray(got?.landmarks))return [];
  return got.landmarks.flatMap((points,i)=>{
    const handed=got.handedness?.[i]?.[0],name=typeof handed?.categoryName==="string"?handed.categoryName.toLowerCase():null,score=handed?.score;
    const label=["left","right"].includes(name)&&Number.isFinite(score)&&score>=.7&&score<=1?name:null;
    if(!Array.isArray(points)||points.length!==21)return [];
    const finite=k=>[points[k]?.x,points[k]?.y].every(Number.isFinite);
    if(![0,5,9,13,17].every(finite))return [];
    const palm=[0,5,9,13,17].map(k=>points[k]),x=palm.reduce((sum,p)=>sum+p.x,0)/palm.length,y=palm.reduce((sum,p)=>sum+p.y,0)/palm.length;
    const width=Math.hypot((points[5].x-points[17].x)*aspect,points[5].y-points[17].y);
    const length=Math.hypot((points[0].x-points[9].x)*aspect,points[0].y-points[9].y),radius=Math.max(width,length);
    if(![x,y].every(v=>Number.isFinite(v)&&v>=0&&v<=1)||!Number.isFinite(radius)||!(radius>0))return [];
    const sample=gestures?gestureSample(points,{aspect,mirror,previous}):[4,8].every(finite)?pinchSample(points,{aspect,mirror,holding,other:previous?.other}):null;
    const valid=sample&&[sample.x,sample.y].every(v=>Number.isFinite(v)&&v>=0&&v<=1);
    return [{label:valid?label:null,score,x,y,radius,sample:valid?sample:null}];
  });
}
function sameHand(candidates,last,aspect,side){
  if(!last&&!side)return candidates.length===1&&candidates[0].label?candidates[0]:null;
  const distance=(a,b)=>Math.hypot((a.x-b.x)*aspect,a.y-b.y);
  const matches=candidates.filter(p=>p.label===(last?.label??side)&&(!last||distance(p,last)<=Math.min(.25,Math.max(.12,1.5*Math.max(p.radius,last.radius)))));
  if(matches.length!==1)return null;
  const chosen=matches[0];
  // Occluded/overlapping hands are not evidence of release, even when the
  // detector assigned a label. Brief uncertainty is a missed frame. Two hands that
  // are both followed may come closer, side by side, to make something small.
  return candidates.some(p=>p!==chosen&&distance(p,chosen)<=Math.max(.04,(p.radius+chosen.radius)/(side?4:2)))?null:chosen;
}
export function handCamera({root,view,detect,tracker,seen=()=>{},mirror=true,strictFacing=false,gestures=false,preview,active=()=>true,changed=()=>{}}){
  const hands=[tracker].flat().map((one,n,all)=>({tracker:one,side:all.length>1?["left","right"][n]:null,holding:false,last:null}));
  if(!root?.ownerDocument||hands.length>2||typeof gestures!=="boolean"||gestures&&hands.length!==1||![detect,seen,active,changed,...hands.flatMap(({tracker:t})=>[t?.start,t?.stop,t?.sample,t?.tick])].every(fn=>typeof fn==="function"))throw TypeError("hand camera options");
  const reset=one=>{one.holding=false;one.last=null;};
  const camera=sampledCamera({root,view,facing:mirror?"user":"environment",strictFacing,active,preview,every:33,forget(){for(const one of hands){reset(one);one.tracker.stop();}},
    changed(state){if(state==="live")for(const one of hands)one.tracker.start();changed(state);},
    read(source,timestamp,current){
      const got=detect(source,timestamp);
      if(!current())return;
      const aspect=source.videoWidth/source.videoHeight;
      for(const [n,one] of hands.entries()){
        if(!current())return;
        const chosen=sameHand(handCandidates(got,aspect,mirror,one.holding,gestures,one.last?.sample),one.last,aspect,one.side);
        if(!chosen){if(one.tracker.tick(timestamp))reset(one);seen(null,n);continue;}   // its tracker alone owns the allowed gap and cancellation
        const {sample,score,label,x,y,radius}=chosen;
        one.holding=sample.holding;one.last={label,x,y,radius,sample};seen(sample,n);
        if(current()&&one.tracker.sample({...sample,timestamp,confidence:score})===false){reset(one);seen(null,n);}
      }
    }});
  return camera;
}

// Optional live preview for a hand-tracking tool, not the detector's video. The
// mask is a whole-frame visibility switch (not face/scene segmentation). It is
// on for every activation and can be lifted only by its own trusted button.
function handPreview(root,{button,mount,...extra},source,mirror){
  const doc=root.ownerDocument;
  if(Object.keys(extra).length||button?.ownerDocument!==doc||mount?.ownerDocument!==doc||
     button.tagName!=="BUTTON"||button.type!=="button"||mount===button||mount===root||
     !root.contains(button)||!root.contains(mount)||mount.contains(button))throw TypeError("hand preview options");
  const events=new AbortController();
  let picture=null,live=false;
  const valid=()=>root.isConnected&&button.isConnected&&mount.isConnected&&root.contains(button)&&root.contains(mount)&&!root.closest("[hidden]")&&!doc.hidden;
  function mask(){
    mount.hidden=true;button.setAttribute("aria-pressed","true");
    const old=picture;picture=null;
    if(old){old.hidden=true;old.style.display="none";old.srcObject=null;old.pause();old.remove();old.load();}
  }
  function sync(on){
    live=on;mask();button.disabled=!on||!valid();
  }
  const watched=new MutationObserver(()=>{
    if(!valid()||(picture&&picture.parentElement!==mount)){mask();button.disabled=!live||!valid();}
  });
  watched.observe(root,{subtree:true,childList:true});
  button.addEventListener("click",async event=>{
    if(!event.isTrusted||!live||!valid())return;
    if(picture){mask();return;}
    const input=source();if(!input?.srcObject)return;
    const video=doc.createElement("video");
    video.muted=true;video.playsInline=true;video.autoplay=true;video.hidden=true;
    video.setAttribute("aria-hidden","true");
    video.style.cssText="display:none;width:min(100%,320px);height:auto;"+(mirror?"transform:scaleX(-1);":"");
    picture=video;button.setAttribute("aria-pressed","false");
    try{
      mount.append(video);video.srcObject=input.srcObject;
      await video.play();
      if(picture!==video)return;
      if(!live||!valid()||source()!==input||video.srcObject!==input.srcObject){mask();return;}
      video.hidden=false;video.style.display="block";mount.hidden=false;
    }catch{if(picture===video)mask();}
  },{signal:events.signal});
  sync(false);
  return {sync,dispose(){sync(false);events.abort();watched.disconnect();}};
}

// One loop over an explicit camera's detached source: read(source,timestamp,current) is synchronous, and current() is false once the camera stopped meanwhile.
function sampledCamera({root,view,facing,strictFacing=false,read,active,changed,every,forget,preview}){
  let timer,epoch=0,disposed=false,mask;
  const clear=()=>{epoch++;clearTimeout(timer);timer=undefined;mask?.sync(false);forget();};
  const camera=cameraSession({root,view,facing,strictFacing,width:640,height:480,active,
    changed:state=>{if(state==="idle"||state==="unavailable")clear();else mask?.sync(state==="live");changed(state);}});
  try{mask=preview===undefined?null:handPreview(root,preview,()=>camera.source,facing==="user");}
  catch(error){camera.dispose();throw error;}
  function scan(mine){
    if(mine!==epoch||camera.state!=="live")return;
    const source=camera.source;if(!source)return;
    try{if(source.videoWidth&&source.videoHeight)read(source,performance.now(),()=>mine===epoch&&Boolean(camera.source));}
    catch{stop();return;}
    if(mine===epoch&&camera.state==="live")timer=setTimeout(()=>scan(mine),every);
  }
  async function start(){
    if(disposed||camera.state==="requesting"||camera.state==="live")return false;
    clear();const mine=epoch;
    const ok=await camera.start();
    if(!ok||mine!==epoch)return false;
    scan(mine);return mine===epoch&&camera.state==="live";
  }
  function stop(){clear();camera.stop();}
  function dispose(){if(!disposed){disposed=true;clear();camera.dispose();mask?.dispose();}}
  return {start,stop,dispose,get state(){return camera.state;}};
}
