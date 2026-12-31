/* One projection of a host's completed items, not another deck, history or pager state. */
import {once} from "./ui.js";
import {pagerIndex} from "./pager.js";
export function bindArtifactTabs(root,{read,select,close,move,add,list,wrap=false}={}){
 const rail=root.querySelector("[data-ui-artifact-rail]"),addButton=root.querySelector("[data-ui-artifact-add]"),listButton=root.querySelector("[data-ui-artifact-list]");
 if(!rail||typeof read!=="function"||typeof select!=="function")throw Error("artifact tabs need a rail, read and select");
 const key="__pswbArtifactTabs";
 if(!once("artifact-tabs",root))return root[key];
 const doc=root.ownerDocument;
 let grabbed=null;
 const snapshot=()=>{
  const view=read(),items=view?.items;
  if(!Array.isArray(items)||items.some(x=>typeof x?.id!=="string"||!x.id||typeof x.label!=="string"||!x.label.trim()||
    (x.name!=null&&(typeof x.name!=="string"||!x.name.trim()))||(x.closeLabel!=null&&(typeof x.closeLabel!=="string"||!x.closeLabel.trim())))||
    new Set(items.map(x=>x.id)).size!==items.length||(items.length? !items.some(x=>x.id===view.selected):view.selected!==null))
    throw Error("artifact tabs need unique IDs, labels and a current item");
  if(move&&view.revision===undefined)throw Error("movable artifact tabs need a host revision");
  return view
 };
 const make=tag=>doc.createElement(tag),button=()=>Object.assign(make("button"),{type:"button"});
 const focus=()=>rail.querySelector("[aria-current=page]")?.focus({preventScroll:true});
 const render=()=>{
  const v=snapshot(),held=new Map([...rail.children].map(el=>[el.dataset.uiArtifactId,el]));
  v.items.forEach((item,index)=>{
   let cell=held.get(item.id);held.delete(item.id);
   if(!cell){cell=make("div");cell.className="ui-artifact-tab";cell.dataset.uiArtifactId=item.id;
    const b=button();b.dataset.uiArtifactTab=item.id;cell.append(b)}
   const b=cell.firstElementChild,current=item.id===v.selected;
   if(b.textContent!==item.label)b.textContent=item.label;
   b.setAttribute("aria-label",item.name||item.label);b.draggable=!!move&&!v.blocked&&v.movable!==false;
   b.disabled=!!v.blocked;
   if(current)b.setAttribute("aria-current","page");else b.removeAttribute("aria-current");
   cell.toggleAttribute("data-active",current);
   let x=cell.querySelector("[data-ui-artifact-close]");
   if(close&&item.closeLabel){
    if(!x){x=button();x.dataset.uiArtifactClose=item.id;x.textContent="×";cell.append(x)}
    x.setAttribute("aria-label",item.closeLabel);x.disabled=!!v.blocked;x.hidden=!current
   }else x?.remove();
   if(rail.children[index]!==cell)rail.insertBefore(cell,rail.children[index]??null);
  });
  for(const el of held.values())el.remove();
  const current=rail.querySelector("[data-active]");
  if(current&&!root.hasAttribute("data-ui-artifact-wrap")){const rect=current.getBoundingClientRect(),bounds=rail.getBoundingClientRect();
   if(rect.left<bounds.left)rail.scrollLeft+=rect.left-bounds.left;
   else if(rect.right>bounds.right)rail.scrollLeft+=rect.right-bounds.right}
  if(addButton)addButton.disabled=!add||!v.canAdd||!!v.blocked;
  if(listButton){listButton.disabled=!list||!v.items.length||!!v.blocked;listButton.setAttribute("aria-expanded",String(!!v.listOpen))}
  root.hidden=v.items.length===0&&!add;
 };
 const act=(fn,id)=>{const v=snapshot();if(v.blocked||!v.items.some(item=>item.id===id))return false;fn(id);render();return true};
 rail.addEventListener("click",e=>{
  const b=e.target.closest("[data-ui-artifact-tab]"),x=e.target.closest("[data-ui-artifact-close]");
  if(b&&rail.contains(b)&&!b.disabled)act(select,b.dataset.uiArtifactTab);
  else if(x&&rail.contains(x)&&!x.disabled&&close){
   const v=snapshot(),id=x.dataset.uiArtifactClose,item=v.items.find(row=>row.id===id);
   if(item?.closeLabel&&id===v.selected&&act(close,id))focus()}
 });
 rail.addEventListener("keydown",e=>{
  if(e.defaultPrevented||!e.target.closest("[data-ui-artifact-tab]")||e.altKey||e.ctrlKey||e.metaKey)return;
  const action={ArrowLeft:"prev",ArrowRight:"next",Home:"first",End:"last"}[e.key];if(!action)return;
  e.preventDefault();
  const v=snapshot(),index=v.items.findIndex(x=>x.id===v.selected);
  if(index>=0&&act(select,v.items[pagerIndex(index,v.items.length,action,wrap)].id))focus()
 });
 addButton?.addEventListener("click",()=>{const v=snapshot();if(add&&v.canAdd&&!v.blocked){add();render()}});
 listButton?.addEventListener("click",()=>{const v=snapshot();if(list&&v.items.length&&!v.blocked){list();render()}});
 const clear=()=>{grabbed=null;for(const cell of rail.children)cell.removeAttribute("data-drop")};
 const moveOK=v=>!!move&&!v.blocked&&v.movable!==false;
 const dragOK=v=>!!grabbed&&grabbed.revision===v.revision&&moveOK(v)&&v.items.some(x=>x.id===grabbed.id);
 rail.addEventListener("dragstart",e=>{
  const b=e.target.closest("[data-ui-artifact-tab]"),v=snapshot();
  if(!b||!rail.contains(b)||!v.items.some(x=>x.id===b.dataset.uiArtifactTab)||!moveOK(v)||!e.dataTransfer){e.preventDefault();return}
  grabbed={id:b.dataset.uiArtifactTab,revision:v.revision};
  e.dataTransfer.setData("text/plain",b.textContent);e.dataTransfer.effectAllowed="move"
 });
 rail.addEventListener("dragover",e=>{
  const b=e.target.closest("[data-ui-artifact-tab]");
  if(!b||!rail.contains(b)||!e.dataTransfer||!dragOK(snapshot()))return;
  e.preventDefault();e.dataTransfer.dropEffect="move";
  for(const cell of rail.children)cell.toggleAttribute("data-drop",cell===b.parentElement)
 });
 rail.addEventListener("drop",e=>{
  const b=e.target.closest("[data-ui-artifact-tab]"),v=snapshot(),from=grabbed;
  if(!b||!rail.contains(b)||!dragOK(v)){clear();return}
  e.preventDefault();clear();const to=b.dataset.uiArtifactTab;
  if(from.id!==to&&v.items.some(x=>x.id===to)){move(from.id,to);render();focus()}
 });
 rail.addEventListener("dragend",clear);
 const api={render,focus};root[key]=api;return api
}
