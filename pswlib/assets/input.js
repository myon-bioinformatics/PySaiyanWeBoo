/* ⚠️ input_field (#269 投稿 2-12): setInputError(input, message) and the ui-input-error event (detail: {message}) for pages that do not
   import this module (dispatch one on the input or a parent). An empty or null message clears the error. The message is textContent, never markup. No shake. */
export function setInputError(input,message){
  if(!(input instanceof Element)||input.tagName!=="INPUT")throw new TypeError("setInputError needs an input");
  if(!input.id)throw new Error("the input needs an id");
  const errId=input.id+"-error";
  const described=(input.getAttribute("aria-describedby")||"").split(/\s+/).filter(token=>token&&token!==errId);
  if(message==null||message===""){
    input.removeAttribute("aria-invalid");
    if(described.length)input.setAttribute("aria-describedby",described.join(" "));
    else input.removeAttribute("aria-describedby");
    const node=document.getElementById(errId);
    if(node)node.remove();
    return input;
  }
  if(typeof message!=="string")throw new TypeError("the error message is text");
  input.setAttribute("aria-invalid","true");
  described.push(errId);
  input.setAttribute("aria-describedby",described.join(" "));
  let node=document.getElementById(errId);
  if(!node){
    node=document.createElement("p");
    node.className="ui-field-error";
    node.id=errId;
    input.insertAdjacentElement("afterend",node);
  }
  node.textContent=message;
  return input;
}
if(typeof document!=="undefined"){
  document.addEventListener("ui-input-error",event=>{
    const input=event.target instanceof Element&&(event.target.closest("input")||event.target.querySelector("input"));
    if(input)setInputError(input,event.detail&&event.detail.message);
  });
}

/** The image editor's bounded JSON history, shared with explicitly enrolled simple inputs.
 *  The owner supplies its normalizer; neither the history nor its caller writes storage. */
export function historyClass(normalize){
 return class History{
  constructor(value){this.items=[normalize(value)];this.index=0}
  get current(){return JSON.parse(JSON.stringify(this.items[this.index]))}
  commit(value){const next=normalize(value);if(JSON.stringify(next)===JSON.stringify(this.items[this.index]))return;this.items=this.items.slice(0,this.index+1);this.items.push(next);if(this.items.length>40)this.items.shift();this.index=this.items.length-1}
  undo(){this.index=Math.max(0,this.index-1);return this.current}
  redo(){this.index=Math.min(this.items.length-1,this.index+1);return this.current}
 };
}
/** One explicit numeric/choice input scope. Free text, files, passwords, private or hidden
 *  fields are never enrolled. The host may commit after a programmatic stable edit.
 *  Undo/redo replay the original input/change events; transient IME or invalid edits are not stored. */
