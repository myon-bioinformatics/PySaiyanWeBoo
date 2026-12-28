/* 🍞 toast_html (#269 07): showToast(message, {tone, timeout, root}) and the ui-toast event (detail: {message, tone, timeout}) for pages that do not
   import this module. The message is read from the region's live line (a new node each time, so the same words are read again) and shown with a ✖️
   button. Info goes after toastTimeout(message) ms, paused while the pointer or the focus is on it or the page is hidden; an error, or timeout 0,
   stays until closed. Escape on a notice closes it. Each close sends ui-toast-close from the region. Nothing stored or sent. */
const MIN_MS=6000,PER_CHARACTER_MS=80,MAX_MS=20000,open=new Set();
export function toastTimeout(message,tone="info"){return tone==="error"?0:Math.min(MAX_MS,Math.max(MIN_MS,PER_CHARACTER_MS*[...String(message)].length))}
export function showToast(message,{tone="info",timeout,root}={}){
  const box=root&&root.matches&&root.matches("[data-ui-toasts]")?root:document.querySelector("[data-ui-toasts]");
  if(!box)throw new Error("the page has no toast_html region");
  if(tone!=="info"&&tone!=="error")throw new RangeError('a toast\'s tone is "info" or "error"');
  const text=String(message),wait=timeout===undefined?toastTimeout(text,tone):timeout;
  if(typeof wait!=="number"||!Number.isFinite(wait)||wait<0)throw new RangeError("a toast's timeout is 0 (until closed) or more milliseconds");
  const item=document.createElement("li"),words=document.createElement("span"),shut=document.createElement("button"),said=document.createElement("span");
  item.className="ui-toast";item.dataset.uiTone=tone;
  words.className="ui-toast-text";words.textContent=text;
  shut.type="button";shut.className="ui-toast-close";shut.textContent="✖️";shut.setAttribute("aria-label",`${box.dataset.uiToastClose}: ${text}`);
  item.append(words,shut);
  box.querySelector("[data-ui-toast-list]").append(item);
  said.textContent=text;
  box.querySelector(tone==="error"?"[data-ui-toast-alert]":"[data-ui-toast-polite]").replaceChildren(said);
  let timer=0,left=wait,started=0,closed=false,hovered=false,focused=false;
  const pause=()=>{if(timer){clearTimeout(timer);timer=0;left-=Date.now()-started}};
  const resume=()=>{if(closed||wait===0||timer||hovered||focused||document.visibilityState==="hidden")return;started=Date.now();timer=setTimeout(close,Math.max(0,left))};
  const close=()=>{
    if(closed)return;
    closed=true;clearTimeout(timer);open.delete(control);
    const next=item.contains(document.activeElement)?(item.nextElementSibling||item.previousElementSibling):null;
    item.remove();
    if(said.isConnected)said.remove();
    if(next)next.querySelector("button").focus();
    box.dispatchEvent(new CustomEvent("ui-toast-close",{bubbles:true,detail:{message:text,tone}}));
  };
  const control={element:item,close,pause,resume};
  item.addEventListener("pointerenter",()=>{hovered=true;pause()});
  item.addEventListener("pointerleave",()=>{hovered=false;resume()});
  item.addEventListener("focusin",()=>{focused=true;pause()});
  item.addEventListener("focusout",event=>{if(!item.contains(event.relatedTarget)){focused=false;resume()}});
  item.addEventListener("keydown",event=>{if(event.key==="Escape"){event.preventDefault();close()}});
  shut.addEventListener("click",close);
  open.add(control);
  resume();
  return control;
}
if(typeof document!=="undefined"){
  document.addEventListener("visibilitychange",()=>{for(const toast of open)document.visibilityState==="hidden"?toast.pause():toast.resume()});
  document.addEventListener("ui-toast",event=>{
    const detail=event.detail||{},root=event.target instanceof Element?event.target.closest("[data-ui-toasts]"):null;
    showToast(detail.message,{tone:detail.tone,timeout:detail.timeout,root});
  });
}
