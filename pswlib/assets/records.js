/** Record boards: a text and a status filter over table rows or cards, per-field drafts kept in this browser (keeper, best effort), each step's state on its card, and JSON export/import of those drafts (tied to a source version when the board names one). No fetch; values are text, never HTML. */
const KEY=/^[A-Za-z0-9_.:/#@-]{1,200}$/;
function value(field){return field.type==="checkbox"?(field.checked?"1":""):field.value}
function assign(field,text){if(field.type==="checkbox")field.checked=text==="1";else field.value=text;field.dispatchEvent(new Event("input",{bubbles:true}))}
/** The rows of a table's bodies, or the [data-ui-item] elements of a board. */
function items(target){return target.tBodies?[...target.tBodies].flatMap(body=>[...body.rows]):[...target.querySelectorAll("[data-ui-item]")]}
/** Show the items of target whose text has the query, whose data-status is status (when given) and, for each facets key with values, whose data-facet-KEY lists at least one of them ("|" between values on the item; multiple checked boxes for one key OR together); returns the number still shown. */
export function filterItems(target,query="",status="",facets={}){const q=String(query||"").trim().toLowerCase(),wanted=Object.entries(facets).map(([k,v])=>[k,Array.isArray(v)?v.filter(Boolean):v?[v]:[]]).filter(([,v])=>v.length);let shown=0;for(const item of items(target)){const hit=(!q||item.textContent.toLowerCase().includes(q))&&(!status||item.dataset.status===status)&&wanted.every(([k,vals])=>{const have=(item.getAttribute("data-facet-"+k)||"").split("|");return vals.some(v=>have.includes(v))});item.hidden=!hit;if(hit)shown++}return shown}
/** input[data-ui-filter="#target"] (text), select[data-ui-filter-status="#target"] (status) and the facets (select or checkbox[data-ui-filter-facet="#target"][data-ui-facet=KEY]: a select gives its value, a checkbox its value when checked and data-ui-facet-off when not; several checkboxes that share a KEY OR together) filter one target together; data-ui-filter-count="#out" receives the shown count, [data-ui-filter-empty="#target"] shows only when nothing matches, and a [data-ui-filter-clear="#target"] button empties every control of the target. Each change returns the target (and a sideways-scrolling ancestor, a carousel) to its start, so clearing a filter shows the first items again. One run function per target. */
/** 🔁 Each element is bound once, whichever mount() reaches it first: a page may mount the document, then each view as it opens; and
 * whichever copy of this module does it: views joined into one page may inline it and import the file (two module instances), so
 * the memory of what is bound is the page's, not the copy's. */
const fresh=(kind,list)=>[...list].filter(e=>once(kind,e));
export function bindFilter(root=document){const targets=new Map();const slot=target=>{const t=targets.get(target)||{text:null,status:null,count:null,facets:[],empty:[],clear:[]};targets.set(target,t);return t};for(const control of fresh("filter",[...root.querySelectorAll("input[data-ui-filter]"),...root.querySelectorAll("select[data-ui-filter-status]"),...root.querySelectorAll("[data-ui-filter-facet]")])){const target=root.querySelector(control.dataset.uiFilter||control.dataset.uiFilterStatus||control.dataset.uiFilterFacet);if(!target)continue;const t=slot(target);if(control.dataset.uiFilterFacet!==undefined)t.facets.push(control);else if(control.dataset.uiFilterStatus!==undefined)t.status=control;else t.text=control;if(control.dataset.uiFilterCount)t.count=root.querySelector(control.dataset.uiFilterCount)}for(const [kind,list] of [["empty",root.querySelectorAll("[data-ui-filter-empty]")],["clear",root.querySelectorAll("[data-ui-filter-clear]")]])for(const el of fresh("filter-"+kind,[...list])){const target=root.querySelector(kind==="empty"?el.dataset.uiFilterEmpty:el.dataset.uiFilterClear);if(target)slot(target)[kind].push(el)}const facet=c=>c.type==="checkbox"?(c.checked?c.value:c.dataset.uiFacetOff||""):c.value;return[...targets].map(([target,t])=>{let first=true;const run=()=>{const bag={};for(const c of t.facets){const k=c.dataset.uiFacet,v=facet(c);if(!v)continue;(bag[k]??=[]).push(v)}const n=filterItems(target,t.text?t.text.value:"",t.status?t.status.value:"",bag);if(t.count)t.count.textContent=String(n);for(const el of t.empty)el.hidden=n!==0;if(!first){target.scrollLeft=0;target.scrollTop=0;let up=target.parentElement;while(up&&up!==root){if(up.scrollWidth>up.clientWidth)up.scrollLeft=0;up=up.parentElement}}first=false};if(t.text)t.text.addEventListener("input",run);if(t.status)t.status.addEventListener("change",run);for(const c of t.facets)c.addEventListener("change",run);for(const el of t.clear)el.addEventListener("click",()=>{if(t.text)t.text.value="";if(t.status)t.status.value="";for(const c of t.facets)if(c.type==="checkbox")c.checked=false;else c.value="";run()});target.addEventListener("ui-status",run);run();return run})}
/** select[data-ui-status] (a step's state) writes its value to the closest [data-ui-item] (or table row) as data-status and its option's text to that item's [data-ui-status-tag], then tells the filters (event ui-status). */
export function bindStatus(root=document){const fields=fresh("status",root.querySelectorAll("select[data-ui-status]"));for(const field of fields){const item=field.closest?field.closest("[data-ui-item],tr"):null;if(!item)continue;const tag=item.querySelector("[data-ui-status-tag]");const sync=()=>{item.dataset.status=field.value;const option=field.selectedOptions&&field.selectedOptions[0];if(tag)tag.textContent=option?option.textContent:field.value;item.dispatchEvent(new Event("ui-status",{bubbles:true}))};field.addEventListener("input",sync);field.addEventListener("change",sync);sync()}return fields}
/** A design preference belongs only to its design-local wrapper, not an outer editor's drafts or record export. */
function draftFields(root){return [...root.querySelectorAll("[data-ui-draft]")].filter(field=>{
 const local=field.closest?.("[data-ui-design-local]");return !local||local===root
})}
// The once-bound field carries its own non-enumerable metadata; inline/file module copies share that node.
function flushBoundDrafts(root,keys){let complete=true;for(const field of root.querySelectorAll("[data-ui-draft]")){const entry=field.pswbBackupDraft;if(!entry||!keys.some(key=>key.endsWith("*")?entry.key.startsWith(key.slice(0,-1)):entry.key===key))continue;
 const[read,write]=keeper(entry.key),current=value(field),old=read();
 if(current!==old&&(old!==null||current!==entry.initial))complete=write(current)&&complete}return complete}
/** Fields with data-ui-draft="key" restore from and save to this browser (keeper) under scope:key. Returns the bound fields. */
export function bindDrafts(root=document,{scope="pswb-drafts"}={}){const fields=fresh("draft",draftFields(root)).filter(f=>KEY.test(f.dataset.uiDraft));for(const field of fields){const key=scope+":"+field.dataset.uiDraft,[read,write]=keeper(key),saved=read();Object.defineProperty(field,"pswbBackupDraft",{value:{key,initial:value(field)}});if(saved!==null)assign(field,saved);field.addEventListener("input",()=>write(value(field)))}
 const doc=root.ownerDocument??(typeof document!=="undefined"?document:null);if(doc&&once("flush-drafts",doc))doc.addEventListener("pswb-before-backup",event=>{if(!flushBoundDrafts(doc,event.detail?.keys??[]))event.preventDefault()});
 return fields}
/** A whole authored design (validated by validate_design_presets) over existing regions. Only explicitly movable, media-free
 * regions may be reattached; live siblings never move. The existing draft field is the one preference; no other app data is saved.
 * A root may have several [data-ui-design-workspace] containers with the same direct region children. Returns dispose(), or null
 * for an already bound root. Names are fixed tokens, never authored selectors or HTML. */
export function bindDesignPresets(root,spec,{chromeKey=spec.scope,view=spec.scope,onApplied}={}){
 const local=root.querySelector("[data-ui-design-local]"),control=local?.querySelector("select[data-ui-draft]");
 const designs=new Map(spec.presets.map(p=>[p.id,p])),workspaces=[...root.querySelectorAll("[data-ui-design-workspace]")];
 if(!control||root.dataset.uiDesignScope!==spec.scope||!designs.has(spec.default))throw Error("invalid design host");
 const live="canvas,iframe,video,audio,object,embed,.js-plotly-plot,[data-ui-design-live]";
 const groups=workspaces.map(workspace=>{
  const nodes=[...workspace.children],regions=new Map(nodes.map(node=>[node.dataset.uiDesignRegion,node]));
  if(nodes.length!==spec.regions.length||regions.size!==nodes.length||spec.regions.some(id=>!regions.has(id)))throw Error("invalid design regions");
  for(const id of spec.movable){const node=regions.get(id);if(!("uiDesignMovable" in node.dataset)||node.matches(live)||node.querySelector(live))throw Error("unsafe movable design region")}
  const fixed=nodes.filter(n=>!spec.movable.includes(n.dataset.uiDesignRegion)).map(n=>n.dataset.uiDesignRegion);
  for(const design of designs.values())if(design.regions.filter(id=>!spec.movable.includes(id)).join("|")!==fixed.join("|"))throw Error("design moves a fixed region");
  return{workspace,regions};
 });
 const labels=[...root.querySelectorAll("[data-ui-design-iconic][data-ui-design-words]")];
 if(labels.some(node=>node.children.length))throw Error("design labels must be text-only");
 if(!once("design-presets",root))return null;
 const sync=e=>{
  if(e?.detail?.name&&e.detail.name!==view)return;
  const choice=[...document.querySelectorAll("[data-chrome-choice]")].find(node=>node.dataset.chromeChoice===chromeKey);
  local.hidden=Boolean(choice);if(choice)choice.value=control.value;
 };
 // 🔤 Words where the design says so, and everywhere while the header's 🔘 switch "labels" (テキスト風) is on: the chrome says it on <html>.
 const relabel=design=>{const words=design.labels==="words"||(document.documentElement?.dataset?.uiOn||"").split(" ").includes("labels");
  for(const node of labels){const text=words?node.dataset.uiDesignWords:node.dataset.uiDesignIconic;if(node.textContent!==text)node.textContent=text}};
 const apply=()=>{
  const design=designs.get(control.value)??designs.get(spec.default);control.value=design.id;
  // Recheck at each change: an initially empty control region may have acquired live media since binding.
  if(labels.some(node=>node.children.length))return false;
  for(const{workspace,regions}of groups){
   if(workspace.children.length!==regions.size||[...workspace.children].some(node=>regions.get(node.dataset.uiDesignRegion)!==node))return false;
   for(const id of spec.movable){const node=regions.get(id);if(node.matches(live)||node.querySelector(live))return false}
  }
  const changed=root.dataset.uiDesign!==design.id,focused=document.activeElement;
  root.dataset.uiDesign=design.id;
  relabel(design);
  for(const{workspace,regions}of groups){
   let next=null;
   for(const id of [...design.regions].reverse()){const node=regions.get(id);
    if(spec.movable.includes(id)&&node.nextElementSibling!==next)workspace.insertBefore(node,next);
    next=node;
   }
  }
  if(focused?.isConnected&&document.activeElement!==focused)focused.focus({preventScroll:true});
  onApplied?.(design);sync();if(changed)dispatchEvent(new Event("resize"));return true;
 };
 const onInput=()=>{if(!apply()){control.value=root.dataset.uiDesign;sync()}};
 const choose=e=>{if(root.isConnected&&e.detail?.key==="labels"&&designs.has(root.dataset.uiDesign)&&!labels.some(node=>node.children.length))relabel(designs.get(root.dataset.uiDesign));
  if(root.isConnected&&e.detail?.key===chromeKey&&designs.has(e.detail.value)){control.value=e.detail.value;control.dispatchEvent(new Event("input",{bubbles:true}))}};
 // The chrome may register its view listener after this design. Let all synchronous
 // hosting listeners publish their rows first, without a timer or a second selector.
 let disposed=false;
 const onView=e=>{if(e.detail?.name===view||!e.detail?.name)queueMicrotask(()=>{if(!disposed&&root.isConnected)sync(e)})};
 control.addEventListener("input",onInput);document.addEventListener("ui-chrome-action",choose);document.addEventListener("ui-chrome-view",onView);
 onInput();bindDrafts(local);
 return()=>{disposed=true;control.removeEventListener("input",onInput);document.removeEventListener("ui-chrome-action",choose);document.removeEventListener("ui-chrome-view",onView)};
}
/** Non-empty draft values keyed by their data-ui-draft name. */
export function collectDrafts(root=document){const out={};for(const field of draftFields(root)){const text=value(field);if(text!=="")out[field.dataset.uiDraft]=text}return out}
/** Apply {key: text} to the matching draft fields; unknown keys are ignored. Returns the number applied. */
export function applyDrafts(root,drafts){let n=0;if(!drafts||typeof drafts!=="object")return 0;for(const field of draftFields(root)){const text=drafts[field.dataset.uiDraft];if(typeof text==="string"){assign(field,text);n++}}return n}
/** Apply a file's drafts. When the board names its source (data-ui-records-source, a commit) and the file names another, the states (select[data-ui-status]) go back to their first option: records of another version are to be checked again. Returns "loaded", "stale" or "bad". */
export function importDrafts(root,data){if(!data||typeof data!=="object"||Array.isArray(data))return"bad";const drafts=data.drafts&&typeof data.drafts==="object"?data.drafts:data;const board=root.matches&&root.matches("[data-ui-records-source]")?root:root.querySelector("[data-ui-records-source]");const source=board?board.dataset.uiRecordsSource:"";if(!applyDrafts(root,drafts))return"bad";if(!source||data.source===source)return"loaded";for(const field of root.querySelectorAll("select[data-ui-status][data-ui-draft]"))if(field.options&&field.options.length)assign(field,field.options[0].value);return"stale"}
/** [data-ui-export] downloads the drafts as JSON (with the board's source when it names one); input[type=file][data-ui-import] reads such a file back; [data-ui-records-message] says how it went. */
export function bindRecordsIO(root=document,{filename="records.json"}={}){const board=root.matches&&root.matches("[data-ui-records-source]")?root:root.querySelector("[data-ui-records-source]");const source=board?board.dataset.uiRecordsSource:undefined;const say=state=>{for(const out of root.querySelectorAll("[data-ui-records-message]")){const text=out.getAttribute("data-ui-msg-"+state);if(text!==null)out.textContent=text}};for(const button of fresh("export",root.querySelectorAll("[data-ui-export]")))button.addEventListener("click",()=>downloadText(button.dataset.uiExport||filename,JSON.stringify({schema:"pswb-drafts/1",exported:new Date().toISOString(),...(source?{source}:{}),drafts:collectDrafts(root)},null,2)));for(const input of fresh("import",root.querySelectorAll("input[type=file][data-ui-import]")))input.addEventListener("change",async()=>{const file=input.files&&input.files[0];if(!file)return;let state="bad";try{state=importDrafts(root,JSON.parse(await file.text()))}catch{}say(state);input.value=""})}
/** Save text as a file in the browser (a Blob link, revoked after the click). */
export function downloadText(filename,text,type="application/json;charset=utf-8"){const blob=text instanceof Blob?text:new Blob([text],{type});const a=document.createElement("a");a.href=URL.createObjectURL(blob);a.download=filename;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)}
/** [data-ui-download="name.json"] saves the text of its data-ui-download-source (a <script type="application/json">) as that file. Returns the buttons. */
export function bindDownloads(root=document){const buttons=fresh("download",root.querySelectorAll("[data-ui-download]"));for(const button of buttons){const source=root.querySelector(button.dataset.uiDownloadSource||"#none");if(source)button.addEventListener("click",()=>downloadText(button.dataset.uiDownload,source.textContent))}return buttons}
/** select[data-ui-choice="name"] shows the [data-ui-choice-panel="name"] whose data-ui-choice-value is its value and hides the others (without JS every panel shows). With data-ui-draft the choice is kept like any draft. Returns the bound selects. */
export function bindChoice(root=document){const fields=fresh("choice",root.querySelectorAll("select[data-ui-choice]"));for(const field of fields){const panels=[...root.querySelectorAll("[data-ui-choice-panel]")].filter(p=>p.dataset.uiChoicePanel===field.dataset.uiChoice);const sync=()=>{for(const p of panels)p.hidden=p.dataset.uiChoiceValue!==field.value};field.addEventListener("change",sync);field.addEventListener("input",sync);sync()}return fields}
/* 📦📜 A saved state as text, so a page can go on where it stopped on another device or after its storage is gone (no DOM, no storage: the
   page decides what its state is). saveText / saveState: portable JSON as one base64url line (copy it, keep it in a file) — or, with
   kinds, deflated when that is shorter and written as a spell (a Promise then: browsers deflate asynchronously). spellText / spellBytes:
   bytes as a spell (ふっかつのじゅもん) in lines of 5 7 5, of kinds 64 (hiragana, 6 bits a character: to write down and type back), 128
   (with を ん, katakana and A–Z: 7 bits) or 4096 (with JIS kanji: 12 bits, half the characters of base64 — to paste, not to type). Each
   kind holds the one before. bitsPack / bitsUnpack: whole numbers packed by a layout into a few bytes (JSON is too long to type). Every
   text carries a 16-bit check (CRC-16/CCITT-FALSE; the line and a spell of 64 start with it, a spell of 128 or 4096 ends its bytes with
   it, then a 1): in a spell of 64 or 128, one wrong character or two swapped neighbours never pass; any other change passes once in
   65,536. pysaiyanweboo's save_text, save_state, spell_text, spell_bytes, bits_pack and bits_unpack are their twins and read what these
   write. Numbers must fit in JavaScript’s safe range. */
