/* PSWB door: a Door-to-Door pull-down, emoji transitions ("A → B", "A ↔ B") and a seeded draw. Python (pswlib.doors.door_options, emoji_path, door_draw) is the reference. */
export function mulberry32(seed){let a=seed>>>0;return()=>{a=(a+0x6D2B79F5)>>>0;let t=Math.imul(a^a>>>15,a|1);t=((t+Math.imul(t^t>>>7,t|61))^t)>>>0;return((t^t>>>14)>>>0)/4294967296}}
const DROP="\\ufe0e\\ufe0f \\t\\n\\v\\f\\r\\x1c-\\x1f\\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000";
export const emojiKey=e=>e.replace(new RegExp("["+DROP+"]","g"),"");
export function emojiPath(notation,pages){
 const by=new Map([...pages].reverse().map(p=>[emojiKey(p.emoji),p.href])),parts=emojiKey(notation).split(/([→↔])/),path=[parts[0]];   // the first page that has the emoji
 for(let i=1;i+1<parts.length;i+=2){const there=parts[i+1];if(parts[i]==="→")path.push(there);else path.push(there,path[path.length-1])}
 return path.map(k=>{if(!by.has(k))throw new Error("unknown page emoji: "+JSON.stringify(k));return by.get(k)})}
export function doorDraw(seed,count,k){if(!(k>=0&&k<=count))throw new Error("k must be from 0 to count");const rng=mulberry32(seed),order=Array.from({length:count},(_,i)=>i);
 for(let i=0;i<k;i++){const j=i+Math.floor(rng()*(count-i));[order[i],order[j]]=[order[j],order[i]]}return order.slice(0,k)}
export function doorOptions(door,seed=door.seed){const stable=door.pages.filter(p=>p.group==="stable"),found=door.pages.filter(p=>p.group==="discover"),drawn=doorDraw(seed,found.length,door.k).map(i=>found[i]);
 return[stable[0],...drawn,...stable.slice(1)].map(p=>({...p,current:p.href===door.current,drawn:drawn.includes(p)}))}
const safe=href=>{try{const u=new URL(href,location.href);return u.protocol==="http:"||u.protocol==="https:"}catch(e){return false}};
export function bindDoor(root=document){return[...root.querySelectorAll("[data-ui-door]")].map(box=>{
 const door=JSON.parse(box.dataset.door),$=s=>box.querySelector(s),select=$("[data-door-select]"),status=$("[data-door-status]")??{};let seed=door.seed;   // a compact door has no status line
 const narrow=matchMedia("(max-width:600px)"),icon=h=>{const m=h.split(" ")[0];return m!==h&&/^[^\p{L}\p{N}]+$/u.test(m)?m:null};   // 📱 a narrow window: a heading that leads a name is its emoji ("🪐 › 🏫 学校"), so the closed row shows the name
 const fill=()=>{const lang=box.dataset.lang,words=box.dataset.words?JSON.parse(box.dataset.words):{},said=h=>{const[m,...w]=h.split(" ");return words[w.join(" ")]?m+" "+words[w.join(" ")]:h};let group=null,at="";   // 🧭 a page under headings: its first is the group, its second leads its name
  select.replaceChildren(...doorOptions(door,seed).flatMap(o=>{const[first="",...second]=o.path??[],op=document.createElement("option"),name=o.emoji+" "+(o.labels?.[lang]||words[o.label]||o.label),lead=f=>second.map(h=>f(h)+" › ").join("");op.value=o.href;op.textContent=lead(h=>narrow.matches&&icon(h)||said(h))+name+(o.current?box.dataset.here??" (current)":"");if(narrow.matches&&second.some(icon))op.setAttribute("aria-label",lead(said)+name);if(o.current){op.selected=true;op.disabled=true}
   if(!first){group=null;at="";return[op]}if(first===at){group.append(op);return[]}at=first;group=document.createElement("optgroup");group.label=said(first);group.append(op);return[group]}))};
 const again=()=>{const at=select.value;fill();if(at)select.value=at};   // the same rows in other words: the row it showed stays (a view's place, set by views.js)
 box.addEventListener("ui-lang",again);narrow.addEventListener("change",again);   // 🌐 a chrome on the page set data-lang, data-here and data-words (its catalogue there); 📱 the window got narrow or wide
 select.addEventListener("change",()=>{const href=select.value,page=door.pages.find(p=>p.href===href);if(!page||href===door.current)return;
  const stay=!box.dispatchEvent(new CustomEvent("ui-door-leave",{cancelable:true,bubbles:true,detail:{href,emoji:page.emoji,label:page.label}}));
  if(stay){fill();status.textContent="Staying here.";return}
  if(!safe(href)){status.textContent="That destination is not allowed.";fill();return}
  status.textContent="Opening "+page.label+"…";box.dispatchEvent(new CustomEvent("ui-door-go",{bubbles:true,detail:{href}}));if(!box.hasAttribute("data-door-dry"))location.assign(href)});
 $("[data-door-draw]")?.addEventListener("click",()=>{seed=Math.floor(Math.random()*4294967296);fill();box.setAttribute("data-door-draws",String(Number(box.getAttribute("data-door-draws")||0)+1));status.textContent="Drew new entries (seed "+seed+")."});
 const input=$("[data-door-notation]"),path=$("[data-door-path]"),note=$("[data-door-note]");
 const show=()=>{try{const hrefs=emojiPath(input.value,door.pages);path.replaceChildren(...hrefs.map(h=>{const li=document.createElement("li"),a=document.createElement("a");a.textContent=h;if(safe(h))a.href=h;li.append(a);return li}));note.textContent=hrefs.length+" page(s)."}catch(e){path.replaceChildren();note.textContent=e.message}};
 input?.addEventListener("input",show);fill();if(input)show();
 // The browser's own way back restores the page as it was left (the destination still chosen): show the current page again, or the same door would not open twice.
 addEventListener("pageshow",fill);box.dataset.door_ready="";return box})}
globalThis.pswbDoor={emojiKey,emojiPath,mulberry32,doorDraw,doorOptions,bindDoor};
if(typeof document!=="undefined")bindDoor();