export function bindInputHistory(root,fields,controls){
 const doc=root?.ownerDocument;
 if(!doc||!root.contains(controls)||!Array.isArray(fields)||!fields.length||fields.length>32||new Set(fields).size!==fields.length)
  throw new TypeError("history needs one explicit input scope");
 const kinds=new Map(),explicitPublic=field=>!field.closest("[data-chrome-private]")&&["","on","off"].includes((field.getAttribute("autocomplete")||"").toLowerCase().trim());
 for(const field of fields){
  if(!root.contains(field)||!field.hasAttribute("data-ui-history-input")||!explicitPublic(field)||field.closest("[hidden],[inert],[aria-hidden=true]")||field.disabled||field.readOnly)
   throw new TypeError("history field must be explicitly public and visible");
  const kind=field.tagName==="SELECT"&&!field.multiple?"select":field.tagName==="INPUT"&&["number","range","checkbox"].includes(field.type)?field.type:null;
  if(!kind)throw new TypeError("history supports numeric and choice inputs only");
  kinds.set(field,kind);
 }
 const buttons=new Map([...controls.querySelectorAll("button[type=button][data-chrome-history]")].map(b=>[b.dataset.chromeHistory,b]));
 const actions=["undo","undo-2","redo","redo-2","hold","restore"];
 if(buttons.size!==6||actions.some(a=>!buttons.has(a))||controls.querySelectorAll("button[type=button][data-chrome-history]").length!==6)throw new TypeError("history needs six native controls");
 if(!once("input-history",controls))return null;
 const publicFields=()=>fields.every(field=>root.contains(field)&&field.hasAttribute("data-ui-history-input")&&explicitPublic(field)&&(kinds.get(field)==="select"?field.tagName==="SELECT"&&!field.multiple:field.tagName==="INPUT"&&field.type===kinds.get(field)));
 const safe=()=>root.isConnected&&publicFields()&&fields.every(field=>!field.closest("[hidden],[inert],[aria-hidden=true]")&&!field.disabled&&!field.readOnly&&field.validity.valid&&
  (kinds.get(field)==="checkbox"||typeof field.value==="string"&&field.value.length<=256));
 const read=()=>fields.map(field=>kinds.get(field)==="checkbox"?field.checked:field.value);
 const normalize=value=>{if(!Array.isArray(value)||value.length!==fields.length||value.some((v,i)=>kinds.get(fields[i])==="checkbox"?typeof v!=="boolean":typeof v!=="string"||v.length>256))throw new TypeError("invalid input history");return value.slice()};
 const History=historyClass(normalize);let history=safe()?new History(read()):null,held=null,applying=false,disposed=false;
 const reset=()=>{history=null;held=null;sync()};
 const targetOk=value=>safe()&&fields.every((field,i)=>{
  const kind=kinds.get(field),probe=field.cloneNode(kind==="select");
  if(kind==="checkbox"){probe.checked=value[i];return probe.checked===value[i]&&probe.validity.valid}
  probe.value=value[i];
  if(probe.value!==value[i]||!probe.validity.valid)return false;
  if(kind!=="select")return true;
  const option=probe.selectedOptions[0];return !!option&&!option.disabled&&!option.closest("optgroup[disabled]");
 });
 const sync=()=>{
  if(!root.isConnected||!publicFields()){history=null;held=null}
  const good=!disposed&&!!history&&safe(),index=history?.index??0,last=(history?.items.length??1)-1;
  for(const act of actions){let can=good;
   if(act==="undo"||act==="undo-2"){const at=index-(act.endsWith("-2")?2:1);can=can&&at>=0&&targetOk(history.items[at])}
   if(act==="redo"||act==="redo-2"){const at=index+(act.endsWith("-2")?2:1);can=can&&at<=last&&targetOk(history.items[at])}
   if(act==="restore")can=can&&held!==null&&targetOk(held);
   const button=buttons.get(act);if(button.disabled===can)button.disabled=!can;
  }
 };
 const commit=()=>{if(disposed||applying)return false;if(!safe()){sync();return false}if(!history)history=new History(read());else history.commit(read());sync();return true};
 const replay=value=>{
  const before=read();
  applying=true;
  try{
   fields.forEach((field,i)=>{if(kinds.get(field)==="checkbox")field.checked=value[i];else field.value=value[i]});
   fields.forEach((field,i)=>{if(before[i]!==value[i])for(const type of ["input","change"]){const event=new doc.defaultView.Event(type,{bubbles:true});event[Symbol.for("pswb.historyReplay")]=true;field.dispatchEvent(event)}});
  }finally{applying=false}
 };
 const act=name=>{
  if(!commit()||buttons.get(name).disabled)return;
  if(name==="hold")held=history.current;
  else if(name==="restore"){replay(held);history.commit(read())}
  else{const move=name.startsWith("undo")?"undo":"redo";let value;for(let i=0;i<(name.endsWith("-2")?2:1);i++)value=history[move]();replay(value)}
  sync();
 };
 const changed=event=>{if(event.isComposing)return;commit()};
 const activate=()=>{if(!history&&safe())history=new History(read());sync()};
 const click=event=>{const button=event.target.closest("button[data-chrome-history]");if(buttons.get(button?.dataset.chromeHistory)===button)act(button.dataset.chromeHistory)};
 const page=doc.defaultView;
 fields.forEach(field=>field.addEventListener("change",changed));controls.addEventListener("click",click);
 doc.addEventListener("ui-view-loading",reset);doc.addEventListener("ui-chrome-view",activate);page?.addEventListener("pagehide",reset);
 const observer=new MutationObserver(sync);observer.observe(root,{subtree:true,childList:true,attributes:true,attributeFilter:["data-chrome-private","data-ui-history-input","autocomplete","type","multiple","disabled","readonly","hidden","inert","aria-hidden","min","max","step","required","value"]});
 for(let ancestor=root.parentElement;ancestor;ancestor=ancestor.parentElement)observer.observe(ancestor,{childList:true,attributes:true,attributeFilter:["data-chrome-private","hidden","inert","aria-hidden"]});
 const dispose=()=>{if(disposed)return;disposed=true;observer.disconnect();fields.forEach(field=>field.removeEventListener("change",changed));controls.removeEventListener("click",click);doc.removeEventListener("ui-view-loading",reset);doc.removeEventListener("ui-chrome-view",activate);page?.removeEventListener("pagehide",reset);reset()};
 sync();return {commit,dispose};
}
