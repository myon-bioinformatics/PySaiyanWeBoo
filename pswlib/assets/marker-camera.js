/* What an explicit camera is read for: an explicitly paired local marker, or a bare hand. cameraSession remains the only camera owner. */
import {cameraSession} from "./camera-session.js";
import {pinchSample} from "./hand.js";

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

// ✋ A bare hand before the camera works the same tool as a finger. detect(source,timestamp) is the host's own on-device detector
// ({landmarks:[21 points],handedness:[[{score}]]} or nothing); tracker is trackedHand(...), which judges and cancels. Only points leave here:
// seen({x,y,holding}) for a mark on the screen, seen(null) when no hand is there. No frame is copied.
export function handCamera({root,view,detect,tracker,seen=()=>{},mirror=true,active=()=>true,changed=()=>{}}){
  if(!root?.ownerDocument||![detect,seen,active,changed,tracker?.start,tracker?.stop,tracker?.sample,tracker?.tick].every(fn=>typeof fn==="function"))throw TypeError("hand camera options");
  let holding=false;
  const camera=sampledCamera({root,view,facing:mirror?"user":"environment",active,every:33,forget(){holding=false;tracker.stop();},
    changed(state){if(state==="live")tracker.start();changed(state);},
    read(source,timestamp,current){
      const got=detect(source,timestamp);
      if(!current())return;
      const sample=pinchSample(got?.landmarks?.[0],{aspect:source.videoWidth/source.videoHeight,mirror,holding});
      if(!sample){tracker.tick(timestamp);seen(null);return;}   // one missed frame is forgiven; a longer loss puts the object back
      holding=sample.holding;seen(sample);
      if(current())tracker.sample({...sample,timestamp,confidence:got.handedness?.[0]?.[0]?.score});
    }});
  return camera;
}

// One loop over an explicit camera's detached source: read(source,timestamp,current) is synchronous, and current() is false once the camera stopped meanwhile.
function sampledCamera({root,view,facing,read,active,changed,every,forget}){
  let timer,epoch=0,disposed=false;
  const clear=()=>{epoch++;clearTimeout(timer);timer=undefined;forget();};
  const camera=cameraSession({root,view,facing,width:640,height:480,active,
    changed:state=>{if(state==="idle"||state==="unavailable")clear();changed(state);}});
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
  function dispose(){if(!disposed){disposed=true;clear();camera.dispose();}}
  return {start,stop,dispose,get state(){return camera.state;}};
}
