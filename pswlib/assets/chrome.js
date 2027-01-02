/* __PSWB_ROUND_FACE_MODEL__ */
// The optional home-face reads only validated appearance data, never SVG markup or personal labels.
function bindHeaderFace(el) {
 const scope=el.dataset.facePreference,svg=el.querySelector('[data-header-face]'),favicon=svg?.previousElementSibling,glyph=el.querySelector('[data-header-glyph]');
 if(!scope||!svg||!favicon)return;
 const tables=JSON.parse(svg.dataset.faceTables),key='pswb-header-face:'+scope,[read,write]=keeper(key);
 const appearance=data=>{
  const face=validateRoundFace(data,tables);
  if(Object.hasOwn(data.blocks[0],'label')||Object.hasOwn(data.blocks[0],'size'))throw Error('appearance only');
  return roundFaceShapes(face,tables);
 };
 let current=null,drawn=null,context=null;
 const display=()=>{const contextual=glyph&&context!==null;
  svg.toggleAttribute('hidden',contextual||drawn==null);favicon.toggleAttribute('hidden',contextual||drawn!=null);
  if(glyph){glyph.textContent=context??'';glyph.toggleAttribute('hidden',!contextual)}
 };
 const show=(data,shapes)=>{current=data;drawn=shapes;svg.innerHTML=shapes??'';display()};
 const load=()=>{try{const data=JSON.parse(read());show(data,data==null?null:appearance(data))}catch{show(null,null)}};
 load();
 document.addEventListener('ui-header-face',event=>{
  const detail=event.detail;
  if(detail?.scope!==scope)return;
  if(detail.data===null){write(null);show(null,null);return}
  try{const shapes=appearance(detail.data),data=JSON.parse(JSON.stringify(detail.data));write(JSON.stringify(data));show(data,shapes)}catch{}
 });
 document.addEventListener('ui-header-face-context',event=>{
  const detail=event.detail;if(detail?.scope!==scope||!glyph)return;
  const value=detail.glyph;
  if(value!==null&&(typeof value!=='string'||value.length>24||!/^(?:\p{Extended_Pictographic}|\p{Regional_Indicator}|\p{Emoji_Modifier}|\uFE0F|\u200D)+$/u.test(value)))return;
  context=value;display();
 });
 document.addEventListener('ui-header-face-read',event=>{
  if(event.detail?.scope===scope&&typeof event.detail.accept==='function')event.detail.accept(current);
 });
 document.dispatchEvent(new CustomEvent('ui-header-face-ready',{detail:{scope}}));
 globalThis.addEventListener?.('storage',event=>{if(event.key===key||event.key===null)load()});
}
// 🎨 ⚙️'s 🫧 parts: OBJECT_PART_COLORS_JS's bindObjectPartColors
function bindObjectPartColors(scope, parts, {root = document, paint, saved = {}, onChange} = {}) {
  const $ = suffix => root.querySelector(`[id="${scope}-${suffix}"]`);
  const partSel = $('part'), partColor = $('part-color');
  const partById = id => parts.find(p => p.id === id);
  const changed = Object.create(null);
  const draw = paint || ((spec, hex) => {
    for (const id of spec.targets) document.getElementById(id)?.setAttribute(spec.paint, hex || spec.default);
  });
  const put = (spec, hex) => {
    const value = typeof hex === 'string' && /^#[0-9a-f]{6}$/i.test(hex) ? hex.toLowerCase() : null;
    if (value && value !== spec.default) changed[spec.id] = value; else delete changed[spec.id];
    draw(spec, changed[spec.id] || null);
  };
  const sync = () => {
    const spec = partById(partSel.value);
    if (spec) partColor.value = changed[spec.id] || spec.default;
  };
  const tell = () => { sync(); onChange?.({...changed}); };
  const set = (id, hex) => { const spec = partById(id); if (spec) { put(spec, hex); tell(); } };
  const load = colors => { for (const spec of parts) put(spec, colors != null && Object.hasOwn(colors, spec.id) ? colors[spec.id] : null); sync(); };
  load(saved);
  partSel.addEventListener('change', sync);
  partColor.addEventListener('input', () => set(partSel.value, partColor.value));
  $('reset-part').addEventListener('click', () => set(partSel.value, null));
  $('reset-parts').addEventListener('click', () => { for (const spec of parts) put(spec, null); tell(); });
  sync();
  return {sync, set, load, changed: () => ({...changed})};
}
// 🎨 ⚙️'s colors: ui.js's bindTheme, the same lines (one choice, pswb-theme, for every page of this origin)
function bindTheme(root=document,{key="pswb-theme"}={}){const body=document.body,controls=[...root.querySelectorAll("[data-ui-theme-switch],input[name=ui-theme]")];const known=name=>controls.some(c=>c.tagName==="SELECT"?[...c.options].some(o=>o.value===name):c.value===name);if(body.dataset.uiThemePage===undefined)body.dataset.uiThemePage=body.dataset.uiTheme||"";const sync=()=>{const chosen=body.dataset.uiThemeChosen;for(const c of controls){if(c.tagName==="SELECT")c.value=chosen===undefined&&[...c.options].some(o=>o.value==="")?"":body.dataset.uiTheme;else c.checked=c.value===body.dataset.uiTheme}};const choose=name=>{if(name){body.dataset.uiThemeChosen=name;body.dataset.uiTheme=name}else{delete body.dataset.uiThemeChosen;body.dataset.uiTheme=body.dataset.uiThemePage}};const[read,write]=keeper(key),saved=read();if(saved&&known(saved))choose(saved);sync();for(const c of controls)c.addEventListener("change",()=>{if(!known(c.value))return;choose(c.value);sync();write(c.value||null)});return body.dataset.uiTheme}
async function copyText(value){const text=String(value);try{await navigator.clipboard.writeText(text)}catch(error){const box=document.createElement("textarea");box.value=text;box.setAttribute("readonly","");box.style.cssText="position:fixed;opacity:0";try{document.body.append(box);box.select();if(typeof document.execCommand!=="function"||!document.execCommand("copy"))throw error}finally{box.remove()}}document.dispatchEvent(new CustomEvent("pswb-copied",{detail:{text}}))}
function once(kind,el){
 const seen=(globalThis[Symbol.for("pysaiyanweboo.once")]??={})[kind]??=new WeakSet();
 return!seen.has(el)&&!!seen.add(el)}
// 📜 ⚙️'s spell: records.js's saveText / saveState and what they stand on, the same lines
/* __PSWB_CAMERA_SESSION__ */
/* __PSWB_FRAME_PIXELS__ */
/* __PSWB_SPELL_CODEC__ */
// 🧰 The chrome of a tool page: the board, the menus and 🌐 of a world's shell, with no map.
// 🗒️ is this page — on a screen of views, the view that shows: itself (📍), its sections (the h2 of <main>) and the rows it gave, each with a ☆. ⭐ lists the starred places of
// every page sharing the chrome's id (a place is its path and fragment on this site), so they follow you from tool to tool, as 🌐
// does. ⏯️ stops the board; ⋯ moves this screen to its top, end or nearest overflowing scroll_html region. Nothing else is kept or sent.
/** 📝 What an element shows, as Markdown: headings, paragraphs, lists, tables (GFM), quotes, code (a fence, with its language when the
 block says one), links and images by their address, native math by its text, a figure, canvas or player by its label. What is hidden,
 a script, a style, a template, a shut dialog and the site's own chrome and foot are left out; a form field gives its value. */
export function markdownBlocks(text){if(typeof text!=='string')throw new Error('markdown is text');   // 🧱 Python's markdown_blocks, block for block
 const words=t=>t.replace(/!\[([^\]]*)\]\([^)]*\)/g,'$1').replace(/\[([^\]]*)\]\(([^)]*)\)/g,'$1 ($2)').replace(/`([^`]*)`/g,'$1').replace(/(?<!\\)\*\*?/g,'').replace(/\\([\\`*_\[\]|])/g,'$1'),
  lines=text.replace(/\r\n/g,'\n').split('\n'),blocks=[];let i=0;
 while(i<lines.length){const line=lines[i],fence=/^(`{3,})([\w+-]*)$/.exec(line);
  if(fence){let end=i+1;while(end<lines.length&&lines[end]!==fence[1])end++;blocks.push({kind:'code',lang:fence[2],text:lines.slice(i+1,end).join('\n')});i=end+1;continue}
  const heading=/^(#{1,6}) (.*)$/.exec(line),item=/^( *)(- |\d+\. )(.*)$/.exec(line);
  if(!line.trim())i++;
  else if(heading){blocks.push({kind:'heading',level:heading[1].length,text:words(heading[2])});i++}
  else if(line==='---'){blocks.push({kind:'rule'});i++}
  else if(item){blocks.push({kind:'item',depth:Math.min(Math.floor(item[1].length/2),8),mark:item[2]==='- '?'•':item[2].trim().slice(0,8),text:words(item[3])});i++}
  else if(line.startsWith('| ')&&line.endsWith(' |')){const rows=[];
   while(i<lines.length&&lines[i].startsWith('| ')&&lines[i].endsWith(' |')){rows.push(lines[i].slice(2,-2).split(/(?<!\\)\|/).map(c=>words(c.trim())));i++}
   blocks.push({kind:'table',rows:rows.filter((row,n)=>n!==1||row.some(c=>c!=='---'))})}
  else{const quote=line.startsWith('>'),said=[];
   while(i<lines.length&&lines[i].trim()&&lines[i].startsWith('>')===quote&&!(said.length&&/^(?:`{3,}[\w+-]*|#{1,6} .*|---| *(?:- |\d+\. ).*|\| .* \|)$/.test(lines[i]))){said.push(quote?lines[i].replace(/^> ?/,''):lines[i]);i++}
   blocks.push({kind:quote?'quote':'text',text:said.map(part=>words(part.replace(/  $/,''))).join('\n')})}}
 return blocks}
