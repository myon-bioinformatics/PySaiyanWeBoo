/* PSWB sheet (#269 15): a button opens its bottom sheet (a modal <dialog>); Tab and Shift+Tab stay inside; ✖️, Esc and the backdrop close it and the focus goes back to the button. sheet_html builds it. */
const FOCUSABLE='a[href],button:not([disabled]),input:not([disabled]):not([type="hidden"]),select:not([disabled]),textarea:not([disabled]),summary,[tabindex]:not([tabindex="-1"])';
export function openSheet(dialog){bindSheet(dialog);if(!dialog.open)dialog.showModal()}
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
  dialog.addEventListener("keydown",event=>trap(dialog,event));
  dialog.addEventListener("click",event=>{
    // Only a click on the dialog box itself can be the backdrop: Enter or Space on a button or link inside sends a click at 0,0, and
    // that must never close the sheet. The sheet's own padding is the dialog too, so the point must also be outside its box.
    if(event.target instanceof Element&&event.target.closest('a[href^="#"]')){dialog.close();return}   // 🔗 a link to a place on this page: the sheet would cover it
    if(event.target!==dialog)return;
    const r=dialog.getBoundingClientRect();
    if(event.clientX<r.left||event.clientX>r.right||event.clientY<r.top||event.clientY>r.bottom)dialog.close("backdrop");
  });
}
/* Bind every sheet under root (its keys and its backdrop); the openers need nothing (one listener on the document). */
export function bindSheets(root=document){
  for(const dialog of root.querySelectorAll("dialog[data-ui-sheet]"))bindSheet(dialog);
}
if(typeof document!=="undefined"){
  // One listener for every opener, now and added later (openSheet binds a sheet it has not seen and does nothing to one already open),
  // so one copy of this module serves the whole page.
  document.addEventListener("click",event=>{
    const button=event.target instanceof Element&&event.target.closest("[data-ui-sheet-open]");
    if(button)return openSheet(document.getElementById(button.dataset.uiSheetOpen));
    const place=event.target instanceof Element&&event.target.closest('[popover] a[href^="#"]');if(place)place.closest("[popover]").hidePopover();   // 🔗 a menu's link to a place on this page: the popover would cover it
  });
  bindSheets();
}
