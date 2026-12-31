/* One reusable frame sampler for an explicitly paired local marker; cameraSession remains the only camera owner. */
import {cameraSession} from "./camera-session.js";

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
  const canvas=root.ownerDocument.createElement("canvas");
  let timer,epoch=0,disposed=false;
  const clear=()=>{epoch++;clearTimeout(timer);timer=undefined;canvas.width=0;canvas.height=0;};
  const camera=cameraSession({root,view,facing:"environment",width:640,height:480,active,
    changed:state=>{if(state==="idle"||state==="unavailable")clear();changed(state);}});
  function scan(mine){
    if(mine!==epoch||camera.state!=="live")return;
    const source=camera.source;if(!source)return;
    try{
      if(source.videoWidth&&source.videoHeight){
        const scale=Math.min(1,640/Math.max(source.videoWidth,source.videoHeight));
        const timestamp=performance.now(),p=locate(framePixels(source,Math.max(1,source.videoWidth*scale),Math.max(1,source.videoHeight*scale),canvas));
        // Do not keep raw pixels after a synchronous sample, even between frames.
        canvas.width=0;canvas.height=0;
        if(mine===epoch&&camera.source)point(timestamp,p&&[p.x,p.y].every(n=>Number.isFinite(n)&&n>=0&&n<=1)?{x:p.x,y:p.y}:null);
      }
    }catch{stop();return;}
    if(mine===epoch&&camera.state==="live")timer=setTimeout(()=>scan(mine),80);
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
