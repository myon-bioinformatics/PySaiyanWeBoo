/* A rotary dial over a range input (dial_html): drag around its centre, turn the wheel, or use the range's own keys. Value and events stay the input's. */
export function dialAngle(value,min,max){const span=max-min;const t=span>0?(Number(value)-min)/span:0;return -135+270*Math.min(1,Math.max(0,t))}
export function dialValue(angle,min,max,step){const t=(Math.min(135,Math.max(-135,angle))+135)/270,raw=min+t*(max-min),s=step>0?step:1;
 const v=min+Math.round((raw-min)/s)*s;return Math.min(max,Math.max(min,Number(v.toFixed(6))))}
const angleAt=(x,y,r)=>Math.atan2(x-(r.left+r.width/2),(r.top+r.height/2)-y)*180/Math.PI;
export function bindDial(root=document){
 for(const dial of root.querySelectorAll("[data-ui-dial]")){const input=dial.querySelector('input[type="range"]');if(!input||dial.dataset.uiDialBound)continue;dial.dataset.uiDialBound="";
  const num=k=>Number(input[k])||0,paint=()=>dial.style.setProperty("--ui-dial-angle",dialAngle(input.value,num("min"),num("max"))+"deg");
  const turn=(x,y)=>{const a=angleAt(x,y,dial.getBoundingClientRect());
   const v=dialValue(a,num("min"),num("max"),Number(input.step)||0);if(String(v)===input.value)return;input.value=v;input.dispatchEvent(new Event("input",{bubbles:true}));input.dispatchEvent(new Event("change",{bubbles:true}))};
  dial.addEventListener("pointerdown",e=>{if(e.button)return;e.preventDefault();dial.setPointerCapture(e.pointerId);dial.dataset.uiDialDrag="";input.focus({preventScroll:true});turn(e.clientX,e.clientY)});
  dial.addEventListener("pointermove",e=>{if("uiDialDrag"in dial.dataset)turn(e.clientX,e.clientY)});
  for(const t of["pointerup","pointercancel","lostpointercapture"])dial.addEventListener(t,()=>{delete dial.dataset.uiDialDrag});
  dial.addEventListener("wheel",e=>{e.preventDefault();e.deltaY<0?input.stepUp():input.stepDown();input.dispatchEvent(new Event("input",{bubbles:true}));input.dispatchEvent(new Event("change",{bubbles:true}))},{passive:false});
  input.addEventListener("input",paint);paint()}
 bindRotaryDial(root)}

/* Pure bounded clockwise turn, with angle samples in object coordinates (degrees from vertical).
   A hand/AR adapter can supply the same samples without reproducing the DOM pointer projection. */
export function rotaryTurn(travel, previous, angle, limit){
 const delta=((angle-previous+180)%360+360)%360-180;
 return Math.min(limit,Math.max(0,travel+delta));
}
export function bindRotaryDial(root=document){
 for(const dial of root.querySelectorAll("[data-ui-rotary]")){
  if(dial.hasAttribute("data-rotary-bound"))continue;
  dial.setAttribute("data-rotary-bound","");
  const stage=dial.querySelector(".ui-rotary-stage"),ring=dial.querySelector(".ui-rotary-ring");
  const output=dial.querySelector("[data-rotary-output]"),remove=dial.querySelector("[data-rotary-remove]"),clear=dial.querySelector("[data-rotary-clear]");
  let gesture=null,digits="";
  const ready=()=>gesture&&gesture.travel>=gesture.limit-6;
  const paint=()=>{output.textContent=digits;remove.disabled=clear.disabled=!digits};
  const commit=digit=>{digits+=digit;paint()};
  const angle=e=>angleAt(e.clientX,e.clientY,stage.getBoundingClientRect());
  const sample=e=>{
   if(!gesture||gesture.id!==e.pointerId)return;
   const r=stage.getBoundingClientRect(),dx=e.clientX-(r.left+r.width/2),dy=e.clientY-(r.top+r.height/2);
   // Crossing the central hub has no defined turning direction; do not invent one.
   if(Math.hypot(dx,dy)<r.width*.13){gesture.previous=null;return}
   const a=angleAt(e.clientX,e.clientY,r);
   if(gesture.previous!==null)gesture.travel=rotaryTurn(gesture.travel,gesture.previous,a,gesture.limit);
   gesture.previous=a;
   stage.toggleAttribute("data-rotary-ready",Boolean(ready()));
   ring.style.setProperty("--rotary-turn",gesture.travel+"deg");
  };
  const finish=(e,accept)=>{
   if(!gesture||gesture.id!==e.pointerId)return;
   const done=gesture,complete=ready();gesture=null;
   stage.removeAttribute("data-rotary-ready");
   if(accept&&complete)commit(done.digit);
   ring.removeAttribute("data-rotary-drag");ring.style.setProperty("--rotary-turn","0deg");
  };
  ring.addEventListener("pointerdown",e=>{
   const hole=e.target.closest("[data-rotary-digit]");
   if(!hole||e.button||gesture||ring.getAnimations().some(a=>a.playState==="running"))return;
   gesture={id:e.pointerId,digit:hole.dataset.rotaryDigit,limit:Number(hole.dataset.rotaryTravel),previous:angle(e),travel:0};
   e.preventDefault();hole.focus({preventScroll:true});ring.setPointerCapture(e.pointerId);
   ring.setAttribute("data-rotary-drag","");
  });
  ring.addEventListener("pointermove",sample);
  ring.addEventListener("pointerup",e=>{sample(e);finish(e,true)});
  for(const type of ["pointercancel","lostpointercapture"])ring.addEventListener(type,e=>finish(e,false));
  ring.addEventListener("click",e=>{
   const hole=e.target.closest("[data-rotary-digit]");
   if(hole&&e.detail===0&&!gesture)commit(hole.dataset.rotaryDigit);
  });
  remove.addEventListener("click",()=>{digits=digits.slice(0,-1);paint()});
  clear.addEventListener("click",()=>{digits="";paint()});
 }
}
if(typeof document!=="undefined")bindDial();
