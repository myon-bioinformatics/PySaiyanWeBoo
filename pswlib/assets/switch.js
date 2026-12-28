/* 🔘 switch_html (#269 02): the switch is a native checkbox with role="switch", so a click, a tap and Space already toggle it without this
   module, and the browser reports its state as aria-checked. This adds Enter, which a checkbox ignores; a held key toggles once. Nothing stored or sent. */
export function bindSwitchKeys(root=document){
  if(!once("switch",root))return root;
  root.addEventListener("keydown",event=>{
    const target=event.target;
    if(event.key!=="Enter"||event.repeat||event.altKey||event.ctrlKey||event.metaKey||!target.matches('input[type="checkbox"][role="switch"]')||target.disabled)return;
    event.preventDefault();
    target.click();
  });
  return root;
}
if(typeof document!=="undefined")bindSwitchKeys();