const KANA="あいうえおかきくけこさしすせそたちつてとなにぬねのはひふへほまみむめもやゆよらりるれろわがぎぐげござじずぜぞだぢづでどばびぶべぼをんアイエオクケコサシスソタチツテトナニヌネノハヒフホマミムメユヨラルレロワABCDEFGHIJKLMNOPQRSTUVWXYZ";
const KANA_ONLY_EXTRA="ガギグゲゴザジズゼゾダヂヅデドバビブベボパピプペポヴ";
let KANJI="";
/** Spell alphabets: hiragana (64), hiragana/katakana ("kana"), hiragana/katakana/A–Z (128), and the 128 alphabet plus JIS kanji (4096). */
function spellKinds(kinds){if(kinds==="kana")return KANA.slice(0,102)+KANA_ONLY_EXTRA;if(kinds===64||kinds===128)return KANA.slice(0,kinds);if(kinds!==4096)throw new Error("kinds is 10, 64, kana, 128 or 4096, or decimal-v2");
 if(!KANJI){const jis=new TextDecoder("euc-jp",{fatal:true});let found="";for(let row=16;row<85;row++)for(let cell=1;cell<95;cell++)try{found+=jis.decode(Uint8Array.of(160+row,160+cell))}catch{}KANJI=found.slice(0,4096-KANA.length)}return KANA+KANJI}
