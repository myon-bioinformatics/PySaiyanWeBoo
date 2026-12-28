/* 🔦 coachmark_html / tour_html: one coachmark open at a time (opening one closes the others with "replaced"); the target is scrolled
   to the middle at once (no smooth scroll) and ringed by a fixed box whose shadow dims the rest, and the card (a non-modal dialog) stands on the
   free side. ✖️, Esc, OK, 次へ, skip and a dot close it and send ui-coachmark {action, step, steps, to?}; a tour opens its next step or sends
   ui-tour. When the last closes, the focus goes back to where it was. Nothing stored or sent. */
let coachFrom=null,coachChain=false;
/* The target, or null when there is none to light: a selector the browser refuses (only this coachmark goes without its target; the others
   still bind), no element, or an element with no box (display:none, zero width or height), which would put the ring at the top left. */
export function coachTarget(box){
  let el;try{el=document.querySelector(box.dataset.uiCoachTarget)}catch{return null}
  const r=el&&el.getBoundingClientRect();
  return r&&r.width>0&&r.height>0?el:null;
}
/* 💡 outside the target, so none of its tap area is covered: at its right, else its left, else above, else below; kept on the screen. */
export function coachSpotAt(r){
  const w=innerWidth,h=innerHeight,mid=r.top+r.height/2-22,center=r.left+r.width/2-22;
  const [x,y]=r.right+48<=w?[r.right+4,mid]:r.left>=48?[r.left-48,mid]:r.top>=48?[center,r.top-48]:[center,r.bottom+4];
  return [Math.min(w-44,Math.max(0,x)),Math.min(h-44,Math.max(0,y))];
}
const coachOpen=()=>document.querySelector("[data-ui-coach]>dialog[open]");
export function placeCoachmark(box){
  const dialog=box.querySelector(":scope>dialog"),ring=box.querySelector(":scope>[data-ui-coach-ring]"),spot=box.querySelector(":scope>[data-ui-coach-spot]");
  const el=coachTarget(box),r=el&&el.getBoundingClientRect();
  if(spot){spot.hidden=!el;if(el){const [x,y]=coachSpotAt(r);spot.style.left=`${x}px`;spot.style.top=`${y}px`}}
  ring.hidden=!(el&&dialog.open);
  if(ring.hidden){dialog.dataset.uiCoachSide="bottom";dialog.style.maxHeight="";return}
  Object.assign(ring.style,{left:`${r.left-4}px`,top:`${r.top-4}px`,width:`${r.width+8}px`,height:`${r.height+8}px`});
  const above=r.top,below=innerHeight-r.bottom,side=below>=above?"bottom":"top";
  dialog.dataset.uiCoachSide=side;dialog.style.maxHeight=`${Math.max(120,Math.floor((side==="bottom"?below:above)-16))}px`;
}
export function openCoachmark(box){
  const dialog=box.querySelector(":scope>dialog");
  if(!coachOpen()&&!coachChain)coachFrom=document.activeElement;
  for(const other of document.querySelectorAll("[data-ui-coach]>dialog[open]"))if(other!==dialog)other.close("replaced");
  if(dialog.open)return;
  const el=coachTarget(box);
  if(el)el.scrollIntoView({block:"center",inline:"nearest",behavior:"instant"});
  dialog.returnValue="";dialog.show();placeCoachmark(box);
}
export function bindCoachmarks(root=document){
  for(const box of root.querySelectorAll("[data-ui-coach]")){
    if(!once("coachmark",box))continue;
    const dialog=box.querySelector(":scope>dialog"),spot=box.querySelector(":scope>[data-ui-coach-spot]");let to=0;
    if(spot)spot.addEventListener("click",()=>openCoachmark(box));
    dialog.addEventListener("click",event=>{   // a dot: this coachmark asks for that step (the pager itself never moves)
      const dot=event.target.closest("[data-ui-pager-to]");if(!dot)return;
      event.stopPropagation();to=Number(dot.dataset.uiPagerTo)+1;dialog.close("goto");
    },true);
    dialog.addEventListener("close",()=>{
      placeCoachmark(box);
      const detail={action:dialog.returnValue,step:Number(box.dataset.uiCoachStep),steps:Number(box.dataset.uiCoachSteps)};
      if(detail.action==="goto")detail.to=to;
      coachChain=true;box.dispatchEvent(new CustomEvent("ui-coachmark",{bubbles:true,detail}));coachChain=false;
      if(!coachOpen())coachFrom.focus();
    });
    placeCoachmark(box);
    if("uiCoachOpen"in box.dataset)openCoachmark(box);
  }
}
export function startTour(tour,step=1){openCoachmark(tour.querySelectorAll(":scope>[data-ui-coach]")[step-1])}
export function bindTours(root=document){
  for(const tour of root.querySelectorAll("[data-ui-tour]")){
    if(!once("tour",tour))continue;
    tour.addEventListener("ui-coachmark",event=>{
      const {action,step,steps,to}=event.detail;
      if(action==="next"||action==="goto")startTour(tour,action==="next"?step+1:to);
      else tour.dispatchEvent(new CustomEvent("ui-tour",{bubbles:true,detail:{action:action==="ok"?"done":action,step,steps}}));
    });
    if("uiTourOpen"in tour.dataset)startTour(tour);
  }
}
if(typeof document!=="undefined"){
  document.addEventListener("keydown",event=>{if(event.key==="Escape")for(const d of document.querySelectorAll("[data-ui-coach]>dialog[open]"))d.close("escape")});
  const all=()=>{for(const box of document.querySelectorAll("[data-ui-coach]"))placeCoachmark(box)};
  addEventListener("resize",all);addEventListener("scroll",all,{capture:true,passive:true});
  document.addEventListener("click",event=>{
    const button=event.target instanceof Element&&event.target.closest("[data-ui-tour-start]");
    if(!button)return;
    const tour=document.getElementById(button.dataset.uiTourStart);
    if(tour?.hasAttribute("data-ui-tour")){bindCoachmarks();bindTours();startTour(tour);}
  });
  document.addEventListener("ui-chrome-view",()=>{bindCoachmarks();bindTours()});   // 🧰 a view's coachmarks (views.js runs this module once a page)
  bindCoachmarks();bindTours();
}
