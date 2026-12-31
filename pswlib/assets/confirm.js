/* ✅ confirm_html (#269 投稿 2-06): a button opens a bottom sheet (sheet.js); confirm and cancel are method=dialog buttons (no swipe).
   bindConfirm() sends ui-confirm (detail: {confirmed}) when the sheet closes. Nothing stored or sent. */
export function bindConfirm(root=document){
  for(const box of root.querySelectorAll("[data-ui-confirm]")){
    if(!once("confirm",box))continue;
    const dialog=box.querySelector("dialog[data-ui-sheet]");
    dialog.addEventListener("close",()=>{
      box.dispatchEvent(new CustomEvent("ui-confirm",{bubbles:true,detail:{confirmed:dialog.returnValue==="confirm"}}));
    });
  }
}
/* askConfirm(message,{title,confirmLabel,cancelLabel}): the same sheet, asked by a script in the middle of a task (built here, so a page needs
   only the bundle's sheet styles); resolves true for confirm, false for cancel, ✖️, Esc or the backdrop. */
export function askConfirm(message,{title="",confirmLabel="確定",cancelLabel="やめる"}={}){
  const make=(tag,props={},...kids)=>{const node=Object.assign(document.createElement(tag),props);node.append(...kids);return node};
  const words=String(message),dialog=make("dialog",{className:"ui-sheet"});
  const pick=(value,label,act)=>{const b=make("button",{type:"submit",className:"ui-button",value},label);b.dataset.uiConfirmAct=act;return b};
  const shut=make("button",{type:"submit",className:"ui-sheet-close",value:"close",title:cancelLabel},"✖️");shut.setAttribute("aria-label",cancelLabel);
  dialog.dataset.uiSheet="";dialog.setAttribute("closedby","any");dialog.setAttribute("aria-label",title||words);
  dialog.append(make("div",{className:"ui-sheet-head"},...(title?[make("h2",{className:"ui-sheet-title"},title)]:[]),make("form",{method:"dialog"},shut)),
   make("div",{className:"ui-sheet-body"},make("p",{className:"ui-confirm-message"},words),
    make("form",{method:"dialog",className:"ui-confirm-actions"},pick("confirm",confirmLabel,"ok"),pick("cancel",cancelLabel,"cancel"))));
  let backdrop=false;
  const outside=e=>{const r=dialog.getBoundingClientRect();
   return e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom};
  dialog.addEventListener("pointerdown",e=>{backdrop=e.target===dialog&&outside(e)});
  dialog.addEventListener("cancel",()=>{if(backdrop){dialog.returnValue="cancel";backdrop=false}});   // closedby light dismiss, as sheet.js
  dialog.addEventListener("click",e=>{   // the backdrop where closedby is unknown: the dialog itself, outside its box (as sheet.js)
   backdrop=false;
   if(e.target===dialog&&outside(e))dialog.close("cancel")});
  return new Promise(resolve=>{dialog.addEventListener("close",()=>{dialog.remove();resolve(dialog.returnValue==="confirm")},{once:true});
   document.body.append(dialog);dialog.showModal()});
}
if(typeof document!=="undefined")bindConfirm();
