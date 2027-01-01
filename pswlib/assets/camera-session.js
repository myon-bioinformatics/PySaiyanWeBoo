/* One explicit camera owner per document. No frame extraction, renderer, storage or network. */
export function cameraSession(options){
  const {root,view,facing="user",strictFacing=false,width,height,active=()=>true,changed=()=>{}}=options;
  if(!root?.ownerDocument||!["user","environment"].includes(facing)||typeof strictFacing!=="boolean"||typeof active!=="function"||typeof changed!=="function"||
     Object.keys(options).some(k=>!["root","view","facing","strictFacing","width","height","active","changed"].includes(k))||
     ![width,height].every(n=>n===undefined||(Number.isInteger(n)&&n>0&&n<=4096)))throw TypeError("camera session options");
  const doc=root.ownerDocument, win=doc.defaultView, owner={};
  const video=doc.createElement("video");
  video.muted=true;video.playsInline=true;video.autoplay=true;video.hidden=true;
  video.setAttribute("aria-hidden","true");
  const events=new AbortController();
  let stream=null, token=0, state="idle", disposed=false, ends, watched, permission;
  const allowed=()=>!disposed&&root.isConnected&&!doc.hidden&&!root.closest("[hidden]")&&active()&&!video.isConnected;
  const say=next=>{state=next;try{changed(next);}catch{}};
  const release=got=>{for(const track of got?.getTracks()??[])track.stop();};
  // An explicit side is a privacy boundary, not an ideal preference. Unknown is not a match.
  const facingMatches=got=>{
    if(!strictFacing)return true;
    try{const tracks=got.getVideoTracks();return tracks.length>0&&tracks.every(track=>track.readyState==="live"&&track.getSettings?.()?.facingMode===facing);}
    catch{return false;}
  };
  const stop=(reason="idle")=>{
    token++;
    ends?.abort();ends=undefined;permission=undefined;watched?.disconnect();watched=undefined;
    release(stream);stream=null;video.pause();video.srcObject=null;video.hidden=true;
    if(state!==reason)say(reason);
  };
  async function start(){
    if(state==="requesting"||state==="live")return false;
    if(!allowed()||!win.navigator.mediaDevices?.getUserMedia){say("unavailable");return false;}
    const mine=++token;say("requesting");
    // Same-document ownership is a transient event, not a second registry.
    doc.dispatchEvent(new win.CustomEvent("ui-camera-owner",{detail:owner}));
    if(mine!==token||!allowed()){if(mine===token)stop();return false;}
    // Only the camera's root/ancestors, not the whole document subtree.
    // Rebind after a move so hiding a new ancestor still releases the camera.
    let ancestors=[];
    const observeAncestors=()=>{
      const chain=[];for(let node=root;node;node=node.parentElement)chain.push(node);
      if(chain.length===ancestors.length&&chain.every((node,i)=>node===ancestors[i]))return;
      watched.disconnect();ancestors=chain;
      for(const node of chain)watched.observe(node,{attributes:true,attributeFilter:["hidden"],childList:true});
    };
    watched=new MutationObserver(()=>{if(!allowed())stop();else observeAncestors();});
    observeAncestors();
    try{
      const got=await win.navigator.mediaDevices.getUserMedia({audio:false,video:{facingMode:strictFacing?{exact:facing}:{ideal:facing},...(width?{width:{ideal:width}}:{}),...(height?{height:{ideal:height}}:{})}});
      if(mine!==token||!allowed()){release(got);if(mine===token)stop();return false;}
      if(!got.getVideoTracks().length||got.getAudioTracks().length||!facingMatches(got)){release(got);stop("unavailable");return false;}
      stream=got;ends=new AbortController();
      for(const track of got.getTracks())track.addEventListener("ended",()=>stop("unavailable"),{once:true,signal:ends.signal});
      // Permission API may be unsupported; track "ended" remains mandatory.
      Promise.resolve().then(()=>win.navigator.permissions?.query({name:"camera"})).then(value=>{
        if(mine!==token||!value)return;
        permission=value;const revoke=()=>{if(permission.state==="denied")stop("unavailable");};
        permission.addEventListener("change",revoke,{signal:ends.signal});revoke();
      }).catch(()=>{});
      video.srcObject=stream;await video.play();
      if(mine!==token||!allowed()){if(mine===token)stop();return false;}
      if(!facingMatches(stream)){stop("unavailable");return false;}
      say("live");return true;
    }catch{
      if(mine===token)stop("unavailable");return false;
    }
  }
  const departure=event=>{if(!allowed()||(view&&event.detail?.name&&event.detail.name!==view))stop();};
  const on=(target,type,handler)=>target.addEventListener(type,handler,{signal:events.signal});
  on(doc,"ui-camera-owner",event=>{if(event.detail!==owner&&(state==="requesting"||state==="live"))stop();});
  on(doc,"visibilitychange",()=>{if(doc.hidden)stop();});
  on(doc,"ui-view-loading",departure);on(doc,"ui-chrome-view",departure);
  on(win,"pagehide",()=>stop());
  return {start,stop,get state(){return state;},
    // Detached, hidden source for a trusted on-device detector; not a picture.
    get source(){if(state!=="live")return null;if(!allowed()){stop();return null;}if(!facingMatches(stream)){stop("unavailable");return null;}return video;},
    dispose(){if(!disposed){disposed=true;stop();events.abort();}}};
}
