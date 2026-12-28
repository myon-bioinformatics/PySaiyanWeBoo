/* ⌨️ keyboard_html: pressKey(box, key) updates target input/textarea and dispatches ui-key {key, value, shift}. */
export function pressKey(box,key){
  const shiftBtn=box.querySelector('[data-ui-key="Shift"]');
  if(key==="Shift"){
    const on=shiftBtn?shiftBtn.getAttribute("aria-pressed")!=="true":false;
    if(shiftBtn)shiftBtn.setAttribute("aria-pressed",String(on));
    box.dispatchEvent(new CustomEvent("ui-key",{bubbles:true,detail:{key,value:null,shift:on}}));
    return null;
  }
  const shift=shiftBtn?shiftBtn.getAttribute("aria-pressed")==="true":false;
  const targetId=box.dataset.uiKeyboardTarget;
  const target=targetId?document.getElementById(targetId):null;
  let value=target&&typeof target.value==="string"?target.value:null;
  if(target&&value!==null){
    if(key==="Backspace")value=value.slice(0,-1);
    else if(key==="Space")value+=" ";
    else if(key==="Enter"){if(target.tagName==="TEXTAREA")value+="\n";}
    else value+=shift?key.toUpperCase():key;
    target.value=value;
    target.dispatchEvent(new Event("input",{bubbles:true}));
  }
  box.dispatchEvent(new CustomEvent("ui-key",{bubbles:true,detail:{key,value,shift}}));
  return value;
}
export function bindKeyboard(root=document){
  for(const box of root.querySelectorAll("[data-ui-keyboard]")){
    if(!once("keyboard",box))continue;
    box.addEventListener("click",event=>{
      const btn=event.target.closest("[data-ui-key]");
      if(btn&&box.contains(btn))pressKey(box,btn.dataset.uiKey);
    });
  }
}
if(typeof document!=="undefined")bindKeyboard();
