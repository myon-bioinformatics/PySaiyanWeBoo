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

// ✋ A bare hand before the camera works the same tool as a finger. detect(source,timestamp) supplies aligned landmarks
// and reliable Left/Right handedness categories; tracker is trackedHand(...). Only points leave here, never a frame.
// Palm continuity is deliberately conservative; the result-array index is not an identity.
function handCandidates(got,aspect,mirror,holding){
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
    const sample=[4,8].every(finite)?pinchSample(points,{aspect,mirror,holding}):null;
    const valid=sample&&[sample.x,sample.y].every(v=>Number.isFinite(v)&&v>=0&&v<=1);
    return [{label:valid?label:null,score,x,y,radius,sample:valid?sample:null}];
  });
}
function sameHand(candidates,last,aspect){
  if(!last)return candidates.length===1&&candidates[0].label?candidates[0]:null;
  const distance=(a,b)=>Math.hypot((a.x-b.x)*aspect,a.y-b.y);
  const matches=candidates.filter(p=>p.label===last.label&&distance(p,last)<=Math.min(.25,Math.max(.12,1.5*Math.max(p.radius,last.radius))));
  if(matches.length!==1)return null;
  const chosen=matches[0];
  // Occluded/overlapping hands are not evidence of release, even when the
  // detector assigned a label. Brief uncertainty is a missed frame.
  return candidates.some(p=>p!==chosen&&distance(p,chosen)<=Math.max(.04,(p.radius+chosen.radius)/2))?null:chosen;
}
export function handCamera({root,view,detect,tracker,seen=()=>{},mirror=true,active=()=>true,changed=()=>{}}){
  if(!root?.ownerDocument||![detect,seen,active,changed,tracker?.start,tracker?.stop,tracker?.sample,tracker?.tick].every(fn=>typeof fn==="function"))throw TypeError("hand camera options");
  let holding=false,last=null;
  const reset=()=>{holding=false;last=null;};
  const camera=sampledCamera({root,view,facing:mirror?"user":"environment",active,every:33,forget(){reset();tracker.stop();},
    changed(state){if(state==="live")tracker.start();changed(state);},
    read(source,timestamp,current){
      const got=detect(source,timestamp);
      if(!current())return;
      const aspect=source.videoWidth/source.videoHeight,chosen=sameHand(handCandidates(got,aspect,mirror,holding),last,aspect);
      if(!chosen){if(tracker.tick(timestamp))reset();seen(null);return;}   // tracker alone owns the allowed gap and cancellation
      const {sample,score,label,x,y,radius}=chosen;
      holding=sample.holding;last={label,x,y,radius};seen(sample);
      if(current()&&tracker.sample({...sample,timestamp,confidence:score})===false){reset();seen(null);}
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
