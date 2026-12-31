/* PSWB sheet (#269 15): a button opens its bottom sheet (a modal <dialog closedby="any">); Tab and Shift+Tab stay inside; ✖️, Esc and the backdrop close it and the focus goes back to the button. sheet_html builds it. */
const FOCUSABLE='a[href],button:not([disabled]),input:not([disabled]):not([type="hidden"]),select:not([disabled]),textarea:not([disabled]),summary,[tabindex]:not([tabindex="-1"])';
/* Opening clears returnValue: Esc and light dismiss set no value of their own, so without the reset a reopened confirm would report
   the last close's "confirm" again when it is dismissed. openSheet resets at once; the toggle listener in bindSheet covers a sheet
   page code opens with showModal() itself. */
export function openSheet(dialog){bindSheet(dialog);if(!dialog.open){dialog.returnValue="";dialog.showModal()}}
function trap(dialog,event){
  if(event.key!=="Tab"||!dialog.matches(":modal"))return;                       // a sheet shown beside the page (show()) lets Tab leave it
  const items=[...dialog.querySelectorAll(FOCUSABLE)].filter(el=>el.getClientRects().length),first=items[0],last=items[items.length-1];
  const at=document.activeElement,inside=items.includes(at);
  // From the last control to the first and back, and from a click on plain text to the nearest end: never out to the page or the browser.
  if(inside&&at!==(event.shiftKey?first:last))return;
  event.preventDefault();
  (event.shiftKey?last:first).focus();
}
/* One sheet's keys and backdrop, once: at load, and at its first opening for a sheet added later (a view's <template>, #689). */
function bindSheet(dialog){
  if(!once("sheet",dialog))return;
  let backdrop=false;
  const outside=event=>{const r=dialog.getBoundingClientRect();
    return event.clientX<r.left||event.clientX>r.right||event.clientY<r.top||event.clientY>r.bottom};
  dialog.addEventListener("toggle",event=>{if(event.newState==="open"&&dialog.open)dialog.returnValue=""});   // still open: a same-task close keeps its value
  dialog.addEventListener("keydown",event=>trap(dialog,event));
  // closedby="any" light-dismisses natively and sets no returnValue; remember a press that began on the backdrop so the close
  // request it sends still reports "backdrop", as the click handler below does where closedby is unknown. A press that ends
  // inside the sheet is no backdrop press (the click that follows clears the mark).
  dialog.addEventListener("pointerdown",event=>{backdrop=event.target===dialog&&outside(event)});
  dialog.addEventListener("cancel",()=>{if(backdrop){dialog.returnValue="backdrop";backdrop=false}});
  dialog.addEventListener("click",event=>{
    backdrop=false;
    // Only a click on the dialog box itself can be the backdrop: Enter or Space on a button or link inside sends a click at 0,0, and
    // that must never close the sheet. The sheet's own padding is the dialog too, so the point must also be outside its box.
    if(event.target instanceof Element&&event.target.closest('a[href^="#"]')){dialog.close();return}   // 🔗 a link to a place on this page: the sheet would cover it
    if(event.target!==dialog)return;
    if(outside(event))dialog.close("backdrop");
  });
}
/* Bind every sheet under root (its keys and its backdrop); the openers need nothing (one listener on the document). */
export function bindSheets(root=document){
  for(const dialog of root.querySelectorAll("dialog[data-ui-sheet]"))bindSheet(dialog);
}
if(typeof document!=="undefined"){
  // One listener for every opener, now and added later (openSheet binds a sheet it has not seen and does nothing to one already open),
  // so one copy of this module serves the whole page. Where invoker commands are known the button's commandfor/command="show-modal"
  // opens the sheet itself: the click fires before the command, so bind first (the toggle listener resets returnValue, also for a
  // sheet added later) and do not open it again here. Everywhere else this listener is the opener (showModal fallback).
  document.addEventListener("click",event=>{
    const button=event.target instanceof Element&&event.target.closest("[data-ui-sheet-open]");
    if(button){const dialog=document.getElementById(button.dataset.uiSheetOpen);
      if("commandForElement" in button&&button.commandForElement===dialog){bindSheet(dialog);return}
      return openSheet(dialog)}
    const place=event.target instanceof Element&&event.target.closest('[popover] a[href^="#"]');if(place)place.closest("[popover]").hidePopover();   // 🔗 a menu's link to a place on this page: the popover would cover it
  });
  bindSheets();
}
