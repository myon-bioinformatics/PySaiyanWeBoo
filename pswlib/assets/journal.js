/* PSWB journal: entries recorded in the page and kept in this browser (keeper: ui-journal:ID) beside the page's own (📌), with a facet, search and order, ratios, a pair table, ✏️ 🗑️ and ↓↑ JSON. checkEntry agrees with Python's journal_entry. */
export const JOURNAL_STATES=[["todo", "調査中"], ["doing", "着手中"], ["pass", "完了"], ["hold", "保留"], ["block", "ブロッカー"]];

const units=s=>s.length;
function validDate(v){const m=/^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})$/.exec(v);if(!m)return false;const [y,mo,d,h,mi]=m.slice(1).map(Number);const t=new Date(Date.UTC(y,mo-1,d,h,mi));
 return y>=1900&&t.getUTCFullYear()===y&&t.getUTCMonth()===mo-1&&t.getUTCDate()===d&&h<24&&mi<60}
function validLink(v){if(!/^https?:\/\//i.test(v)||/\s/.test(v)||units(v)>2000)return false;try{return !!new URL(v).hostname}catch{return false}}
/** 🧾 One entry as the journal keeps it (id first, every field a string; an empty state is todo), or an Error with the message the page shows. */
export function checkEntry(spec,raw){
 if(!raw||typeof raw!=="object"||Array.isArray(raw))throw new Error("🧾 記録はオブジェクト");
 const id=raw.id;if(typeof id!=="string"||!/^[A-Za-z0-9_.:-]{1,200}$/.test(id))throw new Error("🆔 記録IDが不正");
 const out={id},states=JOURNAL_STATES.map(s=>s[0]);
 for(const f of spec.fields){let v=raw[f.name];if(v===undefined||v===null)v="";else if(typeof v==="number"&&Number.isInteger(v))v=String(v);
  if(typeof v!=="string")throw new Error(f.label+"：文字で指定");
  if(f.kind==="state"&&v==="")v="todo";
  if(f.required&&!v.trim())throw new Error(f.label+"：必須");
  if(v){let bad="";
   if((f.kind==="text"||f.kind==="note")&&units(v)>(f.kind==="text"?1000:8000))bad="長すぎる";
   else if(f.kind==="choice"&&!f.options.includes(v))bad="選択肢にない";
   else if(f.kind==="state"&&!states.includes(v))bad="状態が不正";
   else if(f.kind==="datetime"&&!validDate(v))bad="日時は YYYY-MM-DDTHH:MM";
   else if(f.kind==="count"&&!(/^[0-9]+$/.test(v)&&Number(v)<=Number.MAX_SAFE_INTEGER))bad="0以上の整数";
   else if(f.kind==="link"&&!validLink(v))bad="http(s) の URL";
   if(bad)throw new Error(f.label+"："+bad)}
  out[f.name]=v}
 const label=n=>spec.fields.find(f=>f.name===n).label;
 for(const f of spec.fields)if(f.when&&out[f.name]&&out[f.when.field]!==f.when.value)throw new Error(f.label+"："+label(f.when.field)+"が「"+f.when.value+"」のときだけ");
 for(const r of spec.ratios){const a=out[r.of],b=out[r.per];if(a&&(!b||Number(a)>Number(b)))throw new Error(r.label+"："+label(r.of)+" ≤ "+label(r.per))}
 return out}
/** of/per (xx.xx%); — when either is empty, 分母ゼロ for a zero per. */
export function ratioText(a,b){if(a===""||b===""||a==null||b==null)return "—";return Number(b)===0?`${a}/${b} (分母ゼロ)`:`${a}/${b} (${(100*Number(a)/Number(b)).toFixed(2)}%)`}
/** The pair table's rows: [key values, {column: latest entry}] for the entries that share every `by` value and have a column's split value. */
export function journalPairs(spec,entries){const p=spec.pairs;if(!p)return[];const groups=new Map;
 for(const e of [...entries].sort((x,y)=>x[spec.date]<y[spec.date]?-1:x[spec.date]>y[spec.date]?1:0))if(p.by.every(f=>e[f])&&p.columns.includes(e[p.split])){
  const k=JSON.stringify(p.by.map(f=>e[f]));if(!groups.has(k))groups.set(k,[p.by.map(f=>e[f]),{}]);groups.get(k)[1][e[p.split]]=e}
 return[...groups.values()]}
const el=(tag,props={},...kids)=>{const n=document.createElement(tag);for(const[k,v]of Object.entries(props))if(k.startsWith("data-")||k==="role")n.setAttribute(k,v);else n[k]=v;n.append(...kids.filter(k=>k!==null&&k!==""));return n};
/** 🧾 Binds every [data-ui-journal] under root once: loads the kept entries, renders the list and wires the form, the bar, ✏️ 🗑️ and ↓↑ JSON. */
export function bindJournal(root=document){
 const boards=[...(root.matches&&root.matches("[data-ui-journal]")?[root]:[]),...root.querySelectorAll("[data-ui-journal]")].filter(b=>once("journal",b));
 return boards.map(board=>{
  const q=s=>board.querySelector(s),spec=JSON.parse(q("[data-ui-journal-data]").textContent),key="ui-journal:"+spec.id;
  const form=q("[data-ui-journal-form]"),list=q("[data-ui-journal-list]"),status=q("[data-ui-journal-status]"),count=q("[data-ui-journal-count]");
  const facetBox=q("[data-ui-journal-facet]"),search=q("[data-ui-journal-search]"),order=q("[data-ui-journal-order]"),pairsBox=q("[data-ui-journal-pairs]");
  const facet=spec.fields.find(f=>f.facet),stateField=spec.fields.find(f=>f.kind==="state"),words=Object.fromEntries(JOURNAL_STATES),label=n=>spec.fields.find(f=>f.name===n).label;
  const say=t=>{status.textContent=t};let saved=[],editing=null;
  const[read,write]=keeper(key);
  try{const raw=read();if(raw!==null){const d=JSON.parse(raw);if(d.version!==1||!Array.isArray(d.entries))throw new Error();saved=d.entries.map(e=>checkEntry(spec,e))}}
  catch{say("⚠️ 保存記録を読めない（↑ JSON で戻せる）")}
  const persist=()=>write(JSON.stringify({version:1,entries:saved}))||(say("⚠️ ブラウザに保存できない（↓ JSON で残す）"),false);
  const now=()=>{const d=new Date(),p=n=>String(n).padStart(2,"0");return`${d.getFullYear()}-${p(d.getMonth()+1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`};
  const reset=()=>{form.reset();form.elements[spec.date].value=now();editing=null;q("[data-ui-journal-save]").textContent="➕ 記録";q("[data-ui-journal-cancel]").hidden=true};
  const item=e=>{
   const tags=spec.fields.filter(f=>(f.kind==="choice"||f.kind==="state")&&e[f.name]).map(f=>el("span",{className:"ui-tag",textContent:f.kind==="state"?words[e[f.name]]:e[f.name]}));
   const facts=el("dl",{className:"ui-facts"});for(const f of spec.fields)if((f.kind==="text"||f.kind==="count")&&f.name!==spec.titleField&&e[f.name])facts.append(el("dt",{textContent:f.label}),el("dd",{textContent:e[f.name]}));
   const ratios=spec.ratios.filter(r=>e[r.of]||e[r.per]).map(r=>el("p",{textContent:r.label+" "+ratioText(e[r.of],e[r.per])}));
   const notes=spec.fields.filter(f=>f.kind==="note"&&e[f.name]).map(f=>el("p",{className:"ui-journal-note",textContent:e[f.name]}));
   const links=spec.fields.filter(f=>f.kind==="link"&&e[f.name]&&validLink(e[f.name])).map(f=>el("a",{href:e[f.name],target:"_blank",rel:"noopener",textContent:"🔗 "+f.label}));
   const tools=e.seed?el("small",{textContent:"📌"}):el("span",{},el("button",{className:"ui-button",type:"button","data-ui-journal-edit":e.id,textContent:"✏️"})," ",el("button",{className:"ui-button",type:"button","data-ui-journal-delete":e.id,textContent:"🗑️"}));
   const li=el("li",{className:"ui-card ui-journal-entry","data-ui-item":"","data-status":stateField?e[stateField.name]:""},
    el("p",{},el("small",{textContent:"📅 "+e[spec.date].replace("T"," ")+" "}),...tags),el("h3",{textContent:e[spec.titleField]}),facts.childElementCount?facts:"",...ratios,...notes,...links.length?[el("p",{},...links)]:[],tools);
   if(e.seed)li.setAttribute("data-seed","");return li};
  const pairsTable=()=>{const rows=journalPairs(spec,[...spec.entries,...saved]),p=spec.pairs,r=spec.ratios.find(x=>x.label===p.ratio);
   if(!rows.length)return el("p",{className:"ui-muted",textContent:"🆚 ∅"});
   const head=el("tr",{},el("th",{textContent:p.by.map(label).join(" · ")}),...p.columns.map(c=>el("th",{textContent:c+" "+r.label})));
   const body=rows.map(([k,cells])=>el("tr",{},el("td",{textContent:k.join(" · ")}),...p.columns.map(c=>el("td",{textContent:cells[c]?ratioText(cells[c][r.of],cells[c][r.per]):"—"}))));
   return el("div",{className:"ui-shell-scroll","data-ui-scroll":"table"},el("table",{className:"ui-table"},el("thead",{},head),el("tbody",{},...body)))};
  const render=()=>{const f=facetBox?facetBox.value:"",text=search.value.trim().toLowerCase(),asc=order.value==="asc";
   const shown=[...spec.entries.map(e=>({...e,seed:true})),...saved].filter(e=>(!f||e[facet.name]===f)&&(!text||JSON.stringify(e).toLowerCase().includes(text)))
    .sort((a,b)=>(a[spec.date]<b[spec.date]?-1:a[spec.date]>b[spec.date]?1:0)*(asc?1:-1));
   list.replaceChildren(...shown.map(item));count.textContent=String(shown.length);if(pairsBox)pairsBox.replaceChildren(pairsTable())};
  form.addEventListener("submit",event=>{event.preventDefault();const was=editing,raw=Object.fromEntries(new FormData(form));raw.id=was||"j-"+Date.now().toString(36)+"-"+Math.random().toString(36).slice(2,8);
   try{const e=checkEntry(spec,raw);saved=saved.filter(x=>x.id!==e.id).concat([e]);const ok=persist();reset();render();if(ok)say(was?"💾 更新":"✅ 記録")}catch(error){say("⚠️ "+error.message)}});
  q("[data-ui-journal-cancel]").addEventListener("click",()=>{reset();say("")});
  list.addEventListener("click",event=>{const edit=event.target.closest("[data-ui-journal-edit]"),drop=event.target.closest("[data-ui-journal-delete]");
   if(edit){const e=saved.find(x=>x.id===edit.dataset.uiJournalEdit);if(!e)return;for(const f of spec.fields)form.elements[f.name].value=e[f.name];editing=e.id;
    q("[data-ui-journal-save]").textContent="💾 更新";q("[data-ui-journal-cancel]").hidden=false;form.elements[spec.titleField].focus()}
   if(drop){if(drop.dataset.armed!==undefined){saved=saved.filter(x=>x.id!==drop.dataset.uiJournalDelete);persist();render();say("🗑️ 削除")}else{drop.dataset.armed="";drop.textContent="🗑️?"}}});
  for(const control of[facetBox,order])if(control)control.addEventListener("change",render);search.addEventListener("input",render);
  q("[data-ui-journal-export]").addEventListener("click",()=>{const blob=new Blob([JSON.stringify({kind:"ui-journal",id:spec.id,version:1,exported_at:new Date().toISOString(),entries:saved},null,2)],{type:"application/json"});
   const a=el("a",{href:URL.createObjectURL(blob),download:spec.file});document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),1000);say("↓ "+saved.length)});
  q("[data-ui-journal-import]").addEventListener("change",async event=>{const file=event.target.files[0];event.target.value="";if(!file)return;
   try{if(file.size>2e6)throw new Error("↑ 2MB まで");const d=JSON.parse(await file.text());if(!d||d.version!==1||!Array.isArray(d.entries)||d.entries.length>2000)throw new Error("↑ ui-journal の JSON（version 1）");
    const incoming=d.entries.map(e=>checkEntry(spec,e)),ids=new Set(incoming.map(e=>e.id));if(ids.size!==incoming.length)throw new Error("🆔 重複");
    if(spec.entries.some(e=>ids.has(e.id)))throw new Error("📌 ページの記録と同じID");
    saved=[...new Map([...saved,...incoming].map(e=>[e.id,e])).values()];persist();render();say("↑ "+incoming.length)}catch(error){say("⚠️ "+error.message)}});
  reset();render();return{render,get entries(){return saved}}})}
if(typeof document!=="undefined"){const start=()=>bindJournal(document);if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",start,{once:true});else start();
 document.addEventListener("ui-chrome-view",event=>{const root=event.detail&&event.detail.root;if(root&&root.nodeType===1&&root.ownerDocument===document)bindJournal(root)})}
