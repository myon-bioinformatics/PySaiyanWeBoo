/* PSWB rows (#269 09, 20): 🗑️ deletes a row, ⬆️ ⬇️ move it, all buttons (tap, click, Tab + Enter/Space), no swipe, drag or hover. rows_html builds the list; Python's rows_step is the reference for rowsStep. */
export function rowsStep(order,action,index){
  if(!Array.isArray(order)||!Number.isInteger(index)||index<0||index>=order.length)throw new RangeError("a row step acts on one of the rows");
  const out=[...order];
  if(action==="delete")out.splice(index,1);
  else if(action==="up"||action==="down"){const to=index+(action==="down"?1:-1);if(to>=0&&to<out.length)[out[index],out[to]]=[out[to],out[index]]}
  else throw new RangeError('a row action is "up", "down" or "delete"');
  return out;
}
/* ⬆️ off on the first row, ⬇️ off on the last: after a change, or after the page added or removed rows itself. */
export function refreshRows(root){
  const rows=[...root.querySelector(".ui-rows-list").children];
  rows.forEach((row,i)=>{
    for(const b of row.querySelectorAll('[data-ui-row-act="up"]'))b.disabled=i===0;
    for(const b of row.querySelectorAll('[data-ui-row-act="down"]'))b.disabled=i===rows.length-1;
  });
}
function act(root,button){
  const list=root.querySelector(".ui-rows-list"),row=button.closest("[data-ui-row]"),rows=[...list.children];
  const action=button.dataset.uiRowAct,key=row.dataset.uiRow,from=rows.indexOf(row),order=rowsStep(rows.map(r=>r.dataset.uiRow),action,from);
  const to=order.indexOf(key);
  // The page can say no (a confirm, a locked row) before anything moves: event.preventDefault().
  if(!root.dispatchEvent(new CustomEvent("ui-rows",{bubbles:true,cancelable:true,detail:{action,key,from,to,order}})))return;
  const text=row.querySelector(".ui-row-text").textContent,news=root.querySelector("[data-ui-rows-news]");
  if(action==="delete"){
    const near=rows[from+1]||rows[from-1];
    row.remove();
    (near?near.querySelector('[data-ui-row-act="delete"]'):list).focus();
    news.textContent=`${root.dataset.deleted}: ${text}`;
  }else{
    if(action==="up")row.previousElementSibling.before(row);else row.nextElementSibling.after(row);
    refreshRows(root);
    // Moving the row drops the focus: give it back, to the other arrow when this one is now at its end.
    (button.disabled?row.querySelector(`[data-ui-row-act="${action==="up"?"down":"up"}"]`):button).focus();
    news.textContent=`${root.dataset.moved}: ${text} (${to+1}/${rows.length})`;
  }
  refreshRows(root);
}
export function bindRows(root=document){
  for(const list of root.querySelectorAll("[data-ui-rows]")){
    if(!once("rows",list))continue;
    list.addEventListener("click",event=>{const button=event.target.closest("[data-ui-row-act]");if(button)act(list,button)});
    refreshRows(list);
  }
}
if(typeof document!=="undefined")bindRows();
