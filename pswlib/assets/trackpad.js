/* 🖱️ trackpad_html: moveCursor(box, x, y) moves cursor in [0..100]% via drag, mouse move, or arrow keys; dispatches ui-cursor. */
const clamp=v=>Math.max(0,Math.min(100,Math.round(v*100)/100));
export function moveCursor(box,x,y,clicked=false){
  const nx=clamp(x),ny=clamp(y);
  box.style.setProperty("--ui-cursor-x",String(nx));
  box.style.setProperty("--ui-cursor-y",String(ny));
  const pos=box.querySelector("[data-ui-trackpad-pos]");
  if(pos)pos.textContent=`x: ${Math.round(nx)}% · y: ${Math.round(ny)}%`;
  box.dispatchEvent(new CustomEvent("ui-cursor",{bubbles:true,detail:{x:nx,y:ny,clicked}}));
  return{x:nx,y:ny,clicked};
}
export function bindTrackpad(root=document){
  for(const box of root.querySelectorAll("[data-ui-trackpad]")){
    if(!once("trackpad",box))continue;
    const surface=box.querySelector("[data-ui-trackpad-surface]");
    const clickBtn=box.querySelector("[data-ui-trackpad-click]");
    const cur=()=>({x:Number(box.style.getPropertyValue("--ui-cursor-x")||50),y:Number(box.style.getPropertyValue("--ui-cursor-y")||50)});
    let last=null;
    surface.addEventListener("pointerdown",e=>{last={x:e.clientX,y:e.clientY};surface.setPointerCapture?.(e.pointerId);});
    surface.addEventListener("pointermove",e=>{
      const rect=surface.getBoundingClientRect();
      if(!rect.width||!rect.height)return;
      if(last){
        const dx=((e.clientX-last.x)/rect.width)*100,dy=((e.clientY-last.y)/rect.height)*100;
        last={x:e.clientX,y:e.clientY};
        const p=cur();moveCursor(box,p.x+dx,p.y+dy,false);
      }else if(e.pointerType==="mouse"){
        moveCursor(box,((e.clientX-rect.left)/rect.width)*100,((e.clientY-rect.top)/rect.height)*100,false);
      }
    });
    const end=()=>{last=null;};
    surface.addEventListener("pointerup",end);
    surface.addEventListener("pointercancel",end);
    surface.addEventListener("keydown",e=>{
      const p=cur(),step=e.shiftKey?10:2;
      if(e.key==="ArrowLeft"){e.preventDefault();moveCursor(box,p.x-step,p.y);}
      else if(e.key==="ArrowRight"){e.preventDefault();moveCursor(box,p.x+step,p.y);}
      else if(e.key==="ArrowUp"){e.preventDefault();moveCursor(box,p.x,p.y-step);}
      else if(e.key==="ArrowDown"){e.preventDefault();moveCursor(box,p.x,p.y+step);}
      else if(e.key==="Enter"||e.key===" "){e.preventDefault();moveCursor(box,p.x,p.y,true);}
    });
    if(clickBtn)clickBtn.addEventListener("click",()=>{const p=cur();moveCursor(box,p.x,p.y,true);});
  }
}
if(typeof document!=="undefined")bindTrackpad();