function crc16(bytes){let c=0xFFFF;for(const b of bytes){c^=b<<8;for(let i=0;i<8;i++)c=(c&0x8000?c<<1^0x1021:c<<1)&0xFFFF}return c}
function checked(bytes){const c=crc16(bytes),out=new Uint8Array(bytes.length+2);out[0]=c>>8;out[1]=c&255;out.set(bytes,2);return out}
function unchecked(raw,wrong){if(raw.length<2||crc16(raw.subarray(2))!==(raw[0]<<8|raw[1]))throw new Error(wrong);return raw.subarray(2)}
function portableNumber(_,value){
 if(typeof value==="number"&&!(value>=-Number.MAX_SAFE_INTEGER&&value<=Number.MAX_SAFE_INTEGER))throw new Error("use text for numbers outside the portable JSON range");
 return value
}

/** Apply one browser-native stream. With a limit, bound retained output and cancel on overflow. */
export function through(bytes,stream,limit){return (async()=>{
 if(limit!==undefined&&(!Number.isSafeInteger(limit)||limit<0))throw TypeError("stream output limit");
 const output=new Blob([bytes]).stream().pipeThrough(stream);
 if(limit===undefined)return new Uint8Array(await new Response(output).arrayBuffer());
 const reader=output.getReader(),parts=[];let size=0;
 try{for(;;){const {done,value}=await reader.read();if(done)break;
  size+=value.byteLength;if(size>limit){await reader.cancel();throw Error("stream output exceeds limit")}parts.push(value)}}
 finally{reader.releaseLock()}
 const result=new Uint8Array(size);let at=0;for(const part of parts){result.set(part,at);at+=part.byteLength}
 return result;
 })();
}
/** Portable JSON as one base64url line: a 16-bit check, then its compact UTF-8 JSON. With kinds (10, 64, kana, 128, 4096 or decimal-v2) a Promise of a spell instead: a format/compression byte and the JSON, deflated when shorter. zip ({zlibSync, unzlibSync, dictionary}: MAKIMONO's qr) deflates with a preset dictionary, which saveState then needs too. */
export function saveText(state,kinds,zip){const bytes=()=>{const json=JSON.stringify(state,portableNumber);if(typeof json!=="string")throw new Error("a save must be a JSON value");return new TextEncoder().encode(json)};
 if(kinds)return (async()=>{const raw=bytes(),plain=zip?.zlibSync?zip.zlibSync(raw,{level:9}):await through(raw,new CompressionStream("deflate"));let body=raw,form=0;
  if(plain.length<body.length){body=plain;form=1}
  if(zip?.dictionary){const preset=zip.zlibSync(raw,{level:9,dictionary:zip.dictionary});if(preset.length<body.length){body=preset;form=5}}
  const out=new Uint8Array(body.length+1);out[0]=(kinds==="kana"?2:0)+form;out.set(body,1);return spellText(out,kinds)})();
 let text="";for(const b of checked(bytes()))text+=String.fromCharCode(b);return btoa(text).replace(/\+/g,"-").replace(/\//g,"_").replace(/=+$/,"")}
/** The value saveText (or save_text) wrote, with the same kinds (a Promise then); an Error when the text was cut or changed. Spaces and line breaks in it are ignored. */
export function saveState(text,kinds,zip){const wrong="the save text is cut or changed",parse=raw=>JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(raw),portableNumber);
 if(kinds)return (async()=>{try{const bytes=spellBytes(text,kinds),form=bytes[0]-(kinds==="kana"?2:0),body=bytes.subarray(1);if(![0,1,5].includes(form)||(form===5&&!zip?.dictionary))throw 0;return parse(form===5?zip.unzlibSync(body,{dictionary:zip.dictionary}):form?(zip?.unzlibSync?zip.unzlibSync(body):await through(body,new DecompressionStream("deflate"))):body)}catch{throw new Error(wrong)}})();
 try{const raw=atob(String(text).replace(/[ \t\r\n]/g,"").replace(/-/g,"+").replace(/_/g,"/"));return parse(unchecked(Uint8Array.from(raw,c=>c.charCodeAt(0)),wrong))}catch{throw new Error(wrong)}}
const DIGITS=[0,3,5,8,10,13,15,17];
const DAMM=["0317598642","7092154863","4206871359","1750983426","6123045978","3674209581","5869720134","8945362017","9438617205","2581436790"];
function decimalCheck(line){let state=0;for(const digit of line)state=Number(DAMM[state][Number(digit)]);return String(state)}

/** Bytes (a Uint8Array or an array of 0..255) as a spell of kinds 64 (default), kana, 128 or 4096, in lines of 5 7 5; 10 is the legacy digits-alone format, 7 bytes in 17, for a QR code; decimal-v2 explicitly wraps those digits with a version, count and Damm check digit. Legacy decimal CRC may collide. 12 bytes are 19, 17, 17 or 10 characters. */
export function spellText(data,kinds=64){if(kinds==="decimal-v2"){const digits=spellText(data,10),checked=digits+decimalCheck(digits);return "v2:"+checked.length+":"+checked}
 if(kinds===10){const raw=[...data],c=crc16(Uint8Array.from(raw));raw.push(c>>8,c&255);let line="";
 for(let i=0;i<raw.length;i+=7){const part=raw.slice(i,i+7);line+=String(part.reduce((n,b)=>n*256n+BigInt(b),0n)).padStart(DIGITS[part.length],"0")}return line}
 const chars=spellKinds(kinds),width=Math.log2(chars.length),bytes=Uint8Array.from(data),byte=b=>b.toString(2).padStart(8,"0");let bits="";
 if(kinds===64)for(const b of checked(bytes))bits+=byte(b);                                                  // 64: the check, the bytes
 else{for(const b of bytes)bits+=byte(b);bits+=crc16(bytes).toString(2).padStart(16,"0")+"1"}                // 128, 4096: the bytes, the check, a 1 (so their end is known)
 bits+="0".repeat((width-bits.length%width)%width);let text="";for(let i=0;i<bits.length;i+=width)text+=chars[parseInt(bits.slice(i,i+width),2)];const lines=[];
 for(let i=0;i<text.length;i+=17)lines.push([text.slice(i,i+5),text.slice(i+5,i+12),text.slice(i+12,i+17)].filter(Boolean).join(" "));return lines.join("\n")}
/** The bytes spellText (or spell_text) wrote with the same kinds, as a Uint8Array; spaces and line breaks are ignored, and in a spell of 64 katakana reads as hiragana. A rejected spell throws Error("じゅもんが ちがいます"). Explicit decimal-v2 never falls back to the legacy decimal mode. */
export function spellBytes(text,kinds=64){const wrong="じゅもんが ちがいます";
 if(kinds==="decimal-v2"){const line=typeof text==="string"?text.replace(/^[ \t\r\n\u3000]+|[ \t\r\n\u3000]+$/g,""):"",match=/^v2:([1-9][0-9]*):([0-9]+)$/.exec(line);if(!match||match[0]!==line||match[1]!==String(match[2].length)||decimalCheck(match[2])!=="0")throw new Error(wrong);return spellBytes(match[2].slice(0,-1),10)}
 if(kinds===10){const line=String(text).replace(/[ \t\r\n\u3000]/g,""),raw=[];if(!/^[0-9]+$/.test(line))throw new Error(wrong);
  for(const part of line.match(/.{1,17}/g)){const size=DIGITS.indexOf(part.length),hex=BigInt(part).toString(16).padStart(size*2,"0");if(size<1||hex.length>size*2)throw new Error(wrong);for(let i=0;i<size;i++)raw.push(parseInt(hex.slice(i*2,i*2+2),16))}
  const n=raw.length-2,bytes=Uint8Array.from(raw.slice(0,Math.max(0,n)));if(n<0||crc16(bytes)!==(raw[n]<<8|raw[n+1]))throw new Error(wrong);return bytes}
 const chars=spellKinds(kinds),width=Math.log2(chars.length),at=new Map([...chars].map((c,i)=>[c,i]));let bits="";
 for(let c of String(text)){if(" \t\r\n　".includes(c))continue;if(kinds===64&&c>="ァ"&&c<="ヶ")c=String.fromCharCode(c.charCodeAt(0)-96);if(!at.has(c))throw new Error(wrong);bits+=at.get(c).toString(2).padStart(width,"0")}
 const bytes=n=>Uint8Array.from({length:n},(_,i)=>parseInt(bits.slice(i*8,i*8+8),2));
 if(kinds===64){const n=bits.length>>3;if(!bits.length||bits.length-n*8>=6||bits.slice(n*8).includes("1"))throw new Error(wrong);return unchecked(bytes(n),wrong)}
 const end=bits.lastIndexOf("1");if(end<16||bits.length-end>width||end%8)throw new Error(wrong);
 const raw=bytes(end/8),n=raw.length-2;if(crc16(raw.subarray(0,n))!==(raw[n]<<8|raw[n+1]))throw new Error(wrong);return raw.subarray(0,n)}
function layoutBits(layout){for(const[name,width]of layout)if(typeof name!=="string"||!Number.isInteger(width)||width<1||width>32)throw new Error("a layout is [name, width in bits (1 to 32)] pairs");if(new Set(layout.map(f=>f[0])).size!==layout.length)throw new Error("a layout names each field once");return layout.reduce((sum,f)=>sum+f[1],0)}
/** Whole numbers packed by layout ([["version",4],["level",7],["gold",16]]: name and width in bits, first field first), zero-padded to whole bytes. A missing value is 0. */
export function bitsPack(layout,values={}){const total=layoutBits(layout),names=new Set(layout.map(f=>f[0]));for(const name of Object.keys(values))if(!names.has(name))throw new Error("no field "+name);let bits="";
 for(const[name,width]of layout){const value=Number(values[name]??0);if(!Number.isInteger(value)||value<0||value>=2**width)throw new Error(name+" does not fit "+width+" bits");bits+=value.toString(2).padStart(width,"0")}
 bits+="0".repeat((8-total%8)%8);return Uint8Array.from({length:bits.length/8},(_,i)=>parseInt(bits.slice(i*8,i*8+8),2))}
/** The numbers bitsPack (or bits_pack) packed by the same layout; an Error when the bytes are not that layout's. */
export function bitsUnpack(layout,data){const total=layoutBits(layout),bits=[...Uint8Array.from(data)].map(b=>b.toString(2).padStart(8,"0")).join("");if(bits.length!==Math.ceil(total/8)*8||bits.slice(total).includes("1"))throw new Error("the bytes are not this layout's");
 const out={};let at=0;for(const[name,width]of layout){out[name]=parseInt(bits.slice(at,at+width),2);at+=width}return out}
/** Bind everything inside root; pages mark the board with data-ui-records (or carry a data download) so loading the module is enough. */
export function mount(root=document,options={}){bindDrafts(root,options);bindChoice(root);bindStatus(root);bindFilter(root);bindRecordsIO(root,options);bindDownloads(root);return root}
if(typeof document!=="undefined"&&(document.querySelector("[data-ui-records]")||document.querySelector("[data-ui-download]"))){const start=()=>mount(document);if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",start,{once:true});else start()}
/** 🧰 A view of views_html joins the page when it first opens (views.js says so with ui-chrome-view): its boards mount then. Load this module before views.js. */
if(typeof document!=="undefined")document.addEventListener("ui-chrome-view",event=>{const root=event.detail&&event.detail.root;if(root&&root.nodeType===1&&root.ownerDocument===document)mount(root)})
