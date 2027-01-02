/* PSWB views: one page of many #views (views_html). 🏠 #home lists them; #name shows one, #section opens the view that holds it.
A view is an inert <template> until first opened, then its scripts run in the page's order; 🪶 a <template data-src> is empty until then:
its markup is fetched from that address first (the previous view rests, a loading status names the requested view, the root element's data-ui-view-loading names the one on its way,
⏸ stands in if it cannot be had, and opening the view again retries the same address). A view not shown is hidden and inert, its
styles off, its dialogs and popovers closed and its audio and video paused; a framed view goes back to its <template> (its frame unloads, and loads again when shown);
♻️ a joined view leaves the document once its scripts have run (its styles, scripts, canvases, images and ids with it; its data-ui-view-ran marks
that they have) and comes back as it was left, its scripts not run again, so switching back and forth adds no <style>, <script> or listener (#689);
a joined view holding a nested frame stays (out of the document the frame would reload), unless the frame says it builds again when it
loads (<iframe data-ui-reloads>, its page fills it on load): then the view leaves too and the frame reloads when the view comes back (#763);
a plain section (🏠 too) leaves at once, so the page holds one <main> (#743). The page's title is the view's, 🚪 (a door's
select) points at it, 📟 the board says what it is, and the chrome hears which view shows (ui-chrome-view). A framed view's frame tells
the host when it loads (ui-view-frame {name, frame}); globalThis.uiViews {mount, show, current} lets the host move between views.
🗂️ Plain sections switch the same way: each <section id=name data-ui-view>, the first (or #home) by default, view_tabs' [data-ui-nav]
links marked aria-current. Unknown nonempty fragments show a notice and link back without losing the current view; native host anchors keep their behavior. Loading the module binds the page (once). */
export function bindViews(){
 const views=[...document.querySelectorAll('[data-ui-view]')],names=views.map(v=>v.id),home=document.getElementById('home')||views[0];let current='',lead=JSON.parse(home?.dataset.about||'[]').length,own=null;
 if(!views.length||globalThis.uiViews)return globalThis.uiViews;
 const framed='iframe.ui-view-frame';   // 🖼 a framed app is the view's own frame: a frame a joined view holds (a preview) is that view's
 const mark=()=>{const door=document.querySelector('[data-door-select]');if(!door?.options.length)return;   // 🚪 where you are: the place inside the view (#tokyo) if it has a row, else the view, else the page the door marks as this one, else its first (🏠: no row of its own)
  const at=name=>name&&[...door.options].find(o=>o.value.endsWith('#'+name));let here='';try{here=decodeURIComponent(location.hash.slice(1))}catch(e){}door.value=(at(here)||at(asked?.view.id)||at(current)||at(document.querySelector('[data-ui-view-group]:not([hidden])')?.dataset.uiViewGroup)||door.querySelector('option:disabled')||door.options[0]).value};
 const inside=(view,target,fragment)=>{const frame=view.querySelector(framed);if(!frame){const at=document.getElementById(target)||view;   // a heading in a closed <details> (a nav's sections) opens it first
   for(let d=at.closest('details:not([open])');d;d=d.parentElement.closest('details:not([open])'))d.open=true;
   return at.scrollIntoView()}
  const go=()=>{if(location.hash===fragment)frame.contentWindow.location.replace('about:srcdoc'+fragment)};
  if(frame.dataset.ready)go();else frame.addEventListener('load',go,{once:true})};   // 🖼️ a framed app's own #section
 const runs=type=>['','text/javascript','module'].includes(type);
 const play=async marks=>{for(const[mark,old]of marks){const s=document.createElement('script');for(const a of old.attributes)s.setAttribute(a.name,a.value);   // ▶️ in the page's order
   if(old.src){s.async=false;const done=new Promise(r=>{s.onload=s.onerror=r});mark.replaceWith(s);await done}
   else if(s.type==='module'){const id='ui-view-ran-'+Math.random().toString(36).slice(2),stop=new AbortController(),o={signal:stop.signal};let wait;   // 🧹 its listeners and timer go once it ran
    const done=new Promise(r=>{addEventListener(id,r,o);addEventListener('error',r,o);wait=setTimeout(r,10000)}).then(()=>{stop.abort();clearTimeout(wait)});
    s.textContent=old.textContent+'\n;dispatchEvent(new Event('+JSON.stringify(id)+'))';mark.replaceWith(s);await done}
   else{s.textContent=old.textContent;mark.replaceWith(s)}}};
 const parked=new WeakMap(),held=new WeakMap(),joined=new WeakMap();   // 🖼 a framed view's <template>, for when it leaves; ♻️ a joined view's own nodes while another shows (joined: until its scripts have run)
 const mount=view=>{if(held.has(view)){view.replaceChildren(held.get(view));held.delete(view);return}   // ♻️ back as it was left
  const inert=view.querySelector(':scope>template');if(!inert||inert.dataset.src)return;const part=document.importNode(inert.content,true);   // 💤 loads when first opened
  if(part.querySelector(framed))parked.set(view,inert);
  const marks=[...part.querySelectorAll('script')].filter(s=>runs(s.type)).map(s=>{const mark=document.createComment('▶️');s.replaceWith(mark);return[mark,s]});
  delete view.dataset.uiViewRan;view.replaceChildren(part);const ran=play(marks).then(()=>{view.dataset.uiViewRan=''});if(!parked.has(view))joined.set(view,ran);
  for(const frame of view.querySelectorAll(framed))frame.addEventListener('load',()=>{frame.dataset.ready='1';
   document.dispatchEvent(new CustomEvent('ui-view-frame',{detail:{name:view.id,frame}}))},{once:true})};
 const tell=view=>{const run=document.querySelector('.ui-board-run');if(!run)return;   // 📟 what the open view is, then the rest of the board
  const about=JSON.parse((view.dataset.about?view:home).dataset.about||'[]');own??=[...run.children].slice(lead,run.children.length/2);   // the board's own lines, kept whole
  const first=[...about.map(text=>Object.assign(document.createElement('span'),{className:'ui-board-item',textContent:text})),...own].slice(0,12);   // a board holds 12 at most
  run.replaceChildren(...first,...first.map(n=>{const c=n.cloneNode(true);c.setAttribute('aria-hidden','true');return c}))};
 const host=view=>{const frame=view.querySelector(framed),say=()=>document.dispatchEvent(new CustomEvent('ui-chrome-view',{detail:{name:view.id,root:frame?frame.contentDocument:view}}));
  if(frame&&!frame.dataset.ready){document.dispatchEvent(new CustomEvent('ui-view-loading',{detail:{name:view.id,root:view}}));   // 🖼 until its frame loads, the last view's rows leave (myon-bioinformatics.github.io#808)
   frame.addEventListener('load',()=>{if(current===view.id)say()},{once:true})}else say()};   // ⚙️ ⋯ the view's own rows
 document.addEventListener('ui-chrome-ready',()=>{if(asked){document.dispatchEvent(new CustomEvent('ui-view-loading',{detail:{name:asked.view.id,root:asked.view}}));return}const view=current&&document.getElementById(current);if(view)host(view)});   // a chrome bound after the first view showed
 const rest=v=>{if(parked.has(v)){v.replaceChildren(parked.get(v));parked.delete(v);return}   // 💤 a view not shown: a frame unloads, the rest stays but does nothing
  for(const n of v.querySelectorAll('[popover]'))try{n.hidePopover()}catch{}for(const d of v.querySelectorAll('dialog[open]'))d.close();for(const m of v.querySelectorAll('audio,video'))m.pause();
  (joined.get(v)??Promise.resolve()).then(()=>{if(!v.hidden||held.has(v)||v.querySelector(':scope>template,iframe:not([data-ui-reloads]),object,embed'))return;   // ♻️ out of the document once its scripts ran, a plain section at once (a nested frame would reload: it stays, unless it says data-ui-reloads; one never opened is its <template>)
   const nodes=document.createDocumentFragment();nodes.append(...v.childNodes);held.set(v,nodes)})};
 const fetched=new WeakMap();let asked=null;   // 🪶 a deferred view's markup on its way; only the latest request (even to the same view) wins
 const activate=view=>{for(const v of views){const off=v!==view;if(off&&(!v.hidden||!current))rest(v);v.hidden=v.inert=off;
   for(const s of v.querySelectorAll('style,link[rel~=stylesheet]'))s.disabled=off}   // 🎨 its styles only while it shows
  for(const n of document.querySelectorAll('[popover]'))if(!view.contains(n))try{n.hidePopover()}catch{}   // 🧭 a popover outside the view shown (a header's, a foot's card) closes on a route change too
  if(view.dataset.title)document.title=view.dataset.title;tell(view);
  for(const n of document.querySelectorAll('[data-ui-nav]'))if(n.dataset.uiNav===view.id)n.setAttribute('aria-current','page');else n.removeAttribute('aria-current');
  for(const tabs of document.querySelectorAll('[data-ui-view-group]'))tabs.hidden=!tabs.querySelector('[data-ui-nav][aria-current=page]')};
 let missingRoute=null;
 const clearMissingRoute=()=>{missingRoute?.remove();missingRoute=null};
 const sayMissingRoute=()=>{const ja=document.documentElement.lang==='ja',view=views.find(v=>v.id===current)||home;
  const notice=document.createElement('p'),back=document.createElement('a');
  notice.className='ui-page';notice.dataset.uiViewNotFound='';notice.setAttribute('role','status');
  notice.append(document.createTextNode(ja?'指定された画面が見つかりません。 ':'The requested view was not found. '));
  back.href='#'+encodeURIComponent(home.id);back.textContent=home.id==='home'?(ja?'一覧へ':'View list'):(ja?'最初の画面へ':'First view');
  notice.append(back);view.before(notice);missingRoute=notice;document.dispatchEvent(new CustomEvent('ui-view-notice',{detail:{root:notice}}));notice.scrollIntoView({block:'start'})};
 const show=(view,target,fragment)=>{clearMissingRoute();const far=view.querySelector(':scope>template[data-src]');
  if(asked){asked.view.querySelector(':scope>[data-ui-view-wait]')?.remove();asked.view.removeAttribute('aria-busy');asked=null}
  view.querySelector(':scope>[data-ui-view-error]')?.remove();
  if(far){const request={view};asked=request;document.documentElement.dataset.uiViewLoading=view.id;
   const wait=document.createElement('p');wait.dataset.uiViewWait='';wait.className='ui-page';wait.setAttribute('role','status');
   // Keep the status word and the title separate so the chrome's catalogue can translate each.
   wait.append(document.createTextNode(document.documentElement.lang==='ja'?'⏳ 読み込み中: ':'⏳ Loading: '),Object.assign(document.createElement('span'),{textContent:view.dataset.title||view.id}));
   view.append(wait);view.setAttribute('aria-busy','true');activate(view);scrollTo(0,0);mark();
   document.dispatchEvent(new CustomEvent('ui-view-loading',{detail:{name:view.id,root:view}}));
   if(!fetched.has(view))fetched.set(view,fetch(new URL(far.dataset.src,document.baseURI)).then(r=>{if(!r.ok)throw Error(r.status);return r.text()})
    .then(text=>{far.innerHTML=text;far.removeAttribute('data-src');return true}).catch(()=>{fetched.delete(view);return false}));
   return fetched.get(view).then(ready=>{
    if(asked!==request)return;
    if(ready)return show(view,target,fragment);
    // A failed fetch isn't a mounted view. Keep its original template so the next explicit visit can retry.
    asked=null;delete document.documentElement.dataset.uiViewLoading;wait.remove();view.removeAttribute('aria-busy');
    const error=document.createElement('p');error.dataset.uiViewError='';error.className='ui-page';error.setAttribute('role','status');
    error.textContent=document.documentElement.lang==='ja'?'⏸ 読み込めませんでした。もう一度開いてください。':'⏸ Could not load. Open this view again.';
    view.append(error);activate(view);current=view.id;mark();host(view)})}
  delete document.documentElement.dataset.uiViewLoading;mount(view);activate(view);
  if(target)inside(view,target,fragment);else if(current&&current!==view.id)scrollTo(0,0);current=view.id;mark();host(view)};
 const route=()=>{clearMissingRoute();const fragment=location.hash,raw=fragment.slice(1).split('?',1)[0];let name='';
  try{name=decodeURIComponent(raw)}catch{}
  if(names.includes(name))return show(document.getElementById(name));
  const owner=name&&views.find(v=>(v.dataset.routes||'').split(' ').includes(name)||v.querySelector(':scope>template')?.content.getElementById(name)||v.contains(document.getElementById(name))||held.get(v)?.getElementById(name));
  if(owner)return show(owner,name,fragment);
  if(!raw||!current)show(home);else if(asked)show(document.getElementById(current));
  if(raw&&!document.getElementById(name))sayMissingRoute()};
 addEventListener('hashchange',route);addEventListener('pageshow',()=>setTimeout(mark));
 if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',route);else route();
 return globalThis.uiViews={mount,show,get current(){return current}};
}
if(typeof document==="object"&&document.querySelector("[data-ui-view]"))bindViews();