export function pageMarkdown(root){if(!root)return'';
 const skip='script,style,template,noscript,[hidden],[aria-hidden="true"],dialog:not([open]),[data-ui-chrome],[data-chrome-adopted],.ui-door-foot,.ui-chrome',
  abs=u=>{try{return new URL(u,root.baseURI||location.href).href}catch{return u}},clean=t=>t.replace(/\s+/g,' '),
  label=n=>(n.getAttribute('aria-label')||n.getAttribute('title')||n.getAttribute('alt')||'').trim(),
  kids=(n,f)=>[...n.childNodes].map(f).join(''),
  inline=n=>{if(n.nodeType===3)return clean(n.nodeValue).replace(/([\\`*_\[\]])/g,'\\$1');if(n.nodeType!==1||n.matches(skip))return'';
   const t=n.localName,x=()=>kids(n,inline).trim();
   if(t==='br')return'  \n';if(t==='strong'||t==='b'){const v=x();return v?'**'+v+'**':''}if(t==='em'||t==='i'){const v=x();return v?'*'+v+'*':''}
   if(t==='code'||t==='kbd'||t==='samp')return'`'+n.textContent.replace(/`/g,'ˋ')+'`';
   if(t==='a'){const v=x()||label(n),h=n.getAttribute('href');return!h||h==='#'||/^javascript:/i.test(h)?v:'['+v+']('+abs(h)+')'}
   if(t==='img'){const src=n.getAttribute('src')||'';return'!['+label(n)+']('+(/^data:/i.test(src)?'':abs(src))+')'}
   if(t==='math')return'`'+clean(n.textContent).trim()+'`';
   if(t==='svg'||t==='canvas'||t==='video'||t==='audio'||t==='iframe'){const v=label(n);return v?'['+v+']':''}
   if(t==='input'){return n.type==='checkbox'||n.type==='radio'?(n.checked?'[x]':'[ ]'):n.type==='hidden'||n.type==='file'||n.type==='password'?'':clean(n.value)}
   if(t==='select')return clean(n.selectedOptions[0]?.textContent||'');if(t==='textarea')return clean(n.value);
   return kids(n,inline)},
  cell=n=>kids(n,inline).trim().replace(/\|/g,'\\|').replace(/\n/g,' ')||' ',
  table=n=>{const rows=[...n.querySelectorAll('tr')].filter(r=>r.closest('table')===n).map(r=>[...r.children].map(cell));if(!rows.length)return'';
   const width=Math.max(...rows.map(r=>r.length)),line=r=>'| '+[...r,...Array(width-r.length).fill(' ')].join(' | ')+' |';
   return[line(rows[0]),line(Array(width).fill('---')),...rows.slice(1).map(line)].join('\n')+'\n\n'},
  list=(n,depth)=>[...n.children].filter(li=>li.localName==='li'&&!li.matches(skip)).map((li,i)=>{
    const own=[...li.childNodes].filter(c=>!(c.nodeType===1&&(c.localName==='ul'||c.localName==='ol'))).map(inline).join('').trim(),
     nested=[...li.children].filter(c=>c.localName==='ul'||c.localName==='ol').map(c=>list(c,depth+1)).join('');
    return'  '.repeat(depth)+(n.localName==='ol'?(i+1)+'. ':'- ')+own+'\n'+nested}).join(''),
  block=n=>{if(n.nodeType===3){const v=clean(n.nodeValue).trim();return v?inline(n).trim()+'\n\n':''}if(n.nodeType!==1||n.matches(skip))return'';
   const t=n.localName,h=/^h([1-6])$/.exec(t);
   if(h){const v=kids(n,inline).trim();return v?'#'.repeat(Number(h[1]))+' '+v+'\n\n':''}
   if(t==='p'||t==='summary'||t==='figcaption'||t==='label'||t==='button'||t==='output'){const v=kids(n,inline).trim();return v?(t==='summary'?'**'+v+'**':v)+'\n\n':''}
   if(t==='ul'||t==='ol'){const v=list(n,0);return v?v+'\n':''}if(t==='table')return table(n);if(t==='hr')return'---\n\n';
   if(t==='pre'){const lang=/(?:^|\s)language-([\w+-]+)/.exec((n.querySelector('code')||n).className||'')?.[1]||'',v=n.textContent.replace(/\n$/,'');
    const fence='`'.repeat(Math.max(3,...(v.match(/`+/g)||[]).map(m=>m.length+1)));return fence+lang+'\n'+v+'\n'+fence+'\n\n'}
   if(t==='blockquote'){const v=kids(n,block).trim();return v?v.split('\n').map(l=>'> '+l).join('\n')+'\n\n':''}
   if(t==='math'||t==='img'||t==='svg'||t==='canvas'||t==='video'||t==='audio'||t==='iframe'||t==='input'||t==='select'||t==='textarea'||t==='a'||t==='span'||t==='strong'||t==='em'||t==='code'||t==='b'||t==='i'){const v=inline(n).trim();return v?v+'\n\n':''}
   const flow=[...n.childNodes].some(c=>c.nodeType===3&&c.nodeValue.trim());
   if(flow&&![...n.children].some(c=>/^(?:h[1-6]|p|ul|ol|table|pre|blockquote|div|section|article|details|figure|form|fieldset|header|footer|main|nav|aside|hr|dl)$/.test(c.localName))){const v=kids(n,inline).trim();return v?v+'\n\n':''}
   return kids(n,block)};
 return block(root).replace(/\n{3,}/g,'\n\n').trim()}
/** Native field hints on the site shell, including later views. Keep authored placeholders and never change a field's value; links keep only authored titles (no mechanical href copy, #687). */
function bindFieldHints(root=document){
 if(!root?.documentElement||!once("field-hints",root))return;
 const fields="input,textarea";
 const generatedPlaceholders=new WeakMap();
 let pageLang=root.documentElement.lang;
 const types=new Set(["text","search","tel","url","email","password","number"]);
 const clean=text=>(text||"").trim().replace(/\s+/g," ");
 const label=el=>{
  const named=clean((el.getAttribute("aria-labelledby")||"").split(/\s+/)
   .map(id=>root.getElementById(id)?.textContent).join(" "));
  return named||clean(el.getAttribute("aria-label"))||
   clean([...(el.labels||[])].map(node=>node.textContent).join(" "));
 };
 const field=el=>{
  const placeholder=el.getAttribute("placeholder");
  if((placeholder!==null&&placeholder!==generatedPlaceholders.get(el))||el.readOnly||el.disabled||
     (el.localName==="input"&&!types.has(el.type)))return;
  const lang=el.closest("[lang]:not(html)")?.lang||pageLang;
  const hint=label(el)||chromeWord(lang.toLowerCase().split("-")[0],"field-hint");
  const value=hint.length<=120?hint:hint.slice(0,119)+"…";
  if(value!==placeholder)el.setAttribute("placeholder",value);
  generatedPlaceholders.set(el,value);
 };
 const scan=node=>{
  if(node.matches?.(fields))field(node);
  node.querySelectorAll?.(fields).forEach(field);
 };
 const frame=el=>{
  if(!el.matches?.("iframe.ui-view-frame[srcdoc]"))return;
  const doc=el.contentDocument;
  if(doc?.URL.startsWith("about:srcdoc"))bindFieldHints(doc);
 };
 root.addEventListener("load",event=>frame(event.target),true);
 root.addEventListener("ui-lang",event=>{
  if(!event.detail?.lang)return;
  pageLang=event.detail.lang;
  root.querySelectorAll(fields).forEach(field);
 });
 root.querySelectorAll("iframe.ui-view-frame[srcdoc]").forEach(frame);
 scan(root);
 if(typeof MutationObserver==="undefined")return;
 new MutationObserver(records=>{
  for(const change of records)for(const node of change.addedNodes)scan(node);
 }).observe(root.documentElement,{subtree:true,childList:true});
}
/* __PSWB_OPERATION_BAR__ */
/** Mirror marked native history controls of the active studio only. No state/history/storage is carried by the chrome. */
export function bindChromeHistory(chrome){
 const menu=chrome.querySelector('[data-menu="more"]'), rows=[...chrome.querySelectorAll('[data-chrome-history-act]')], note=chrome.querySelector('[data-chrome-history-note]');
 if(!rows.length)return ()=>{};
 const sources=new Map(),adopted=new Map();let root=null,observer=null;
 const release=src=>{const [value,priority]=adopted.get(src);if(value)src.style.setProperty('display',value,priority);else src.style.removeProperty('display');delete src.dataset.chromeHistoryAdopted;adopted.delete(src)};
 const candidate=key=>{
  if(!root?.querySelectorAll||!root.isConnected)return null;
  if(root.nodeType===9&&root!==chrome.ownerDocument){
   try{const frame=root.defaultView?.frameElement;if(!frame?.isConnected||frame.closest('[hidden],[inert],[aria-hidden="true"]'))return null}catch{return null}}
  const found=[...root.querySelectorAll('button[type="button"][data-chrome-history]')].filter(src=>!chrome.contains(src)&&src.dataset.chromeHistory===key&&!src.closest('[hidden],[inert],[aria-hidden="true"]'));
  return found.length===1?found[0]:null};
 const sync=()=>{
  const next=new Set();sources.clear();
  for(const row of rows){const src=candidate(row.dataset.chromeHistoryAct);if(src){next.add(src);sources.set(row,src)}
   const unavailable=!src||src.disabled;if(row.disabled!==unavailable)row.disabled=unavailable}
  if(note){const canMove=rows.some(row=>['undo','undo-2','redo','redo-2'].includes(row.dataset.chromeHistoryAct)&&!row.disabled);
   const key=!sources.size?'history-unsupported':canMove?'':'history-empty';note.hidden=!key;
   if(key){const span=note.querySelector('span')||note;delete span.dataset.texts;span.textContent=chromeWord(chrome.lang||'ja',key)}}
  for(const src of adopted.keys())if(!next.has(src))release(src);
  for(const src of next)if(!adopted.has(src)){adopted.set(src,[src.style.getPropertyValue('display'),src.style.getPropertyPriority('display')]);src.style.setProperty('display','none','important');src.dataset.chromeHistoryAdopted=''}
 };
 for(const row of rows)row.addEventListener('click',event=>{event.preventDefault();event.stopPropagation();sync();const src=sources.get(row);if(src&&!src.disabled&&!row.disabled){src.click();sync()}});
 menu?.addEventListener('toggle',()=>{if(menu.open)sync()});
 return (active,loading=false)=>{
  observer?.disconnect();for(const src of adopted.keys())release(src);root=loading?null:active;
  sync();
  if(root&&typeof MutationObserver!=='undefined'){observer=new MutationObserver(changes=>{if(changes.some(change=>!chrome.contains(change.target)))sync()});
   observer.observe(root,{subtree:true,childList:true,attributes:true,attributeFilter:['disabled','hidden','inert','aria-hidden','data-chrome-history']})}
 };
}
export function bindChrome(root=document){bindFieldHints(root.ownerDocument||root);return[...root.querySelectorAll('[data-ui-chrome]')].map(el=>{if(el.hasAttribute('data-js'))return el;el.dataset.js='';
 for(const icon of el.querySelectorAll('img.ui-world-favicon')){
  const fallback=()=>icon.replaceWith('🏠');
  icon.addEventListener('error',fallback,{once:true});
  if(icon.complete&&!icon.naturalWidth)fallback();
 }
 const activateHistory=bindChromeHistory(el);
 const shut=bindMenus(el),[load,save]=stored('ui-chrome:'+el.id),kept=load(),sel=el.querySelector('[data-lang]'),page=p=>p.replace(/index\.html$/,'');let lang=el.lang;
 if(el.dataset.words)addWords(JSON.parse(el.dataset.words),true);   // 🌐 the site's own names
 // 🌐 reaches what this chrome brought along (the door's foot, 🫧, the way back) and tells the rest (sayAround).
 const mine=n=>{const c=n.closest('[data-ui-chrome],[data-ui-world]');return!c||c===el},
  say=r=>sayIn(r,lang,mine),setLang=to=>{if(!CHROME_LANGS.includes(to))return;lang=to;el.lang=to;if(sel)sel.value=to;say(document);
   for(const a of el.querySelectorAll('[data-head]')){const h=document.getElementById(a.dataset.head);if(h)a.lastChild.textContent=h.textContent.trim().slice(0,40)}   // 🗒️ says the sections as they read now
   sayAround(to,mine)};
 bindTheme(el);   // 🎨 its controls are in ⚙️
 // The screen font is a single presentation preference, independent of theme, authored text and code.
 const font=el.querySelector('[data-ui-font-switch]'),[readFont,writeFont]=keeper('pswb-ui-font'),
  fontMedia=font&&window.matchMedia('screen'),fontPrint={active:false},fontStacks={gothic:'"Hiragino Kaku Gothic ProN","Noto Sans CJK JP","Noto Sans JP",sans-serif',
   mincho:'"Hiragino Mincho ProN","Noto Serif CJK JP","Noto Serif JP","MS Mincho",serif'},
  applyFontTo=(root,value)=>{const chosen=Object.hasOwn(fontStacks,value)?value:'';
   if(chosen)root.dataset.uiFont=chosen;else delete root.dataset.uiFont;
   if(chosen&&fontMedia.matches&&!fontPrint.active)root.style.setProperty('--ui-font',fontStacks[chosen]);else root.style.removeProperty('--ui-font');return chosen},
  applyFont=value=>{const chosen=applyFontTo(document.documentElement,value);if(font)font.value=chosen;return chosen};
 if(font)applyFont(readFont());
 const tableSpacing=el.querySelector('[data-ui-table-spacing-switch]'),[readTableSpacing,writeTableSpacing]=keeper('pswb-table-spacing'),
  applyTableSpacing=value=>{if(!tableSpacing)return;const chosen=[...tableSpacing.options].some(o=>o.value===value)?value:tableSpacing.dataset.default;
   tableSpacing.value=chosen;document.documentElement.dataset.uiTableSpacing=chosen;return chosen};
 if(tableSpacing)applyTableSpacing(readTableSpacing());
 bindHeaderFace(el);
 // 🫧 One style for the origin's header face; flat is the default, colors stay in their existing part picker.
 const faceStyle=el.querySelector('[data-chrome-face-style]');
 if(faceStyle){const [readStyle,writeStyle]=keeper('pswb-face-style'),
  applyFaceStyle=value=>{const chosen=value==='solid'?'solid':'flat';faceStyle.value=chosen;
   if(chosen==='solid')document.documentElement.dataset.uiFaceStyle=chosen;
   else delete document.documentElement.dataset.uiFaceStyle;return chosen};
  applyFaceStyle(readStyle());faceStyle.addEventListener('change',()=>{
   const chosen=applyFaceStyle(faceStyle.value);writeStyle(chosen==='flat'?null:chosen)})}
 // 🫧 ⚙️'s row of the round face's parts: 🎨 paints the page's --ui-gaze-<part> (every 🫧 here follows), 🧽 puts a part back; only the
 // parts that differ from their default are kept, in this browser, for every page of this origin (pswb-face), as 🎨 is.
 for(const row of el.querySelectorAll('[data-chrome-face]')){const style=document.documentElement.style,[readFace,writeFace]=keeper('pswb-face');let saved={};try{saved=JSON.parse(readFace())||{}}catch{}
  bindObjectPartColors(row.querySelector('[data-object-part-scope]').dataset.objectPartScope,JSON.parse(row.dataset.parts),{root:row,saved,
   paint:(part,hex)=>hex?style.setProperty('--ui-gaze-'+part.id,hex):style.removeProperty('--ui-gaze-'+part.id),
   onChange:changed=>writeFace(Object.keys(changed).length?JSON.stringify(changed):null)})}
 // 📜 Only a host's explicitly registered keys are portable, even when other sites share its origin. keys is a list, or groups of them
 // ({"🎨 設定": [...]}: a ☑️ each, what is left unticked stays out); a key ending in * is every key that starts so.
 let spellBusy=false,spellEpoch=0,spellKitLoad=null;
 const siteSpell=el.querySelector('[data-menu="settings"] [data-spell-config]'),
  spellConfig=spell=>{const c=JSON.parse(spell.dataset.spellConfig);return{...c,groups:Array.isArray(c.keys)?[['',c.keys]]:Object.entries(c.keys)}},
  spellHas=(keys,key)=>keys.some(k=>k.endsWith('*')?key.startsWith(k.slice(0,-1)):k===key),
  spellSelected=spell=>{const{groups}=spellConfig(spell),out=new Set([...spell.querySelectorAll('[data-spell-group]')].filter(c=>!c.checked).map(c=>c.value));return groups.filter(([name])=>!out.has(name))},
  spellHeld=spell=>spellSelected(spell).map(([name,keys])=>[name,Object.fromEntries(
    keys.flatMap(k=>k.endsWith('*')?keeper(k)[2]().filter(key=>spellHas([k],key)).sort():[k]).map(k=>[k,keeper(k)[0]()]).filter(([,v])=>v!==null))]).filter(([,values])=>Object.keys(values).length),
  spellState=(spell,held=spellHeld(spell))=>({'📜':Object.assign({},...held.map(([,values])=>values)),scope:spellConfig(spell).scope}),
  // 🔳 The site's code module (drawQR, readQR, zlibSync, unzlibSync, and its deflate dictionary when it exports one), loaded at the first press that needs it: the one
  // thing this module ever loads, only for a site that names it. A failed load is tried again.
  spellKit=async({module})=>{if(!module)return null;
   return spellKitLoad??=import(new URL(module,document.baseURI).href).then(kit=>({...kit,dictionary:kit.dictionary&&new TextEncoder().encode(kit.dictionary)})).catch(error=>{spellKitLoad=null;throw error})},
  spellFile=spell=>({schema:'pswb-page-save/1',title:document.title,url:location.href,saved:new Date().toISOString(),state:spellState(spell)}),
  // The entries of a spell in any alphabet, of the address a QR code holds (…#spell=digits) or of 💾's JSON; an Error when it is not this site's.
  spellRead=async(spell,text)=>{const config=spellConfig(spell),at=text.trimStart().startsWith('{')?-1:text.indexOf('#spell='),line=at<0?text.trim():text.slice(at+7);let got=null;
   if(line.startsWith('{')){const saved=JSON.parse(line);got=saved?.schema==='pswb-page-save/1'?saved.state:null}
   else{const kit=await spellKit(config).catch(()=>null);
    for(const n of line.startsWith("v2:")?["decimal-v2"]:/^[0-9\s]+$/.test(line)?[10]:/[\u4e00-\u9fff]/.test(line)?[4096]:[64,"kana",128,4096]){try{got=await saveState(line,n,kit);break}catch{}}}
   const values=got&&typeof got==='object'&&Object.hasOwn(got,'📜')?got['📜']:null;
   if(!values||got.scope!==config.scope||typeof values!=='object'||Array.isArray(values))throw new Error('not a spell of this site');   // 📜 the one way, nothing passed on
   const entries=Object.entries(values);
   if(entries.some(([key,value])=>typeof value!=='string'||!config.groups.some(([,keys])=>spellHas(keys,key))))throw new Error('unregistered spell data');
   return entries},
  spellPut=(entries,tell)=>{
   const slots=entries.map(([key,value])=>[keeper(key),value]),old=slots.map(([[read]])=>read()),written=[];
   for(const [[,write],value] of slots){if(!write(value))break;written.push(write)}
   if(written.length===slots.length)return true;
   // Free up space first (an over-quota write may have failed), then put back the originals.
   let complete=true;
   for(const write of written)complete=write(null)&&complete;
   written.forEach((write,i)=>{if(old[i]!==null)complete=write(old[i])&&complete});
   tell('⚠️ '+chromeWord(lang,complete?'spell-failed':'spell-partial'));return false},
  spellSay=(spell,text)=>{spell.querySelector('[data-spell-said]').textContent=text},
  spellName=name=>sayWord(lang,name)??name,
  // What a QR code, a photo, a file or an address brought: into the box, said, and nothing changes until 🔮.
  spellOffer=async(spell,text,still=()=>true)=>{const entries=await spellRead(spell,text).catch(()=>null);if(!entries||!still())return false;
   const at=text.trimStart().startsWith('{')?-1:text.indexOf('#spell='),names=spellConfig(spell).groups.filter(([name,keys])=>name&&entries.some(([key])=>spellHas(keys,key))).map(([name])=>spellName(name));
   spell.querySelector('[data-spell-text]').value=at<0?text.trim():text.slice(at+7);
   spellSay(spell,'🔎 '+[...names,String(entries.length)].join(' · ')+' → 🔮 '+chromeWord(lang,'spell-ready'));return true},
  spellShow=(spell,node,note='')=>{const box=spell.querySelector('[data-spell-dialog]');
   box.querySelector('[data-spell-view]').replaceChildren(node);box.querySelector('[data-spell-note]').textContent=note;if(!box.open)box.showModal();return box};

 el.addEventListener('click',async e=>{const b=e.target.closest('[data-spell]'),spell=b?.closest('[data-spell-config]');
  if(!spell||spellBusy||spell.hidden)return;
  const config=spellConfig(spell),box=spell.querySelector('[data-spell-text]'),kinds=spell.querySelector('[data-spell-kinds]'),epoch=spellEpoch,act=b.dataset.spell,
   active=()=>spell.isConnected&&!spell.hidden&&(!spell.hasAttribute('data-artifact-spell')||epoch===spellEpoch),
   tell=text=>{if(active())spellSay(spell,text)};
  spellBusy=true;tell('');
  try{
   // Only an explicit export asks registered active editors to commit their pending draft.
   if(['write','file','qr'].includes(act)&&!document.dispatchEvent(new CustomEvent('pswb-before-backup',{cancelable:true,detail:{scope:config.scope,keys:spellSelected(spell).flatMap(([,keys])=>keys)}})))throw new Error('pending draft could not be saved');
   if(act==='write'){const kit=await spellKit(config).catch(()=>null),state=spellState(spell),text=await saveText(state,["kana","decimal-v2"].includes(kinds.value)?kinds.value:Number(kinds.value),kit);
    if(active()){box.value=text;tell('📜 '+Object.keys(state['📜']).length)}}
   else if(act==='file'){const a=document.createElement('a'),url=URL.createObjectURL(new Blob([JSON.stringify(spellFile(spell),null,1)],{type:'application/json'}));
    a.href=url;a.download=config.scope+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);tell('💾 '+a.download)}
   else if(act==='qr'){   // 🔳 this page's address with the spell after its #: a camera app opens the site there, and what follows # is never sent
    const kit=await spellKit(config),held=spellHeld(spell),here=location.href.split(/[?#]/)[0].replace(/index\.html$/,'')+'#spell=',
     draw=async groups=>{const mode=kinds.value==="decimal-v2"?"decimal-v2":10,text=await saveText(spellState(spell,groups),mode,kit);
      const at=mode===10?0:text.lastIndexOf(":")+1;return kit.drawQR([[here+text.slice(0,at),'Byte'],[text.slice(at),'Numeric']]);};
    let fit=held,qr=await draw(held);const over=[];
    if(!qr){fit=[];for(const group of held){const next=await draw([...fit,group]);if(next){fit.push(group);qr=next}else over.push(spellName(group[0]))}}   // one code: what does not fit is said, never dropped in silence
    const left=over.length?'🚫 '+chromeWord(lang,'spell-over')+' '+over.filter(Boolean).join(' · ')+' → 💾':'';tell(left||'🔳 '+Object.keys(spellState(spell,fit)['📜']).length);
    if(fit.length){const view=document.createElement('div');view.innerHTML=qr;view.className='ui-chrome-spell-code';
     view.setAttribute('role','img');view.setAttribute('aria-label',chromeWord(lang,'spell-qr'));
     spellShow(spell,view,[fit.map(([name])=>spellName(name)).filter(Boolean).join(' · '),'⚠️ '+chromeWord(lang,'spell-inside'),left].filter(Boolean).join('\n'))}}
   else if(act==='camera'){
    // A detached camera source: only the decoded code, never the raw image, reaches the dialog.
    const label=document.createElement('p');label.textContent='🔎 '+chromeWord(lang,'spell-camera');label.setAttribute('role','status');
    const box=spellShow(spell,label),cameraActive=()=>box.open&&active()&&epoch===spellEpoch;
    let endScan;const stopped=new Promise(resolve=>{endScan=()=>resolve(false)});
    const camera=cameraSession({root:spell,view:globalThis.uiViews?.current,facing:'environment',width:1920,height:1080,active:cameraActive,
      changed:state=>{if(state==='idle'||state==='unavailable')endScan()}});
    const stop=()=>{camera.stop();endScan()},canvas=document.createElement('canvas'),
      scanLive=()=>cameraActive()&&camera.state==='live'&&camera.source!==null;
    box.addEventListener('close',stop,{once:true});
    try{if(!await Promise.race([camera.start(),stopped])){if(cameraActive()&&camera.state==='unavailable')tell('📷 ⚠️ '+chromeWord(lang,'spell-camera-off'));return}
     const kit=await Promise.race([spellKit(config),stopped]);if(!scanLive())return;
     while(scanLive()){const video=camera.source;if(!video)break;
      if(video.videoWidth){let text;
       // Only the decoded text may survive this synchronous scan, including
       // a failed read, before any validation or the next camera interval.
       try{text=kit.readQR(framePixels(video,video.videoWidth,video.videoHeight,canvas));}
       finally{canvas.width=0;canvas.height=0;}
       // A decoded candidate is valid only while this very camera is still live.
       if(text!==null){if(await Promise.race([spellOffer(spell,text,scanLive),stopped]))break;if(scanLive())box.querySelector('[data-spell-note]').textContent='⚠️ '+chromeWord(lang,'spell-wrong')}}
      await Promise.race([new Promise(resolve=>setTimeout(resolve,80)),stopped])}
    }catch{if(scanLive())tell('📷 ⚠️ '+chromeWord(lang,'spell-camera-off'))}finally{camera.dispose();canvas.width=0;canvas.height=0;box.removeEventListener('close',stop);if(box.open)box.close()}}
   else{const entries=await spellRead(spell,box.value);if(active()&&spellPut(entries,text=>tell('🔮 '+text)))location.reload()}
  }catch{tell('⚠️ '+chromeWord(lang,act==='cast'?'spell-wrong':'spell-off'))}finally{spellBusy=false}});
 // 🖼️ A photo or a screenshot of the code, read here at a few sizes, or 💾's file.
 el.querySelector('[data-spell-file]')?.addEventListener('change',async e=>{const file=e.target.files[0],spell=siteSpell;e.target.value='';if(!file||spellBusy)return;spellBusy=true;spellSay(spell,'');
  try{let text=null;
   if(file.type.startsWith('image/')){const kit=await spellKit(spellConfig(spell)),image=await createImageBitmap(file),most=Math.max(image.width,image.height);
    for(const scale of new Set([1600,960,2400,640].map(side=>Math.min(most<800?2:1,side/most)))){text=kit.readQR(framePixels(image,image.width*scale,image.height*scale));if(text!==null)break}
    image.close();if(text===null){spellSay(spell,'🖼️ ⚠️ '+chromeWord(lang,'spell-none'));return}}
   else text=await file.text();
   if(!await spellOffer(spell,text))spellSay(spell,'⚠️ '+chromeWord(lang,'spell-wrong'))
  }catch{spellSay(spell,'⚠️ '+chromeWord(lang,'spell-off'))}finally{spellBusy=false}});
 siteSpell?.querySelector('[data-spell-dialog]')?.addEventListener('keydown',e=>{if(e.key==='Escape')e.stopPropagation()});   // Escape shuts the code, not ⚙️ behind it
 // 🔳 The address of a QR code (…#spell=digits): it leaves the address bar, ⚙️ opens on it, and it waits for 🔮.
 const spellLand=async()=>{if(!location.hash.startsWith('#spell='))return;const text=location.hash;history.replaceState(history.state,'',location.pathname+location.search);
  const menu=siteSpell.closest('.ui-world-menu');shut(menu);menu.open=true;siteSpell.open=true;if(!await spellOffer(siteSpell,text))spellSay(siteSpell,'⚠️ '+chromeWord(lang,'spell-wrong'));siteSpell.scrollIntoView({block:'nearest'})};
 if(siteSpell){addEventListener('hashchange',spellLand);queueMicrotask(spellLand)}
 // 🧰 What the rows stand in for hides once this runs (data-replaces). A view of a screen (a panel, a framed app) brings its own rows:
 // in ⚙️ and ⋯ while it shows, its keys go to it, and what they replace hides there. The screen says which (ui-chrome-view: {name, root}).
 // A part of PySaiyanWeBoo's found in the view (💻 ⇄ 📱) brings its row on its own (data-chrome-auto), and a framed view takes 🎨 too.
 // 📋 🕘 What was copied (pswb-copied) or typed into the page's fields, newest first, as Python's session_clip_save keeps it;
 // kept in this browser (keeper), so a reload or another page of the site keeps it, and 🧹 lets it go.
 const COPIES='textarea[data-chrome-copy],pre[data-chrome-copy],a[data-chrome-copy],button[data-chrome-copy]',
  clipMenu=el.querySelector('[data-menu="clip"]'),heldList=clipMenu?.querySelector('[data-clip-held]'),clipSaid=t=>{const o=clipMenu?.querySelector('[data-clip-said]');if(o)o.textContent=t};
 const[heldRead,heldWrite]=keeper('pswb-clip');
 let held=(()=>{try{const v=JSON.parse(heldRead());return Array.isArray(v)?v.filter(t=>typeof t==='string'&&t&&t.length<=SESSION_CLIP_MAX_CHARS).slice(0,SESSION_CLIP_MAX_ENTRIES):[]}catch{return[]}})();
 const drawHeld=()=>{heldWrite(held.length?JSON.stringify(held):null);if(!heldList)return;heldList.replaceChildren(...held.map((t,i)=>{const li=document.createElement('li'),a=document.createElement('button'),line=t.replace(/\s+/g,' ').trim();
   a.type='button';a.dataset.clipCopy=String(i);a.title=t.slice(0,512);a.textContent='🕘 '+(line.slice(0,64)||'␣');li.append(a);return li}));
  clipMenu.querySelector('[data-clip-clear]').hidden=!held.length},
  keep=e=>{const text=e.detail?.text;if(typeof text!=='string')return;held=sessionClipSave(held,text)[0];drawHeld()},
  // ✏️ a field's text once it is changed: never a secret (a password, a one-time code, a card: any autocomplete token says so) or
  // data-chrome-private; autocomplete="off" only turns the browser's suggestions off (a search box, a name), so it is kept
  typed=e=>{const f=e.target;if(e[Symbol.for('pswb.historyReplay')]||!f?.matches?.('textarea,input:is([type=text],[type=search],[type=url],[type=number],:not([type]))')||el.contains(f)||f.readOnly||f.closest('[data-chrome-private]'))return;
   if(/(^|\s)(one-time-code|cc-|current-password|new-password)/i.test(f.getAttribute('autocomplete')||''))return;
   const text=f.value.trim();if(text)keep({detail:{text}})},
  listen=doc=>{if(doc?.addEventListener&&once('clip:'+el.id,doc)){doc.addEventListener('pswb-copied',keep);doc.addEventListener('change',typed)}},
  clip=async(at,read)=>{const tell=t=>{const o=at.closest('[data-menu]')?.querySelector('[data-clip-said],[data-share-said]');if(o)o.textContent=t};   // 📋 its own, ⋯ the page's
   tell('');try{await copyText(read());if(at.isConnected)tell('📋 ✅')}catch{if(at.isConnected)tell('📋 ⚠️')}};
 listen(document);drawHeld();
 heldList?.addEventListener('click',e=>{const a=e.target.closest('[data-clip-copy]');if(!a)return;e.preventDefault();e.stopPropagation();const t=held[Number(a.dataset.clipCopy)];if(t!==undefined)clip(heldList,()=>t)});
 clipMenu?.querySelector('[data-clip-clear]').addEventListener('click',e=>{e.stopPropagation();held=[];drawHeld();clipSaid('🧹 ✅')});
 const hide=(root,sel)=>{if(sel)for(const n of root.querySelectorAll(sel)){n.hidden=true;n.style.setProperty('display','none','important')}};   // CSSOM: a frame's CSP allows it
 const hostFormats=(el.dataset.pageFormats??'markdown,html,json').split(',').filter(Boolean);
 let view=null,shownName=null,activeFormats=hostFormats,artifactMode=el.hasAttribute('data-page-formats')||!!el.querySelector('[data-artifact-spell-root]');
 const tint=()=>{const doc=view&&(view.ownerDocument||view),b=doc&&doc!==document&&doc.body,top=document.body;if(!b)return;   // 🎨 into a framed view
  if(font)applyFontTo(doc.documentElement,document.documentElement.dataset.uiFont);
  if(tableSpacing)doc.documentElement.dataset.uiTableSpacing=document.documentElement.dataset.uiTableSpacing;
  if(b.dataset.uiThemePage===undefined)b.dataset.uiThemePage=b.dataset.uiTheme||'';
  if(top.dataset.uiThemeChosen!==undefined){b.dataset.uiThemeChosen=top.dataset.uiThemeChosen;b.dataset.uiTheme=top.dataset.uiThemeChosen}else{delete b.dataset.uiThemeChosen;b.dataset.uiTheme=b.dataset.uiThemePage}},
  // Adopt opt-in PSWB guide openers, not their contents or behavior.
  helpSources='button[data-chrome-help="hint"],button[data-chrome-help="manual"]',
  helpTarget=(root,src)=>{const target=src.ownerDocument.getElementById(src.getAttribute('aria-controls')||'');
   return target&&root.contains(target)&&target.matches(src.dataset.chromeHelp==='hint'?'[data-ui-tour]':'dialog[data-ui-sheet]')?target:null},
  closeHelp=root=>{for(const src of root.querySelectorAll(helpSources)){const target=helpTarget(root,src);if(!target)continue;
   if(target.matches('dialog[open]'))target.close('replaced');
   for(const dialog of target.querySelectorAll('dialog[open]'))dialog.close('replaced')}},
  // ❓ the view's manuals (sheet_html) and 💡 its hints (tour_html) in their own side menus, each shown while the view has one;
  // with one, its emoji opens it at once
  helpMenus={manual:'help',hint:'hint'},
  adoptHelp=()=>{for(const n of el.querySelectorAll('[data-chrome-help-row]'))n.remove();
   const root=view||document;
   for(const src of root.querySelectorAll(helpSources)){
    const menu=el.querySelector('[data-menu="'+helpMenus[src.dataset.chromeHelp]+'"]'),panel=menu?.querySelector('.ui-world-panel');
    if(!panel||el.contains(src)||src.disabled||src.closest('[hidden],[aria-hidden="true"]')||!helpTarget(root,src))continue;
    const rows=document.createElement('ul'),li=document.createElement('li'),a=document.createElement('button');
    rows.className='ui-world-rows';rows.dataset.chromeHelpRow=src.dataset.chromeHelp;
    a.type='button';a.setAttribute('aria-haspopup','dialog');a.textContent=src.textContent.trim();
    a.addEventListener('click',e=>{e.preventDefault();e.stopPropagation();
     if((view||document)!==root||!src.isConnected||src.disabled||src.closest('[hidden],[aria-hidden="true"]')||!helpTarget(root,src))return;
     shut();menu.querySelector('summary')?.focus();src.click()});
    li.append(a);rows.append(li);panel.append(rows);
    src.style.setProperty('display','none','important');src.dataset.chromeAdopted='';
   }
   for(const kind of Object.values(helpMenus)){const menu=el.querySelector('[data-menu="'+kind+'"]');
    if(menu){menu.hidden=!menu.querySelector('[data-chrome-help-row]');if(menu.hidden)menu.open=false}}},
  // 🧭 Another view (a route change, its loading included) closes the side's open menus, 💬 aside, and clears what 💾 📂 said, so no
  // menu stays over the next view with the last one's rows or words (myon-bioinformatics.github.io#808).
  host=(name,root,loading=false)=>{spellEpoch++;el.toggleAttribute('data-ui-view-loading',loading);
  if((name??null)!==shownName){shownName=name??null;shut(el.querySelector('[data-menu=chat]'));for(const o of el.querySelectorAll('[data-save-said],[data-open-said]'))o.textContent=''}if(view&&view!==(root||document))closeHelp(view);listen(root?.ownerDocument||root);
  for(const n of el.querySelectorAll('[data-chrome-hosted]'))n.remove();view=root||document;
  const own=loading?[]:[...el.querySelectorAll('template[data-chrome-view]')].filter(t=>t.dataset.chromeView===name),
   auto=loading?[]:[...el.querySelectorAll('template[data-chrome-auto]')].filter(t=>view.querySelector(t.dataset.chromeAuto));
  activeFormats=loading?[]:own[0]?.dataset.pageFormats!==undefined?own[0].dataset.pageFormats.split(',').filter(Boolean):hostFormats;
  const ownSpell=!!own[0]?.content.querySelector('[data-artifact-spell]');
  for(const n of el.querySelectorAll('[data-artifact-spell-root]')){n.hidden=!!(name&&name!=='home')||ownSpell;if(n.hidden){n.open=false;n.querySelector('[data-spell-text]').value=''}}
  artifactMode=el.hasAttribute('data-page-formats')||own[0]?.dataset.pageFormats!==undefined||ownSpell||!!el.querySelector('[data-artifact-spell-root]');
  for(const t of[...own,...auto]){for(const part of t.content.querySelectorAll('[data-chrome-slot]')){const panel=el.querySelector('[data-menu="'+part.dataset.chromeSlot+'"] .ui-world-panel');
   if(panel)for(const n of part.children){const c=n.cloneNode(true),k=c.querySelector('[data-chrome-action]')?.dataset.chromeAction;   // a key once: a declared row wins
    if(k&&auto.includes(t)&&el.querySelector('[data-chrome-hosted] [data-chrome-action="'+k+'"]'))continue;c.dataset.chromeHosted='';panel.append(c)}}hide(view,t.dataset.replaces)}
  adopt();adoptHelp();tint();activateHistory(view,loading);say(el);showSwitches()},
  // 📂 💾 A page's own way in and out moves into the header: what it marks data-chrome-io="label" is listed in 📂 (a file input) or
  // 💾 (a save link, a download button) while it shows, and the page's own control is put out of sight. The row works that control:
  // the chosen files are given to the input (its change is the page's to hear), the save control is pressed. A row is there only
  // while its control could be used (not hidden, not disabled, a link with an address, not inside a hidden part of the page, where a
  // file input may hide itself); 📂 shows only while it has a row.
  // 📋 Copies go to 📋, above 🕘 (_chrome_clip_html): a text field stays and its row copies what it holds now,
  // a link leaves for 🔗 (open) and 📋 (its address), a button leaves and its row presses it (what it copies is kept below the rows).
  // ⋯ A copy also marked data-chrome-share (a map's point and its Maps addresses) is listed in ⋯ instead, above the page's address, quote and X.
  // Keep a native proxy row while its source and its presentation stay the same: opening a details menu
  // dispatches toggle asynchronously, and deleting a focused button or an open file picker there loses the operation.
  ioRows=new Map(),
  adopt=()=>{const next=new Map();
   const root=view&&view!==document?(view.body||view):document;
   const copyable=src=>!src.disabled&&!src.closest('[hidden],[aria-hidden="true"]')&&src.dataset.chromeCopy.trim();
   for(const n of root.querySelectorAll('[data-chrome-twin]'))if(!el.contains(n)&&el.querySelector('[data-clip-held]')){n.style.display='none';n.dataset.chromeAdopted=''}
   for(const src of root.querySelectorAll('[data-chrome-io],button[data-chrome-share]:not([data-chrome-copy]),'+COPIES)){if(el.contains(src))continue;
    const copy=src.matches(COPIES),text=copy&&src.matches('textarea,pre'),file=!copy&&src.matches('input[type=file]'),shared=src.hasAttribute('data-chrome-share'),
     panel=el.querySelector('[data-menu="'+(file?'open':shared?'more':copy?'clip':'save')+'"] .ui-world-panel');if(!panel)continue;
    if(text){if(!copyable(src))continue}   // an explicitly declared text source stays visible; only its action belongs in the side
    else{
     for(const own of[src.closest('label')||src,...(src.id?root.querySelectorAll('label[for="'+CSS.escape(src.id)+'"]'):[])]){own.style.display='none';own.dataset.chromeAdopted=''}   // out of sight, and out of what 💾 says is shown
     if(!file&&(src.hidden||src.disabled||src.matches('a:not([href])')||copy&&!copyable(src)))continue;
     if(src.parentElement?.closest('[hidden],[aria-hidden="true"]'))continue;}   // a file input may hide itself, but not the part of the page it is in (another choice, a section not yet shown)
    if(file&&src.disabled)continue;
    const below=(copy||shared)?panel.querySelector(shared?':scope>[data-share-rows]':':scope>[data-clip-held]'):null,
     key=JSON.stringify([copy,text,file,shared,src.tagName,src.dataset.chromeIo,src.dataset.chromeCopy,src.dataset.chromeShare,
      file?src.accept:null,file?src.multiple:null,file?src.getAttribute('capture'):null,copy&&src.matches('a')?src.href:null]),
     old=ioRows.get(src);
    if(old&&old.panel===panel&&old.key===key&&old.rows.parentElement===panel){next.set(src,{...old,below});continue}
    const rows=document.createElement('ul'),li=document.createElement('li');rows.className='ui-world-rows';rows.dataset.chromeIoRow='';rows.append(li);
    if(file){const label=document.createElement('label'),input=document.createElement('input');label.className='ui-chrome-load';label.textContent=src.dataset.chromeIo;
     input.type='file';input.accept=src.accept;input.multiple=src.multiple;if(src.hasAttribute('capture'))input.setAttribute('capture',src.getAttribute('capture'));label.append(input);li.append(label);
     input.addEventListener('change',()=>{if(!input.files.length)return;const win=src.ownerDocument.defaultView,given=new win.DataTransfer();
      for(const f of input.files)given.items.add(f);input.value='';src.files=given.files;
      for(const type of['input','change'])src.dispatchEvent(new win.Event(type,{bubbles:true}));shut()})}
    else{const a=document.createElement('button'),link=copy&&src.matches('a');a.type='button';a.textContent=copy?(link?'🔗 ':'📋 ')+src.dataset.chromeCopy:shared?'📲 '+src.dataset.chromeShare:src.dataset.chromeIo;li.append(a);
     if(text){a.dataset.chromeCopyRow='';a.addEventListener('click',e=>{e.preventDefault();e.stopPropagation();
      clip(a,()=>{if(!src.isConnected||!copyable(src))throw new Error('copy source unavailable');return src.matches('textarea')?src.value:src.textContent})})}
     else if(link){const b=document.createElement('button');b.type='button';b.className='ui-chrome-clip-copy';b.textContent='📋';b.dataset.chromeCopyRow='';
      b.setAttribute('aria-label','📋 '+src.dataset.chromeCopy);b.title=src.href;li.append(b);
      b.addEventListener('click',e=>{e.preventDefault();e.stopPropagation();clip(b,()=>{if(!src.isConnected||!src.href)throw new Error('link gone');return src.href})});
      a.addEventListener('click',e=>{e.preventDefault();src.click();shut()})}
     else if(copy){a.dataset.chromeCopyRow='';a.addEventListener('click',e=>{e.preventDefault();e.stopPropagation();const o=panel.querySelector('[data-clip-said],[data-share-said]');if(o)o.textContent='';src.click()})}   // the page copies; 🕘 keeps what it copied
     else{if(shared)a.dataset.chromeShareAction='';a.addEventListener('click',e=>{e.preventDefault();src.click();shut()})}}
    next.set(src,{key,panel,rows,below})}
   for(const [src,old] of ioRows)if(next.get(src)?.rows!==old.rows)old.rows.remove();
   // Place rows in the current source order, without detaching those already in place.
   const tails=new Map();
   for(const row of [...next.values()].reverse()){const {panel,rows,below}=row,tail=tails.has(panel)?tails.get(panel):below;
    if(rows.parentElement!==panel||rows.nextElementSibling!==tail)panel.insertBefore(rows,tail);tails.set(panel,rows)}
   ioRows.clear();for(const [src,row] of next)ioRows.set(src,row);
   const saving=el.querySelector('[data-menu="save"]'),opening=el.querySelector('[data-menu="open"]');
   const ownJson=!!saving?.querySelector('[data-chrome-action="json"]');
   for(const a of saving?.querySelectorAll('[data-save]')||[])a.parentElement.hidden=!activeFormats.includes(a.dataset.save)||!!saving.querySelector('[data-chrome-action="'+a.dataset.save+'"]');
   const restore=opening?.querySelector('[data-save-load]');if(restore){restore.disabled=artifactMode||!activeFormats.includes('json')||ownJson;restore.closest('li').hidden=restore.disabled}
   // The native picker is visually clipped, not hidden; its label is the pointer target and focus ring.
   const hasRows=menu=>[...menu.querySelectorAll('.ui-world-rows a,.ui-world-rows li>button:not([class]),.ui-world-rows input[type=file],.ui-world-lang select,[data-artifact-spell]')].some(n=>
    !n.disabled&&!n.hidden&&!n.closest('li[hidden]')&&(!n.matches('input[type=file]')||!!n.closest('label.ui-chrome-load:not([hidden])')));
   if(opening){opening.hidden=!hasRows(opening);if(opening.hidden)opening.open=false}
   const potential=sel=>[...root.querySelectorAll(sel)].some(n=>!el.contains(n)&&!n.matches('input[type=file]'));
   if(saving){saving.hidden=!hasRows(saving)&&!potential('[data-chrome-io]');if(saving.hidden)saving.open=false}
   },   // 📂 💾 show while they have rows; 📋 and ⋯ are on every page
  send=(n,detail)=>{const to=n.closest('[data-chrome-hosted]')&&view&&view!==document?view:el,win=(to.ownerDocument||to).defaultView||window;
   to.dispatchEvent(new win.CustomEvent('ui-chrome-action',{bubbles:true,detail}))};
 // 🔘 The switches (a settings row with "on", listed under 🔘, which shows while it has one): what the visitor set is kept with 🌐 and ⭐, said on <html> as data-ui-off / data-ui-on
 // (the keys, so CSS alone can follow) and told to the page (ui-chrome-action: key, value "on" | "off").
 const switches=Object.fromEntries(Object.entries(kept.switches&&typeof kept.switches==='object'?kept.switches:{}).filter(([k,v])=>/^[a-z0-9][a-z0-9-]*$/.test(k)&&(v==='on'||v==='off'))),
  showSwitches=()=>{const framed=typeof view==='object'&&view&&(view.ownerDocument||view),roots=[document,...(framed&&framed!==document?[framed]:[])].map(d=>d.documentElement).filter(root=>root?.dataset);   // a framed view hears it too, as it follows 🎨
   for(const[v,name]of[['on','uiOn'],['off','uiOff']]){const keys=Object.keys(switches).filter(k=>switches[k]===v);for(const root of roots){if(keys.length)root.dataset[name]=keys.join(' ');else delete root.dataset[name]}}
   for(const c of el.querySelectorAll('[data-chrome-switch]'))c.checked=(switches[c.dataset.chromeSwitch]??c.dataset.default)==='on';
   const menu=el.querySelector('[data-menu="switches"]');if(menu){menu.hidden=!menu.querySelector('[data-chrome-switch]');if(menu.hidden)menu.open=false}};
 showSwitches();
 // A page whose switch is not the press alone (a consent, a first load that must finish) says what is in effect: ui-chrome-switch {key, value}. It is kept and shown, not sent back.
 document.addEventListener('ui-chrome-switch',e=>{const k=e.detail?.key,v=e.detail?.value;if(typeof k!=='string'||!/^[a-z0-9][a-z0-9-]*$/.test(k)||(v!=='on'&&v!=='off'))return;if(switches[k]!==v){switches[k]=v;save({switches})}showSwitches()});
 // A declared action row shown as-is in ⋮ (a studio's own item, history included) keeps its live disabled state: the page says ui-chrome-row-state {key, disabled} on document, as ui-chrome-switch says a switch. Shown, not sent back.
 document.addEventListener('ui-chrome-row-state',e=>{const k=e.detail?.key,d=e.detail?.disabled;if(typeof k!=='string'||!/^[a-z0-9][a-z0-9-]*$/.test(k)||typeof d!=='boolean')return;for(const b of el.querySelectorAll('[data-chrome-action="'+k+'"]'))b.disabled=d});
 el.addEventListener('change',e=>{const c=e.target.closest('[data-chrome-switch]');if(!c)return;const value=c.checked?'on':'off';switches[c.dataset.chromeSwitch]=value;save({switches});showSwitches();send(c,{key:c.dataset.chromeSwitch,value})});
 document.addEventListener('ui-chrome-view',e=>host(e.detail?.name,e.detail?.root));
 document.addEventListener('ui-view-loading',e=>host(e.detail?.name,e.detail?.root,true));
 for(const m of el.querySelectorAll('[data-menu="open"],[data-menu="save"],[data-menu="clip"],[data-menu="more"]'))m.addEventListener('toggle',()=>{if(m.open)adopt()});
 for(const m of el.querySelectorAll('[data-menu="help"],[data-menu="hint"]'))m.querySelector('summary').addEventListener('click',e=>{
  const one=m.querySelectorAll('[data-chrome-help-row] button');if(one.length===1&&!m.open){e.preventDefault();one[0].click()}});   // ❓ 💡 one: open it   // as the page is now: a save that has just become possible
 el.querySelector('[data-ui-theme-switch]')?.addEventListener('change',tint);
 font?.addEventListener('change',()=>{const picked=applyFont(font.value);writeFont(picked||null);tint()});
 tableSpacing?.addEventListener('change',()=>{const picked=applyTableSpacing(tableSpacing.value);writeTableSpacing(picked);tint()});
 if(tableSpacing)window.addEventListener('storage',e=>{if(e.key===null||e.key==='pswb-table-spacing'){applyTableSpacing(readTableSpacing());tint()}});
 if(font)window.addEventListener('storage',e=>{if(e.key===null||e.key==='pswb-ui-font'){applyFont(readFont());tint()}});
 if(font){const paintFont=()=>{applyFont(font.value);tint()};
  fontMedia.addEventListener('change',paintFont);
  window.addEventListener('beforeprint',()=>{fontPrint.active=true;paintFont()});
  window.addEventListener('afterprint',()=>{fontPrint.active=false;paintFont()})}
 // 💾 This page as a file, made here and sent nowhere: 📝 what the view shows as Markdown (pageMarkdown), 🌐 the page itself as HTML,
 // 🧾 both the Markdown and what the site keeps in this browser (the spell's registered keys, of the groups ticked in ⚙️'s 📜) as JSON,
 // which 📂 (the menu beside it: what the page takes in) takes back. A row the page declared with the same key stands in for the chrome's.
 // A row of the page's own (🎼 MIDI, 📄 Word) hears what is shown with its key: title, markdown and blocks (markdownBlocks), so
 // whoever owns that format only has to write it; the chrome makes no such file itself.
 // 📜 ui-toon: TOON is written and read by a host that claims this event (preventDefault) and answers resolve/reject (the
 // portfolio's Pyodide room runs Ironmate's dump_toon / parse_toon). With a host, 🧾 JSON becomes 📜 TOON; without one it stays JSON.
 const toonAsk=(op,input)=>new Promise((resolve,reject)=>{if(document.dispatchEvent(new CustomEvent('ui-toon',{cancelable:true,detail:{op,input,resolve,reject}})))reject(Error('no TOON host'))}),
  toonRows=()=>{if(document.dispatchEvent(new CustomEvent('ui-toon',{cancelable:true,detail:{op:'probe',resolve(){},reject(){}}})))return;
   for(const row of el.querySelectorAll('[data-save="json"],.ui-chrome-load:has([data-save-load])'))for(const n of row.childNodes)if(n.nodeType===3&&n.data.includes('🧾 JSON'))n.data=n.data.replace('🧾 JSON','📜 TOON')};
 for(const menu of el.querySelectorAll('[data-menu="save"],[data-menu="open"]'))menu.addEventListener('toggle',toonRows);
 let shownNow=null;
 const saving=el.querySelector('[data-menu="save"]');
 if(saving){const said=saving.querySelector('[data-save-said]'),
   tell=t=>{said.textContent=t},name=()=>(document.title||'page').replace(/[\\/:*?"<>|\u0000-\u001f\s]+/g,' ').trim().slice(0,80)||'page',
   shown=()=>view&&view!==document?(view.body||view):(document.querySelector('main')||document.body),
   out=(ext,text,type)=>{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([text],{type}));a.download=name()+'.'+ext;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);tell('💾 '+a.download)},
   page=(includeState=true)=>({schema:'pswb-page-save/1',title:document.title,url:location.href,lang:document.documentElement.lang||lang,saved:new Date().toISOString(),markdown:pageMarkdown(shown()),
    state:includeState&&siteSpell?spellState(siteSpell):null}),   // the groups ⚙️'s 📜 has ticked
   told=made=>'> '+made.url+' · '+made.saved+'\n\n'+made.markdown;
  shownNow=async()=>{const made=page(!artifactMode),markdown=told(made);return{title:made.title,saved:made.saved,markdown,blocks:markdownBlocks(markdown)}};
  saving.addEventListener('click',async e=>{const a=e.target.closest('[data-save]');if(!a)return;e.preventDefault();if(a.parentElement.hidden)return;tell('');
   try{const kind=a.dataset.save;
    if(kind==='html'){saving.open=false;   // as it reads now, with the address its links start from; written as text, so nothing is loaded again
     const base='<base href="'+location.href.replace(/&/g,'&amp;').replace(/"/g,'&quot;')+'">';
     out('html','<!doctype html>\n'+document.documentElement.outerHTML.replace(/<head(\s[^>]*)?>/i,m=>m+base),'text/html');return}
    const made=page(!artifactMode);
    if(kind==='json'){try{out('toon',await toonAsk('dump',made),'text/plain;charset=utf-8')}catch{out('json',JSON.stringify(made,null,1),'application/json')}return}   // 📜 a TOON host writes the original; else JSON
    out('md','# '+made.title+'\n\n'+told(made)+'\n','text/markdown')
   }catch{tell('💾 ⚠️')}});
  const heard=t=>{const o=el.querySelector('[data-open-said]');if(o)o.textContent=t};   // 📂 says its own in its own menu
  el.querySelector('[data-save-load]')?.addEventListener('change',async e=>{const file=e.target.files[0];e.target.value='';if(!file||e.target.disabled)return;const epoch=spellEpoch;heard('');
   try{const text=await file.text(),got=/^[{[]/.test(text.trimStart())?text:JSON.stringify(await toonAsk('parse',text));
    if(artifactMode||epoch!==spellEpoch||!siteSpell||!got.trimStart().startsWith('{'))throw new Error('not a save of this site');
    if(spellPut(await spellRead(siteSpell,got),t=>heard('📂 '+t)))location.reload()   // 📂 all of it or none of it
    }catch{heard('📂 ⚠️ '+chromeWord(lang,'spell-wrong'))}})}
 const sharing=el.querySelector('[data-menu="more"]');   // ⋯ shares on every page: 📲 the device's sheet, the address, a quote, X
 const commonPanel=sharing?.querySelector("[data-chrome-operation-panel]"), floatCommon=bindOperationBar(commonPanel);
 if(sharing){sharing.hidden=false;
  sharing.addEventListener("toggle",()=>{if(!sharing.open)floatCommon(false)});
  const said=sharing.querySelector('[data-share-said]'),xLink=sharing.querySelector('[data-share-x]');
  // Generic page sharing never carries query or custom fragment state (e.g. a map pin).
  const sharedPage=()=>{
   const url=new URL(location.href),hash=url.hash.slice(1);
   url.search='';
   if(!/^[a-z][a-z0-9_-]*$/i.test(hash)||!document.getElementById(hash))url.hash='';
   return {title:(document.title||'').trim(),url:url.href}
  };
  const syncX=()=>{if(xLink){const {title,url}=sharedPage();xLink.href='https://x.com/intent/tweet?'+new URLSearchParams({text:title,url})}};
  sharing.addEventListener('toggle',()=>{if(sharing.open)syncX();else if(said)said.textContent=''});
  document.addEventListener('ui-chrome-view',syncX);
  window.addEventListener('hashchange',syncX);
  for(const event of ['focus','pointerdown','click','auxclick','contextmenu'])xLink?.addEventListener(event,syncX);
  const copyShared=text=>async()=>{if(said)said.textContent='';
   try{await copyText(text(sharedPage()));if(said)said.textContent='📤 ✅'}catch{if(said)said.textContent='📤 ⚠️'}};
  sharing.querySelector('[data-share-quote]')?.addEventListener('click',copyShared(({title,url})=>title+'\n'+url));
  sharing.querySelector('[data-share-link]')?.addEventListener('click',copyShared(({url})=>url));
  const native=sharing.querySelector('[data-share-native]'),full=sharing.querySelector('[data-fullscreen]');
  // 📲 the device's own share sheet and 🖥️ full screen, where this browser has them (navigator.share, the Fullscreen API)
  if(native&&typeof navigator.share==='function'){native.hidden=false;native.addEventListener('click',()=>{shut();navigator.share(sharedPage()).catch(()=>{})})}
  if(full&&document.fullscreenEnabled){full.hidden=false;
   const pressed=()=>full.setAttribute('aria-pressed',String(!!document.fullscreenElement));pressed();document.addEventListener('fullscreenchange',pressed);
   full.addEventListener('click',()=>{shut();(document.fullscreenElement?document.exitFullscreen():document.documentElement.requestFullscreen()).catch(()=>{})})}
  sharing.querySelector('[data-print]')?.addEventListener('click',()=>{shut();print()});
  syncX()}
 hide(document,el.dataset.replaces);host(null,document);   // the page itself is the view until a screen names one
 // ↔️ Only offer a shortcut to a rendered, overflowing scroll_html region of the current view.
 // The actual horizontal movement, arrows and keyboard controls remain owned by scroll.js.
 const more=el.querySelector('[data-menu="more"]'),jump=more?.querySelector('[data-scroll-region]');
 more?.addEventListener('toggle',()=>{if(more.open){adoptHelp();say(el)}});
 if(jump){
  const nearest=()=>{
   let best=null,distance=Infinity;
   for(const n of (view||document).querySelectorAll('[data-ui-scroll="row"],[data-ui-scroll="table"]')){
    if(el.contains(n)||n.closest('[hidden]')||!n.clientWidth||n.scrollWidth-n.clientWidth<=1||!n.getClientRects().length)continue;
    const win=n.ownerDocument.defaultView;
    if(win.getComputedStyle(n).visibility!=='visible')continue;
    const rect=n.getBoundingClientRect(),gap=Math.max(0,-rect.bottom,rect.top-win.innerHeight);
    if(gap<distance){best=n;distance=gap}
   }
   return best;
  };
  more.addEventListener('toggle',()=>{if(more.open)jump.hidden=!nearest()});
  jump.addEventListener('click',()=>{
   const target=nearest();
   if(!target){jump.hidden=true;return}
   shut();
   if(!target.hasAttribute('tabindex'))target.tabIndex=0;
   target.scrollIntoView({block:'nearest',inline:'nearest'});
   target.focus({preventScroll:true});
  });
 }
 sel?.addEventListener('change',()=>{setLang(sel.value);save({lang})});
 el.addEventListener('change',e=>{const c=e.target.closest('[data-chrome-choice]');if(c)send(c,{key:c.dataset.chromeChoice,value:c.value})});   // a choice of the page's own (a notation, a layout)
 let here,title,pend='';const key=a=>a.origin===location.origin?page(a.pathname)+a.hash:a.href,
  row=(href,text,mark='')=>{const li=document.createElement('li'),a=document.createElement('a'),arrow=document.createElement('span'),b=document.createElement('button');a.href=href;arrow.className='ui-world-arrow';arrow.setAttribute('aria-hidden','true');arrow.textContent=mark;a.append(arrow,text);b.type='button';b.className='ui-world-star';b.dataset.t='star';b.dataset.labelTarget=text;li.append(a,b);return li},
  spots=el.querySelector('.ui-world-spots'),favs=el.querySelector('.ui-world-favs');
 // 🗒️ is what shows: the page, or the view a screen says is open (ui-chrome-view) — its #name under the tab's title, then its contents,
 // the h2 to h4 of its own root, each level set in (a framed view keeps its sections to itself). A heading with no id gets
 // <view>-part-N (the page's: <chrome>-part-N). 🖼️ A frame it shows and may read (a preview; not a framed view's own app) adds its
 // h2 to h4 that have an id, in its place: such a row scrolls to its heading and has no ☆ (what a preview shows comes and goes).
 // 🗒️ reads again each time it opens.
 // A heading in a closed <details> (a nav's sections) opens it first.
 let shown=[];
 const reveal=h=>{for(let d=h?.closest('details:not([open])');d;d=d.parentElement.closest('details:not([open])'))d.open=true;return h};
 const place=(name,root)=>{shown=[name,root];for(const li of spots.querySelectorAll('[data-here]'))li.remove();
  const scope=!name||!root||root===document?document:root.ownerDocument===document?root:null,whole=scope===document;
  here=page(location.pathname)+(name?'#'+name:'');title=(document.title.trim()||here).slice(0,40);
  const heads=scope?[...scope.querySelectorAll(whole?'main :is(h2,h3,h4)':'h2,h3,h4')].filter(h=>!el.contains(h)&&h.textContent.trim()&&(h.tagName==='H2'||h.id&&h.dataset.part===undefined)&&(whole||h.getClientRects().length||h.closest('.ui-nav-section'))):[];   // a view's: those it shows; h3, h4 by the id the page gave them
  heads.forEach((h,i)=>{if(!h.id||h.dataset.part!==undefined){h.id=(name||el.id)+'-part-'+(i+1);h.dataset.part=''}});   // an id given here follows the view once it is named
  const framed=scope?[...scope.querySelectorAll(whole?'main iframe:not(.ui-view-frame)':'iframe:not(.ui-view-frame)')].flatMap(f=>{let d=null;try{d=f.contentDocument}catch{}
    return d&&f.getClientRects().length?[...d.querySelectorAll('h2[id],h3[id],h4[id]')].filter(h=>h.textContent.trim()&&(h.getClientRects().length||h.closest('.ui-nav-section'))).map(h=>[f,h]):[]}):[],
   all=heads.map(h=>[h,h]).concat(framed);
  if(framed.length)all.sort(([a],[b])=>a===b?0:a.compareDocumentPosition(b)&4?-1:1);   // stable: a frame's headings stay in their order
  const rows=[row(name?'#'+name:'#',title,'📍'),...all.map(([at,h])=>{const li=row(at===h?'#'+h.id:name?'#'+name:'#',h.textContent.trim().slice(0,40)),a=li.querySelector('a');
    li.dataset.level=h.tagName[1];a.setAttribute('translate','no');   // a section reads as its heading does, not as a catalogue word it happens to spell
    if(at===h){a.dataset.head=h.id;a.addEventListener('click',()=>reveal(document.getElementById(h.id)))}
    else{a.dataset.frameHead=h.id;li.querySelector('.ui-world-star').remove();
     a.addEventListener('click',e=>{e.preventDefault();reveal(at.contentDocument?.getElementById(h.id))?.scrollIntoView({block:'start',behavior:'instant'})})}
    return li})];
  for(const li of rows)li.dataset.here='';spots.prepend(...rows);rows[0].querySelector('a').setAttribute('aria-current','page')},
 // 🔖 #<view>-part-N from elsewhere (⭐, a link): the screen knows #<view>, so that opens first; the section is there once its view shows.
  part=name=>{if(pend&&name&&pend.startsWith(name+'-part-')){const at=document.getElementById(pend);if(at){history.replaceState(null,'','#'+pend);reveal(at).scrollIntoView()}pend='';return}
   let want='';try{want=decodeURIComponent(location.hash.slice(1))}catch{}
   const m=/^(.+)-part-\d+$/.exec(want),at=m&&document.getElementById(want);
   if(at)reveal(at).scrollIntoView();else if(m&&m[1]!==name&&m[1]!==el.id&&document.getElementById(m[1])){pend=want;location.replace('#'+m[1])}};
 place();
 const spotsMenu=spots.closest('details');spotsMenu?.querySelector('summary')?.addEventListener('click',()=>{if(!spotsMenu.open){place(...shown);show()}});   // read before it shows
 let fav=(Array.isArray(kept.fav)?kept.fav:[]).filter(f=>f&&typeof f.label==='string'&&typeof f.href==='string'&&/^(\/(?!\/)|https:\/\/)/.test(f.href));
 const removed=new Set(Array.isArray(kept.favRemoved)?kept.favRemoved:[]);
 // Let callers detect the explicit favorite removal event.
 el.dataset.favRemove='';
 const notifyRemoval=href=>document.dispatchEvent(new CustomEvent('ui-chrome-fav-remove',{detail:{id:el.id,href}}));
 const words=a=>a.lastChild.textContent,show=()=>{for(const a of spots.querySelectorAll('a')){const on=fav.some(f=>f.href===key(a)),b=a.parentElement.querySelector('.ui-world-star');if(b){b.setAttribute('aria-pressed',String(on));b.textContent=on?'★':'☆'}}
  const pin=el.querySelector('[data-pin-page]'),at=spots.querySelector('li[data-here] a');   // 📌 in ⋯ is the ☆ of the page that shows
  if(pin)pin.setAttribute('aria-pressed',String(!!at&&fav.some(f=>f.href===key(at))));
  favs.replaceChildren(...fav.slice(-32).map(f=>{const li=row(f.href,f.label.slice(0,80),f.href===here?'📍':''),b=li.querySelector('button');b.setAttribute('aria-pressed','true');b.textContent='★';return li}));say(el)};
 el.addEventListener('click',e=>{const b=e.target.closest('.ui-world-star'),s=e.target.closest('[data-scroll]');
  if(e.target.closest('[data-pin-page]'))spots.querySelector('li[data-here] .ui-world-star')?.click();
  if(b){const a=b.parentElement.querySelector('a'),k=key(a),item=fav.find(f=>f.href===k);
   if(item){
    fav=fav.filter(f=>f.href!==k);
    if(item.managed){removed.add(k);save({fav,favRemoved:[...removed]})}else save({fav});
    show();notifyRemoval(k);
   }else{fav=[...fav,{href:k,label:k===here?title:title+' › '+words(a)}];save({fav});show()}
  }
  if(s){shut();scrollTo({top:s.dataset.scroll==='top'?0:document.documentElement.scrollHeight,behavior:'smooth'})}
  const act=e.target.closest('[data-chrome-action]');
  if(act){e.preventDefault();
   if(act.hasAttribute('data-chrome-native'))send(act,{key:act.dataset.chromeAction,title:document.title,saved:new Date().toISOString()})
   else if(shownNow&&act.closest('[data-menu="save"]')){const key=act.dataset.chromeAction,requested=view;shownNow().then(shown=>{if(view===requested&&act.isConnected)send(act,{key,...shown})},()=>{if(view===requested&&act.isConnected)send(act,{key})})}
   else send(act,{key:act.dataset.chromeAction})}
  if(e.target.closest('.ui-world-rows a')||act||e.target.closest('[data-save]'))shut()});
 // ⭐ a page stars its own places too (a world's spots, a map's pins): ui-chrome-fav {href, label, on} adds (on true) or drops one,
 // kept as a section's is (a path on this site or https://; anything else is ignored), and ⭐ lists it.
 document.addEventListener('ui-chrome-fav',e=>{const d=e.detail||{},a=document.createElement('a');if(typeof d.href!=='string'||typeof d.label!=='string')return;
  const href=d.href.trim(),external=/^https:\/\//i.test(href);if(!external&&!/^(#|\/(?!\/))/.test(href))return;
  a.href=href;if(!external&&a.origin!==location.origin)return;
  const k=key(a);if(!/^(\/(?!\/)|https:\/\/)/.test(k))return;
  const item=fav.find(f=>f.href===k),managed=d.managed===true,label=d.label.slice(0,80);
  if(d.on){
   // A removal on another page is delivered when the owner next publishes this favorite.
   if(managed&&removed.has(k)){notifyRemoval(k);return}
   if(item){
    if((item.managed&&!managed)||((item.managed===true)===managed&&item.label===label))return;
    if(managed)item.managed=true;
    item.label=label;
   }else fav=[...fav,{href:k,label,...(managed?{managed:true}:{})}];
  }else{
   const acknowledged=managed&&removed.delete(k);
   if(!item&&!acknowledged)return;
   if(item)fav=fav.filter(f=>f.href!==k);
   if(acknowledged){save({fav,favRemoved:[...removed]});show();return}
  }
  save({fav});show()});
 activateHistory(view||document,el.hasAttribute('data-ui-view-loading'));
 show();setLang(CHROME_LANGS.includes(kept.lang)?kept.lang:CHROME_LANGS.includes(lang)?lang:'ja');part();
 // A lazy or framed view may arrive after setLang translated the document. Apply that same
 // validated language to the mounted root only, before reading its headings into the chrome.
 document.addEventListener('ui-chrome-view',e=>{const root=e.detail?.root;if(root!==document&&root?.querySelectorAll)say(root);place(e.detail?.name,root);show();part(e.detail?.name)});
 document.addEventListener('ui-view-loading',e=>{const wait=e.detail?.root?.querySelector?.(':scope>[data-ui-view-wait]');if(wait)say(wait);place(e.detail?.name,e.detail?.root);show()});
 document.addEventListener('ui-view-notice',e=>{const root=e.detail?.root;if(root?.matches?.('[data-ui-view-not-found]'))say(root)});
 document.dispatchEvent(new CustomEvent('ui-chrome-ready',{detail:{id:el.id}}));   // a screen that showed its view before this ran says it again
 const pause=el.querySelector('.ui-world-pause');pause?.addEventListener('click',()=>{const on=el.toggleAttribute('data-motion-paused');pause.setAttribute('aria-pressed',String(on));pause.textContent=on?pause.dataset.resume:pause.dataset.pause});
 // 💬 a chat among the emoji: ✖️ or Escape shuts it (on a phone a tap beside it too; from 960px it stays open while you work beside it,
 // and its own emoji or another menu shuts it). It says when it opens or shuts (ui-chrome-chat {open, box}), so the page that answers
 // can start what it needs then.
 const talk=el.querySelector('[data-menu=chat]');
 // It has an address, its box's id (#tools-chat): a link to it on this page opens it where you are, and a page opened at it starts with it open.
 if(talk){const box=talk.querySelector('[data-ui-chat]'),at=()=>{if(location.hash==='#'+box.id)talk.open=true};
  // Its emoji wears the first sign of the chat's status line (💤 ⏳ ✅ ⚠️): what the chat is doing shows while it is shut, too.
  const line=box.querySelector('[data-chat-status]'),sign=()=>{const text=line.textContent.trim(),
    first=text&&(Intl.Segmenter?[...new Intl.Segmenter().segment(text)][0].segment:[...text][0]);
   talk.firstElementChild.dataset.mark=/\p{Extended_Pictographic}/u.test(first)?first:''};
  new MutationObserver(sign).observe(line,{childList:true,characterData:true,subtree:true});sign();
  // It sits in the shared sheet (sheet_html's dialog; sheet.js keeps Tab in it and hears its backdrop): a modal sheet at the window's foot on a phone,
  // and wider than 960px a column shown beside the page (show(): the page stays yours). The <details> is what is open or shut: the sheet follows it, and tells it.
  const sheet=talk.querySelector('dialog'),wide=matchMedia('not all and (max-width:960px)'),lay=()=>{if(sheet.open)sheet.close();if(!talk.open)return;
   wide.matches?sheet.show():sheet.showModal();if(matchMedia('(pointer:fine)').matches)talk.querySelector('[data-chat-input]').focus()};
  sheet.addEventListener('close',()=>{if(!sheet.open)talk.open=false});wide.addEventListener('change',lay);
  talk.addEventListener('toggle',()=>{if(talk.open!==sheet.open)lay();document.dispatchEvent(new CustomEvent('ui-chrome-chat',{detail:{open:talk.open,box}}))});
  talk.querySelector('[data-chat-shut]').addEventListener('click',()=>{talk.open=false});
  document.addEventListener('click',e=>{const a=e.target.closest?.('a[href]');
   if(a&&a.hash==='#'+box.id&&a.origin===location.origin&&page(a.pathname)===page(location.pathname)){e.preventDefault();talk.open=true}});
  addEventListener('hashchange',at);at()}
 el.addEventListener('keydown',e=>{if(e.key==='Escape'&&!e.isComposing)shut()});
 document.addEventListener('pointerdown',e=>{if(!el.contains(e.target))shut(commonPanel?.matches(':popover-open')?sharing:talk)});
 const board=el.querySelector('.ui-board');if(board)bindBoard(board);return el})}
