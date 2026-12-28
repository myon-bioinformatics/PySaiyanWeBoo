/* PSWB carousel (#269 12): ⬅️ ➡️, a dot per slide, a 48px horizontal swipe (finger or pen) and ←/→/Home/End in the slider; one slide shown, no motion. carousel_html builds it; Python's pager_index is the reference for carouselIndex. */
export function carouselIndex(index,count,action,wrap=false){
  const last=Math.max(0,count-1);
  if(Number.isInteger(action))return Math.min(last,Math.max(0,action));
  if(action==="first"||action==="last")return action==="first"?0:last;
  if(action!=="prev"&&action!=="next")throw new RangeError(`unknown carousel action: ${action}`);
  const target=index+(action==="next"?1:-1);
  return wrap&&count>0?((target%count)+count)%count:Math.min(last,Math.max(0,target));
}
/* Show slide `to` of root (a step word or a number from 0): the dots, ⬅️ ➡️, n/N and ui-carousel follow. Returns the slide shown. */
export function showSlide(root,to){
  const slides=[...root.querySelectorAll("[data-ui-slide]")],dots=[...root.querySelectorAll("[data-ui-carousel-to]")],count=slides.length;
  const wrap=root.hasAttribute("data-ui-carousel-wrap"),from=slides.findIndex(s=>!s.hidden),at=carouselIndex(from,count,to,wrap);
  slides.forEach((s,i)=>{s.hidden=i!==at});
  dots.forEach((d,i)=>{d.textContent=i===at?"●":"○";if(i===at)d.setAttribute("aria-current","true");else d.removeAttribute("aria-current")});
  for(const b of root.querySelectorAll("[data-ui-carousel-go]"))b.disabled=carouselIndex(at,count,b.dataset.uiCarouselGo,wrap)===at;
  root.querySelector(".ui-carousel-at").textContent=`${at+1}/${count}`;
  if(at!==from)root.dispatchEvent(new CustomEvent("ui-carousel",{bubbles:true,detail:{index:at,count}}));
  return at;
}
const KEYS={ArrowLeft:"prev",ArrowRight:"next",Home:"first",End:"last"};
export function bindCarousel(root=document){
  for(const el of root.querySelectorAll("[data-ui-carousel]")){
    if(!once("carousel",el))continue;
    el.addEventListener("click",event=>{
      const button=event.target.closest("[data-ui-carousel-go],[data-ui-carousel-to]");
      if(!button)return;
      showSlide(el,button.dataset.uiCarouselGo||Number(button.dataset.uiCarouselTo));
      if(button.disabled)el.focus();                     // ⬅️ or ➡️ turned off under the focus: the slider keeps it, so the keys still work
    });
    el.addEventListener("keydown",event=>{
      const step=KEYS[event.key];
      if(!step||event.altKey||event.ctrlKey||event.metaKey||event.target.closest("input,select,textarea,[contenteditable]"))return;
      event.preventDefault();
      showSlide(el,step);
    });
    const area=el.querySelector(".ui-carousel-slides");
    let start=null;
    area.addEventListener("pointerdown",event=>{start=event.isPrimary&&event.pointerType!=="mouse"?[event.clientX,event.clientY]:null});
    area.addEventListener("pointercancel",()=>{start=null});
    area.addEventListener("pointerup",event=>{
      if(!start)return;
      const dx=event.clientX-start[0],dy=event.clientY-start[1];
      start=null;
      if(Math.abs(dx)>=48&&Math.abs(dx)>Math.abs(dy))showSlide(el,dx<0?"next":"prev");
    });
  }
}
if(typeof document!=="undefined")bindCarousel();
