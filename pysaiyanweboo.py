"""Dependency-free static HTML wrapper (Python 3.12+).

Text is escaped by default. HTML and CSS supplied explicitly are trusted source,
not sanitized user input. Rendering never fetches assets. JavaScript is omitted
by default; callers may opt in to local module script links. External library
acquisition and ESM assembly belong to the reviewed MAKIMONO build.
"""
from __future__ import annotations

from collections.abc import Mapping
import argparse, ast, base64, binascii, colorsys, contextvars, hashlib, hmac, http.client, http.server, importlib.util, io, json, math, os, posixpath, random, re, shutil, struct, subprocess, sys, tempfile, time, unicodedata, urllib.error, urllib.request, zlib
from collections import Counter; from datetime import date, datetime, timezone; from decimal import Decimal; from html import escape, unescape; from html.parser import HTMLParser; from pathlib import Path; from typing import Any, Sequence; from urllib.parse import quote, urlencode, urlsplit, urlunsplit
# 📦 #710: -I/-P (Python 3.11+) leaves the script directory off sys.path, so name the directory holding this file and pswlib/
if (_here := str(Path(__file__).resolve().parent)) not in sys.path:
    sys.path.insert(0, _here)
from pswlib.assets import asset_text  # 📦 #710: browser JS/CSS data of features in pswlib lives in pswlib/assets
from pswlib.play import IRONY_CARDS


THEMES = ("modern", "github-like")
# Token-only candidates: their values live in the Python tokens.css source; not in contract v1 yet.
CANDIDATE_THEMES = ("green", "red", "blue", "purple", "terminal")
# The browser modules, as data: Python is the only source (there are no js/ files). write_js()/--site writes them under DIR/js/.
class _JSModules(dict):
    """The browser modules by file name. 🖌️ #717: ``heatmap-color.js`` and ``imagestudio.js`` carry the studio's constants as
    placeholders until they are read. Heatmap fills its palette without assembling the editor; ``pswlib.studio`` owns the deferred image-studio program, so this file alone does not need ``pswlib``.
    🟦 #711 Phase 3: ``pixel-grid.js`` carries ``PIXEL_GRID_SCHEMA`` the same way, written in from ``pswlib.pixel_grid``."""

    _ready = False

    def _fill_heatmap(self) -> None:
        if not self._ready or "__STUDIO_PALETTE__" not in dict.get(self, "heatmap-color.js", ""):
            return
        from pswlib.studio import STUDIO_PALETTE

        dict.__setitem__(self, "heatmap-color.js", dict.__getitem__(self, "heatmap-color.js").replace(
            "__STUDIO_PALETTE__", json.dumps(list(STUDIO_PALETTE)), 1))

    def _fill_image_studio(self) -> None:
        if not self._ready or dict.get(self, "imagestudio.js"):
            return
        from pswlib.studio import image_studio_js

        self._fill_heatmap()
        source = image_studio_js(dict.__getitem__(self, "heatmap-color.js"), dict.__getitem__(self, "image-effects.js"))
        for code in _IMAGE_STUDIO_PREAMBLE:
            source = _js_after_header(source, code)
        dict.__setitem__(self, "imagestudio.js", source)

    def _fill_pixel_grid(self) -> None:
        if not self._ready or getattr(self, "_pixel_filled", False) or "__PIXEL_GRID_SCHEMA__" not in dict.get(self, "pixel-grid.js", ""):
            return
        from pswlib.pixel_grid import PIXEL_GRID_SCHEMA   # 🟦 #711 Phase 3: the pixel grid lives in pswlib/pixel_grid.py

        dict.__setitem__(self, "pixel-grid.js", dict.__getitem__(self, "pixel-grid.js").replace(
            "__PIXEL_GRID_SCHEMA__", json.dumps(PIXEL_GRID_SCHEMA), 1))
        self._pixel_filled = True

    def __getitem__(self, key):
        if key == "heatmap-color.js":
            self._fill_heatmap()
        elif key == "imagestudio.js":
            self._fill_image_studio()
        elif key == "pixel-grid.js":
            self._fill_pixel_grid()
        return dict.__getitem__(self, key)

    def items(self):
        self._fill_heatmap()
        self._fill_image_studio()
        self._fill_pixel_grid()
        return dict.items(self)



_JS = _JSModules({
    "ui.js": r"""/** Set text-only content. User-controlled values are never interpreted as HTML. */
export function setText(target,value){const node=typeof target==="string"?document.querySelector(target):target;if(node)node.textContent=String(value)}
/** Serialize a value for human-readable text output. */
export function prettyJson(value){return JSON.stringify(value,null,2)}
/** Copy a value as text; falls back to a hidden textarea where the async clipboard is missing (plain http, old WebViews). Once copied,
 document hears pswb-copied ({text}): a chrome's 📋 keeps it. */
export async function copyText(value){const text=String(value);try{await navigator.clipboard.writeText(text)}catch(error){const box=document.createElement("textarea");box.value=text;box.setAttribute("readonly","");box.style.cssText="position:fixed;opacity:0";try{document.body.append(box);box.select();if(typeof document.execCommand!=="function"||!document.execCommand("copy"))throw error}finally{box.remove()}}document.dispatchEvent(new CustomEvent("pswb-copied",{detail:{text}}))}
/** 💾 One value this page keeps in this browser, best effort: storage that is off, full or private keeps nothing and throws nothing.
 keeper(key) is [read, write]: read() is the text kept (null when none), write(text) keeps it (null lets it go) and says whether it held. */
export function keeper(key){
 const box=()=>{try{return globalThis.localStorage??null}catch{return null}};
 return[()=>{try{return box()?.getItem(key)??null}catch{return null}},
  text=>{try{const b=box();if(!b)return false;if(text==null)b.removeItem(key);else b.setItem(key,String(text));return true}catch{return false}}]}
/** 🔗 Whether a part binds el for the first time on this page: once("sheet", dialog). One registry per page, so every copy of a module
 (a view's inline one and the file) binds an element once. */
export function once(kind,el){
 const seen=(globalThis[Symbol.for("pysaiyanweboo.once")]??={})[kind]??=new WeakSet();
 return!seen.has(el)&&!!seen.add(el)}
/** [data-ui-copy] copies the <pre> of its .ui-code box with copyText; the button shows data-ui-copied (or data-ui-copy-failed) for a moment. Returns the buttons. */
export function bindCopy(root=document){
 const buttons=[...root.querySelectorAll("[data-ui-copy]")];
 const source=button=>button.closest(".ui-code")?.querySelector("pre");
 for(const button of buttons){
  if(!source(button)||!once("copy",button))continue;
  const label=button.textContent;
  button.addEventListener("click",async()=>{
   const pre=source(button);if(!pre)return;
   let ok=true;try{await copyText(pre.textContent)}catch{ok=false}
   button.textContent=(ok?button.dataset.uiCopied:button.dataset.uiCopyFailed)||label;
   setTimeout(()=>{button.textContent=label},1600);
  });
 }
 return buttons;
}
/** Buttons with data-ui-toggle flip aria-pressed on click (memory only: nothing is saved); data-label-on / data-label-off, when present, rename the button. */
export function bindToggles(root=document){return[...root.querySelectorAll("[data-ui-toggle]")].map(b=>{const sync=()=>{const label=b.getAttribute("aria-pressed")==="true"?b.dataset.labelOn:b.dataset.labelOff;if(label){b.setAttribute("aria-label",label);b.title=label}};b.addEventListener("click",()=>{b.setAttribute("aria-pressed",String(b.getAttribute("aria-pressed")!=="true"));sync()});sync();return b})}
/** Switch data-ui-theme on <body> with no reload: controls are <select data-ui-theme-switch> or radios named ui-theme. The choice is remembered (keeper: this browser, best effort) and marked on <body> as data-ui-theme-chosen. An empty-valued option means "the page's own theme" (data-ui-theme-page, by default the theme at bind time; see pageTheme): choosing it forgets the choice. Returns the theme in effect. */
export function bindTheme(root=document,{key="pswb-theme"}={}){const body=document.body,controls=[...root.querySelectorAll("[data-ui-theme-switch],input[name=ui-theme]")];const known=name=>controls.some(c=>c.tagName==="SELECT"?[...c.options].some(o=>o.value===name):c.value===name);if(body.dataset.uiThemePage===undefined)body.dataset.uiThemePage=body.dataset.uiTheme||"";const sync=()=>{const chosen=body.dataset.uiThemeChosen;for(const c of controls){if(c.tagName==="SELECT")c.value=chosen===undefined&&[...c.options].some(o=>o.value==="")?"":body.dataset.uiTheme;else c.checked=c.value===body.dataset.uiTheme}};const choose=name=>{if(name){body.dataset.uiThemeChosen=name;body.dataset.uiTheme=name}else{delete body.dataset.uiThemeChosen;body.dataset.uiTheme=body.dataset.uiThemePage}};const[read,write]=keeper(key),saved=read();if(saved&&known(saved))choose(saved);sync();for(const c of controls)c.addEventListener("change",()=>{if(!known(c.value))return;choose(c.value);sync();write(c.value||null)});return body.dataset.uiTheme}
/** Switch data-ui-labels on <body> with no reload: "emoji" (the default: icon faces) or "words" (as on a PC: every [data-ui-word] shows its short word instead of its face; CSS in components.css). Buttons with data-ui-labels-switch flip it (aria-pressed is true while words show), and so does a header row whose key is "labels" (the ui-chrome-action event): the header's 🔘 switch 🔤 sends "on" (words) or "off" (icons), a row with no value flips. A change is remembered (keeper) and told to the header (ui-chrome-switch), so its switch says what is in effect. Returns the labels in effect. */
export function bindLabels(root=document,{key="pswb-labels"}={}){const body=document.body,buttons=[...root.querySelectorAll("[data-ui-labels-switch]")];const show=v=>{body.dataset.uiLabels=v==="words"?"words":"emoji";for(const b of buttons)b.setAttribute("aria-pressed",String(body.dataset.uiLabels==="words"));return body.dataset.uiLabels};const[read,write]=keeper(key);show(read()||body.dataset.uiLabels);const tell=()=>document.dispatchEvent(new CustomEvent("ui-chrome-switch",{detail:{key:"labels",value:body.dataset.uiLabels==="words"?"on":"off"}})),set=v=>{write(show(v));tell()},flip=()=>set(body.dataset.uiLabels==="words"?"emoji":"words");for(const b of buttons)b.addEventListener("click",flip);document.addEventListener("ui-chrome-action",e=>{if(!e.detail||e.detail.key!=="labels")return;const v=e.detail.value;if(v==="on"||v==="off")set(v==="on"?"words":"emoji");else flip()});document.addEventListener("ui-chrome-view",tell);setTimeout(tell,0);return body.dataset.uiLabels}
/** A toolbar from toolbar_html(): a click on a [data-act] control calls run(act), a button with candidates too (a mode such as 🔷 on a canvas becomes the tool as its row opens; a page with nothing to do for it ignores the name). A button with data-candidates opens its candidates in the toolbar's one candidate row ([data-ui-candidates]), right under its own row; pressing it again closes them. A candidate calls run(its data-acts entry) or, when it names no action, run(the button's act, the candidate's face), and data-close hides the row after the pick. Each candidate's words (data-words, "|"-separated) are its title, aria-label and, up to "（", its data-ui-word. Pressing a control keeps the focus where it was, so a text being typed stays open. A candidate whose act has a chooser ([data-ui-file], from a candidate with accept) opens it instead, and the chosen File runs run(act, file). Returns {offer(button), close(), choose(act)}: choose opens an act's chooser from the page (a host's key). */
export function bindToolbar(root,run){const row=root.querySelector("[data-ui-candidates]"),files={};for(const f of root.querySelectorAll("[data-ui-file]")){files[f.dataset.uiFile]=f;f.addEventListener("change",()=>{const x=f.files&&f.files[0];f.value="";if(x)run(f.dataset.uiFile,x)})}const close=()=>{if(!row)return;row.hidden=true;row.dataset.tool="";row.replaceChildren()};const offer=b=>{if(!row)return;if(row.dataset.tool===b.dataset.act&&!row.hidden)return close();const faces=b.dataset.candidates.split(" "),acts=(b.dataset.acts||"").split(" "),words=(b.dataset.words||"").split("|");row.dataset.tool=b.dataset.act;b.closest(".ui-toolbar-row").after(row);row.hidden=false;row.replaceChildren(...faces.map((face,i)=>{const c=document.createElement("button");c.type="button";c.textContent=face;const said=words[i]||face;c.title=said;c.setAttribute("aria-label",said);if(words[i])c.dataset.uiWord=said.split("（")[0];c.addEventListener("click",()=>{if(files[acts[i]])files[acts[i]].click();else if(acts[i])run(acts[i]);else run(b.dataset.act,face);if("close"in b.dataset)close()});return c}))};root.addEventListener("pointerdown",e=>{if(e.target.closest("button,a"))e.preventDefault()});root.addEventListener("click",e=>{const b=e.target.closest("[data-act]");if(!b||!root.contains(b)||b.disabled)return;if(b.dataset.candidates)offer(b);run(b.dataset.act)});return{offer,close,choose:a=>files[a]&&files[a].click()}}
/** Tell bindTheme which theme is the page's own (a page whose own look changes, such as display modes): it shows unless the visitor chose one. Returns the theme in effect. */
export function pageTheme(name){const body=document.body;body.dataset.uiThemePage=name;if(body.dataset.uiThemeChosen===undefined)body.dataset.uiTheme=name;return body.dataset.uiTheme}
/** Mark on-screen elements with data-lit (IntersectionObserver); CSS decides what lit looks like. Without IntersectionObserver every element counts as lit. Returns a stop function. */
export function observeLit(targets,{threshold=0.4,root=null}={}){const nodes=typeof targets==="string"?[...document.querySelectorAll(targets)]:[...targets];if(typeof IntersectionObserver==="undefined"){for(const n of nodes)n.dataset.lit="";return()=>{}}const io=new IntersectionObserver(entries=>{for(const e of entries){if(e.isIntersecting)e.target.dataset.lit="";else delete e.target.dataset.lit}},{threshold,root});for(const n of nodes)io.observe(n);return()=>io.disconnect()}
/** Click-to-enlarge for <a href="full.png"><img alt="..."></a> items inside [data-ui-lightbox]: one <dialog>; Esc, the backdrop and the close button shut it, arrows, buttons and a 48px swipe step through. Returns {open, close, dialog}, or null without items or <dialog>. */
export function bindLightbox(root=document){const items=[...root.querySelectorAll("[data-ui-lightbox] a[href]")];if(!items.length||typeof HTMLDialogElement==="undefined")return null;const dialog=document.createElement("dialog");dialog.className="ui-lightbox";dialog.setAttribute("closedby","any");dialog.setAttribute("aria-label","Image viewer");dialog.innerHTML='<img alt=""><p class="ui-muted"></p><div class="ui-lightbox-bar"><button class="ui-button" type="button" data-step="-1" aria-label="Previous">\u2190</button><button class="ui-button" type="button" data-step="1" aria-label="Next">\u2192</button><button class="ui-button" type="button" data-step="0" aria-label="Close">\u00d7</button></div>';const img=dialog.querySelector("img"),note=dialog.querySelector("p");let at=0,x=null;const show=i=>{at=(i+items.length)%items.length;const a=items[at],t=a.querySelector("img");img.src=a.href;img.alt=note.textContent=t?t.alt:""};const open=i=>{show(i);if(!dialog.open)dialog.showModal()};items.forEach((a,i)=>a.addEventListener("click",e=>{e.preventDefault();open(i)}));dialog.addEventListener("click",e=>{const b=e.target.closest("[data-step]");if(b){const s=Number(b.dataset.step);if(s)show(at+s);else dialog.close()}else if(e.target===dialog){const r=dialog.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)dialog.close()}});dialog.addEventListener("keydown",e=>{if(e.key==="ArrowLeft")show(at-1);if(e.key==="ArrowRight")show(at+1)});dialog.addEventListener("pointerdown",e=>{x=e.clientX});dialog.addEventListener("pointerup",e=>{if(x!==null&&Math.abs(e.clientX-x)>=48)show(at+(e.clientX<x?1:-1));x=null});document.body.append(dialog);return{open,close:()=>dialog.close(),dialog}}
/** One output slot per workshop (studio_html's [data-ui-studio-output]). mount(node) replaces whatever was shown; unmount() empties it. */
export function bindStudioOutput(root=document){const slot=typeof root==="string"?document.querySelector(root):root.querySelector?.("[data-ui-studio-output]")??(root.matches?.("[data-ui-studio-output]")?root:null);if(!slot)return null;return{slot,mount(node){slot.replaceChildren(node);slot.hidden=false;return slot},unmount(){slot.replaceChildren();return slot}}}
""",
    "records.js": r"""/** Record boards: a text and a status filter over table rows or cards, per-field drafts kept in this browser (keeper, best effort), each step's state on its card, and JSON export/import of those drafts (tied to a source version when the board names one). No fetch; values are text, never HTML. */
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
/** Fields with data-ui-draft="key" restore from and save to this browser (keeper) under scope:key. Returns the bound fields. */
export function bindDrafts(root=document,{scope="pswb-drafts"}={}){const fields=fresh("draft",draftFields(root)).filter(f=>KEY.test(f.dataset.uiDraft));for(const field of fields){const[read,write]=keeper(scope+":"+field.dataset.uiDraft),saved=read();if(saved!==null)assign(field,saved);field.addEventListener("input",()=>write(value(field)))}return fields}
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
export function downloadText(filename,text,type="application/json"){const a=document.createElement("a");a.href=URL.createObjectURL(new Blob([text],{type}));a.download=filename;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)}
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
function spellKinds(kinds){if(kinds==="kana")return KANA.slice(0,102)+KANA_ONLY_EXTRA;if(kinds===64||kinds===128)return KANA.slice(0,kinds);if(kinds!==4096)throw new Error("kinds is 64, kana, 128 or 4096");
 if(!KANJI){const jis=new TextDecoder("euc-jp",{fatal:true});let found="";for(let row=16;row<85;row++)for(let cell=1;cell<95;cell++)try{found+=jis.decode(Uint8Array.of(160+row,160+cell))}catch{}KANJI=found.slice(0,4096-KANA.length)}return KANA+KANJI}
function crc16(bytes){let c=0xFFFF;for(const b of bytes){c^=b<<8;for(let i=0;i<8;i++)c=(c&0x8000?c<<1^0x1021:c<<1)&0xFFFF}return c}
function checked(bytes){const c=crc16(bytes),out=new Uint8Array(bytes.length+2);out[0]=c>>8;out[1]=c&255;out.set(bytes,2);return out}
function unchecked(raw,wrong){if(raw.length<2||crc16(raw.subarray(2))!==(raw[0]<<8|raw[1]))throw new Error(wrong);return raw.subarray(2)}
function portableNumber(_,value){
 if(typeof value==="number"&&!(value>=-Number.MAX_SAFE_INTEGER&&value<=Number.MAX_SAFE_INTEGER))throw new Error("use text for numbers outside the portable JSON range");
 return value
}

async function through(bytes,stream){return new Uint8Array(await new Response(new Blob([bytes]).stream().pipeThrough(stream)).arrayBuffer())}
/** Portable JSON as one base64url line: a 16-bit check, then its compact UTF-8 JSON. With kinds (64, kana, 128 or 4096) a Promise of a spell instead: a format/compression byte and the JSON, deflated when shorter. */
export function saveText(state,kinds){const bytes=()=>{const json=JSON.stringify(state,portableNumber);if(typeof json!=="string")throw new Error("a save must be a JSON value");return new TextEncoder().encode(json)};
 if(kinds)return (async()=>{const raw=bytes(),small=await through(raw,new CompressionStream("deflate")),body=small.length<raw.length?small:raw,out=new Uint8Array(body.length+1);out[0]=(kinds==="kana"?2:0)+(body===small?1:0);out.set(body,1);return spellText(out,kinds)})();
 let text="";for(const b of checked(bytes()))text+=String.fromCharCode(b);return btoa(text).replace(/\+/g,"-").replace(/\//g,"_").replace(/=+$/,"")}
/** The value saveText (or save_text) wrote, with the same kinds (a Promise then); an Error when the text was cut or changed. Spaces and line breaks in it are ignored. */
export function saveState(text,kinds){const wrong="the save text is cut or changed",parse=raw=>JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(raw),portableNumber);
 if(kinds)return (async()=>{try{const bytes=spellBytes(text,kinds),tag=kinds==="kana"?2:0;if(!bytes.length||(bytes[0]!==tag&&bytes[0]!==tag+1))throw 0;return parse(bytes[0]===tag+1?await through(bytes.subarray(1),new DecompressionStream("deflate")):bytes.subarray(1))}catch{throw new Error(wrong)}})();
 try{const raw=atob(String(text).replace(/[ \t\r\n]/g,"").replace(/-/g,"+").replace(/_/g,"/"));return parse(unchecked(Uint8Array.from(raw,c=>c.charCodeAt(0)),wrong))}catch{throw new Error(wrong)}}
/** Bytes (a Uint8Array or an array of 0..255) as a spell of kinds 64 (default), kana, 128 or 4096, in lines of 5 7 5. 12 bytes are 19, 17, 17 or 10 characters. */
export function spellText(data,kinds=64){const chars=spellKinds(kinds),width=Math.log2(chars.length),bytes=Uint8Array.from(data),byte=b=>b.toString(2).padStart(8,"0");let bits="";
 if(kinds===64)for(const b of checked(bytes))bits+=byte(b);                                                  // 64: the check, the bytes
 else{for(const b of bytes)bits+=byte(b);bits+=crc16(bytes).toString(2).padStart(16,"0")+"1"}                // 128, 4096: the bytes, the check, a 1 (so their end is known)
 bits+="0".repeat((width-bits.length%width)%width);let text="";for(let i=0;i<bits.length;i+=width)text+=chars[parseInt(bits.slice(i,i+width),2)];const lines=[];
 for(let i=0;i<text.length;i+=17)lines.push([text.slice(i,i+5),text.slice(i+5,i+12),text.slice(i+12,i+17)].filter(Boolean).join(" "));return lines.join("\n")}
/** The bytes spellText (or spell_text) wrote with the same kinds, as a Uint8Array; spaces and line breaks are ignored, and in a spell of 64 katakana reads as hiragana. A spell that is not one throws Error("じゅもんが ちがいます"). */
export function spellBytes(text,kinds=64){const wrong="じゅもんが ちがいます",chars=spellKinds(kinds),width=Math.log2(chars.length),at=new Map([...chars].map((c,i)=>[c,i]));let bits="";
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
""",
    "controls.js": r"""/* Provider-independent, text-only dropdown binding. No fetches or HTML input. */
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  else {
    root.pswbControls = api;
    if (typeof document !== "undefined") {
      if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", () => api.mount(document));
      else api.mount(document);
    }
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";
  function bindSelect(select, output) {
    let entries = new Map(), fullText = "";
    function change() {
      output.textContent = entries.has(select.value) ? entries.get(select.value) : fullText;
    }
    select.addEventListener("change", change);
    return {
      update(items, text, fullLabel = "(full extract)") {
        const next = new Map();
        const options = [{value: "", label: fullLabel}];
        for (const item of items) {
          const value = String(item.value);
          if (!value || next.has(value)) throw new Error("section values must be nonempty and unique");
          next.set(value, String(item.body));
          options.push({value, label: String(item.label)});
        }
        const nodes = options.map(item => {
          const option = select.ownerDocument.createElement("option");
          option.value = item.value;
          option.textContent = item.label;
          return option;
        });
        entries = next;
        fullText = String(text);
        select.replaceChildren(...nodes);
        select.value = "";
        select.disabled = items.length === 0;
        change();
      },
      clear() { this.update([], ""); },
      destroy() { select.removeEventListener("change", change); }
    };
  }
    function mount(root) {
    root.querySelectorAll("[data-ui-section-browser]").forEach(panel => {
      if (!once("controls", panel)) return;
      const data = JSON.parse(panel.querySelector("[data-ui-section-data]").textContent);
      const control = bindSelect(panel.querySelector("select"), panel.querySelector("[data-ui-section-output]"));
      control.update(data.items, data.fullText, data.fullLabel);
    });
  }
  return {bindSelect, mount};
});
""",
    "collection.js": r"""/* Portable, DOM-free collection filtering. Domain semantics stay with consumers. */
(function (root, factory) {
  'use strict';
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.pswbCollections = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  function normalizeText(value) {
    return String(value == null ? '' : value).trim().toLowerCase();
  }

  function matchesFacet(actual, expected) {
    if (Array.isArray(actual)) return actual.includes(expected);
    return actual === expected;
  }

  /**
   * Filter without modifying items or relying on DOM/network globals.
   *
   * text(item) may return a scalar or an array of searchable fields.
   * facets is an object of exact selected values. If an item's facet value
   * is an array, membership is tested. Omit inactive facets (no 'all' magic).
   * facetValues optionally maps facet names to item accessors.
   * predicates is an optional array of additional AND conditions.
   */
  function filterItems(items, options = {}) {
    if (!Array.isArray(items)) throw new TypeError('items must be an array');
    if (!options || typeof options !== 'object') throw new TypeError('options must be an object');
    const { query = '', text = item => item, facets = {}, facetValues = {}, predicates = [] } = options;
    if (typeof text !== 'function') throw new TypeError('text must be a function');
    if (!facets || typeof facets !== 'object' || Array.isArray(facets)) throw new TypeError('facets must be an object');
    if (!facetValues || typeof facetValues !== 'object' || Array.isArray(facetValues)) throw new TypeError('facetValues must be an object');
    if (!Array.isArray(predicates) || predicates.some(fn => typeof fn !== 'function')) throw new TypeError('predicates must be functions');
    const needle = normalizeText(query);
    const selected = Object.entries(facets).filter(([, value]) => value !== undefined);
    for (const [key] of selected) {
      if (Object.prototype.hasOwnProperty.call(facetValues, key) && typeof facetValues[key] !== 'function') {
        throw new TypeError('facetValues entries must be functions');
      }
    }
    return items.filter(item => {
      if (needle) {
        const raw = text(item);
        const fields = Array.isArray(raw) ? raw : [raw];
        if (!fields.some(field => normalizeText(field).includes(needle))) return false;
      }
      for (const [key, expected] of selected) {
        const actual = Object.prototype.hasOwnProperty.call(facetValues, key) ? facetValues[key](item) : item?.[key];
        if (!matchesFacet(actual, expected)) return false;
      }
      return predicates.every(predicate => predicate(item));
    });
  }

  return { filterItems, normalizeText };
});
""",
    "navigation.js": r"""/** Shared declarative source links and route tables; no fetch or storage. Views switch with views.js (one way).
 * UMD: a classic script, an ES module (side effect) or Node's require.
 */
(function(root,factory){
  const api=factory();
  if(typeof module==='object' && module.exports) module.exports=api;
  else {root.pswbNavigation=api; if(root.document){const start=()=>api.bindNavigation(root);if(root.document.readyState==='loading')root.document.addEventListener('DOMContentLoaded',start,{once:true});else start();}}
})(typeof globalThis==='undefined'?this:globalThis,function(){
  'use strict';
  function sourceURL(value){
    if(typeof value!=='string' || !/^https?:\/\//.test(value) || /[\s\\]/.test(value))throw Error('取得元は絶対HTTP(S) URLを指定してください。');
    const u=new URL(value);if(!u.hostname || u.username || u.password)throw Error('取得元URLに認証情報は指定できません。');
    return value;
  }
  function openExternalURL(value,win){
    const url=sourceURL(value);return win.open(url,'_blank','noopener,noreferrer');
  }
  const sourceBindings=new WeakMap();
  function bindSourceLink(input,link){
    if(!input || !link || link.tagName.toLowerCase()!=='a')throw Error('source link requires an input and anchor');
    if(sourceBindings.has(link))return sourceBindings.get(link);
    const update=()=>{
      link.target='_blank';link.rel='noopener noreferrer';link.referrerPolicy='no-referrer';
      try{link.href=sourceURL(input.value.trim());link.hidden=false;link.removeAttribute('aria-disabled');}
      catch{link.removeAttribute('href');link.hidden=true;link.setAttribute('aria-disabled','true');}
    };
    const check=event=>{update();if(link.hidden)event.preventDefault();};
    input.addEventListener('input',update);input.addEventListener('change',update);link.addEventListener('click',check);
    const handle={update,destroy(){input.removeEventListener('input',update);input.removeEventListener('change',update);link.removeEventListener('click',check);sourceBindings.delete(link);}};
    sourceBindings.set(link,handle);update();return handle;
  }
  // Route table: a visible identity (emoji or short name) -> app route, as in
  // BrowserTestKit route_trail.py registries ({"/route": "\u{1F3E0}"}). Identity
  // drops U+FE0F, so both spellings of a heading emoji resolve to one route.
  const emojiIdentity=value=>String(value).replace(/️/g,'');
  function routeTable(registry){
    const rows=Array.isArray(registry)?registry:Object.entries(registry||{}).map(([route,key])=>({route,key}));
    const byKey=new Map(),routes=new Set(),entries=[];
    for(const row of rows){
      const route=row.route,key=row.key??row.emoji;
      if(typeof route!=='string' || !/^\/[^\s#?\\]*$/.test(route) || route.includes('//'))throw Error('route must be an absolute app path such as /map: '+route);
      if(typeof key!=='string' || !key.trim() || /\s/.test(key))throw Error('route key must be a nonempty token: '+route);
      const id=emojiIdentity(key);
      if(routes.has(route))throw Error('duplicate route: '+route);
      if(byKey.has(id))throw Error('route key names two routes: '+key);
      routes.add(route);byKey.set(id,route);entries.push({route,key,identity:id,label:typeof row.label==='string'?row.label:null});
    }
    if(!entries.length)throw Error('route table is empty');
    const lookup=value=>{const id=emojiIdentity(String(value??'').trim());return byKey.get(id)??(routes.has(id)?id:null);};
    return {entries,lookup};
  }
  function routeHref(route,{base='',routing='hash'}={}){
    if(routing!=='hash' && routing!=='path')throw Error('routing must be hash or path');
    return routing==='hash'?base+'#'+route:String(base).replace(/\/$/,'')+route;
  }
  const routeBindings=new WeakMap();
  function bindRouteTable(win,registry,{routing='hash',attribute='data-ui-go'}={}){
    const doc=win.document;
    if(routeBindings.has(doc))return routeBindings.get(doc);
    const table=routeTable(registry);
    const current=()=>routing==='hash'?(String(win.location.hash).replace(/^#/,'').split('?')[0]||'/'):win.location.pathname;
    const go=key=>{const route=table.lookup(key);if(route===null)throw Error('unknown route key: '+key);
      if(routing==='hash')win.location.hash=route;else win.location.assign(routeHref(route,{routing}));return route;};
    const controls=[...doc.querySelectorAll('['+attribute+']')];
    const sync=()=>{const here=current();for(const el of controls){const route=table.lookup(el.getAttribute(attribute));
      if(route===null){el.setAttribute('aria-disabled','true');continue;}
      if(el.tagName.toLowerCase()==='a')el.setAttribute('href',routeHref(route,{routing}));
      if(route===here)el.setAttribute('aria-current','page');else el.removeAttribute('aria-current');}
      return here;};
    const click=event=>{const el=event.target.closest?.('['+attribute+']');if(!el || el.tagName.toLowerCase()==='a')return;
      if(table.lookup(el.getAttribute(attribute))!==null){event.preventDefault();go(el.getAttribute(attribute));}};
    doc.addEventListener('click',click);win.addEventListener('hashchange',sync);win.addEventListener('popstate',sync);
    const handle={table,go,sync,current,destroy(){doc.removeEventListener('click',click);win.removeEventListener('hashchange',sync);win.removeEventListener('popstate',sync);routeBindings.delete(doc);}};
    routeBindings.set(doc,handle);sync();return handle;
  }
  function bindNavigation(win){
    const doc=win.document;
    const links=[...doc.querySelectorAll('[data-ui-source-for]')].map(link=>bindSourceLink(doc.getElementById(link.getAttribute('data-ui-source-for')),link));
    const tableScript=doc.getElementById('ui-route-table');
    const routes=tableScript?bindRouteTable(win,JSON.parse(tableScript.textContent),{routing:tableScript.getAttribute('data-ui-routing')||'hash'}):null;
    return {links,routes};
  }
  return {sourceURL,openExternalURL,bindSourceLink,emojiIdentity,routeTable,routeHref,bindRouteTable,bindNavigation};
});
""",
    "repository-diagnostics.js": r"""(function (global) {
  "use strict";

  function esc(value) {
    return String(value).replace(/[&<>"']/g, function (c) {
      return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c];
    });
  }

  function bytes(value) {
    if (value === null || value === undefined) return "not measured";
    if (!Number.isInteger(value) || value < 0) throw new Error("invalid byte measurement");
    var units = ["B", "KiB", "MiB", "GiB"], n = value, i = 0;
    while (n >= 1024 && i < units.length - 1) { n /= 1024; i += 1; }
    return (i === 0 ? String(n) : n.toFixed(2)) + " " + units[i];
  }

  function validate(record) {
    if (!record || record.schema_version !== "1.0") throw new Error("unsupported metadata schema");
    if (!record.head || !record.repository || !record.measurements) throw new Error("incomplete metadata");
    if (typeof record.repository.full_name !== "string" || !record.repository.full_name) throw new Error("invalid repository");
    if (record.head.short_sha !== record.head.sha.slice(0, 8)) throw new Error("invalid short sha");
    return record;
  }

  function commitLine(record) {
    validate(record);
    var h = record.head;
    return "Commit " + h.short_sha + " · " + h.branch + " · " + h.timestamp + " · " + h.subject;
  }

  function render(record) {
    validate(record);
    var m = record.measurements;
    return '<section class="repo-diagnostics" data-schema-version="' + esc(record.schema_version) + '">' +
      '<h2>Repository diagnostics</h2>' +
      '<p class="repo-diagnostics__repository">' + esc(record.repository.full_name) + '</p>' +
      '<p class="repo-diagnostics__commit">' + esc(commitLine(record)) + '</p>' +
      '<dl class="repo-diagnostics__measurements">' +
      '<dt>GitHub reported</dt><dd>' + esc(bytes(m.github_reported_size_bytes)) + '</dd>' +
      '<dt>Working tree</dt><dd>' + esc(bytes(m.working_tree_bytes)) + '</dd>' +
      '<dt>Release artifact</dt><dd>' + esc(bytes(m.release_artifact_bytes)) + '</dd>' +
      '</dl></section>';
  }

  function observationCard(item) {
    var status = item && item.http_status != null ? "HTTP: " + esc(item.http_status) : "HTTP: not observed";
    var url = item && typeof item.url === "string" ? item.url : "";
    return '<article class="ui-card"><h3>' + esc(item && item.kind || "resource") + '</h3>' +
      '<p class="ui-tag">' + esc(item && item.status || "unknown") + '</p>' +
      '<p class="ui-muted">' + status + '</p>' +
      // A link only for an https:// address; anything else is shown as text.
      (/^https:\/\//.test(url) ? '<a href="' + esc(url) + '" target="_blank" rel="noopener">' + esc(url) + '</a>' : url ? '<span>' + esc(url) + '</span>' : '') + '</article>';
  }
  function summaryLine(resolver) {
    return "Auth: " + (resolver && resolver.auth || "unknown") + " \u00b7 Status: " + (resolver && resolver.status || "unknown");
  }
  function renderObservations(resolver) {
    var items = resolver && Array.isArray(resolver.observations) ? resolver.observations : [];
    return items.map(observationCard).join("");
  }
  function mount(doc, url) {
    // The diagnostics page: metadata, summary line and observation cards from one JSON next to the page.
    var root = doc.getElementById("metadata"), summary = doc.getElementById("summary"), list = doc.getElementById("observations");
    return fetch(url, {cache: "no-store"}).then(function (response) {
      if (!response.ok) throw new Error("fetch failed");
      return response.json();
    }).then(function (payload) {
      root.innerHTML = render(payload.metadata);
      summary.textContent = summaryLine(payload.resolver);
      list.innerHTML = renderObservations(payload.resolver);
    }).catch(function () {
      summary.textContent = "Diagnostics could not be loaded.";
      list.innerHTML = "";
    });
  }

  var api = {validate: validate, formatBytes: bytes, commitLine: commitLine, render: render,
             observationCard: observationCard, summaryLine: summaryLine, renderObservations: renderObservations, mount: mount};
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  global.RepositoryDiagnostics = api;
})(typeof globalThis !== "undefined" ? globalThis : this);
""",
    "gif.js": r"""/* gif.js — animated GIF from canvas frames, for pages and tools built with pysaiyanweboo. No dependencies.
 * Browser: classic script, sets window.UiGif. Node: require() the file `pysaiyanweboo.py --site DIR` writes (the encoder needs
 * no DOM; Composer and Recorder need a canvas).
 *
 * The browser does what it already does well: decode the PNG (createImageBitmap), resize and crop it (drawImage) and
 * draw caption text (fillText). This module adds only what no browser offers:
 *   bucket keys (6 bits per channel) and a histogram while frames arrive, keeping only the rectangle that changed;
 *   one global palette (exact when distinct RGB colours fit in it, else bucket median cut + refinement), one lookup per pixel;
 *   each frame as its tight changed rectangle, unchanged pixels transparent when that encodes smaller;
 *   GIF LZW (12-bit, clear on full table) into GIF89a: loop forever, delays in centiseconds and at least 2, so no
 *   browser rewrites them; over a byte budget, fewer colours, then fewer frames of a burst.
 */
(function (root) {
  "use strict";

  const MIN_DELAY_CS = 2;                          // browsers raise 0–1 cs to 10 cs
  const KEYS = 1 << 18;                            // 6 bits per channel
  const FONT = "Meiryo, メイリオ, sans-serif";       // UI_FONT

  function fromBase64(text) {
    if (typeof Uint8Array.fromBase64 === "function") return Uint8Array.fromBase64(text);
    if (typeof Buffer === "function") return new Uint8Array(Buffer.from(text, "base64"));
    const bin = atob(text), out = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
    return out;
  }

  function toBase64(bytes) {
    if (typeof bytes.toBase64 === "function") return bytes.toBase64();
    if (typeof Buffer === "function") return Buffer.from(bytes.buffer, bytes.byteOffset, bytes.byteLength).toString("base64");
    let bin = "";
    for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
    return btoa(bin);
  }

  class Bytes {
    constructor(size) { this.buf = new Uint8Array(size || 65536); this.length = 0; }
    room(n) {
      if (this.length + n <= this.buf.length) return;
      let size = this.buf.length * 2;
      while (size < this.length + n) size *= 2;
      const next = new Uint8Array(size); next.set(this.buf.subarray(0, this.length)); this.buf = next;
    }
    byte(b) { this.room(1); this.buf[this.length++] = b; }
    u16(v) { this.room(2); this.buf[this.length++] = v & 255; this.buf[this.length++] = (v >> 8) & 255; }
    put(a) { this.room(a.length); this.buf.set(a, this.length); this.length += a.length; }
    ascii(s) { for (let i = 0; i < s.length; i++) this.byte(s.charCodeAt(i) & 127); }
    done() { return this.buf.slice(0, this.length); }
  }

  // ---- palette --------------------------------------------------------------------------------------------------

  const bucketKey = rgb => ((rgb >> 18) << 12) | (((rgb >> 10) & 63) << 6) | ((rgb >> 2) & 63);
  const WR = 3, WG = 4, WB = 2;                    // "nearest colour" weights: green most, blue least

  /** ≤ maxColors colours for a bucket histogram {count, sum, used} and a lookup table key → index. */
  function palette(hist, maxColors) {
    if (hist.exact && hist.exact.size <= maxColors) {
      const colors = new Uint8Array(hist.exact.size * 3), exact = new Map();
      for (const rgb of hist.exact.keys()) {
        const i = exact.size; exact.set(rgb, i);
        colors.set([rgb >> 16, (rgb >> 8) & 255, rgb & 255], i * 3);
      }
      return {colors, size: exact.size, index: rgb => exact.get(rgb)};
    }
    const n = hist.used, ids = new Uint32Array(n), mean = new Float64Array(n * 3), cnt = new Float64Array(n);
    for (let k = 0, j = 0; k < KEYS; k++) {
      const c = hist.count[k];
      if (!c) continue;
      ids[j] = k; cnt[j] = c;
      for (let ch = 0; ch < 3; ch++) mean[j * 3 + ch] = hist.sum[k * 3 + ch] / c;
      j++;
    }
    const lut = new Uint8Array(KEYS);
    if (n <= maxColors) {
      const colors = new Uint8Array(Math.max(1, n) * 3);
      for (let j = 0; j < n; j++) { lut[ids[j]] = j; for (let ch = 0; ch < 3; ch++) colors[j * 3 + ch] = Math.round(mean[j * 3 + ch]); }
      return {colors, size: Math.max(1, n), index: rgb => lut[bucketKey(rgb)]};
    }
    const order = new Uint32Array(n);
    for (let j = 0; j < n; j++) order[j] = j;
    const measure = box => {
      let total = 0; const lo = [255, 255, 255], hi = [0, 0, 0];
      for (let i = box.a; i < box.b; i++) {
        const j = order[i]; total += cnt[j];
        for (let ch = 0; ch < 3; ch++) { const v = mean[j * 3 + ch]; if (v < lo[ch]) lo[ch] = v; if (v > hi[ch]) hi[ch] = v; }
      }
      const spread = [(hi[0] - lo[0]) * WR, (hi[1] - lo[1]) * WG, (hi[2] - lo[2]) * WB];
      box.axis = spread[0] >= spread[1] && spread[0] >= spread[2] ? 0 : spread[1] >= spread[2] ? 1 : 2;
      box.total = total; box.score = box.b - box.a > 1 ? total * spread[box.axis] : -1;
      return box;
    };
    const boxes = [measure({a: 0, b: n})];
    while (boxes.length < maxColors) {
      let best = -1;
      for (let i = 0; i < boxes.length; i++) if (boxes[i].score > 0 && (best < 0 || boxes[i].score > boxes[best].score)) best = i;
      if (best < 0) break;
      const box = boxes[best], axis = box.axis;
      order.set(Array.from(order.subarray(box.a, box.b)).sort((x, y) => mean[x * 3 + axis] - mean[y * 3 + axis]), box.a);
      let acc = 0, cut = box.b - 1;                 // never past half before the end: the heavy last bucket stands alone
      for (let i = box.a; i < box.b - 1; i++) { acc += cnt[order[i]]; if (acc * 2 >= box.total) { cut = i + 1; break; } }
      boxes.splice(best, 1, measure({a: box.a, b: cut}), measure({a: cut, b: box.b}));
    }
    const size = boxes.length, pal = new Float64Array(size * 3), assign = new Uint16Array(n);
    boxes.forEach((box, p) => {
      let total = 0; const s = [0, 0, 0];
      for (let i = box.a; i < box.b; i++) {
        const j = order[i], w = cnt[j]; assign[j] = p; total += w;
        for (let ch = 0; ch < 3; ch++) s[ch] += mean[j * 3 + ch] * w;
      }
      for (let ch = 0; ch < 3; ch++) pal[p * 3 + ch] = s[ch] / total;
    });
    for (let pass = 0, passes = n * size <= 1.5e7 ? 2 : n * size <= 4e7 ? 1 : 0; pass < passes; pass++) {
      for (let j = 0; j < n; j++) {
        let best = assign[j], bestD = Infinity;
        for (let p = 0; p < size; p++) {
          const dr = mean[j * 3] - pal[p * 3], dg = mean[j * 3 + 1] - pal[p * 3 + 1], db = mean[j * 3 + 2] - pal[p * 3 + 2];
          const d = WR * dr * dr + WG * dg * dg + WB * db * db;
          if (d < bestD) { bestD = d; best = p; }
        }
        assign[j] = best;
      }
      const acc = new Float64Array(size * 4);
      for (let j = 0; j < n; j++) {
        const p = assign[j], w = cnt[j]; acc[p * 4] += w;
        for (let ch = 0; ch < 3; ch++) acc[p * 4 + 1 + ch] += mean[j * 3 + ch] * w;
      }
      for (let p = 0; p < size; p++) if (acc[p * 4] > 0) for (let ch = 0; ch < 3; ch++) pal[p * 3 + ch] = acc[p * 4 + 1 + ch] / acc[p * 4];
    }
    const colors = new Uint8Array(size * 3);
    for (let i = 0; i < size * 3; i++) colors[i] = Math.round(pal[i]);
    for (let j = 0; j < n; j++) lut[ids[j]] = assign[j];
    return {colors, size, index: rgb => lut[bucketKey(rgb)]};
  }

  // ---- LZW ------------------------------------------------------------------------------------------------------

  const codeAt = new Uint16Array(1 << 20), stampAt = new Uint32Array(1 << 20);   // key = prefix << 8 | index
  let generation = 0;
  const fresh = () => { if (++generation === 0xFFFFFFFF) { stampAt.fill(0); generation = 1; } };

  /** GIF LZW of indices (< 2**minCodeSize) as sub-blocks + terminator: widen when the next code reaches 2**width,
   *  clear when the table reaches 4096 — the rules every decoder follows. */
  function lzw(indices, minCodeSize) {
    const clear = 1 << minCodeSize, eoi = clear + 1, stream = new Bytes(Math.max(64, indices.length >> 1));
    let width = minCodeSize + 1, next = eoi + 1, acc = 0, bits = 0;
    const emit = code => { acc |= code << bits; bits += width; while (bits >= 8) { stream.byte(acc & 255); acc >>>= 8; bits -= 8; } };
    fresh(); emit(clear);
    let prefix = indices[0] || 0;
    for (let i = 1; i < indices.length; i++) {
      const k = indices[i], key = (prefix << 8) | k;
      if (stampAt[key] === generation) { prefix = codeAt[key]; continue; }
      emit(prefix);
      if (next === 4096) { emit(clear); width = minCodeSize + 1; next = eoi + 1; fresh(); }
      else { if (next >= 1 << width) width++; stampAt[key] = generation; codeAt[key] = next++; }
      prefix = k;
    }
    emit(prefix); emit(eoi);
    if (bits > 0) stream.byte(acc & 255);
    const data = stream.done(), out = new Bytes(data.length + (data.length / 255 | 0) + 4);
    out.byte(minCodeSize);
    for (let i = 0; i < data.length; i += 255) { const n = Math.min(255, data.length - i); out.byte(n); out.put(data.subarray(i, i + n)); }
    out.byte(0);
    return out.done();
  }

  const bitsFor = entries => { let b = 2; while ((1 << b) < entries) b++; return b; };

  /** GIF89a bytes: global palette (size colours + one transparent slot), loop forever, frames {x,y,w,h,transparent,delayCs,lzw}. */
  function assemble(width, height, pal, frames, comment) {
    const tableBits = bitsFor(pal.size + 1), out = new Bytes(1 << 20);
    out.ascii("GIF89a"); out.u16(width); out.u16(height); out.byte(0x80 | 0x70 | (tableBits - 1)); out.byte(0); out.byte(0);
    const table = new Uint8Array((1 << tableBits) * 3); table.set(pal.colors.subarray(0, pal.size * 3)); out.put(table);
    out.put([0x21, 0xFF, 0x0B]); out.ascii("NETSCAPE2.0"); out.put([3, 1, 0, 0, 0]);
    if (comment) { const text = String(comment).replace(/[^\x20-\x7e]/g, "?").slice(0, 255); out.put([0x21, 0xFE, text.length]); out.ascii(text); out.byte(0); }
    for (const f of frames) {
      out.put([0x21, 0xF9, 4, 4 | (f.transparent ? 1 : 0)]); out.u16(Math.max(MIN_DELAY_CS, Math.min(65535, f.delayCs)));
      out.byte(f.transparent ? pal.size : 0); out.byte(0);
      out.byte(0x2C); out.u16(f.x); out.u16(f.y); out.u16(f.w); out.u16(f.h); out.byte(0); out.put(f.lzw);
    }
    out.byte(0x3B);
    return out.done();
  }

  // ---- encoder --------------------------------------------------------------------------------------------------

  /** Frames in, one GIF out. add() takes RGBA (ImageData or {data}) of width x height; consecutive frames that look
   *  the same merge into one longer frame; only the changed rectangle is kept. group > 0 marks a burst whose inner
   *  frames may be dropped to meet a byte budget. */
  class Encoder {
    constructor(opts) {
      const o = opts || {};
      this.width = o.width; this.height = o.height; this.pixels = o.width * o.height;
      this.count = new Uint32Array(KEYS); this.sum = new Float64Array(KEYS * 3); this.used = 0;
      this.current = null; this.frames = []; this.merged = 0; this.exact = new Map();
    }

    add(image, delayMs, opts) {
      const rgba = image.data || image, W = this.width, H = this.height, keys = new Uint32Array(this.pixels);
      for (let i = 0, p = 0; i < this.pixels; i++, p += 4) keys[i] = (rgba[p] << 16) | (rgba[p + 1] << 8) | rgba[p + 2];
      let x0 = 0, y0 = 0, x1 = W - 1, y1 = H - 1;
      if (this.current) {
        x0 = W; y0 = H; x1 = -1; y1 = -1;
        for (let y = 0, i = 0; y < H; y++) for (let x = 0; x < W; x++, i++) if (keys[i] !== this.current[i]) {
          if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y;
        }
        if (x1 < 0) { this.frames[this.frames.length - 1].delay += delayMs || 0; this.merged++; return false; }
      }
      const w = x1 - x0 + 1, h = y1 - y0 + 1, part = new Uint32Array(w * h);
      for (let y = 0; y < h; y++) {
        const row = (y0 + y) * W + x0;
        part.set(keys.subarray(row, row + w), y * w);
        for (let x = 0; x < w; x++) {
          const rgb = keys[row + x], k = bucketKey(rgb), p = (row + x) * 4;
          if (this.exact) {
            this.exact.set(rgb, true);
            if (this.exact.size > 255) this.exact = null; // bounded exact path; retain the bucket fallback
          }
          if (this.count[k]++ === 0) this.used++;
          this.sum[k * 3] += rgba[p]; this.sum[k * 3 + 1] += rgba[p + 1]; this.sum[k * 3 + 2] += rgba[p + 2];
        }
      }
      this.frames.push({x: x0, y: y0, w, h, keys: part, delay: delayMs || 0, group: (opts && opts.group) || 0});
      this.current = keys;
      return true;
    }

    _once(colors, thin, comment) {
      const W = this.width, H = this.height, N = this.pixels, pal = palette(this, colors), index = pal.index;
      const minCode = bitsFor(pal.size + 1), T = pal.size, state = new Uint32Array(N), shown = new Uint8Array(N), out = [];
      let ux0 = W, uy0 = H, ux1 = -1, uy1 = -1, pos = 0, last = 0, t = 0, shownCs = 0;
      const close = endMs => { if (out.length) { const f = out[out.length - 1]; f.delayCs = Math.max(MIN_DELAY_CS, Math.round(endMs / 10) - shownCs); shownCs += f.delayCs; } };
      for (let j = 0; j < this.frames.length; j++) {
        const f = this.frames[j];
        for (let y = 0; y < f.h; y++) state.set(f.keys.subarray(y * f.w, (y + 1) * f.w), (f.y + y) * W + f.x);
        ux0 = Math.min(ux0, f.x); uy0 = Math.min(uy0, f.y); ux1 = Math.max(ux1, f.x + f.w - 1); uy1 = Math.max(uy1, f.y + f.h - 1);
        pos = f.group && f.group === last ? pos + 1 : 0; last = f.group;
        const end = !f.group || j + 1 === this.frames.length || this.frames[j + 1].group !== f.group;
        const start = t; t += f.delay;
        if (out.length && thin > 0 && f.group && !end && pos % (1 << thin) !== 0) continue;
        if (!out.length) {
          const idx = new Uint8Array(N);
          for (let i = 0; i < N; i++) idx[i] = index(state[i]);
          shown.set(idx);
          out.push({x: 0, y: 0, w: W, h: H, transparent: false, lzw: lzw(idx, minCode)});
        } else {
          let x0 = W, y0 = H, x1 = -1, y1 = -1;
          for (let y = uy0; y <= uy1; y++) for (let x = ux0, i = y * W + ux0; x <= ux1; x++, i++) if (index(state[i]) !== shown[i]) {
            if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y;
          }
          ux0 = W; uy0 = H; ux1 = -1; uy1 = -1;
          if (x1 < 0) continue;                       // the same picture under this palette: the previous frame lasts longer
          close(start);
          const w = x1 - x0 + 1, h = y1 - y0 + 1, solid = new Uint8Array(w * h), holes = new Uint8Array(w * h);
          for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
            const i = (y0 + y) * W + x0 + x, v = index(state[i]);
            solid[y * w + x] = v; holes[y * w + x] = v === shown[i] ? T : v; shown[i] = v;
          }
          const a = lzw(solid, minCode), b = lzw(holes, minCode);
          out.push({x: x0, y: y0, w, h, transparent: b.length < a.length, lzw: b.length < a.length ? b : a});
          continue;
        }
        ux0 = W; uy0 = H; ux1 = -1; uy1 = -1;
      }
      close(t);
      // GIF stores at most 65535 cs per image. Repeating the same disposal-1 rectangle is idempotent,
      // including transparent pixels. Avoid a 1 cs remainder, which browsers would inflate.
      const timed = [];
      for (const f of out) {
        if (!Number.isSafeInteger(f.delayCs)) throw new RangeError("GIF duration must be finite and safely representable in centiseconds");
        let remaining = f.delayCs;
        while (remaining > 65535) {
          const delayCs = remaining === 65536 ? 65534 : 65535;
          timed.push({...f, delayCs}); remaining -= delayCs;
        }
        timed.push({...f, delayCs: remaining});
      }
      return {bytes: assemble(W, H, pal, timed, comment), frames: timed.length, colors: pal.size, thin};
    }

    /** {colors ≤ 255, maxBytes, comment} → {bytes, report}. Over maxBytes: colours halve down to 16, then burst frames
     *  thin (every 2nd, 4th, 8th); the smallest attempt comes back with overBudget when nothing fits. */
    encode(opts) {
      const o = opts || {}, t0 = Date.now(), colors = Math.max(2, Math.min(255, o.colors || 255));
      if (!this.frames.length) throw new Error("no frames");
      const ladder = [];
      for (let c = colors; ; c = Math.max(16, c >> 1)) { ladder.push(c); if (c <= 16) break; }
      const thinMax = this.frames.some(f => f.group) ? 3 : 0;
      let best = null, attempts = 0;
      search: for (let thin = 0; thin <= thinMax; thin++) for (const c of ladder) {
        const r = this._once(c, thin, o.comment); attempts++;
        if (!best || r.bytes.length < best.bytes.length) best = r;
        if (!o.maxBytes || r.bytes.length <= o.maxBytes) { best = r; break search; }
      }
      return {bytes: best.bytes, report: {
        bytes: best.bytes.length, frames: best.frames, colors: best.colors, thin: best.thin, attempts, stored: this.frames.length,
        merged: this.merged, buckets: this.used, overBudget: !!o.maxBytes && best.bytes.length > o.maxBytes, encodeMs: Date.now() - t0,
      }};
    }
  }

  // ---- canvas composition (browser) -------------------------------------------------------------------------------

  function canvas(w, h) {
    if (typeof OffscreenCanvas === "function") return new OffscreenCanvas(w, h);
    const c = document.createElement("canvas"); c.width = w; c.height = h; return c;
  }

  /** Frame indices for a playback order: "forward" 0…n−1, "reverse" n−1…0, "pingpong" 0…n−1 and back n−2…1, so the loop never shows
   *  an end twice in a row. Python's gif_frame_order is the reference. */
  function frameOrder(n, order) {
    if (!Number.isInteger(n) || n < 0) throw new Error("frameOrder needs a frame count");
    const forward = Array.from({length: n}, (_, i) => i);
    if (order === undefined || order === "forward") return forward;
    if (order === "reverse") return forward.reverse();
    if (order === "pingpong") return forward.concat(forward.slice(1, -1).reverse());
    throw new Error(`unknown frame order: ${order}`);
  }

  // ---- pointer overlay: any picture, SVG or text (emoji) drawn over the frames; the presets are only data ------------------------------
  const xml = text => String(text).replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"})[c]);
  const POINTERS = {
    finger: {asset: () => ({text: "👆", hotspot: [0.4, 0]})},
    arrow: {asset: () => ({svg: '<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 48 48"><path d="M3 3 L44 20 L26 26 L20 44 Z"'
      + ' fill="#ff6f00" stroke="#fff" stroke-width="3" stroke-linejoin="round"/></svg>', hotspot: [0.0625, 0.0625]})},
    callout: {asset: label => {
      const text = Array.from(String(label || "")).slice(0, 40).join(""), w = Math.max(64, 24 + 18 * Array.from(text).length);
      return {hotspot: [2 / w, 62 / 64], svg: `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="64" viewBox="0 0 ${w} 64"><path d="M2 2 H${w - 2} V44 H26 L2 62 L12 44 H2 Z"`
        + ` fill="#263238" stroke="#fff" stroke-width="3" stroke-linejoin="round"/><text x="12" y="30" font-size="18" fill="#fff"`
        + ` font-family="${xml(FONT)}">${xml(text)}</text></svg>`};
    }},
  };
  const svgImage = svg => new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => resolve(img); img.onerror = () => reject(new Error("the pointer SVG did not load"));
    img.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svg);
  });

  /** A pointer ready to draw from {preset: "finger"|"arrow"|"callout", label} (or the preset name), {svg: "<svg…>"}, {image: a Blob,
   *  File, ImageBitmap, canvas or <img>} or {text: "👆"}; also hotspot [hx, hy] (0..1 of the asset: the point that touches x, y),
   *  size (its height in px, default 48), x and y (0..1 of the picture, default its centre). An already resolved pointer passes through. */
  async function pointerAsset(spec) {
    const s = typeof spec === "string" ? {preset: spec} : {...spec};
    if (s.preset) {
      const p = POINTERS[s.preset];
      if (!p) throw new Error(`unknown pointer preset: ${s.preset}`);
      const made = p.asset(s.label);
      Object.assign(s, made, {hotspot: s.hotspot || made.hotspot});
    }
    if (s.svg) s.image = await svgImage(s.svg);
    else if (typeof Blob === "function" && s.image instanceof Blob) s.image = await createImageBitmap(s.image);
    if (!s.image && !s.text) throw new Error("a pointer needs an image, an SVG, a text or a preset");
    return {image: s.image || null, text: s.image ? "" : String(s.text), hotspot: s.hotspot || [0, 0], size: s.size || 48,
            x: s.x === undefined ? 0.5 : s.x, y: s.y === undefined ? 0.5 : s.y};
  }

  /** Frames of width x (caption + height): an image (or a rectangle of it) fitted under a caption bar. */
  class Composer {
    constructor(opts) {
      const o = opts || {};
      this.width = o.width || 720; this.height = o.height || 480; this.caption = o.caption === undefined ? 32 : o.caption;
      this.background = o.background || "#eceff1"; this.font = o.font || `14px ${FONT}`;
      this.ok = o.okColor || "#1b5e20"; this.fail = o.failColor || "#b71c1c"; this.outline = o.outlineColor || "#ff6f00";
      this.surface = canvas(this.width, this.height + this.caption);
      this.ctx = this.surface.getContext("2d", {willReadFrequently: true});
    }

    /** A decoded image from PNG bytes or base64 — the browser's own decoder. */
    image(png) { return createImageBitmap(new Blob([typeof png === "string" ? fromBase64(png) : png], {type: "image/png"})); }

    /** base with patch drawn at (x, y) in base pixels — a burst that captured only part of the page. */
    patched(base, patch, x, y) {
      const c = canvas(base.width, base.height), g = c.getContext("2d");
      g.drawImage(base, 0, 0); g.drawImage(patch, x, y);
      return c;
    }

    /** Step-halving before the final draw, so a large reduction stays smooth on engines without high-quality scaling. */
    _source(img, rect, dw, dh) {
      let src = img, r = rect;
      while (r.w / dw > 2.5 && r.h / dh > 2.5) {
        const w = Math.max(1, Math.round(r.w / 2)), h = Math.max(1, Math.round(r.h / 2)), c = canvas(w, h), g = c.getContext("2d");
        g.imageSmoothingEnabled = true; g.imageSmoothingQuality = "high";
        g.drawImage(src, r.x, r.y, r.w, r.h, 0, 0, w, h);
        src = c; r = {x: 0, y: 0, w, h};
      }
      return {src, r};
    }

    /** ImageData of one frame: rect of img (default all of it) fitted into the area — enlarged only up to maxScale —
     *  centred on the background under the caption; outline (image px) drawn as a 2 px frame; pointer (a pointerAsset) on top. */
    frame(img, opts) {
      const o = opts || {}, W = this.width, H = this.height, C = this.caption, g = this.ctx;
      const rect = o.rect || {x: 0, y: 0, w: img.width, h: img.height};
      const scale = Math.min(W / rect.w, H / rect.h, o.maxScale || 1);
      const dw = Math.max(1, Math.min(W, Math.round(rect.w * scale))), dh = Math.max(1, Math.min(H, Math.round(rect.h * scale)));
      const ox = (W - dw) >> 1, oy = C + ((H - dh) >> 1);
      g.fillStyle = this.background; g.fillRect(0, C, W, H);
      if (C) {
        g.fillStyle = o.ok === false ? this.fail : this.ok; g.fillRect(0, 0, W, C);
        g.font = this.font; g.fillStyle = "#fff"; g.textBaseline = "middle";
        let chars = Array.from(String(o.caption || ""));
        if (g.measureText(chars.join("")).width > W - 16) {
          while (chars.length && g.measureText(chars.join("") + "…").width > W - 16) chars.pop();
          chars.push("…");
        }
        g.fillText(chars.join(""), 8, C / 2 + 1);
      }
      const {src, r} = this._source(img, rect, dw, dh);
      g.imageSmoothingEnabled = true; g.imageSmoothingQuality = "high";
      g.drawImage(src, r.x, r.y, r.w, r.h, ox, oy, dw, dh);
      if (o.outline) {
        const k = dw / rect.w, b = o.outline;
        g.save(); g.beginPath(); g.rect(ox, oy, dw, dh); g.clip();
        g.strokeStyle = this.outline; g.lineWidth = 2;
        g.strokeRect(ox + (b.x - rect.x) * k - 1, oy + (b.y - rect.y) * k - 1, b.w * k + 2, b.h * k + 2);
        g.restore();
      }
      if (o.pointer) {   // its hotspot on (x, y) of the picture; it may stick out of the picture but not into the caption
        const p = o.pointer, h = p.size;
        g.save(); g.beginPath(); g.rect(0, C, W, H); g.clip();
        g.font = `${h}px ${FONT}`; g.textBaseline = "top"; g.fillStyle = this.outline;
        const w = p.image ? h * p.image.width / p.image.height : g.measureText(p.text).width;
        const x = ox + p.x * dw - p.hotspot[0] * w, y = oy + p.y * dh - p.hotspot[1] * h;
        if (p.image) g.drawImage(p.image, x, y, w, h); else g.fillText(p.text, x, y);
        g.restore();
      }
      return g.getImageData(0, 0, W, H + C);
    }

    /** Rectangles from the whole image to target (eased), the last one held — a zoom made from one capture. */
    zoomPath(img, target, steps) {
      const aspect = this.width / this.height, out = [];
      let w = target.w, h = target.h;
      if (w / h < aspect) w = h * aspect; else h = w / aspect;
      w = Math.min(w, img.width); h = Math.min(h, img.height);
      const cx = target.x + target.w / 2, cy = target.y + target.h / 2;
      const end = {x: Math.max(0, Math.min(img.width - w, cx - w / 2)), y: Math.max(0, Math.min(img.height - h, cy - h / 2)), w, h};
      for (let s = 1; s <= steps; s++) {
        const t = s / steps, e = t * t * (3 - 2 * t);
        out.push({x: end.x * e, y: end.y * e, w: img.width + (end.w - img.width) * e, h: img.height + (end.h - img.height) * e});
      }
      return out;
    }
  }

  /** Composer + Encoder behind one call per batch: items are
   *   {png?, cssWidth?, patch?: {png, x, y}, caption, ok, delay, group, pointer?}  a frame (no png: the last image again; pointer: pointerAsset's spec)
   *   {zoom: {x, y, w, h} or {x, y, width, height}, png?, cssWidth?, steps, ms, hold, pad, maxScale, caption, ok}   a zoom onto a CSS-px rectangle
   * so a caller that saw an identical screenshot sends no image at all. */
  class Recorder {
    constructor(opts) {
      const o = opts || {};
      this.composer = new Composer(o);
      this.encoder = new Encoder({width: this.composer.width, height: this.composer.height + this.composer.caption});
      this.base = null; this.css = 0;
      this.stats = {images: 0, reused: 0, patches: 0, synthesized: 0};
    }

    async add(items) {
      for (const it of items) {
        if (it.png) { this.base = await this.composer.image(it.png); this.css = it.cssWidth || this.base.width; this.stats.images++; }
        else if (!this.base) throw new Error("the first item needs a png");
        else if (!it.patch) this.stats.reused++;
        const dpr = this.base.width / this.css;
        if (it.zoom) { this._zoom(it, dpr); continue; }
        let img = this.base;
        if (it.patch) {
          img = this.composer.patched(this.base, await this.composer.image(it.patch.png), Math.round(it.patch.x * dpr), Math.round(it.patch.y * dpr));
          this.stats.patches++;
        }
        const pointer = it.pointer ? await pointerAsset(it.pointer) : null;
        this.encoder.add(this.composer.frame(img, {caption: it.caption, ok: it.ok, pointer}), it.delay || 0, {group: it.group || 0});
      }
      return {stored: this.encoder.frames.length, merged: this.encoder.merged, ...this.stats};
    }

    _zoom(it, dpr) {
      const pad = (it.pad === undefined ? 16 : it.pad) * dpr, z = it.zoom, maxScale = it.maxScale || 3;
      const zw = z.w === undefined ? z.width : z.w, zh = z.h === undefined ? z.height : z.h;   // {w, h} or a bounding box {width, height}
      if (![z.x, z.y, zw, zh].every(Number.isFinite)) throw new Error("zoom needs a finite {x, y, w, h}");
      const el = {x: z.x * dpr, y: z.y * dpr, w: Math.max(1, zw * dpr), h: Math.max(1, zh * dpr)};
      const minW = this.composer.width / maxScale, grow = Math.max(0, minW - (el.w + 2 * pad)) / 2;
      const target = {x: el.x - pad - grow, y: el.y - pad, w: el.w + 2 * pad + 2 * grow, h: el.h + 2 * pad};
      const steps = Math.max(1, it.steps || 6), ms = it.ms === undefined ? 900 : it.ms, path = this.composer.zoomPath(this.base, target, steps);
      path.forEach((rect, s) => {
        const delay = s + 1 === steps ? (it.hold === undefined ? 1200 : it.hold) : ms / steps;
        this.encoder.add(this.composer.frame(this.base, {rect, caption: it.caption, ok: it.ok, maxScale, outline: el}), delay, {group: 0});
      });
      this.stats.synthesized += steps - 1;
    }

    encode(opts) { return this.encoder.encode(opts); }
    encodeBase64(opts) { const r = this.encode(opts); return {gif: toBase64(r.bytes), report: {...r.report, ...this.stats}}; }
  }

  function isGifHeader(bytes) {
    return bytes.length >= 6 && ["GIF87a", "GIF89a"].includes(String.fromCharCode(...bytes.subarray(0, 6)));
  }

  /** Visit complete, composited GIF frames using the native decoder. Borrow each VideoFrame only until visit returns. */
  async function readGifFrames(blob, visit, {maxFrames = 256, maxPixels = 64000000, maxBytes = 32 * 1024 * 1024} = {}) {
    if (![maxFrames, maxPixels, maxBytes].every(v => Number.isSafeInteger(v) && v >= 0)) throw new RangeError("invalid GIF input limits");
    if (blob.size > maxBytes) throw new RangeError("GIF input byte limit exceeded");
    const data = await blob.arrayBuffer(), bytes = new Uint8Array(data);
    if (bytes.length < 13 || !isGifHeader(bytes)) throw new Error("invalid GIF header");
    const width = bytes[6] | bytes[7] << 8, height = bytes[8] | bytes[9] << 8;
    if (!width || !height || width * height > maxPixels) throw new RangeError("GIF decoded pixel limit exceeded");
    if (typeof ImageDecoder !== "function" || !await ImageDecoder.isTypeSupported("image/gif"))
      throw new Error("GIF frame decoding is not supported in this browser");
    const decoder = new ImageDecoder({data, type: "image/gif", preferAnimation: true});
    try {
      await Promise.all([decoder.tracks.ready, decoder.completed]);
      const frameCount = decoder.tracks.selectedTrack?.frameCount;
      if (!Number.isSafeInteger(frameCount) || frameCount < 1) throw new Error("GIF has no decoded frames");
      if (frameCount > maxFrames || width * height * frameCount > maxPixels) throw new RangeError("GIF frame or decoded pixel limit exceeded");
      for (let index = 0; index < frameCount; index++) {
        const {image, complete} = await decoder.decode({frameIndex: index, completeFramesOnly: true});
        try {
          if (!complete || image.displayWidth !== width || image.displayHeight !== height) throw new Error("incomplete GIF frame");
          const durationMs = image.duration === null ? null : image.duration / 1000;
          if (frameCount > 1 && (durationMs === null || !Number.isFinite(durationMs) || durationMs < 0)) throw new Error("invalid GIF frame duration");
          await visit({image, index, frameCount, durationMs, width, height});
        } finally { image.close(); }
      }
      return {width, height, frameCount};
    } finally { decoder.close(); }
  }

  function smearRgba(prev, next, width, height) {
    const out = new Uint8ClampedArray(prev.length);
    for (let y = 0; y < height; y++) {
      const row = y * width;
      for (let x = 0; x < width; x++) {
        const i = (row + x) * 4;
        const xl = (row + (x >= 3 ? x - 3 : 0)) * 4;
        const xr = (row + (x + 3 < width ? x + 3 : width - 1)) * 4;
        for (let c = 0; c < 4; c++) {
          out[i + c] = Math.round(prev[xl + c] * 0.2 + prev[i + c] * 0.25 + next[i + c] * 0.3 + next[xr + c] * 0.25);
        }
      }
    }
    return out;
  }

  function encodeMakerFrames(frames, {width, height, order, delay, smeared}) {
    const encoder = new Encoder({width, height});
    const ordered = frameOrder(frames.length, order);
    const preferred = Math.max(40, Math.min(80, Math.round(delay / 5)));
    const minMs = MIN_DELAY_CS * 10;
    for (let k = 0; k < ordered.length; k++) {
      const frame = frames[ordered[k]], next = frames[ordered[k + 1]];
      // Spend part of this frame's delay, keeping the next observation at its original time.
      // Skip stationary composed images and short intervals that cannot fit two GIF frames.
      const transition = Math.min(preferred, frame.delay - minMs);
      if (smeared && next && transition >= minMs) {
        const before = frame.data.data || frame.data, after = next.data.data || next.data;
        if (before.some((value, i) => i % 4 !== 3 && value !== after[i])) {
          encoder.add(frame.data, frame.delay - transition);
          encoder.add(smearRgba(before, after, width, height), transition);
          continue;
        }
      }
      encoder.add(frame.data, frame.delay);
    }
    return encoder.encode();
  }

  /** 🎞 gif_maker_html's [data-ui-gif-maker]: the images the visitor picks become one looping GIF, made and kept in the page
   *  (nothing is sent or stored); the size, the delay, an optional file-name caption, an optional smear transition within the selected delay,
   *  the playback order (forward, reverse, pingpong) and an optional pointer (a preset or the visitor's own picture, at X%, Y%
   *  of every frame) come from its controls. */
  function bindMaker(scope) {
    const doc = scope || (typeof document === "object" ? document : null);
    if (!doc) return [];
    return [...doc.querySelectorAll("[data-ui-gif-maker]")].map(box => {
      const $ = role => box.querySelector(`[data-ui-gif="${role}"]`), files = $("files"), status = $("status"), say = text => { status.textContent = text; };
      let url = null;
      files.addEventListener("change", () => say(`🖼 ${files.files.length}${box.dataset.uiGifUnit || ""}`));
      $("make").addEventListener("click", async () => {
        const picked = [...files.files], unit = box.dataset.uiGifUnit || "";
        if (!picked.length) { say(box.dataset.uiGifEmpty || "📂"); return; }
        const [width, height] = $("size").value.split("x").map(Number), delay = Number($("delay").value), named = $("names").checked;
        const smeared = Boolean($("smear") && $("smear").checked);
        const kind = $("pointer").value, own = $("pointer-file").files[0];
        if (kind === "custom" && !own) { say(box.dataset.uiGifPointerEmpty); return; }
        const order = $("order").value, captionHeight = named ? 32 : 0;
        $("make").disabled = true;
        if (url) URL.revokeObjectURL(url);
        url = null;
        $("preview").hidden = true; $("preview").removeAttribute("src");
        $("save").hidden = true; $("save").removeAttribute("href");
        say(`⏳ ${picked.length}${unit}…`);
        try {
          const maxFrames = Math.min(256, Math.floor(32000000 / (width * (height + captionHeight))));
          if (picked.length > maxFrames || picked.reduce((n, file) => n + file.size, 0) > 32 * 1024 * 1024)
            throw new RangeError("image input byte or frame limit exceeded");
          const composer = new Composer({width, height, caption: captionHeight}), frames = [];
          let sourcePixels = 64000000;
          const pointer = kind === "none" ? null : await pointerAsset({...(kind === "custom" ? {image: own} : {preset: kind, label: $("pointer-label").value}),
            size: Math.round(Math.min(width, height) / 6), x: Number($("pointer-x").value) / 100, y: Number($("pointer-y").value) / 100});
          for (const file of picked) {
            const caption = named ? file.name : "";
            const add = (image, duration, rect) => {
              if (frames.length >= maxFrames) throw new RangeError("image frame limit exceeded");
              frames.push({data: composer.frame(image, {caption, pointer, rect}), delay: duration});
            };
            const header = new Uint8Array(await file.slice(0, 6).arrayBuffer());
            if (file.type === "image/gif" || isGifHeader(header)) {
              const info = await readGifFrames(file, ({image, frameCount, durationMs, width, height}) =>
                add(image, frameCount > 1 ? durationMs : delay, {x: 0, y: 0, w: width, h: height}),
                {maxFrames: maxFrames - frames.length, maxPixels: sourcePixels});
              sourcePixels -= info.width * info.height * info.frameCount;
            } else {
              const bitmap = await createImageBitmap(file);
              try {
                sourcePixels -= bitmap.width * bitmap.height;
                if (sourcePixels < 0) throw new RangeError("image decoded pixel limit exceeded");
                add(bitmap, delay);
              } finally { bitmap.close(); }
            }
          }
          const {bytes} = encodeMakerFrames(frames, {width, height: height + captionHeight, order, delay, smeared});
          url = URL.createObjectURL(new Blob([bytes], {type: "image/gif"}));
          $("preview").src = url; $("preview").hidden = false; $("save").href = url; $("save").hidden = false;
          say(`✅ ${picked.length}${unit} · 🎞 ${frames.length} · ${Math.max(1, Math.round(bytes.length / 1024))} KiB`);
        } catch (error) { say("⛔ " + error.message); }
        finally { $("make").disabled = false; }
      });
      return box;
    });
  }

  const api = {MIN_DELAY_CS, FONT, POINTERS, Encoder, Composer, Recorder, palette, lzw, assemble, bitsFor, fromBase64, toBase64, bindMaker, frameOrder, pointerAsset, readGifFrames, smearRgba, encodeMakerFrames};
  if (typeof module === "object" && module.exports) module.exports = api;
  root.UiGif = api;
  if (typeof document === "object" && document.querySelector) {   // a page with a maker binds it once the markup is there
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", () => bindMaker()); else bindMaker();
  }
})(typeof globalThis === "object" ? globalThis : this);
""",
})


def _js_take(module: str, name: str) -> str:
    """🔗 One function of another module, its own lines (``export`` dropped), for a module that runs alone on its page: the first line,
    the indented lines under it and a closing ``}``. One source, so the copies never drift (the loop after the last module says where each goes)."""
    found = re.search(rf"^export (?:async )?function {re.escape(name)}\(.*(?:\n[ \t].*)*(?:\n\}})?", _JS[module], re.M)
    if not found:
        raise KeyError(f"{module} exports no function {name}")
    return found[0].replace("export ", "", 1) + "\n"


def _js_after_header(source: str, code: str) -> str:
    """``code`` after a module's first comment (what it is), before its own lines."""
    end = source.index("*/") + 2 if source.lstrip().startswith("/*") else 0
    return source[:end] + "\n" + code + source[end:].lstrip("\n")
EMBEDDED_UI_JS = _JS["ui.js"]

SHARED_SCRIPT_NAMES = ("ui.js", "repository-diagnostics.js", "navigation.js", "controls.js", "records.js", "views.js")
_REMOTE_ASSET_MAX_BYTES = 8 * 1024 * 1024

# Same stack as the --ui-font token in css/tokens.css and every literal copy in the browser modules (tests/test_pages.py keeps them equal).
UI_FONT = "Meiryo, メイリオ, sans-serif"


def text_panel(text: str, *, heading: str = "") -> str:
    """Render user-controlled content as text using the stable v1 classes."""
    title = f'<h1 class="ui-title">{escape(heading)}</h1>' if heading else ""
    return f'<main class="ui-page"><section class="ui-panel">{title}<pre class="ui-output">{escape(text)}</pre></section></main>'


def _require_local_or_https(value: str, *, label: str, allow_query: bool = True) -> None:
    parsed = urlsplit(value)
    if (parsed.scheme and parsed.scheme != "https") or parsed.netloc and not parsed.scheme:
        raise ValueError(f"{label} must use a local path or HTTPS URL")
    if parsed.username or parsed.password:
        raise ValueError(f"{label} must not contain credentials")
    if not allow_query and (parsed.query or parsed.fragment):
        raise ValueError(f"{label} must not contain credentials, query or fragment")


# The stylesheets, as data: Python is the only source (there are no css/ files). Names are kept so the bundle order is stable.
_CSS = {
    "shell.css": (
        "@layer components{"
        ".ui-shell{display:grid;grid-template-columns:minmax(0,1fr);grid-template-rows:auto minmax(0,1fr) auto;height:100vh;height:100dvh;min-width:0;background:var(--ui-bg);color:var(--ui-fg)}"
        ""
        ".ui-shell-icons{position:absolute;width:0;height:0;overflow:hidden}"
        ".ui-shell svg{width:24px;height:24px;flex:none;fill:none;stroke:currentColor;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}"
        ".ui-shell-header{display:flex;align-items:center;gap:8px;min-height:56px;padding:0 8px;background:var(--ui-panel);border-bottom:1px solid var(--ui-border)}"
        ".ui-shell-title{flex:1;min-width:0;margin:0 8px;font-size:1.25rem;font-weight:400;line-height:1.25;overflow-wrap:anywhere}"
        ".ui-shell-actions{display:flex;align-items:center;gap:8px;flex:none}.ui-shell-actions .ui-input{padding:8px;max-width:128px}"
        ".ui-icon-button{display:inline-flex;align-items:center;justify-content:center;width:40px;height:40px;padding:0;border-radius:50%;flex:none;cursor:pointer}"
        ".ui-icon-button[aria-pressed=true] svg{fill:currentColor}"
        ".ui-shell-body{display:flex;min-height:0}"
        ".ui-rail{display:none;flex-direction:column;gap:8px;width:80px;flex:none;padding:8px;border-right:1px solid var(--ui-border);background:var(--ui-panel);overflow:auto}"
        ".ui-rail-item,.ui-bottom-item{display:flex;align-items:center;gap:16px;min-height:48px;padding:0 16px;border-radius:var(--ui-radius);cursor:pointer}"
        ".ui-rail-label,.ui-bottom-label{font-size:.75rem}"
        ".ui-shell-main{flex:1;min-width:0;min-height:0;overflow-x:hidden;overflow-y:auto;padding:24px;overscroll-behavior:contain}"
        ".ui-shell-main h2{margin:0 0 16px;font-size:1.5rem;font-weight:400}"
        ".ui-shell-tags{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 24px}"
        ".ui-shell-cards{display:grid;gap:16px;grid-template-columns:repeat(auto-fit,minmax(256px,1fr))}"
        ".ui-shell-card{display:flex;gap:16px;margin:0;min-width:0}.ui-shell-card h3{margin:0 0 8px;font-size:1rem;font-weight:400}.ui-shell-card p{margin:0;overflow-wrap:anywhere}"
        ".ui-table td[data-num],.ui-table th[data-num]{text-align:right;font-variant-numeric:tabular-nums}.ui-table td img,.ui-table th img{display:block;max-width:none;height:auto;margin:0 0 8px}"
        ".ui-table td[data-missing]{color:var(--ui-muted)}.ui-table td{white-space:pre-line}"
        ".ui-shell-scroll{overflow-x:auto}.ui-shell-controls{display:flex;flex-wrap:wrap;align-items:center;gap:8px}"
        ".ui-bottom-nav{display:flex;border-top:1px solid var(--ui-border);background:var(--ui-panel)}"
        ".ui-bottom-item{flex:1;flex-direction:column;justify-content:center;gap:0;min-height:64px;padding:8px 0;text-align:center}"
        "@media not all and (max-width:960px){.ui-rail{display:flex}.ui-bottom-nav{display:none}.ui-rail-item{justify-content:center;padding:0}"
        ".ui-rail-label{position:absolute;width:1px;height:1px;margin:-1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}}"
        "@media not all and (max-width:1200px){.ui-rail{width:256px}.ui-rail-item{justify-content:flex-start;padding:0 16px}"
        ".ui-rail-label{position:static;width:auto;height:auto;margin:0;overflow:visible;clip-path:none;white-space:normal}}"
        "@media(max-height:480px){.ui-shell{height:auto;min-height:100dvh}.ui-shell-body{min-height:240px}.ui-shell-main{overflow:visible}}"
        "@media(prefers-reduced-motion:reduce){.ui-shell-main{scroll-behavior:auto}}"
        "}"
    ),
    "tokens.css": r""":root{--ui-bg:#0d1117;--ui-panel:#101820;--ui-fg:#d1f7c4;--ui-muted:#8b949e;--ui-border:#58a6ff;--ui-accent:#7ee787;--ui-danger:#f85149;--ui-radius:0;--ui-text:16px;--ui-space:1rem;--ui-max:960px;--ui-font:Meiryo,メイリオ,sans-serif;--ui-font-mono:ui-monospace,SFMono-Regular,Menlo,Monaco,Consolas,"Liberation Mono","Courier New",monospace}
""",
    "base.css": r"""@layer base{*{box-sizing:border-box}body{margin:0;background:var(--ui-bg);color:var(--ui-fg);font:var(--ui-text)/1.6 var(--ui-font)}pre,code,kbd,samp{font-family:var(--ui-font-mono)!important}.ui-page{max-width:var(--ui-max);margin:auto;padding:var(--ui-space)}.ui-title,.ui-card{overflow-wrap:anywhere}.ui-title{text-wrap:balance}a{color:inherit}.ui-print-only{display:none}@media print{body{background:#fff;color:#000}.ui-page{max-width:none;padding:0}.ui-no-print{display:none}.ui-print-only{display:block}a{text-decoration:none}}@media(prefers-reduced-motion:reduce){*,::before,::after{animation-duration:.01ms!important;animation-iteration-count:1!important;transition-duration:.01ms!important;scroll-behavior:auto!important}}}""",
    "components.css": r"""@layer components{.ui-panel,.ui-card,.ui-output{background:var(--ui-panel);border:1px solid var(--ui-border)}.ui-panel,.ui-card{padding:var(--ui-space);margin:var(--ui-space) 0;border-radius:var(--ui-radius)}.ui-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:.75rem}.ui-tag{display:inline-block;border:1px solid var(--ui-border);padding:.1rem .4rem}.ui-button,.ui-input,.ui-elements button,.ui-elements select,.ui-elements textarea,.ui-elements input:not([type=checkbox],[type=radio],[type=range],[type=color],[type=file]){font:inherit;background:var(--ui-panel);color:var(--ui-fg);border:1px solid var(--ui-border);padding:8px;border-radius:var(--ui-radius)}.ui-button,.ui-elements button{cursor:pointer}.ui-button[aria-current=page]{border-color:var(--ui-accent);font-weight:700}.ui-button:hover,.ui-elements button:hover{border-color:var(--ui-accent)}.ui-button:disabled,.ui-elements button:disabled{opacity:.4;cursor:default}.ui-elements input[type=range],.ui-elements input[type=checkbox],.ui-elements input[type=radio]{accent-color:var(--ui-accent)}.ui-elements label{color:var(--ui-muted)}.ui-muted{color:var(--ui-muted)}.ui-back{margin:0 0 8px;font-size:.875rem}.ui-back .ui-links{margin:0}.ui-back a{color:var(--ui-muted);text-decoration:none}.ui-back a:hover,.ui-back a:focus-visible{color:var(--ui-accent);text-decoration:underline}.ui-output{font:inherit;white-space:pre-wrap;overflow:auto;color:var(--ui-fg);border-radius:4px;padding:.75rem}pre code,.ui-output code{font-family:inherit;color:inherit}pre.ui-output code{background:transparent}@media(max-width:600px){.ui-page{padding:.75rem}.ui-grid{grid-template-columns:minmax(0,1fr)}.ui-card,.ui-panel{margin:.75rem 0;padding:.75rem}}.ui-lightbox{border:1px solid var(--ui-border);background:var(--ui-panel);color:var(--ui-fg);padding:1rem;max-width:min(96vw,960px);max-height:96vh;border-radius:var(--ui-radius)}.ui-lightbox::backdrop{background:rgba(0,0,0,.72)}.ui-lightbox img{display:block;max-width:100%;max-height:calc(96vh - 8rem);margin:auto}.ui-lightbox-bar{display:flex;gap:.5rem;justify-content:space-between;margin-top:.75rem}body:has(.ui-lightbox[open]){overflow:hidden}.ui-table,.ui-elements table{border-collapse:collapse;width:100%}.ui-table th,.ui-table td,.ui-elements th,.ui-elements td{border-bottom:1px solid var(--ui-border);padding:.25rem .5rem;text-align:left;vertical-align:top;overflow-wrap:anywhere}.ui-table th,.ui-elements th{color:var(--ui-muted);font-weight:500}.ui-table caption,.ui-elements caption{text-align:left;color:var(--ui-muted);padding:.25rem 0}.ui-pass{color:var(--ui-accent)}.ui-fail{color:var(--ui-danger)}.ui-changed{background:color-mix(in srgb,var(--ui-accent) 18%,transparent)}.ui-tag.ui-pass{border-color:var(--ui-accent)}.ui-tag.ui-fail{border-color:var(--ui-danger)}}
body[data-ui-labels=words] [data-ui-word]{font-size:0}[data-ui-labels=words] [data-ui-word]::after{content:attr(data-ui-word);font-size:14px}[data-ui-group]~[data-ui-group]{border-top:1px dashed var(--ui-border);padding-top:8px}""",
    "shared.css": r"""@layer components{.ui-visually-hidden{position:absolute;width:1px;height:1px;margin:-1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap;border:0}:where([class^="ui-"],[class*=" ui-"],[class^="ui-"] *,[class*=" ui-"] *):focus-visible{outline:2px solid var(--ui-accent);outline-offset:2px}.ui-tool h3{margin:24px 0 8px}}""",
    "matrix.css": r"""@layer components{.ui-matrix:has(>section:target)>section:not(:target){display:none}.ui-matrix>section{scroll-margin-top:16px}.ui-matrix-tiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(var(--ui-matrix-col,160px),1fr));gap:var(--ui-matrix-gap,8px);padding:0;list-style:none}.ui-matrix-tiles li{border:1px solid var(--ui-border);padding:var(--ui-matrix-pad,8px);font-size:.8rem;overflow-wrap:anywhere}.ui-matrix-tiles img{display:block;width:100%;height:auto;margin:var(--ui-matrix-pad,8px) 0;background:#fff}.ui-matrix-tiles .is-missing{border-style:dashed;color:var(--ui-muted)}.ui-matrix-tiles .is-fail{outline:2px solid var(--ui-danger)}.ui-matrix-tiles .is-reference{outline:2px solid var(--ui-accent)}.ui-matrix-page>nav{display:flex;flex-wrap:wrap;gap:8px;margin:16px 0}.ui-matrix-page>nav .ui-button{white-space:nowrap;text-decoration:none}.ui-matrix a{overflow-wrap:anywhere}}
""",
    "repository-diagnostics.css": r""".repo-diagnostics{box-sizing:border-box;border:1px solid var(--ui-border,#c9c9cf);border-radius:1rem;padding:1.25rem;background:var(--ui-panel,#fff);color:var(--ui-fg,#222)}.repo-diagnostics h2{margin:0 0 .75rem;font-size:1.25rem}.repo-diagnostics__commit{overflow-wrap:anywhere}.repo-diagnostics__measurements{display:grid;grid-template-columns:minmax(8rem,1fr) 1fr;gap:.45rem 1rem;margin:1rem 0 0}.repo-diagnostics__measurements dt,.repo-diagnostics__measurements dd{margin:0}.repo-diagnostics__measurements dd{font-variant-numeric:tabular-nums}@media(max-width:600px){.repo-diagnostics__measurements{grid-template-columns:1fr}.repo-diagnostics__measurements dd{margin-bottom:.35rem}}
""",
    "stub.css": r"""@layer components{
.stub-shell{display:grid;gap:1rem}
/* Keep title/description and metadata side-by-side when space permits; wrap rather than compress either region. */
.stub-header{display:flex;align-items:flex-start;justify-content:space-between;gap:1rem;flex-wrap:wrap}
.stub-toolbar{display:flex;gap:.5rem;flex-wrap:wrap}
.stub-toolbar fieldset{display:flex;gap:.5rem;align-items:end;flex-wrap:wrap;width:100%;border:0;padding:0;margin:0}
.stub-toolbar label{display:block}
.stub-toolbar .ui-input{flex:1 1 16rem}
.stub-status{margin:.75rem 0 0}
.stub-meta{display:flex;gap:.5rem;flex-wrap:wrap;margin:.75rem 0}
/* Primary result pane + secondary evidence/history sidebar. */
.stub-workspace{display:grid;grid-template-columns:minmax(0,1fr) minmax(16rem,.45fr);gap:1rem}
.stub-result,.stub-evidence,.stub-history{min-width:0}
.stub-actions{display:flex;gap:.5rem;flex-wrap:wrap;margin-top:.75rem;padding-top:.75rem;border-top:1px solid var(--ui-border)}
.stub-endpoint{overflow-wrap:anywhere}
@media(max-width:960px){.stub-workspace{grid-template-columns:1fr}.stub-header{display:block}}
}""",
    "themes/github-like.css": r"""/* GitHub-like prioritizes familiar light GitHub visual cues while remaining a generic light theme. */
@layer theme{
body[data-ui-theme="github-like"]{
  color-scheme:light;
  background:#ffffff;
  color:#1f2328;
  --ui-bg:#ffffff;
  --ui-panel:#f6f8fa;
  --ui-fg:#1f2328;
  --ui-muted:#59636e;
  --ui-border:#d0d7de;
  --ui-accent:#0969da;
  --ui-danger:#cf222e;
}
body[data-ui-theme="github-like"] .ui-panel,
body[data-ui-theme="github-like"] .ui-card{
  background:var(--ui-panel);
  color:var(--ui-fg);
  border-radius:.375rem;
  box-shadow:none;
}
body[data-ui-theme="github-like"] .ui-button,
body[data-ui-theme="github-like"] .ui-input{
  background:#ffffff;
  color:var(--ui-fg);
}
body[data-ui-theme="github-like"] .ui-title{
  border-bottom:1px solid var(--ui-border);
  padding-bottom:.5rem;
}
body[data-ui-theme="github-like"] .ui-tag{
  border-radius:999px;
  color:var(--ui-accent);
}
}
""",
    "themes/terminal.css": r"""/* terminal: glyphs for the token-only terminal palettes in tokens.css (# titles, [tags], output a step darker while the page is dark). */
@layer theme{body[data-ui-theme="terminal"] .ui-title::before{content:"# ";color:var(--ui-accent)}body[data-ui-theme="terminal"] .ui-tag:not(.ui-pass,.ui-fail)::before{content:"["}body[data-ui-theme="terminal"] .ui-tag:not(.ui-pass,.ui-fail)::after{content:"]"}body[data-ui-theme="terminal"] .ui-button:hover{border-color:var(--ui-accent)}body[data-ui-theme="terminal"] .ui-output{border-radius:0}body[data-ui-theme="terminal"] .ui-output:not([data-ui-ground]){background:light-dark(var(--ui-panel),#05080a)}body[data-ui-theme="terminal"] .ui-panel,body[data-ui-theme="terminal"] .ui-card{box-shadow:none}}""",
    "themes/modern.css": r"""@layer theme{body[data-ui-theme="modern"]{color-scheme:dark;--ui-danger:#f85149}body[data-ui-theme="modern"] .ui-title::before,body[data-ui-theme="modern"] .ui-card>h2::before{content:"> ";color:var(--ui-accent)}body[data-ui-theme="modern"] .ui-panel,body[data-ui-theme="modern"] .ui-card{background:var(--ui-panel);box-shadow:4px 4px 0 rgba(88,166,255,.16)}body[data-ui-theme="modern"] .ui-tag:not(.ui-pass,.ui-fail)::before{content:"#";color:var(--ui-accent)}}""",
}
_CSS["parts.css"] = (
    # 🧱 the page blocks that began as ui-mock pictures: HTML's own details, popover, checkbox and scroll-snap, no script
    "@layer components{.ui-accordion{margin:16px 0;border:thin solid var(--ui-border);border-radius:8px}.ui-accordion>details+details{border-top:thin solid var(--ui-border)}"
    ".ui-accordion summary{padding:16px!important;list-style-position:inside;min-block-size:24px;cursor:pointer;font-weight:600;overflow-wrap:anywhere}.ui-accordion>details>div{padding:0 16px 8px;overflow-x:auto}.ui-accordion>details>div>:first-child{margin-top:0}"
    # ☑️ counted by CSS after the rows (✓ ones of all), so a tick updates it with no script
    ".ui-checklist{display:flex;flex-direction:column;margin:16px 0;counter-reset:ui-all ui-done}.ui-checklist>.ui-list{margin:0;order:1}"
    ".ui-checklist-head{margin:0 0 8px;overflow-wrap:anywhere}.ui-checklist::after{content:'☑ ' counter(ui-done) ' / ' counter(ui-all);content:'☑ ' counter(ui-done) ' / ' counter(ui-all)/'';align-self:flex-end;order:2;color:var(--ui-muted);padding:8px 0 0}"
    ".ui-checklist li{counter-increment:ui-all}.ui-checklist li:has(:checked){counter-increment:ui-all ui-done}"
    ".ui-checklist label{cursor:pointer}.ui-checklist input{flex:none;inline-size:24px;block-size:24px;margin:0;accent-color:var(--ui-accent)}"
    ".ui-gallery{margin:16px 0;overflow-x:auto;overscroll-behavior-x:contain;scroll-snap-type:x proximity;scrollbar-width:thin}.ui-gallery:focus-visible{outline:2px solid var(--ui-accent);outline-offset:-2px}"
    ".ui-gallery>ul{display:flex;gap:16px;margin:0;padding:8px 8px 16px;list-style:none}.ui-gallery>ul>li{display:flex;flex:0 0 min(208px,80%);min-inline-size:0;scroll-snap-align:center}.ui-gallery[data-ui-look~=wide]>ul>li{flex-basis:min(480px,88%)}"
    ".ui-gallery-card{display:flex;flex:1;flex-direction:column;gap:8px;min-width:0;padding:16px;border:thin solid var(--ui-border);border-radius:8px;background:var(--ui-panel);color:inherit;text-decoration:none;overflow-wrap:anywhere}"
    ".ui-gallery-card>small{color:var(--ui-muted)}.ui-gallery-art{font-size:2.5rem;line-height:1.25}.ui-gallery-card>img{inline-size:100%;aspect-ratio:16/9;object-fit:contain}.ui-gallery[data-ui-look~=wide]>ul>li>.ui-gallery-card>img{aspect-ratio:auto;height:auto;max-block-size:80dvh}"
    # 🧩 a card's blocks: what is wider than the card scrolls in it; the card breaks any word, its tables and code do not
    ".ui-gallery-card>div{min-inline-size:0;overflow-x:auto;overflow-wrap:break-word}.ui-gallery-card>div>:first-child{margin-top:0}.ui-gallery-card>div>:last-child{margin-bottom:0}.ui-gallery-card img{max-inline-size:100%;height:auto}"
    "a.ui-gallery-card:hover,a.ui-gallery-card:focus-visible{border-color:var(--ui-accent)}a.ui-gallery-card>b::after,.ui-gallery-card>b>a::after{content:' ›';content:' ›'/''}"
    ".ui-bubbles{display:flex;flex-direction:column;gap:16px;margin:16px 0;padding:0;list-style:none}.ui-bubbles>li{position:relative;max-inline-size:80%;align-self:flex-start;overflow-wrap:anywhere}"
    ".ui-bubbles>li>p{margin:0;padding:8px 16px;border:thin solid var(--ui-border);border-radius:16px 16px 16px 0;background:var(--ui-panel);white-space:pre-line}.ui-bubbles small{color:var(--ui-muted)}"
    ".ui-bubbles>[data-ui-mine]{align-self:flex-end}.ui-bubbles>[data-ui-mine]>small{display:block;text-align:end}.ui-bubbles>[data-ui-mine]>p{border-color:var(--ui-accent);border-radius:16px 16px 0}"
    ".ui-bubbles>li>span{position:absolute;inset:auto -8px -16px auto;padding:0 8px;border:thin solid var(--ui-border);border-radius:16px;background:var(--ui-bg)}.ui-bubbles>[data-ui-mine]>span{inset:auto auto -16px -8px}"
    ".ui-rule{margin:24px 0}p.ui-rule{display:flex;align-items:center;gap:16px;color:var(--ui-muted)}.ui-rule>span{min-width:0;overflow-wrap:anywhere}"
    "p.ui-rule::before,p.ui-rule::after{content:'';flex:1;border-top:thin solid var(--ui-border)}hr.ui-rule{border:0;border-top:thin solid var(--ui-border)}"
    ".ui-dialog{box-sizing:border-box;inline-size:min(560px,100% - 32px);max-block-size:80dvh;overflow:auto;overscroll-behavior:contain;padding:0 16px 16px;color:var(--ui-fg);background:var(--ui-bg);border:thin solid var(--ui-border);border-radius:16px}"
    ".ui-dialog::backdrop{background:rgb(0 0 0/.4)}.ui-dialog-head{position:sticky;inset-block-start:0;z-index:1;display:flex;align-items:center;justify-content:space-between;gap:16px;margin:0 -16px;padding:16px 16px 8px;background:var(--ui-bg);overflow-wrap:anywhere}"
    ".ui-button[popovertarget^=ui-dialog-]{min-inline-size:48px;min-block-size:48px}.ui-button:has(+.ui-dialog){margin:8px 8px 8px 0}"
    ".ui-screen{box-sizing:border-box;max-inline-size:100%;margin:16px 0;overflow:clip;border:thin solid var(--ui-border);border-radius:8px;background:var(--ui-bg)}"
    ".ui-screen[data-ui-frame=phone]{inline-size:384px;margin-inline:auto;border-width:8px;border-radius:32px}.ui-screen-bar{display:flex;align-items:center;gap:8px;margin:0;padding:8px 16px;border-bottom:thin solid var(--ui-border);background:var(--ui-panel);overflow-wrap:anywhere}"
    ".ui-screen-bar>span{color:var(--ui-muted)}.ui-screen[data-ui-frame=phone]>.ui-screen-bar{justify-content:center}.ui-screen[data-ui-frame=browser]>.ui-screen-bar>b{flex:1;padding:0 16px;border:thin solid var(--ui-border);border-radius:16px;font-weight:400}"
    ".ui-screen-body{padding:0 16px;overflow-x:auto}"
    # 🔘 both panels say their state; :has() (else, and in print, both stay) keeps the one that holds and drops the word the switch already shows
    ".ui-toggle{margin:16px 0;border:thin solid var(--ui-border);border-radius:8px}.ui-toggle-row{display:flex;flex-wrap:wrap;align-items:center;column-gap:16px;padding:0 16px}"
    ".ui-toggle-row>.ui-switch{min-height:48px;max-inline-size:100%;overflow-wrap:anywhere}.ui-toggle-row>.ui-switch>span{min-inline-size:0}.ui-toggle-row .ui-switch-state{flex:none}.ui-toggle-row>small{min-width:0;padding:8px 0;overflow-wrap:anywhere;color:var(--ui-muted)}"
    ".ui-toggle-panel{padding:0 16px 8px;border-top:thin solid var(--ui-border);overflow-x:auto}.ui-toggle-state{margin:8px 0 0}"
    "@media screen{.ui-toggle:has(>.ui-toggle-row>.ui-switch>:checked)>[data-ui-state=off],.ui-toggle:not(:has(>.ui-toggle-row>.ui-switch>:checked))>[data-ui-state=on],"
    ".ui-toggle:has(>.ui-toggle-row)>.ui-toggle-panel>.ui-toggle-state{display:none}}"
    # 🏷️ the chips show only where :has() can act on them. A row left out stays in the page, hidden and flat (WebKit loses a counter when display changes), and is not counted: the count, last in the page, is drawn beside the name
    ".ui-filter{display:grid;grid-template-columns:minmax(0,1fr) auto;column-gap:16px;margin:16px 0;counter-reset:ui-shown}.ui-filter>*{grid-column:1/-1;margin:0}.ui-filter-head{overflow-wrap:anywhere}.ui-filter>.ui-filter-head{grid-column:1}.ui-filter li{counter-increment:ui-shown}"
    # the first row shown need not be the first row: every row has its line, and the first one's is clipped away
    ".ui-filter>.ui-list{overflow:clip}.ui-filter>.ui-list>li{margin-top:-1px;border-top:thin solid var(--ui-border)}.ui-filter .ui-list-row:focus-visible{outline-offset:-2px}"
    ".ui-filter-chips{display:none;gap:8px;padding:8px 2px;overflow-x:auto;overscroll-behavior-x:contain;scrollbar-width:thin}.ui-filter:has(>.ui-list)>.ui-filter-chips{display:flex}"
    ".ui-filter-chips>label{display:flex;flex:none;align-items:center;gap:8px;box-sizing:border-box;min-block-size:48px;padding:0 16px;border:thin solid var(--ui-border);border-radius:24px;cursor:pointer}"
    ".ui-filter-chips input{inline-size:16px;block-size:16px;margin:0;accent-color:var(--ui-accent)}.ui-filter-chips>label:has(:checked){border-color:var(--ui-accent);background:var(--ui-panel);font-weight:600}"
    ".ui-filter>.ui-filter-count{grid-area:1/2}.ui-filter-count{color:var(--ui-muted);font-variant-numeric:tabular-nums}.ui-filter-count::before{content:counter(ui-shown)}"
    ".ui-filter-none{display:none;padding:16px;border:thin dashed var(--ui-border);border-radius:8px;text-align:center}"
    ".ui-filter:has([data-ui-none]:checked):not(:has([value]:not([data-ui-none]):checked))>.ui-filter-none{display:block}"
    ".ui-filter:has([data-ui-none]:checked):not(:has([value]:not([data-ui-none]):checked))>.ui-list{visibility:hidden}"
    ".ui-filter:has(input:not([value='0']):checked)>.ui-list>li{visibility:hidden;block-size:0;overflow:clip;counter-increment:none}"
    + "".join(f".ui-filter:has([value='{k}']:checked)>.ui-list>[data-ui-tags~='{k}']{{visibility:visible;block-size:auto;overflow:visible;counter-increment:ui-shown}}" for k in range(1, 9)) +
    # 🧭 nav: one row that scrolls sideways; the page (or place) you are at is bold with a thick edge. sticky keeps it at the top, and a #link's target clear of it
    ".ui-navbar{margin:16px 0;overflow-x:auto;overscroll-behavior-x:contain;scrollbar-width:thin;border:thin solid var(--ui-border);border-radius:8px;background:var(--ui-panel)}.ui-navbar>ul{display:flex;margin:0;padding:0;list-style:none}.ui-navbar li{flex:none}"
    ".ui-navbar a{box-sizing:border-box;display:flex;align-items:center;justify-content:center;gap:8px;min-inline-size:48px;min-block-size:48px;padding:8px 16px;color:inherit;text-decoration:none;white-space:nowrap}"
    ".ui-navbar a[aria-current]{padding-block-end:4px;border-block-end:4px solid var(--ui-accent);font-weight:700;scroll-initial-target:nearest}.ui-navbar a[href]:hover{text-decoration:underline}.ui-navbar a:focus-visible{outline-offset:-4px}"
    ".ui-navbar[data-ui-look~=sticky]{position:sticky;inset-block-start:0;z-index:2}:root:has(.ui-navbar[data-ui-look~=sticky]){scroll-padding-block-start:72px}"
    # ☰ menu: a popover beside its button (its implicit anchor); a browser without anchor positioning centers it. Half the screen at most, so it fits above or below
    ".ui-button[popovertarget^=ui-menu-]{min-inline-size:48px;min-block-size:48px;padding:8px 16px}.ui-button[popovertarget^=ui-menu-]::after{content:' ▾';content:' ▾'/''}"
    ".ui-menu{box-sizing:border-box;inline-size:min(320px,100vw - 32px);max-block-size:calc(50dvh - 40px);overflow:auto;overscroll-behavior:contain;padding:0;color:var(--ui-fg);background:var(--ui-bg);border:thin solid var(--ui-border);border-radius:8px}.ui-menu>.ui-list{margin:0;border:0}"
    "@supports(position-area:block-end){.ui-menu{position-anchor:auto;inset:auto;margin:8px 0;position-area:block-end span-inline-end;position-try-fallbacks:flip-block,flip-inline,flip-block flip-inline,block-end span-all,block-start span-all}}"
    # 📖 pager: the parts before and after in a series, half each; up is a row of its own
    ".ui-series{display:flex;flex-wrap:wrap;gap:8px;margin:24px 0}.ui-series>a{box-sizing:border-box;flex:0 1 calc(50% - 4px);display:flex;flex-direction:column;justify-content:center;min-width:0;min-block-size:48px;padding:8px 16px;border:thin solid var(--ui-border);border-radius:8px;color:inherit;text-decoration:none;overflow-wrap:anywhere}"
    ".ui-series small{color:var(--ui-muted)}.ui-series>a[rel=next]{margin-inline-start:auto;text-align:end}.ui-series>a:not([rel]){flex-basis:100%;text-align:center}.ui-series>a:is(:hover,:focus-visible){border-color:var(--ui-accent);background:var(--ui-panel)}"
    # 🔍 search: a GET form to another site; it says where the words go before the button
    ".ui-search{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:8px;margin:16px 0}.ui-search>label{display:grid;gap:8px;min-width:0;font-weight:600;overflow-wrap:anywhere}.ui-search>small{grid-area:2/1/auto/-1;color:var(--ui-muted);overflow-wrap:anywhere}"
    ".ui-search .ui-input{box-sizing:border-box;inline-size:100%;min-width:0;min-block-size:48px;font-size:max(1rem,16px);font-weight:400}.ui-search>.ui-button{grid-area:1/2;align-self:end;min-inline-size:48px;min-block-size:48px;padding:8px 16px}"
    ".ui-links[data-ui-look~=buttons]{display:flex;flex-wrap:wrap;gap:8px}.ui-links[data-ui-look~=buttons]>a{display:inline-flex;align-items:center;box-sizing:border-box;max-inline-size:100%;min-block-size:48px;padding:8px 16px;overflow-wrap:anywhere;border:thin solid var(--ui-accent);border-radius:8px;color:inherit;text-decoration:none;font-weight:600}"
    ".ui-links[data-ui-look~=buttons]>a:hover,.ui-links[data-ui-look~=buttons]>a:focus-visible{background:var(--ui-panel);text-decoration:underline}"
    # tabs_css() is in no layer, so what differs from it is !important too
    ".ui-tabs[data-ui-look~=segments]>.ui-tab-row .ui-tab{margin:0 -1px 8px 0!important;border-radius:0!important}.ui-tabs[data-ui-look~=segments]>.ui-tab-row .ui-tab-input:checked+.ui-tab{font-weight:700}"
    # 🎨 look wins over the block's own ground and edge and over a theme's (a later layer), so it is !important
    ":is(.ui-tabs,.ui-links):is([data-ui-look~=strong],[data-ui-look~=shadow]){padding:16px}"
    "[data-ui-look~=clear]:not(.ui-dialog,[data-ui-look~=sticky]),.ui-gallery[data-ui-look~=clear] .ui-gallery-card,.ui-screen[data-ui-look~=clear]>.ui-screen-bar{background:transparent!important}"
    "[data-ui-look~=strong]:not(.ui-gallery),.ui-gallery[data-ui-look~=strong] .ui-gallery-card{border:.25rem solid var(--ui-accent)!important}"
    "[data-ui-look~=shadow]:not(.ui-gallery),.ui-gallery[data-ui-look~=shadow] .ui-gallery-card{box-shadow:0 8px 24px color-mix(in srgb,var(--ui-fg) 32%,transparent)!important}"
    ".ui-gallery[data-ui-look~=shadow]>ul{padding:16px 24px 40px}"
    "@media(forced-colors:active){[data-ui-look~=shadow]{outline:thin solid CanvasText}}}")
_CSS["records.css"] = ("@layer components{.ui-records table.ui-table{margin:8px 0}.ui-records .ui-table th,.ui-records .ui-table td{border:thin solid var(--ui-border);padding:8px}"
                       ".ui-records .ui-table caption{font-weight:600;padding:8px 0}.ui-stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:8px;margin:8px 0}"
                       ".ui-stat .ui-stat-value{display:block;font-size:32px;line-height:40px}.ui-stat .ui-stat-label{display:block;color:var(--ui-muted)}.ui-stat .ui-stat-hint{display:block;font-size:.75rem;color:var(--ui-muted)}"
                       ".ui-records-bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:8px 0}.ui-records-bar .ui-input{flex:1 1 240px}.ui-records-io{display:inline-flex;gap:8px}.ui-records [data-ui-draft]{width:100%;box-sizing:border-box}"
                       ".ui-callout{border-left:8px solid var(--ui-border);padding:8px 16px;margin:8px 0;background:var(--ui-panel)}.ui-callout[data-tone=warn]{border-left-color:var(--ui-accent)}.ui-callout[data-tone=block]{border-left-color:var(--ui-danger)}"
                       # 👣 stepper: where a person is in a process. Done steps show ✓, the current one a thick ring and bold text (never colour alone).
                       ".ui-stepper{display:flex;gap:8px;margin:16px 0;padding:0;list-style:none;counter-reset:ui-step}"
                       ".ui-stepper li{flex:1;min-width:0;display:flex;flex-direction:column;align-items:center;gap:8px;text-align:center;overflow-wrap:anywhere;counter-increment:ui-step}"
                       ".ui-stepper li::before{content:counter(ui-step);display:grid;place-items:center;inline-size:32px;block-size:32px;border:thin solid currentColor;border-radius:50%}"
                       ".ui-stepper li[data-state=done]::before{content:'✓'}.ui-stepper li[aria-current]{font-weight:700}.ui-stepper li[aria-current]::before{border-width:.25rem}"
                       ".ui-stepper li>small{font-weight:400;color:var(--ui-muted)}"
                       # 📋 list: rows of an icon, a text and a small note; a row with href is one link at least 48px tall.
                       ".ui-list{margin:16px 0;padding:0;list-style:none;border:thin solid var(--ui-border);border-radius:8px}"
                       ".ui-list li+li{border-top:thin solid var(--ui-border)}"
                       ".ui-list-row{display:flex;align-items:center;gap:8px;min-block-size:48px;padding:8px 16px;color:inherit;text-decoration:none}"
                       ".ui-list-row>b{display:grid;place-items:center;flex:none;inline-size:32px;block-size:32px;border:thin solid var(--ui-border);border-radius:50%;font-weight:400}"
                       ".ui-list-row>span{flex:1;min-width:0;overflow-wrap:anywhere}.ui-list-row>small{flex:0 1 auto;min-width:0;max-inline-size:50%;overflow-wrap:anywhere;color:var(--ui-muted)}"
                       ".ui-list-row:has(>small):has(>.ui-list-value){flex-wrap:wrap}.ui-list-row:has(>small):has(>.ui-list-value)>span:not(.ui-list-value){flex-basis:50%}"   # 📱 three texts: a narrow row takes a second line
                       "a.ui-list-row::after{content:'›'}a.ui-list-row:hover,a.ui-list-row:focus-visible{background:var(--ui-panel)}"
                       ".ui-list-row>.ui-list-value{flex:none;max-inline-size:50%;text-align:end;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}"
                       # 🧭 breadcrumb: the way down to this page, a nav with an ordered list; › between the steps, the page itself bold (aria-current) and never a link.
                       ".ui-breadcrumb ol{display:flex;flex-wrap:wrap;column-gap:8px;margin:8px 0;padding:0;list-style:none}"
                       ".ui-breadcrumb li{display:flex;align-items:center;gap:8px;min-width:0;min-block-size:48px;overflow-wrap:anywhere}.ui-breadcrumb a{min-width:0;padding:16px 0}.ui-breadcrumb li+li::before{content:'›';color:var(--ui-muted)}"
                       ".ui-breadcrumb li[aria-current]{font-weight:700}"
                       # ⭐ rating: rows of a label, a standard <meter>, stars (decoration) and the value as text, so it reads without CSS.
                       ".ui-rating{display:grid;gap:8px;margin:16px 0;padding:0;list-style:none}"
                       ".ui-rating li{display:flex;flex-wrap:wrap;align-items:center;gap:8px 16px}.ui-rating label{display:flex;flex:1 1 160px;flex-wrap:wrap;align-items:center;gap:8px 16px;min-width:0}"
                       ".ui-rating label>span{flex:1 1 96px;min-width:0;overflow-wrap:anywhere}.ui-rating meter{flex:0 1 160px;min-width:0;block-size:16px}"
                       ".ui-rating b{font-weight:400}.ui-rating data{font-variant-numeric:tabular-nums}.ui-rating small{flex-basis:100%;color:var(--ui-muted)}"
                       ".ui-code{position:relative;margin:8px 0}.ui-code pre{margin:0;padding:16px;padding-right:112px;white-space:pre-wrap;overflow-wrap:anywhere}.ui-code [data-ui-copy]{position:absolute;top:8px;right:8px}"
                       ".ui-steps{display:grid;gap:16px}.ui-step[hidden]{display:none}.ui-step-head{display:flex;flex-wrap:wrap;gap:8px;align-items:center;justify-content:space-between}.ui-step-head h3{margin:0}"
                       ".ui-step[data-status=doing] [data-ui-status-tag]{border-style:dashed;color:var(--ui-accent)}.ui-step[data-status=pass] [data-ui-status-tag]{color:var(--ui-accent)}.ui-step[data-status=block] [data-ui-status-tag]{color:var(--ui-danger)}.ui-step[data-status=todo] [data-ui-status-tag]{color:var(--ui-muted)}.ui-step[data-status=hold] [data-ui-status-tag]{border-style:dashed}"
                       ".ui-facts{display:grid;grid-template-columns:minmax(96px,max-content) minmax(0,1fr);gap:8px 16px;margin:8px 0}.ui-facts dt{color:var(--ui-muted)}.ui-facts dd{margin:0;white-space:pre-line;overflow-wrap:anywhere}"
                       ".ui-step-record{display:grid;gap:8px;margin-top:8px}.ui-step-record h4{margin:0}"
                       ".ui-heading{display:flex;flex-wrap:wrap;gap:16px;align-items:flex-start;justify-content:space-between;margin:8px 0 16px}.ui-heading h1{margin:0}.ui-eyebrow{color:var(--ui-muted);font-size:.8rem;letter-spacing:.08em;text-transform:uppercase;margin:0 0 8px}.ui-heading-lead{margin:8px 0 0;color:var(--ui-muted)}.ui-chips{display:flex;flex-wrap:wrap;gap:8px;margin-top:8px}.ui-chips>*{border:thin solid var(--ui-border);border-radius:var(--ui-radius);padding:0 8px;color:var(--ui-fg);text-decoration:none}.ui-chips>a:hover{border-color:var(--ui-accent)}.ui-stamp{display:grid;gap:8px;min-width:160px;border:thin dashed var(--ui-border);border-radius:var(--ui-radius);padding:8px 16px;background:var(--ui-panel)}.ui-stamp b{font-size:1.25rem;color:var(--ui-accent)}.ui-stamp small{color:var(--ui-muted);white-space:pre-line}.ui-table tr[hidden]{display:none}"
                       "@media(max-width:600px){.ui-facts{grid-template-columns:1fr}.ui-code pre{padding-right:16px;padding-top:56px}}}")


_CSS_CORE = ("tokens.css", "base.css", "components.css")


def css_source(name: str) -> str:
    """One stylesheet source by name, e.g. ``tokens.css`` or ``themes/modern.css`` (raw text).

    ``tokens.css`` is the ``:root`` defaults plus one generated block per token-only theme (CANDIDATE_THEMES)."""
    try:
        text = _CSS[name]
    except KeyError:
        raise ValueError(f"unknown stylesheet: {name}") from None
    return text.rstrip("\n") + "\n" + _token_theme_css() if name == "tokens.css" else text


class _PageStyles(HTMLParser):
    """Read only ordinary, unconditional inline sheets in the head."""
    def __init__(self, head: str):
        super().__init__(convert_charrefs=False)
        self.sheets: list[str] = []
        self._inert = 0
        self._style = False
        self.feed(head)
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag in ("template", "noscript"):
            self._inert += 1
        self._style = tag == "style" and not attrs and not self._inert

    def handle_endtag(self, tag):
        if tag in ("template", "noscript") and self._inert:
            self._inert -= 1
        self._style = False

    def handle_data(self, data):
        if self._style:
            self.sheets.append(data)


def _css_once(css: str, held: Sequence[str] = ()) -> str:
    """``css`` with each stylesheet source (``_CSS``, e.g. ``shared.css``) at most once: its first copy kept, or none where ``held``
    (the page's ``<head>`` so far) already has it. Parts that each list ``shared.css`` then put it on a page once (#558, #559).
    The sheets built from fixed text count as sources too: the token themes, ``tabs_css()`` and page_fragment_css's own rules (#689)."""
    for text in (t.strip("\n") for t in (*_CSS.values(), _token_theme_css(), _TABS_CSS, _PAGE_FRAGMENT_CSS)):
        if text and text in css:
            keep = 0 if any(text in sheet for sheet in held) else css.index(text) + len(text)
            css = css[:keep] + css[keep:].replace(text, "")
    return css


def bundled_css() -> str:
    """Every stylesheet as one string, built in memory (nothing is written, there are no css/ files).

    ``render_document(css=bundled_css())`` gives a single-file page that works under every
    ``data-ui-theme``, so switching themes needs no stylesheet swap and no reload. Order is part
    of the contract: tokens, base and components, then the other top-level sources by name, then
    the themes by name; the ``@layer`` line fixes layer order whichever source comes first.
    """
    order = [*_CSS_CORE, *(n for n in sorted(_CSS) if "/" not in n and n not in _CSS_CORE),
             *(n for n in sorted(_CSS) if n.startswith("themes/"))]
    parts = ["@layer base,components,theme;\n"]
    for name in order:
        parts.append(f"/* css/{name} */\n{css_source(name).replace(chr(13) + chr(10), chr(10)).strip(chr(10))}\n")
    return "".join(parts)


AUTO_THEME = "auto"  # the :root (modern) palette, or github-like when the browser prefers light; tokens.css carries it


REGISTERED_THEMES: set[str] = set()  # consumers' palettes, registered by theme_css() in this process
_REGISTERED_THEME_CSS: dict[str, str] = {}  # their CSS, so page_document can embed a brand it was told about


def _theme_name(theme: Any) -> bool:
    """A theme the page may name: one of ours, ``auto``, or a consumer's own registered with ``theme_css``."""
    return isinstance(theme, str) and (theme in THEMES or theme in CANDIDATE_THEMES or theme == AUTO_THEME
                                       or theme in REGISTERED_THEMES)


def core_css(theme: str = "modern") -> str:
    """The small bundle for a consumer's report page: tokens, base, components and one theme (about 4 KB),
    against ``bundled_css()``'s every stylesheet (tens of KB). ``theme`` is a ``themes/<name>.css`` source or a
    ``CANDIDATE_THEMES`` palette (those live in tokens.css already); ``render_document(theme=...)`` must name
    the same theme for it to apply."""
    source = f"themes/{theme}.css"
    if source not in _CSS and theme not in CANDIDATE_THEMES and theme != AUTO_THEME:
        raise ValueError(f"unknown theme: {theme!r}")
    order = [*_CSS_CORE, *([source] if source in _CSS else [])]
    parts = ["@layer base,components,theme;\n"]
    for name in order:
        parts.append(f"/* css/{name} */\n{css_source(name).replace(chr(13) + chr(10), chr(10)).strip(chr(10))}\n")
    return "".join(parts)


def source_commit() -> str | None:
    """The git commit this module came from: pip's install record when installed from git (the consumers' pinned
    dependency), else the checkout's HEAD when run from the repository, else None. Stdlib only, no subprocess."""
    commit = installed_commit()
    if commit:
        return commit
    git = Path(__file__).resolve().parent / ".git"
    try:
        head = (git / "HEAD").read_text(encoding="utf-8").strip()
        if head.startswith("ref: "):
            ref = head[5:]
            if (git / ref).is_file():
                head = (git / ref).read_text(encoding="utf-8").strip()
            else:
                head = next((line.split()[0] for line in (git / "packed-refs").read_text(encoding="utf-8").splitlines()
                             if line.endswith(" " + ref)), "")
        return head if re.fullmatch(r"[0-9a-f]{40}", head) else None
    except OSError:
        return None


BUNDLE_SCHEMA = "pswb-bundle/1"
_BUNDLE_HEADER = re.compile(r"^/\* (pswb-bundle/\d+) commit=([0-9a-f]{40}|unknown) sha256=([0-9a-f]{64}) ([^\n]*)\*/\n")


def bundle_css(*, theme: str | None = "modern", brand: tuple[str, dict[str, str]] | None = None, extra_css: str = "",
               layouts: Any = None) -> str:
    """The stylesheet a consumer ships: ``core_css(theme)``, then the consumer's own palette (``theme_css``), then
    switchable layout presets (``layout_presets_css``; ``EXAMPLES["page-layouts"]`` or the consumer's own), then its
    layout rules. ``brand`` is ``(name, tokens)``; render the pages with ``theme=name`` so the palette applies.
    ``theme=None`` leaves the core out, for a second sheet loaded after the first."""
    body = core_css(theme) if theme is not None else ""
    if brand is not None:
        body += theme_css(*brand)
    if layouts is not None:
        body += layout_presets_css(layouts)
    return body + extra_css


def write_bundle(path: Path | str, *, theme: str | None = "modern", brand: tuple[str, dict[str, str]] | None = None,
                 extra_css: str = "", layouts: Any = None, note: str = "") -> dict[str, str]:
    """Write ``bundle_css(...)`` to ``path`` under a one-line provenance header (schema, this module's commit, the
    sha256 of the body, ``note``). The file is meant to be committed, so stdlib-only consumers can serve it without
    pysaiyanweboo installed; ``check_bundle`` with the same arguments says when it is stale. Returns the header fields."""
    body = bundle_css(theme=theme, brand=brand, extra_css=extra_css, layouts=layouts)
    if "*/" in note or "\n" in note:
        raise ValueError("note must be one line without */")
    fields = {"schema": BUNDLE_SCHEMA, "commit": source_commit() or "unknown",
              "sha256": hashlib.sha256(body.encode("utf-8")).hexdigest(), "note": note}
    text = f"/* {fields['schema']} commit={fields['commit']} sha256={fields['sha256']} {note}*/\n" + body
    Path(path).write_text(text, encoding="utf-8")
    return fields


def check_bundle(path: Path | str, *, theme: str | None = "modern", brand: tuple[str, dict[str, str]] | None = None,
                 extra_css: str = "", layouts: Any = None) -> list[str]:
    """Problems with a committed bundle (empty when it is current): missing, no header, body edited by hand
    (sha256), or stale against ``bundle_css(...)`` from this module (including a moved pin)."""
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return [f"{path}: {exc.strerror or exc}"]
    match = _BUNDLE_HEADER.match(text)
    if not match:
        return [f"{path}: no {BUNDLE_SCHEMA} header; run write_bundle"]
    body = text[match.end():]
    problems = []
    if hashlib.sha256(body.encode("utf-8")).hexdigest() != match.group(3):
        problems.append(f"{path}: body does not match its sha256 (edited by hand?)")
    if body != bundle_css(theme=theme, brand=brand, extra_css=extra_css, layouts=layouts):
        problems.append(f"{path}: stale against pysaiyanweboo {(source_commit() or 'unknown')[:8]} (header commit {match.group(2)[:8]}); run write_bundle")
    return problems


def _require_local_script_path(value: str, *, label: str) -> None:
    # Check before urlsplit, which strips some whitespace/control characters.
    # Browsers also treat backslashes as slashes in HTTP(S) URL references.
    if (not value or any(ord(char) <= 32 or ord(char) == 127 for char in value)
            or "\\" in value or "?" in value or "#" in value):
        raise ValueError(f"{label} must be a local path without whitespace, controls, backslashes, query or fragment")
    parsed = urlsplit(value)
    if parsed.scheme or parsed.netloc or value.startswith("//"):
        raise ValueError(f"{label} must be a local path; remote scripts are not supported")


_INTEGRITY = re.compile(r"(sha256|sha384|sha512)-([A-Za-z0-9+/]+={0,2})\Z")
_ALGORITHM_NAMES = {"sha256": "SHA-256", "sha384": "SHA-384", "sha512": "SHA-512"}


def sri(raw: bytes, algorithm: str = "sha384") -> str:
    """Subresource Integrity value (``sha384-...``) for exact bytes, for pinning a new asset."""
    if not isinstance(raw, bytes):
        raise TypeError("payload must be bytes")
    if algorithm not in _ALGORITHM_NAMES:
        raise ValueError("algorithm must be sha256, sha384 or sha512")
    return f"{algorithm}-" + base64.b64encode(hashlib.new(algorithm, raw).digest()).decode("ascii")


def _parse_integrity(integrity: str) -> tuple[str, bytes]:
    if isinstance(integrity, str) and re.fullmatch(r"[0-9a-f]{64}", integrity):
        return "sha256", bytes.fromhex(integrity)
    match = _INTEGRITY.match(integrity) if isinstance(integrity, str) else None
    if not match:
        raise ValueError("integrity must be 64 lowercase hex (SHA-256) or sha256-/sha384-/sha512- SRI")
    digest = base64.b64decode(match.group(2), validate=True)
    if len(digest) != hashlib.new(match.group(1)).digest_size:
        raise ValueError("integrity digest has the wrong length")
    return match.group(1), digest


def verify_pinned_asset(raw: bytes, integrity: str, *, max_bytes: int = _REMOTE_ASSET_MAX_BYTES,
                        label: str = "asset") -> bytes:
    """Return ``raw`` only if it matches ``integrity``; fail before any decoding, caching or execution.

    ``integrity`` is a 64-hex SHA-256 or an SRI value (``sha256-``/``sha384-``/``sha512-``),
    so the same pin serves the ``<script integrity>`` attribute and offline embedding.
    """
    algorithm, expected = _parse_integrity(integrity)
    if isinstance(max_bytes, bool) or not isinstance(max_bytes, int) or max_bytes < 1:
        raise ValueError("max_bytes must be a positive integer")
    if not isinstance(raw, bytes):
        raise TypeError(f"{label} payload must be bytes")
    if not raw:
        raise RuntimeError(f"{label}: empty body")
    if len(raw) > max_bytes:
        raise RuntimeError(f"{label} exceeds {max_bytes} byte limit")
    actual = hashlib.new(algorithm, raw).digest()
    if not hmac.compare_digest(actual, expected):
        shown = actual.hex() if algorithm == "sha256" else base64.b64encode(actual).decode("ascii")
        raise RuntimeError(f"{label} {_ALGORITHM_NAMES[algorithm]} mismatch: {shown}")
    return raw


def fetch_pinned_asset(url: str, integrity: str, *, max_bytes: int = _REMOTE_ASSET_MAX_BYTES,
                       timeout: float = 60.0, label: str | None = None) -> bytes:
    """Explicitly fetch fixed HTTPS bytes and verify them; never accept alternate or partial bytes.

    Rendering helpers do not call this. Consumers own caching of verified bytes and can
    re-check cached or local copies with verify_pinned_asset().
    """
    label = label or url
    _parse_integrity(integrity)
    if isinstance(max_bytes, bool) or not isinstance(max_bytes, int) or max_bytes < 1:
        raise ValueError("max_bytes must be a positive integer")
    if urlsplit(url).scheme != "https":
        raise ValueError("url must be https")
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("timeout must be finite and positive")
    request = urllib.request.Request(url, headers={"User-Agent": "PySaiyanWeBoo/1.0 (verified asset)"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status = response.status if hasattr(response, "status") else response.getcode()
            if status != 200:
                raise RuntimeError(f"{label} returned HTTP {status} for {url}")
            raw = response.read(max_bytes + 1)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"{label} request failed: HTTP {exc.code} {exc.reason}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"{label} request failed: {exc.reason}") from exc
    except (OSError, http.client.HTTPException) as exc:
        raise RuntimeError(f"{label} request failed: {exc}") from exc
    return verify_pinned_asset(raw, integrity, max_bytes=max_bytes, label=label)


def shared_scripts(asset_base: str, *, names: tuple[str, ...] = ("ui.js",)) -> tuple[str, ...]:
    """Link named local modules; callers own vendoring, exact pins and serving.

    This validates path syntax and known names, not file contents or provenance.
    """
    _require_local_script_path(asset_base, label="asset_base")
    if not names:
        raise ValueError("names must not be empty")
    unknown = sorted(set(names) - set(SHARED_SCRIPT_NAMES))
    if unknown:
        raise ValueError(f"unknown shared script: {', '.join(unknown)}")
    return tuple(f'{asset_base.rstrip("/")}/js/{name}' for name in names)



def module_asset(name: str = "ui.js") -> tuple[bytes, str]:
    """Return immutable bundled module bytes and the JavaScript MIME type."""
    if name != "ui.js":
        raise ValueError("unknown embedded module")
    return EMBEDDED_UI_JS.encode("utf-8"), "text/javascript; charset=utf-8"


def gif_recorder_document(*, title: str = "pysaiyanweboo GIF recorder") -> str:
    """A blank page carrying ``gif.js`` (``window.UiGif``) for a browser driver to build animated GIFs in.

    The driver opens it in a context of its own (no routes, no network), creates ``new UiGif.Recorder({width, height,
    caption})``, sends screenshots as base64 PNG with ``add([...])`` — the browser decodes, fits, zooms and captions
    them on a canvas — and reads the GIF back once with ``encodeBase64({colors, maxBytes, comment})``. Screenshots go
    in once each; pixels never come back. BrowserTestKit's ``evidence_gif.py`` is the reference driver."""
    return render_document(trusted_html="<main></main>" + classic_script(js_source("gif.js")), title=title, css="")


GIF_ORDERS = {"forward": "▶ 順再生", "reverse": "◀ 逆再生", "pingpong": "🔁 往復"}


def gif_frame_order(n: int, order: str = "forward") -> list[int]:
    """🔁 Frame indices for a playback order (#269 idea B): ``forward`` 0…n−1, ``reverse`` n−1…0, ``pingpong`` 0…n−1 and back n−2…1, so a
    looping GIF never shows an end twice in a row. gif.js's ``frameOrder`` gives the same."""
    if type(n) is not int or n < 0:
        raise ValueError("a frame count is a non-negative integer")
    if order not in GIF_ORDERS:
        raise ValueError(f"a GIF order is one of {', '.join(GIF_ORDERS)}")
    forward = list(range(n))
    return forward[::-1] if order == "reverse" else forward + forward[-2:0:-1] if order == "pingpong" else forward


def gif_maker_html(*, id: str = "gif", sizes: Sequence[str] = ("240x432", "320x240", "480x360", "640x480", "392x704"),
                   size: str = "480x360", delays: Sequence[int] = (200, 400, 600, 1000, 1500), delay: int = 600,
                   filename: str = "gif.gif", order: str = "forward", smear: bool = False, text_labels: bool = False) -> str:
    """🎞 Images → one looping GIF in the page (``text_labels`` adds words to the icon-only controls): 📂 pick images, 📐 a canvas size (``WxH``, the default ones multiples of 8),
    ⏱ a delay in ms, 🏷 the file name as a caption, 💨 a motion-smear transition inside the original delay between different composed frames,
    🔁 the playback ``order`` (▶ forward, ◀ reverse, 🔁 pingpong — #269 idea B),
    👆 a pointer over every frame (none, a finger emoji, an arrow or a callout with its 💬 words — presets of one overlay — or 🖼 the
    visitor's own picture) at X %, Y % of the picture, ▶ make, ⬇ save (``filename``). gif.js's ``UiGif.bindMaker`` binds it (on
    load, when the page carries gif.js — ``gif_maker_document`` does); nothing leaves the browser. Ids are ``{id}-files``,
    ``{id}-size``, ``{id}-delay``, ``{id}-names``, ``{id}-smear``, ``{id}-order``, ``{id}-pointer``, ``{id}-pointer-x``, ``{id}-pointer-y``,
    ``{id}-pointer-label``, ``{id}-pointer-file``, ``{id}-make``, ``{id}-save``, ``{id}-status`` and ``{id}-preview``."""
    key = _element_id(id)
    if type(text_labels) is not bool:
        raise ValueError("text_labels must be a boolean")
    if type(smear) is not bool:
        raise ValueError("smear must be a boolean")
    if order not in GIF_ORDERS:
        raise ValueError(f"a GIF order is one of {', '.join(GIF_ORDERS)}")
    if size not in sizes or delay not in delays or not all(re.fullmatch(r"[1-9]\d{1,3}x[1-9]\d{1,3}", s) for s in sizes):
        raise ValueError("sizes are WxH, delays ms, and the defaults are among them")
    if not all(type(d) is int and 20 <= d <= 60000 for d in delays):
        raise ValueError("a delay is 20..60000 ms")
    option = lambda value, label, chosen: f'<option value="{value}"{" selected" if chosen else ""}>{escape(label)}</option>'
    label = lambda icon, text: f"{icon} {text}" if text_labels else icon
    return (f'<div class="ui-gif-maker" data-ui-gif-maker data-ui-gif-unit="枚" data-ui-gif-empty="📂 画像を選んでください"'
            ' data-ui-gif-pointer-empty="🖼 指し示す画像を選んでください">'
            '<div class="ui-grid" data-ui-gif-workspace><section aria-label="画像と生成条件" data-ui-gif-controls style="min-width:0">'
            f'<div class="ui-studio-row"><label style="min-width:0;max-width:100%">{label("📂", "画像")} <input id="{key}-files" data-ui-gif="files" data-chrome-io="🖼 画像" type="file" accept="image/*" multiple style="max-width:{"100%" if text_labels else "calc(100% - 2em)"}"></label></div>'
            f'<div class="ui-studio-row"><label>{label("📐", "サイズ")} <select id="{key}-size" data-ui-gif="size">' + "".join(option(s, s.replace("x", "×") + " px", s == size) for s in sizes)
            + f'</select></label> <label>{label("⏱", "間隔")} <select id="{key}-delay" data-ui-gif="delay">' + "".join(option(d, f"{d} ms", d == delay) for d in delays)
            + f'</select></label> <label>🏷 <input id="{key}-names" data-ui-gif="names" type="checkbox"> ファイル名</label>'
            f' <label>💨 <input id="{key}-smear" data-ui-gif="smear" type="checkbox"{" checked" if smear else ""}> スミア</label></div>'
            f'<div class="ui-studio-row"><label>{label("🔁", "再生順")} <select id="{key}-order" data-ui-gif="order">' + "".join(option(o, GIF_ORDERS[o], o == order) for o in GIF_ORDERS)
            + f'</select></label> <label>{label("👆", "ポインタ")} <select id="{key}-pointer" data-ui-gif="pointer">'
            + "".join(option(k, v, k == "none") for k, v in (("none", "なし"), ("finger", "👆 指"), ("arrow", "↖ 矢印"), ("callout", "💬 吹き出し"), ("custom", "🖼 画像")))
            + f'</select></label> <label>{label("X", "横位置")} <input id="{key}-pointer-x" data-ui-gif="pointer-x" type="number" min="0" max="100" value="50" style="width:5em"> %</label>'
            f' <label>{label("Y", "縦位置")} <input id="{key}-pointer-y" data-ui-gif="pointer-y" type="number" min="0" max="100" value="50" style="width:5em"> %</label>'
            f' <label>{label("💬", "吹き出し")} <input id="{key}-pointer-label" data-ui-gif="pointer-label" type="text" maxlength="40" value="ここ" style="width:8em"></label>'
            f' <label style="min-width:0;max-width:100%">{label("🖼", "ポインタ画像")} <input id="{key}-pointer-file" data-ui-gif="pointer-file" data-chrome-io="👆 ポインタ画像" type="file" accept="image/*" style="max-width:{"100%" if text_labels else "calc(100% - 2em)"}"></label></div></section>'
            '<section aria-label="生成結果" data-ui-gif-result style="min-width:0">'
            f'<div class="ui-studio-row"><button id="{key}-make" data-ui-gif="make" type="button" class="ui-button">▶ つくる</button> '
            f'<a id="{key}-save" data-ui-gif="save" data-chrome-io="🎞 GIF" class="ui-button" download="{escape(filename, quote=True)}" hidden>⬇ 保存</a> '
            f'<span id="{key}-status" data-ui-gif="status" role="status"></span></div>'
            f'<img id="{key}-preview" data-ui-gif="preview" alt="🎞 できた GIF" hidden style="max-width:100%;height:auto"></section></div></div>')


def gif_maker_document(*, title: str = "🎞 GIF工房", intro: str = "🖼 画像を選ぶ → ▶ つくる → ⬇ 保存。端末の中だけで作り、画像はどこにも送らず、残しもしない。",
                       css: str | None = None, **maker: Any) -> str:
    """🎞 A page of one ``gif_maker_html`` (``maker`` are its options) with gif.js; ``css`` defaults to ``bundled_css()``."""
    body = (f'<main class="ui-page"><h1 class="ui-title">{escape(title)}</h1>'
            + (f'<p class="ui-muted">{escape(intro)}</p>' if intro else "")
            + gif_maker_html(**maker) + "</main>" + classic_script(js_source("gif.js")))
    return render_document(trusted_html=body, title=title, css=bundled_css() if css is None else css)


def home_label(page: str, label: str, *, icon: str | None = None, touch_icon: str | None = None) -> str:
    """📱 Name a page's home-screen shortcut ``label`` (iOS reads apple-mobile-web-app-title, Chrome application-name): a long
    <title> is cut off under the icon. ``icon`` / ``touch_icon`` (hrefs) replace the page's tab icon / home-screen icon.
    Replaces any earlier label, so it is idempotent; the tags go right after </title> (else before </head>)."""
    page = re.sub(r'<meta\b[^>]*\bname=["\'](?:apple-mobile-web-app-title|application-name)["\'][^>]*>', "", page, flags=re.I)
    value = escape(_spec_text(label, "home label", limit=60, required=True), quote=True)
    tags = f'<meta name="apple-mobile-web-app-title" content="{value}"><meta name="application-name" content="{value}">'
    for rel, href in (("icon", icon), ("apple-touch-icon", touch_icon)):
        if href is not None:
            page = re.sub(rf'<link\b[^>]*\brel=["\']{rel}["\'][^>]*>', "", page, flags=re.I)
            kind = ' type="image/png"' if href.lower().endswith(".png") else ""
            tags += f'<link rel="{rel}"{kind} href="{escape(href, quote=True)}">'
    for anchor in ("</title>", "</head>"):
        if anchor in page:
            return page.replace(anchor, anchor + tags if anchor == "</title>" else tags + anchor, 1)
    raise ValueError("page has no </title> or </head>")


def classic_script(source: str, *, nonce: str | None = None) -> str:
    """Emit trusted classic JavaScript without fetching or evaluating it in Python.

    Inline bodies require CSP script-src nonce/hash/unsafe-inline authorization.
    """
    return _inline_script(source, nonce=nonce, module=False)


def _nonce_attribute(nonce: str | None) -> str:
    if nonce is None:
        return ""
    if not re.fullmatch(r"[A-Za-z0-9+/_=-]+", nonce):
        raise ValueError("invalid CSP nonce")
    return f' nonce="{escape(nonce, quote=True)}"'


def _inline_script(source: str, *, nonce: str | None, module: bool) -> str:
    attribute = _nonce_attribute(nonce)
    if re.search(r"</script(?=[\s/>])", source, re.IGNORECASE):
        kind = "module" if module else "script"
        raise ValueError(f"{kind} contains HTML script end tag")
    script_type = ' type="module"' if module else ""
    return f"<script{script_type}{attribute}>{source}</script>"


def script_json(value: Any, *, ensure_ascii: bool = False, **kwargs: Any) -> str:
    """Serialize JSON safe for embedding inside a ``<script>`` element (escapes ``<``)."""
    return json.dumps(value, ensure_ascii=ensure_ascii, **kwargs).replace("<", "\\u003c")


def _attr_json(value: Any, *, ensure_ascii: bool = False, compact: bool = True) -> str:
    """Serialize JSON escaped for an HTML attribute value."""
    separators = (",", ":") if compact else None
    return escape(json.dumps(value, ensure_ascii=ensure_ascii, separators=separators), quote=True)


def module_script(source: str, *, mode: str = "inline", nonce: str | None = None) -> str:
    """Emit trusted ES module source without fetching or evaluating it in Python.

    Inline mode requires CSP script-src nonce/hash/unsafe-inline authorization.
    Data mode requires script-src data: and does not support relative imports.
    """
    if mode not in ("inline", "data"):
        raise ValueError("unknown module mode")
    if mode == "data":
        if nonce is not None:
            _nonce_attribute(nonce)
            raise ValueError("nonce is only supported for inline mode")
        encoded = base64.b64encode(source.encode("utf-8")).decode("ascii")
        return f'<script type="module" src="data:text/javascript;base64,{encoded}"></script>'
    return _inline_script(source, nonce=nonce, module=True)


_RUNBOOK_IMPORTS = {"ui.js": ("bindCopy",), "records.js": ("mount",)}


def _shared_module_import(base: str, name: str, bindings: Sequence[str]) -> str:
    _require_local_script_path(base, label="module_base")
    target = f"{base.rstrip('/')}/js/{name}"
    if not target.startswith(("./", "../", "/")):
        target = "./" + target
    return f"import {{{', '.join(bindings)}}} from {json.dumps(target)};\n"


def module_csp_hash(source: str) -> str:
    """CSP sha256 source expression for an inline module's exact UTF-8 body."""
    digest = base64.b64encode(hashlib.sha256(source.encode("utf-8")).digest()).decode("ascii")
    return f"'sha256-{digest}'"


def _refuse_style_end(css: str) -> str:
    """🛑 Caller-authored CSS goes into a style element as is, so an HTML raw-text terminator is refused, not escaped (#602: the one
    guard render_document and pswlib's inline widgets share)."""
    if re.search(r"</style(?=[\s/>])", css, re.IGNORECASE):
        raise ValueError("CSS must not contain a style end tag")
    return css


def render_document(
    text: str = "",
    *,
    title: str = "PySaiyanWeBoo",
    theme: str = "modern",
    css: str = "",
    stylesheets: tuple[str, ...] = (),
    scripts: tuple[str, ...] = (),
    embedded_modules: tuple[str, ...] = (),
    module_mode: str = "inline",
    module_nonce: str | None = None,
    trusted_html: str | None = None,
    favicon: str | None = None,
    touch_icon: str | None = None,
    description: str | None = None,
    url: str | None = None,
) -> str:
    """Wrap escaped text or trusted HTML with CSS; scripts are opt-in links only.

    ``favicon`` and ``touch_icon`` are optional PNG links (a local path or an HTTPS URL) for the tab and the home screen.
    🏷 ``description`` (what the page says of itself) is its ``<meta name="description">`` and, with the title, its Open Graph card
    (``og:title``, ``og:description``, ``og:type``); ``url``, the page's own HTTPS address, is its ``<link rel="canonical">`` and ``og:url``.

    CSS is caller-authored. Reject an HTML raw-text terminator rather than allow
    it to escape the style element. Stylesheets allow local or HTTPS paths;
    scripts allow only local paths, without query/fragment. Callers own script contents, imports and serving without remote redirects.
    trusted_html is verbatim and may bypass these link checks (including via a
    base element); it must only contain caller-audited HTML. This is an HTML
    emitter, not a general HTML/CSS/JS sanitizer or provenance verifier.
    """
    if not _theme_name(theme):
        raise ValueError("unknown theme")
    css = _css_once(_refuse_style_end(css))                                    # 🧹 a sheet the caller joined twice (tabs_css() and a fragment's) once (#689)
    links = []
    for href in stylesheets:
        _require_local_or_https(href, label="stylesheet")
        links.append(f'<link rel="stylesheet" href="{escape(href, quote=True)}">')
    for href, tag in ((favicon, '<link rel="icon" type="image/png" href="{}">'), (touch_icon, '<link rel="apple-touch-icon" href="{}">')):
        if href is not None:
            if not isinstance(href, str) or not href:
                raise ValueError("an icon is a path or an HTTPS URL")
            _require_local_or_https(href, label="icon", allow_query=False)
            links.append(tag.format(escape(href, quote=True)))
    if url is not None:
        if not isinstance(url, str) or not url.startswith("https://") or any(c in url for c in "\"<> "):
            raise ValueError("url is the page's own HTTPS address")
        links.append(f'<link rel="canonical" href="{escape(url, quote=True)}"><meta property="og:url" content="{escape(url, quote=True)}">')
    if description is not None:
        if not isinstance(description, str) or not description.strip():
            raise ValueError("description is the page's words about itself")
        said = escape(" ".join(description.split()), quote=True)
        links.insert(0, f'<meta name="description" content="{said}"><meta property="og:type" content="website">'
                        f'<meta property="og:title" content="{escape(title, quote=True)}"><meta property="og:description" content="{said}">')
    style = f"<style>{css}</style>" if css else ""
    body = text_panel(text, heading=title) if trusted_html is None else trusted_html
    script_tags = []
    for src in scripts:
        _require_local_script_path(src, label="script")
        script_tags.append(f'<script type="module" src="{escape(src, quote=True)}"></script>')
    if len(set(embedded_modules)) != len(embedded_modules):
        raise ValueError("duplicate embedded module")
    for name in embedded_modules:
        data, _ = module_asset(name)
        script_tags.append(module_script(data.decode("utf-8"), mode=module_mode, nonce=module_nonce))
    return (
        '<!doctype html>\n<html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f'{generator_meta()}'
        f'<title>{escape(title)}</title>{"".join(links)}{style}</head>'
        f'<body data-ui-theme="{theme}">{body}{"".join(script_tags)}</body></html>\n'
    )


GENERATOR_META = re.compile(r'<meta name="generator" content="pysaiyanweboo ([0-9a-f]{40}|checkout)">')


def generator_meta() -> str:
    """The ``<meta name="generator">`` every rendered page carries: which pysaiyanweboo commit drew it, so a screenshot or
    a GIF receipt (BrowserTestKit's evidence_gif reads it as ``generator``) says what it is evidence of. The commit
    is the installed module's (pip's install record); a checkout says ``checkout``, because a page committed from a
    checkout cannot name the commit that will contain it."""
    return f'<meta name="generator" content="pysaiyanweboo {installed_commit() or "checkout"}">'


def installed_commit() -> str | None:
    """The git commit the installed module came from (pip's install record), or None in a checkout."""
    try:
        import importlib.metadata
        raw = importlib.metadata.distribution("pysaiyanweboo").read_text("direct_url.json")
        commit = (json.loads(raw).get("vcs_info") or {}).get("commit_id") if raw else None
        return commit if isinstance(commit, str) and re.fullmatch(r"[0-9a-f]{40}", commit) else None
    except Exception:  # not installed, or not from git
        return None


def _finite_number(value: Any) -> bool:
    return type(value) in (int, float) and math.isfinite(value)


_PART_HEX6 = re.compile(r"^#[0-9a-fA-F]{6}$")
_SLUG40 = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")


def repository_diagnostics_page(
    repository: str,
    *,
    theme: str = "modern",
    json_name: str = "repository-diagnostics.json",
    jsonl_name: str = "repository-diagnostics.jsonl",
    icon: str | None = "./icon.png",
    favicon: str | None = "./favicon.png",
    description: str = "Canonical metadata plus anonymous public GitHub observations.",
) -> str:
    """The single-file repository-diagnostics page every repository publishes on Pages.

    The page is self-contained: ``bundled_css()`` and ``repository-diagnostics.js`` are embedded, so
    nothing is fetched from a CDN and the page looks the same wherever it is served. In the browser,
    ``RepositoryDiagnostics.mount`` reads ``json_name`` (the ``{"metadata", "resolver"}`` payload the
    repository writes next to the page) and fills ``#metadata``, ``#summary`` and ``#observations``;
    ``jsonl_name`` is linked as the raw metadata record. Consumers produce the JSON with their own
    gh_identity / resolver data and call this for the HTML, so one renderer serves every repository.
    """
    body = ('<main class="ui-page">' + repository_diagnostics_body(repository, json_name=json_name, jsonl_name=jsonl_name, icon=icon, description=description)
            + "</main>" + classic_script(js_source("repository-diagnostics.js")) + classic_script(f'RepositoryDiagnostics.mount(document, "./{json_name}");'))
    return render_document(trusted_html=body, title=f"{repository} repository diagnostics", theme=theme, css=bundled_css(),
                           favicon=favicon, touch_icon=icon)


def repository_diagnostics_body(
    repository: str,
    *,
    json_name: str = "repository-diagnostics.json",
    jsonl_name: str = "repository-diagnostics.jsonl",
    icon: str | None = "./icon.png",
    description: str = "Canonical metadata plus anonymous public GitHub observations.",
) -> str:
    """The body of ``repository_diagnostics_page()``: icon, title, ``#metadata``, ``#summary`` and ``#observations`` (filled by
    ``RepositoryDiagnostics.mount(document, "./" + json_name)``) and the JSON / JSONL links. For a page of your own; COMPONENTS calls it too."""
    if not isinstance(repository, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
        raise ValueError("repository must be owner/name")
    for name, label in ((json_name, "json_name"), (jsonl_name, "jsonl_name")):
        _require_local_script_path(name, label=label)
    if icon is not None:
        _require_local_or_https(icon, label="icon", allow_query=False)
    title = f"{repository} repository diagnostics"
    picture = f'<img src="{escape(icon, quote=True)}" width="80" height="80" alt="{escape(repository, quote=True)} icon">' if icon else ""
    return (picture + f'<h1 class="ui-title">{escape(title)}</h1><p class="ui-muted">{escape(description)}</p>'
            + '<div id="metadata"></div>'
            + '<section class="ui-panel"><h2>Public URL observations</h2>'
            + '<p id="summary" class="ui-muted">Loading\u2026</p><div id="observations" class="ui-grid"></div></section>'
            + f'<p><a href="./{escape(json_name, quote=True)}">JSON</a> \u00b7 <a href="./{escape(jsonl_name, quote=True)}">JSONL</a></p>')


def build_meta(head, *, status=None, env=None, version=None, ignore=()):
    """🏷️ The flat Pages build metadata assembled from gh_identity observations: ``version``, ``sha``, ``shortSha``,
    ``ref``, ``committedAt``, ``subject``, ``commitUrl`` and ``dirty``.

    ``head`` is ``gh_identity.checkout_head()`` (``None`` when it could not be measured: every identity
    field is null). ``status`` is ``gh_identity.git_status()``; ``None`` or a truncated observation makes
    ``dirty`` null, never falsely clean. Records under an ``ignore`` prefix (repository-relative, e.g. the
    Pages output ``"_site"``) do not count. ``env`` (default ``os.environ``) supplies only
    ``GITHUB_REPOSITORY`` / ``GITHUB_SERVER_URL`` for the commit link: Actions refs and ``GITHUB_SHA`` never
    replace the observed branch or HEAD. ``shortSha`` is the first eight hex digits, for display.
    """
    head = head or {}
    sha = head.get("sha")
    if status is None or status["truncated"]:
        dirty = None
    else:
        prefixes = tuple(prefix.strip("/") for prefix in ignore)
        dirty = any(not (record["path"] and any(record["path"].rstrip("/") == prefix or record["path"].startswith(prefix + "/")
                                                 for prefix in prefixes)) for record in status["records"])
    environ = os.environ if env is None else env
    repository = (environ.get("GITHUB_REPOSITORY") or "").strip()
    server = ((environ.get("GITHUB_SERVER_URL") or "").strip() or "https://github.com").rstrip("/")
    return {"version": None if version is None else str(version), "sha": sha, "shortSha": sha[:8] if sha else None,
            "ref": head.get("branch"), "committedAt": head.get("timestamp"), "subject": head.get("subject"),
            "commitUrl": f"{server}/{repository}/commit/{sha}" if sha and repository else None, "dirty": dirty}


def build_meta_html(meta) -> str:
    """🏷️ ``build_meta()`` as one ``<p id="build-meta" class="ui-muted">`` line: Version · Commit (linked when
    ``commitUrl`` is set, full SHA as its title) · ref · committedAt · subject · ``(dirty)`` / ``(dirty unknown)``."""
    parts = [f"Version {escape(str(meta['version']))}"] if meta.get("version") else []
    title = f' title="{escape(str(meta["sha"]), quote=True)}"' if meta.get("sha") else ""
    label = f"Commit {escape(str(meta.get('shortSha') or 'unknown'))}"
    url = meta.get("commitUrl")
    parts.append(f'<a href="{escape(str(url), quote=True)}"{title}>{label}</a>' if url else f"<span{title}>{label}</span>")
    parts += [escape(str(meta[key])) for key in ("ref", "committedAt", "subject") if meta.get(key)]
    if meta.get("dirty") is True:
        parts.append("(dirty)")
    elif meta.get("dirty") is None:
        parts.append("(dirty unknown)")
    return f'<p id="build-meta" class="ui-muted">{" · ".join(parts)}</p>'


def _element_id(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", value):
        raise ValueError("element id must be an ASCII identifier")
    return value


def highlight_html(text: str, phrases: Sequence[str] = (), *, tone: str = "accent", shape: str = "marker") -> str:
    """🖍️ Text with its key phrases under a marker pen (#269 投稿3-12): each occurrence of each phrase (case as written, the longest
    first, never overlapping) becomes ``<mark class="ui-highlight">``; with no phrases the whole text is marked. The text is escaped.
    highlight.css mixes the theme's accent (``tone="warn"``: ``--ui-danger``) into the background, so the words keep the theme's
    text colour and contrast, a marker broken over two lines is drawn on both, and forced-colors mode uses Mark/MarkText. ``shape="circle"``
    (✍️ an annotation) draws a still oval line around each phrase instead of the marker, in the same colour, on each line it breaks over. No script, no motion."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("highlighted text is a nonempty string")
    if tone not in ("accent", "warn"):
        raise ValueError('a highlight tone is "accent" or "warn"')
    if shape not in ("marker", "circle"):
        raise ValueError('a highlight shape is "marker" or "circle"')
    if not isinstance(phrases, (list, tuple)) or not all(isinstance(p, str) and p for p in phrases):
        raise ValueError("phrases are a list of non-empty strings")
    tag = ('<mark class="ui-highlight"' + ("" if tone == "accent" else ' data-ui-tone="warn"')
           + ("" if shape == "marker" else ' data-ui-shape="circle"') + ">")
    if not phrases:
        return f"{tag}{escape(text)}</mark>"
    pattern = re.compile("(" + "|".join(re.escape(p) for p in sorted(set(phrases), key=len, reverse=True)) + ")")
    return "".join(f"{tag}{escape(part)}</mark>" if i % 2 else escape(part) for i, part in enumerate(pattern.split(text)))


_CSS["highlight.css"] = (
    "@layer components{.ui-highlight{color:var(--ui-fg);background:color-mix(in srgb,var(--ui-accent) 25%,var(--ui-bg));padding:0 .15em;"
    "border-radius:.2em;-webkit-box-decoration-break:clone;box-decoration-break:clone}"
    ".ui-highlight[data-ui-tone=warn]{background:color-mix(in srgb,var(--ui-danger) 25%,var(--ui-bg))}"
    # ✍️ the circle: an oval line, no fill (the text keeps the page's background), on every line a phrase breaks over
    ".ui-highlight[data-ui-shape=circle]{background:transparent;padding:0 .35em;border:2px solid var(--ui-accent);border-radius:50%}"
    ".ui-highlight[data-ui-shape=circle][data-ui-tone=warn]{border-color:var(--ui-danger)}"
    "@media(forced-colors:active){.ui-highlight{background:Mark;color:MarkText}.ui-highlight[data-ui-shape=circle]{background:Canvas;color:CanvasText;"
    "border-color:Highlight}}}\n")


# --- ✍️ Still annotations (#269 注釈): a leader line to a short note, corner brackets around a part, a still arrow; the circle is highlight_html(shape="circle") ---
# All in the flow of the page (nothing laid over other content, so nothing takes a tap meant for it); the drawn parts are aria-hidden and
# pointer-events:none, and the words (the note, an arrow's label) are ordinary text a screen reader reads. No script and no motion.
ANNOTATION_SIDES = ("right", "left", "above", "below")
ARROW_DIRECTIONS = {"right": 0, "down": 90, "left": 180, "up": 270}


def leader_html(trusted_html: str, note: str, *, side: str = "right", id: str | None = None) -> str:
    """✍️ A leader line from a part of the page (``trusted_html``, the caller's markup) to a short ``note`` on ``side`` (right, left, above or
    below): the part, a still line and the note (``role="note"``, escaped text) stand side by side in the flow, so
    the note is read after the part and nothing covers it. On a narrow screen the note wraps in its own width, and when the part leaves no
    room for it the note moves to the next line; it never spills out."""
    if not isinstance(trusted_html, str) or not trusted_html:
        raise ValueError("a leader's part is trusted HTML text")
    if not isinstance(note, str) or not note.strip():
        raise ValueError("a leader's note is some text")
    if side not in ANNOTATION_SIDES:
        raise ValueError(f"a leader's side is one of {', '.join(ANNOTATION_SIDES)}")
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    return (f'<span class="ui-leader" data-ui-leader-side="{side}"{identity}><span class="ui-leader-part">{trusted_html}</span>'
            f'<span class="ui-leader-line" aria-hidden="true"></span><span class="ui-leader-note" role="note">{escape(note)}</span></span>')


def brackets_html(trusted_html: str, *, label: str | None = None, block: bool = False, id: str | None = None) -> str:
    """✍️ Corner brackets (かぎ括弧) at the four corners of a part (``trusted_html``): drawn as the box's own background, so there is no element
    over the part and every tap reaches it. ``label`` names it as a group for screen readers (else it is a plain span); ``block`` makes it a
    block (``div``) instead of an inline box."""
    if not isinstance(trusted_html, str) or not trusted_html:
        raise ValueError("bracketed content is trusted HTML text")
    if label is not None and (not isinstance(label, str) or not label.strip()):
        raise ValueError("a bracket label is some text or None")
    if type(block) is not bool:
        raise ValueError("block is True or False")
    tag, identity = ("div" if block else "span"), (f' id="{_element_id(id)}"' if id is not None else "")
    named = f' role="group" aria-label="{escape(label, quote=True)}"' if label is not None else ""
    return f'<{tag} class="ui-brackets"{named}{identity}>{trusted_html}</{tag}>'


def arrow_html(direction: str = "right", *, label: str | None = None, id: str | None = None) -> str:
    """✍️ A still arrow pointing ``direction`` (right, down, left or up): an aria-hidden SVG in the accent colour, with ``label`` (escaped) as
    visible text beside it, read by a screen reader; with no label the arrow is decoration only (aria-hidden as a whole)."""
    if direction not in ARROW_DIRECTIONS:
        raise ValueError(f"an arrow's direction is one of {', '.join(ARROW_DIRECTIONS)}")
    if label is not None and (not isinstance(label, str) or not label.strip()):
        raise ValueError("an arrow's label is some text or None")
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    turn = ARROW_DIRECTIONS[direction]
    svg = (f'<svg class="ui-arrow-svg" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><g transform="rotate({turn} 12 12)">'
           '<path d="M3 12H19M13 6L19 12L13 18"/></g></svg>')
    words = "" if label is None else f'<span class="ui-arrow-label">{escape(label)}</span>'
    hidden = ' aria-hidden="true"' if label is None else ""
    return f'<span class="ui-arrow" data-ui-arrow="{direction}"{hidden}{identity}>{svg}{words}</span>'


_CSS["annotate.css"] = (
    "@layer components{"
    # the leader: part, line and note in a row (or a column for above / below); the line keeps its length, the note wraps
    ".ui-leader{display:inline-flex;flex-wrap:wrap;align-items:center;box-sizing:border-box;width:max-content;max-width:100%;vertical-align:middle}"
    ".ui-leader-part{flex:0 0 auto;max-width:100%}"
    ".ui-leader[data-ui-leader-side=left]{flex-direction:row-reverse}"
    ".ui-leader[data-ui-leader-side=above]{flex-direction:column-reverse;align-items:flex-start}"
    ".ui-leader[data-ui-leader-side=below]{flex-direction:column;align-items:flex-start}"
    ".ui-leader-line{flex:0 0 auto;box-sizing:border-box;width:24px;height:0;border-top:2px solid var(--ui-accent);pointer-events:none}"
    ".ui-leader:is([data-ui-leader-side=above],[data-ui-leader-side=below]) .ui-leader-line{width:0;height:16px;margin-left:12px;border-top:0;"
    "border-left:2px solid var(--ui-accent)}"
    ".ui-leader-note{flex:0 1 auto;box-sizing:border-box;max-width:100%;padding:2px 8px;font-size:.875rem;color:var(--ui-fg);background:var(--ui-panel);"
    "border:1px solid var(--ui-accent);border-radius:var(--ui-radius);overflow-wrap:anywhere}"
    # the brackets: eight still strokes in the background, two per corner
    ".ui-brackets{--ui-bracket:var(--ui-accent);--ui-bracket-len:14px;--ui-bracket-w:2px;display:inline-block;box-sizing:border-box;max-width:100%;"
    "padding:6px 10px;background:"
    + ",".join(f"linear-gradient(var(--ui-bracket),var(--ui-bracket)) {corner}/{size} no-repeat"
               for corner in ("left top", "right top", "left bottom", "right bottom")
               for size in ("var(--ui-bracket-len) var(--ui-bracket-w)", "var(--ui-bracket-w) var(--ui-bracket-len)")) + "}"
    "div.ui-brackets{display:block}"
    # the arrow: a stroke in the accent colour, as tall as the text
    ".ui-arrow{display:inline-flex;align-items:center;gap:4px;vertical-align:middle;color:var(--ui-fg)}"
    ".ui-arrow-svg{display:block;flex:none;width:1.5em;height:1.5em;fill:none;stroke:var(--ui-accent);stroke-width:2.5;stroke-linecap:round;"
    "stroke-linejoin:round;pointer-events:none}"
    "@media(forced-colors:active){.ui-leader-line{border-color:CanvasText}.ui-leader-note{border-color:CanvasText}"
    ".ui-brackets{forced-color-adjust:none;--ui-bracket:CanvasText;color:CanvasText}.ui-arrow-svg{stroke:CanvasText}}}\n")


def badge(text: str, *, status: str | None = None) -> str:
    """Escaped badge/tag using the stable v1 .ui-tag class; ``status`` (``pass``, ``fail`` or ``changed``) adds its ``ui-*`` colour."""
    if status not in (None, "pass", "fail", "changed"):
        raise ValueError("a badge status is pass, fail or changed")
    return f'<span class="ui-tag{" ui-" + status if status else ""}">{escape(text)}</span>'


def count_badge_html(icon: str, count: int, *, label: str, id: str | None = None, name: str = "{label}、{count}件") -> str:
    """🔔 An icon with a count on it (#269 投稿 2-13): the count is written as given (never rounded or capped). The accessible
    name comes from ``name`` (default ``{label}、{count}件``), so a screen reader hears how many; the icon is aria-hidden. CSS only."""
    if type(count) is not int or count < 0:
        raise ValueError("a count is an integer of 0 or more")
    if not all(isinstance(text, str) and text.strip() for text in (icon, label)):
        raise ValueError("a count badge needs an icon and a label")
    if not isinstance(name, str) or "{label}" not in name or "{count}" not in name or not name.strip():
        raise ValueError("a count badge name is a pattern with {label} and {count}")
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    spoken = escape(name).replace("{count}", str(count)).replace("{label}", escape(label))
    return (f'<span class="ui-count-badge"{identity}>'
            f'<span class="ui-count-badge-icon" aria-hidden="true">{escape(icon)}</span>'
            f'<span class="ui-visually-hidden">{spoken}</span>'
            f'<span class="ui-count-badge-count" aria-hidden="true">{count}</span></span>')


_CSS["count-badge.css"] = (
    "@layer components{.ui-count-badge{position:relative;display:inline-flex;align-items:center;justify-content:center;"
    "min-width:44px;min-height:44px;padding:4px;vertical-align:middle}"
    ".ui-count-badge-icon{font-size:1.5rem;line-height:1}"
    ".ui-count-badge-count{position:absolute;top:0;right:0;min-width:1.25em;padding:.1em .35em;border-radius:999px;"
    "background:var(--ui-danger);color:var(--ui-panel);font-size:.75rem;font-variant-numeric:tabular-nums;line-height:1.2;text-align:center}"
    ""
    "@media(forced-colors:active){.ui-count-badge-count{background:Mark;color:Canvas;border:1px solid CanvasText}}}\n")

def revision_html(old: str, new: str, *, old_label: str = "旧", new_label: str = "新", id: str | None = None) -> str:
    """✏️ The old value struck through and the new value beside it (#269 投稿 3-17): a ``<del>`` and an ``<ins>``. A visually hidden
    label on each so a screen reader tells them apart (browsers often do not announce del/ins themselves). Text is escaped. CSS only."""
    if not isinstance(old, str) or not isinstance(new, str):
        raise ValueError("a revision's old and new values are text")
    for name, text in (("old_label", old_label), ("new_label", new_label)):
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"a revision's {name} is some text")
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    return (f'<span class="ui-revision"{identity}>'
            f'<del><span class="ui-visually-hidden">{escape(old_label)}: </span>{escape(old)}</del>'
            f' <ins><span class="ui-visually-hidden">{escape(new_label)}: </span>{escape(new)}</ins></span>')


_CSS["revision.css"] = (
    "@layer components{.ui-revision{display:inline;overflow-wrap:anywhere}"
    ""
    ".ui-revision del,.ui-revision ins{position:relative}"
    ".ui-revision del{text-decoration:line-through;color:var(--ui-muted)}"
    ".ui-revision ins{text-decoration:none;font-weight:600;margin-inline-start:.4em}"
    "@media(forced-colors:active){.ui-revision del,.ui-revision ins{color:CanvasText}}}\n")


# --- Tool-screen patterns (社内ツールの画面の型): named layouts from existing parts -----------------
# Request by pattern name. Markup + CSS only (no animation, no plotting engine, no domain actions).
# Kanban / master-detail / wizard / bulk use native radios or :has(:checked). Approve, save, drag and
# dependency shifting stay with the consumer. Gantt uses native CSS Grid day tracks, not DRAgoWing charts.

TOOL_SCREEN_PATTERNS = (
    "kanban", "gantt", "calendar", "timeline", "master-detail", "inline-table",
    "inbox", "wizard", "dashboard", "facets", "bulk", "history",
)

_TOOL_SCREEN_ID = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,39}")
_TOOL_SCREEN_STATUS = re.compile(r"[a-z0-9][a-z0-9-]{0,31}")
_GANTT_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")


def tool_screen_patterns() -> tuple[str, ...]:
    """The twelve named internal-tool screen patterns ``tool_screen_html`` builds from existing parts."""
    return TOOL_SCREEN_PATTERNS


def _tool_id(value: Any, label: str = "id") -> str:
    if not isinstance(value, str) or not _TOOL_SCREEN_ID.fullmatch(value):
        raise ValueError(f"a tool-screen {label} is 1..40 of A-Za-z0-9_- starting with a letter")
    return value


def _tool_status(value: Any) -> str:
    if not isinstance(value, str) or not _TOOL_SCREEN_STATUS.fullmatch(value):
        raise ValueError("a column or item status is a lowercase token of up to 32 characters")
    return value


def _tool_text(value: Any, label: str, *, limit: int = 200, required: bool = True) -> str:
    return _spec_text(value, label, limit=limit, required=required)


def kanban_html(columns: Sequence[Any], *, id: str | None = None, label: str = "カンバン") -> str:
    """🗂 Columns of status cards (pattern 1). Each column is ``{id, title, items:[{id, title, meta?}]}``.
    Layout only: moving a card is the consumer's. Cards are ``data-ui-item`` with ``data-status`` for ``status_filter``."""
    if not isinstance(columns, (list, tuple)) or not 1 <= len(columns) <= 12:
        raise ValueError("kanban has 1..12 columns")
    seen_cols, seen_items, parts = set(), set(), []
    for col in columns:
        if not isinstance(col, dict) or set(col) - {"id", "title", "items"}:
            raise ValueError("a kanban column is {id, title, items}")
        cid = _tool_status(col.get("id"))
        if cid in seen_cols:
            raise ValueError(f"duplicate kanban column {cid!r}")
        seen_cols.add(cid)
        items = col.get("items", [])
        if not isinstance(items, list) or len(items) > 64:
            raise ValueError("a kanban column has up to 64 items")
        cards = []
        for item in items:
            if not isinstance(item, dict) or set(item) - {"id", "title", "meta"}:
                raise ValueError("a kanban item is {id, title, meta?}")
            iid = _tool_id(item.get("id"), "item id")
            if iid in seen_items:
                raise ValueError(f"duplicate kanban item {iid!r}")
            seen_items.add(iid)
            meta = item.get("meta")
            aside = f'<p class="ui-muted">{escape(_tool_text(meta, "kanban meta", limit=120))}</p>' if meta is not None else ""
            cards.append(f'<article class="ui-card ui-kanban-card" data-ui-item data-status="{cid}" data-ui-row="{escape(iid, quote=True)}">'
                         f'<h3>{escape(_tool_text(item.get("title"), "kanban title", limit=120))}</h3>{aside}</article>')
        title = _tool_text(col.get("title"), "column title", limit=80)
        accessible_name = escape(f"{title} ({len(items)})", quote=True)
        parts.append(f'<section class="ui-kanban-col" data-status="{cid}" aria-label="{accessible_name}">'
                     f'<h3>{escape(title)}'
                     f' <span class="ui-muted">({len(items)})</span></h3><div class="ui-kanban-stack">{"".join(cards)}</div></section>')
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    return (f'<div class="ui-kanban" data-ui-tool-screen="kanban"{identity} aria-label="{escape(_tool_text(label, "kanban label"), quote=True)}">'
            + "".join(parts) + "</div>")


def gantt_html(rows: Sequence[Any], *, start: str, end: str, id: str | None = None, label: str = "ガントチャート",
               ticks: Sequence[str] = ()) -> str:
    """📊 Schedule bars across a date range (pattern 2). Each row is ``{id, title, start, end, status?}`` with ISO dates.

    The chart and each bar use **inclusive calendar days** (``start``/``end`` both count): a same-day bar is one day
    wide, and a bar on the chart's last day ends at the final grid line. Native CSS Grid — not a plotting engine
    (DRAgoWing keeps generic bars/axes). Shifting dependents is the consumer's."""
    if not _GANTT_DAY.fullmatch(start if isinstance(start, str) else "") or not _GANTT_DAY.fullmatch(end if isinstance(end, str) else ""):
        raise ValueError("gantt start and end are YYYY-MM-DD")
    import datetime as dt
    origin, finish = dt.date.fromisoformat(start), dt.date.fromisoformat(end)
    if finish < origin:
        raise ValueError("gantt end must be on or after start")
    days = (finish - origin).days + 1
    if days > 366:
        raise ValueError("gantt spans 1..366 inclusive days")
    if not isinstance(rows, (list, tuple)) or not 1 <= len(rows) <= 64:
        raise ValueError("gantt has 1..64 rows")
    if not isinstance(ticks, (list, tuple)) or len(ticks) > 16 or any(not isinstance(t, str) or not t or len(t) > 20 for t in ticks):
        raise ValueError("gantt ticks are up to 16 short labels")
    marks = ticks or [origin.isoformat(), finish.isoformat()]
    head = "".join(f"<span>{escape(t)}</span>" for t in marks)
    seen, body = set(), []
    for row in rows:
        if not isinstance(row, dict) or set(row) - {"id", "title", "start", "end", "status"}:
            raise ValueError("a gantt row is {id, title, start, end, status?}")
        rid = _tool_id(row.get("id"), "row id")
        if rid in seen:
            raise ValueError(f"duplicate gantt row {rid!r}")
        seen.add(rid)
        a, b = row.get("start"), row.get("end")
        if not isinstance(a, str) or not _GANTT_DAY.fullmatch(a) or not isinstance(b, str) or not _GANTT_DAY.fullmatch(b):
            raise ValueError("a gantt row's start and end are YYYY-MM-DD")
        left, right = dt.date.fromisoformat(a), dt.date.fromisoformat(b)
        if right < left or left < origin or right > finish:
            raise ValueError("a gantt bar must lie inside the chart range")
        first_line = (left - origin).days + 1
        last_line = (right - origin).days + 2
        status = row.get("status")
        mark = f' data-status="{_tool_status(status)}"' if status is not None else ""
        body.append(f'<div class="ui-gantt-row" data-ui-row="{escape(rid, quote=True)}"{mark}>'
                    f'<div class="ui-gantt-label">{escape(_tool_text(row.get("title"), "gantt title", limit=120))}</div>'
                    f'<div class="ui-gantt-track" role="img" aria-label="{escape(a)} – {escape(b)}">'
                    f'<span class="ui-gantt-bar" style="grid-column:{first_line}/{last_line}"></span></div></div>')
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    return (f'<div class="ui-gantt" data-ui-tool-screen="gantt"{identity} style="--ui-gantt-days:{days}" aria-label="{escape(_tool_text(label, "gantt label"), quote=True)}">'
            f'<div class="ui-gantt-axis" aria-hidden="true"><span class="ui-gantt-label"></span><div class="ui-gantt-ticks">{head}</div></div>'
            + "".join(body) + "</div>")


def calendar_month_html(year: int, month: int, events: Sequence[Any] = (), *, id: str | None = None,
                        label: str | None = None, weekdays: Sequence[str] = ("月", "火", "水", "木", "金", "土", "日")) -> str:
    """📅 A month grid with day events (pattern 3). Each event is ``{day, title, id?}`` (day 1..31). Adding schedules is the consumer's."""
    import calendar as cal
    if type(year) is not int or not 1970 <= year <= 2100 or type(month) is not int or not 1 <= month <= 12:
        raise ValueError("calendar needs a year 1970..2100 and month 1..12")
    if not isinstance(weekdays, (list, tuple)) or len(weekdays) != 7 or any(not isinstance(w, str) or not w or len(w) > 8 for w in weekdays):
        raise ValueError("weekdays are seven short labels (Monday first)")
    if not isinstance(events, (list, tuple)) or len(events) > 128:
        raise ValueError("a calendar has up to 128 events")
    by_day: dict[int, list[tuple[str, str]]] = {}
    seen = set()
    last = cal.monthrange(year, month)[1]
    for event in events:
        if not isinstance(event, dict) or set(event) - {"day", "title", "id"}:
            raise ValueError("a calendar event is {day, title, id?}")
        day = event.get("day")
        if type(day) is not int or not 1 <= day <= last:
            raise ValueError(f"a calendar day is 1..{last} for that month")
        eid = event.get("id", f"d{day}-{len(by_day.get(day, ()))}")
        eid = _tool_id(eid if isinstance(eid, str) else str(eid), "event id")
        if eid in seen:
            raise ValueError(f"duplicate calendar event {eid!r}")
        seen.add(eid)
        by_day.setdefault(day, []).append((eid, _tool_text(event.get("title"), "event title", limit=80)))
    title = label if label is not None else f"{year}年{month}月"
    head = "".join(f"<th scope=\"col\">{escape(w)}</th>" for w in weekdays)
    weeks = cal.Calendar(firstweekday=0).monthdayscalendar(year, month)
    rows = []
    for week in weeks:
        cells = []
        for day in week:
            if day == 0:
                cells.append('<td class="ui-cal-empty"></td>')
                continue
            pins = "".join(f'<li data-ui-row="{escape(eid, quote=True)}">{escape(text)}</li>' for eid, text in by_day.get(day, ()))
            pins = f'<ul class="ui-cal-events">{pins}</ul>' if pins else ""
            cells.append(f'<td class="ui-cal-day"><time datetime="{year:04d}-{month:02d}-{day:02d}">{day}</time>{pins}</td>')
        rows.append("<tr>" + "".join(cells) + "</tr>")
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    return (f'<div class="ui-calendar" data-ui-tool-screen="calendar"{identity}>'
            f'<h3>{escape(_tool_text(title, "calendar label", limit=80))}</h3>'
            f'<table class="ui-table ui-cal-grid"><thead><tr>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>')


def activity_timeline_html(entries: Sequence[Any], *, id: str | None = None, label: str = "タイムライン") -> str:
    """📜 Newest-first project events (pattern 4). Each entry is ``{id, when, title, detail?}``. Distinct from the zoned ``timeline_document``."""
    if not isinstance(entries, (list, tuple)) or not 1 <= len(entries) <= 128:
        raise ValueError("a timeline has 1..128 entries")
    seen, items = set(), []
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) - {"id", "when", "title", "detail"}:
            raise ValueError("a timeline entry is {id, when, title, detail?}")
        eid = _tool_id(entry.get("id"), "entry id")
        if eid in seen:
            raise ValueError(f"duplicate timeline entry {eid!r}")
        seen.add(eid)
        detail = entry.get("detail")
        body = f'<p>{escape(_tool_text(detail, "timeline detail", limit=400))}</p>' if detail is not None else ""
        items.append(f'<li class="ui-activity-item" data-ui-row="{escape(eid, quote=True)}">'
                     f'<time class="ui-muted">{escape(_tool_text(entry.get("when"), "timeline when", limit=40))}</time>'
                     f'<div><b>{escape(_tool_text(entry.get("title"), "timeline title", limit=120))}</b>{body}</div></li>')
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    return (f'<div class="ui-activity" data-ui-tool-screen="timeline"{identity}>'
            f'<h3>{escape(_tool_text(label, "timeline label", limit=80))}</h3>'
            f'<ol class="ui-activity-list">{"".join(items)}</ol></div>')


def master_detail_html(items: Sequence[Any], *, id: str, selected: str | None = None, list_label: str = "一覧",
                       empty: str = "案件を選ぶと詳細がここに出ます") -> str:
    """◫ List left, details right (pattern 5). Each item is ``{id, title, facts: [[label, value], ...]``, summary?}``.
    Native radios + ``:has()`` CSS (no script): picking a row shows its panel. On a narrow screen the panels stack."""
    key = _element_id(id)
    if not isinstance(items, (list, tuple)) or not 1 <= len(items) <= 64:
        raise ValueError("master-detail has 1..64 items")
    seen, radios, panels, rules = set(), [], [], []
    for index, item in enumerate(items):
        if not isinstance(item, dict) or set(item) - {"id", "title", "summary", "facts"}:
            raise ValueError("a master-detail item is {id, title, summary?, facts?}")
        iid = _tool_id(item.get("id"), "item id")
        if iid in seen:
            raise ValueError(f"duplicate master-detail item {iid!r}")
        seen.add(iid)
        title = _tool_text(item.get("title"), "item title", limit=120)
        summary = item.get("summary")
        facts = item.get("facts", [])
        if not isinstance(facts, list) or len(facts) > 32:
            raise ValueError("facts are up to 32 [label, value] pairs")
        pairs = []
        for fact in facts:
            if not isinstance(fact, (list, tuple)) or len(fact) != 2:
                raise ValueError("a fact is [label, value]")
            pairs.append((_tool_text(fact[0], "fact label", limit=80),
                          _tool_text(str(fact[1]) if isinstance(fact[1], (int, float)) else fact[1], "fact value", limit=400)))
        checked = selected == iid if selected is not None else index == 0
        rid = f"{key}-{iid}"
        radios.append(f'<label class="ui-md-row"><input type="radio" class="ui-md-input" name="{key}" id="{rid}" value="{escape(iid, quote=True)}"'
                      f'{" checked" if checked else ""}>'
                      f'<span class="ui-md-pick"><b>{escape(title)}</b>'
                      + (f'<span class="ui-muted">{escape(_tool_text(summary, "summary", limit=120))}</span>' if summary is not None else "")
                      + "</span></label>")
        fact_html = ('<dl class="ui-facts">' + "".join(f"<dt>{escape(a)}</dt><dd>{escape(b)}</dd>" for a, b in pairs) + "</dl>") if pairs else ""
        panels.append(f'<article class="ui-md-panel" data-ui-md-for="{escape(iid, quote=True)}">'
                      f'<h3>{escape(title)}</h3>{fact_html}</article>')
        rules.append(f'#{key}:has(#{rid}:checked) [data-ui-md-for="{escape(iid, quote=True)}"]{{display:block}}'
                     f'#{key}:has(#{rid}:checked) .ui-md-empty{{display:none}}')
    if selected is not None and selected not in seen:
        raise ValueError("selected must name one of the items")
    style = f'<style data-ui-md="{key}">{" ".join(rules)}</style>' if rules else ""
    return (style + f'<div class="ui-master-detail" data-ui-tool-screen="master-detail" id="{key}">'
            f'<div class="ui-md-list" role="listbox" aria-label="{escape(_tool_text(list_label, "list label"), quote=True)}">{"".join(radios)}</div>'
            f'<div class="ui-md-detail"><p class="ui-md-empty ui-muted">{escape(_tool_text(empty, "empty", limit=120))}</p>'
            + "".join(panels) + "</div></div>")


def inline_table_html(headers: Sequence[str], rows: Sequence[Sequence[Any]], *, id: str, caption: str | None = None) -> str:
    """🖊 A table whose cells may be draft fields (pattern 6). A cell is text, or ``{draft, label, value?, type?, options?}``
    (``options`` makes a ``draft_select``; otherwise ``draft_input``). Saving remains the consumer's / records.js drafts."""
    if not isinstance(headers, (list, tuple)) or not headers or len(headers) > 16:
        raise ValueError("inline-table has 1..16 headers")
    if not isinstance(rows, (list, tuple)) or not 1 <= len(rows) <= 64:
        raise ValueError("inline-table has 1..64 rows")
    key = _element_id(id)
    rendered = []
    for r_index, row in enumerate(rows):
        if not isinstance(row, (list, tuple)) or len(row) != len(headers):
            raise ValueError(f"row {r_index} must have one cell per header")
        cells = []
        for c_index, cell in enumerate(row):
            if isinstance(cell, dict):
                if set(cell) - {"draft", "label", "value", "type", "options"} or "draft" not in cell or "label" not in cell:
                    raise ValueError("an editable cell is {draft, label, value?, type?, options?}")
                draft, label = cell["draft"], cell["label"]
                field_id = f"{key}-r{r_index}c{c_index}"
                if "options" in cell:
                    options = cell["options"]
                    if not isinstance(options, (list, tuple)) or not options:
                        raise ValueError("editable options are a nonempty list of values or (value, label) pairs")
                    pairs = tuple(o if isinstance(o, tuple) else (o, o) for o in options)
                    cells.append(draft_select(pairs, key=str(draft), id=field_id, label=str(label),
                                              selected=None if cell.get("value") is None else str(cell.get("value"))))
                else:
                    cells.append(draft_input(key=str(draft), id=field_id, label=str(label),
                                             value="" if cell.get("value") is None else str(cell.get("value")),
                                             type=str(cell.get("type", "text"))))
            else:
                cells.append("" if cell is None else str(cell))
        rendered.append(cells)
    return (f'<div class="ui-inline-table" data-ui-tool-screen="inline-table">'
            + table(tuple(str(h) for h in headers), rendered, caption=caption, id=key, trusted_html=True) + "</div>")


def inbox_html(items: Sequence[Any], *, id: str | None = None, label: str = "承認待ち",
               approve_label: str = "承認", reject_label: str = "差戻") -> str:
    """📥 Approval queue with on-the-spot actions (pattern 7). Each item is ``{id, title, meta?, by?}``.
    Buttons carry ``data-ui-inbox-act`` (approve|reject) and ``data-ui-row``; the consumer handles the click."""
    if not isinstance(items, (list, tuple)) or not 1 <= len(items) <= 64:
        raise ValueError("inbox has 1..64 items")
    seen, cards = set(), []
    for item in items:
        if not isinstance(item, dict) or set(item) - {"id", "title", "meta", "by"}:
            raise ValueError("an inbox item is {id, title, meta?, by?}")
        iid = _tool_id(item.get("id"), "item id")
        if iid in seen:
            raise ValueError(f"duplicate inbox item {iid!r}")
        seen.add(iid)
        bits = []
        if item.get("meta") is not None:
            bits.append(escape(_tool_text(item["meta"], "inbox meta", limit=120)))
        if item.get("by") is not None:
            bits.append(escape(_tool_text(item["by"], "inbox by", limit=80)))
        meta = f'<p class="ui-muted">{" · ".join(bits)}</p>' if bits else ""
        cards.append(f'<article class="ui-card ui-inbox-item" data-ui-item data-status="pending" data-ui-row="{escape(iid, quote=True)}">'
                     f'<div class="ui-inbox-body"><h3>{escape(_tool_text(item.get("title"), "inbox title", limit=120))}</h3>{meta}</div>'
                     f'<div class="ui-inbox-acts">'
                     f'<button class="ui-button" type="button" data-ui-inbox-act="approve" data-ui-row="{escape(iid, quote=True)}">'
                     f'{escape(_tool_text(approve_label, "approve label", limit=40))}</button>'
                     f'<button class="ui-button" type="button" data-ui-inbox-act="reject" data-ui-row="{escape(iid, quote=True)}">'
                     f'{escape(_tool_text(reject_label, "reject label", limit=40))}</button></div></article>')
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    return (f'<section class="ui-inbox" data-ui-tool-screen="inbox"{identity}>'
            f'<h3>{escape(_tool_text(label, "inbox label", limit=80))}</h3>{"".join(cards)}</section>')


def wizard_html(steps: Sequence[Any], *, id: str, current: int = 0, next_label: str = "次へ") -> str:
    """🧙 Multi-step registration (pattern 8). Each step is ``{title, html}`` (trusted host HTML for the step body).
    Native radios + ``:has()`` show one step; the consumer owns validation and advancing (or a form submit on the last step)."""
    key = _element_id(id)
    if not isinstance(steps, (list, tuple)) or not 2 <= len(steps) <= 8:
        raise ValueError("a wizard has 2..8 steps")
    if type(current) is not int or not 0 <= current < len(steps):
        raise ValueError("current is a step index")
    markers, panels, rules = [], [], []
    for index, step in enumerate(steps):
        if not isinstance(step, dict) or set(step) - {"title", "html"} or "html" not in step:
            raise ValueError("a wizard step is {title, html}")
        if not isinstance(step["html"], str):
            raise ValueError("a wizard step's html is trusted host HTML as text")
        title = _tool_text(step.get("title"), "step title", limit=80)
        sid = f"{key}-s{index}"
        markers.append(f'<label class="ui-wizard-mark"><input type="radio" class="ui-wizard-input" name="{key}" id="{sid}" value="{index}"'
                       f'{" checked" if index == current else ""}><span>{index + 1}. {escape(title)}</span></label>')
        foot = "" if index >= len(steps) - 1 else (
            f'<p class="ui-wizard-next"><label class="ui-button" for="{key}-s{index + 1}">{escape(_tool_text(next_label, "next label", limit=40))}</label></p>')
        panels.append(f'<section class="ui-wizard-panel" data-ui-wizard-step="{index}">'
                      f'<h3>{escape(title)}</h3>{step["html"]}{foot}</section>')
        rules.append(f'#{key}:has(#{sid}:checked) [data-ui-wizard-step="{index}"]{{display:block}}')
    style = f'<style data-ui-wizard="{key}">{" ".join(rules)}</style>'
    return (style + f'<div class="ui-wizard" data-ui-tool-screen="wizard" id="{key}">'
            f'<div class="ui-wizard-marks" aria-label="手順">{"".join(markers)}</div>'
            + "".join(panels) + "</div>")


def dashboard_html(stats: Sequence[Any], *, id: str | None = None, label: str = "ダッシュボード",
                   trusted_html: str = "") -> str:
    """📈 Opening overview (pattern 9): ``stat_tiles`` plus optional trusted host HTML (a table, a figure from DRAgoWing)."""
    if not isinstance(stats, (list, tuple)) or not 1 <= len(stats) <= 12:
        raise ValueError("dashboard has 1..12 stats")
    if not isinstance(trusted_html, str):
        raise ValueError("dashboard trusted_html is host HTML as text")
    tiles = []
    for item in stats:
        if not isinstance(item, (list, tuple)) or len(item) not in (2, 3):
            raise ValueError("a dashboard stat is (label, value) or (label, value, hint)")
        tiles.append(tuple(item))
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    return (f'<section class="ui-dashboard" data-ui-tool-screen="dashboard"{identity}>'
            f'<h3>{escape(_tool_text(label, "dashboard label", limit=80))}</h3>'
            + stat_tiles(tuple(tiles)) + trusted_html + "</section>")


def facet_checks(target_id: str, key: str, options: Sequence[Any], *, id: str, label: str) -> str:
    """🏷️ Checkbox facets with counts (pattern 10 companion). Each option is ``value``, ``(value, label)`` or
    ``(value, label, count)``. Same ``key`` ORs together in records.js; unchecked means no limit on that option."""
    _facet_key(key)
    if not isinstance(options, (list, tuple)) or not 1 <= len(options) <= 32:
        raise ValueError("facet checks have 1..32 options")
    boxes, seen = [], set()
    base = _element_id(id)
    for index, option in enumerate(options):
        count = None
        if isinstance(option, tuple) and len(option) == 3:
            value, text, count = option
            if type(count) is not int or count < 0:
                raise ValueError("a facet count is an integer of 0 or more")
        elif isinstance(option, tuple) and len(option) == 2:
            value, text = option
        elif isinstance(option, str):
            value = text = option
        else:
            raise ValueError("a facet option is value, (value, label) or (value, label, count)")
        if not isinstance(value, str) or not value or "|" in value or value in seen:
            raise ValueError("facet values are unique nonempty text without |")
        seen.add(value)
        oid = f"{base}-{index}"
        said = escape(str(text)) + (f' <span class="ui-muted">({count})</span>' if count is not None else "")
        boxes.append(f'<label class="ui-check"><input type="checkbox" id="{oid}" data-ui-filter-facet="#{_element_id(target_id)}" '
                     f'data-ui-facet="{key}" value="{escape(value, quote=True)}" data-ui-facet-off=""> {said}</label>')
    return (f'<fieldset class="ui-facet-checks" data-ui-tool-screen="facets"><legend>{escape(_tool_text(label, "facet label", limit=80))}</legend>'
            + "".join(boxes) + "</fieldset>")


def bulk_html(headers: Sequence[str], rows: Sequence[Any], *, id: str, action_label: str = "担当を変更",
              selected_label: str = "件選択", caption: str | None = None) -> str:
    """☑️ Multi-select rows with a bulk action bar (pattern 11). Each row is ``{id, cells: [...]}``.
    The bar appears via CSS ``:has(:checked)`` when any row is checked; the consumer owns the action."""
    if not isinstance(headers, (list, tuple)) or not headers or len(headers) > 16:
        raise ValueError("bulk has 1..16 headers")
    if not isinstance(rows, (list, tuple)) or not 1 <= len(rows) <= 64:
        raise ValueError("bulk has 1..64 rows")
    key = _element_id(id)
    body, order, seen = [], [], set()
    for row in rows:
        if not isinstance(row, dict) or set(row) - {"id", "cells"} or "cells" not in row:
            raise ValueError("a bulk row is {id, cells}")
        rid = _tool_id(row.get("id"), "row id")
        if rid in seen:
            raise ValueError(f"duplicate bulk row {rid!r}")
        seen.add(rid)
        order.append(rid)
        cells = row["cells"]
        if not isinstance(cells, (list, tuple)) or len(cells) != len(headers):
            raise ValueError("each bulk row needs one cell per header")
        check = (f'<input class="ui-bulk-check" type="checkbox" id="{key}-{rid}" name="{key}" value="{escape(rid, quote=True)}" '
                 f'data-ui-row="{escape(rid, quote=True)}" aria-label="選択">')
        body.append([check, *[escape("" if c is None else str(c)) for c in cells]])
    table_html_body = table(("選択", *[str(h) for h in headers]), body, caption=caption, id=f"{key}-table",
                            trusted_html=True, row_ids=tuple(order))
    return (f'<div class="ui-bulk" data-ui-tool-screen="bulk" id="{key}">{table_html_body}'
            f'<div class="ui-bulk-bar" role="status">'
            f'<span class="ui-bulk-count"><span class="ui-bulk-n" aria-hidden="true"></span>'
            f'{escape(_tool_text(selected_label, "selected label", limit=40))}</span>'
            f'<button class="ui-button" type="button" data-ui-bulk-act="{escape(_tool_text(action_label, "action label", limit=40), quote=True)}">'
            f'{escape(_tool_text(action_label, "action label", limit=40))}</button></div></div>')


def history_html(entries: Sequence[Any], *, id: str | None = None, label: str = "変更履歴") -> str:
    """🕑 Who changed what, with before → after (pattern 12). Each entry is
    ``{id, when, who, field, old, new}`` and reuses ``revision_html`` for the values."""
    if not isinstance(entries, (list, tuple)) or not 1 <= len(entries) <= 128:
        raise ValueError("history has 1..128 entries")
    seen, items = set(), []
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) - {"id", "when", "who", "field", "old", "new"}:
            raise ValueError("a history entry is {id, when, who, field, old, new}")
        eid = _tool_id(entry.get("id"), "entry id")
        if eid in seen:
            raise ValueError(f"duplicate history entry {eid!r}")
        seen.add(eid)
        items.append(f'<li class="ui-history-item" data-ui-row="{escape(eid, quote=True)}">'
                     f'<header><time class="ui-muted">{escape(_tool_text(entry.get("when"), "when", limit=40))}</time>'
                     f' <span>{escape(_tool_text(entry.get("who"), "who", limit=80))}</span></header>'
                     f'<p><b>{escape(_tool_text(entry.get("field"), "field", limit=80))}</b> '
                     + revision_html(str(entry.get("old", "")), str(entry.get("new", ""))) + "</p></li>")
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    return (f'<section class="ui-history" data-ui-tool-screen="history"{identity}>'
            f'<h3>{escape(_tool_text(label, "history label", limit=80))}</h3>'
            f'<ol class="ui-history-list">{"".join(items)}</ol></section>')


_TOOL_SCREEN_BUILDERS = {
    "kanban": lambda spec: kanban_html(spec["columns"], id=spec.get("id"), label=spec.get("label", "カンバン")),
    "gantt": lambda spec: gantt_html(spec["rows"], start=spec["start"], end=spec["end"], id=spec.get("id"),
                                     label=spec.get("label", "ガントチャート"), ticks=spec.get("ticks", ())),
    "calendar": lambda spec: calendar_month_html(spec["year"], spec["month"], spec.get("events", ()), id=spec.get("id"),
                                                 label=spec.get("label"), weekdays=spec.get("weekdays", ("月", "火", "水", "木", "金", "土", "日"))),
    "timeline": lambda spec: activity_timeline_html(spec["entries"], id=spec.get("id"), label=spec.get("label", "タイムライン")),
    "master-detail": lambda spec: master_detail_html(spec["items"], id=spec["id"], selected=spec.get("selected"),
                                                     list_label=spec.get("list_label", "一覧"), empty=spec.get("empty", "案件を選ぶと詳細がここに出ます")),
    "inline-table": lambda spec: inline_table_html(spec["headers"], spec["rows"], id=spec["id"], caption=spec.get("caption")),
    "inbox": lambda spec: inbox_html(spec["items"], id=spec.get("id"), label=spec.get("label", "承認待ち"),
                                     approve_label=spec.get("approve_label", "承認"), reject_label=spec.get("reject_label", "差戻")),
    "wizard": lambda spec: wizard_html(spec["steps"], id=spec["id"], current=spec.get("current", 0),
                                       next_label=spec.get("next_label", "次へ")),
    "dashboard": lambda spec: dashboard_html(spec["stats"], id=spec.get("id"), label=spec.get("label", "ダッシュボード"),
                                             trusted_html=spec.get("html", "")),
    "facets": lambda spec: (facet_checks(spec["target"], spec["key"], spec["options"], id=spec["id"], label=spec["label"])
                            + (spec["list_html"] if isinstance(spec.get("list_html"), str) else "")),
    "bulk": lambda spec: bulk_html(spec["headers"], spec["rows"], id=spec["id"], action_label=spec.get("action_label", "担当を変更"),
                                   selected_label=spec.get("selected_label", "件選択"), caption=spec.get("caption")),
    "history": lambda spec: history_html(spec["entries"], id=spec.get("id"), label=spec.get("label", "変更履歴")),
}


def tool_screen_html(pattern: str, spec: Any = None, **fields: Any) -> str:
    """Build one of ``TOOL_SCREEN_PATTERNS`` from a dict (or keyword fields). Prefer the named helpers when the
    pattern is known at call time; this entry is for page blocks and ``--example tool-screens``."""
    if pattern not in TOOL_SCREEN_PATTERNS:
        raise ValueError(f"unknown tool-screen pattern {pattern!r}; one of {', '.join(TOOL_SCREEN_PATTERNS)}")
    data = {} if spec is None else dict(spec)
    if fields:
        data.update(fields)
    if not isinstance(data, dict):
        raise ValueError("a tool-screen spec is an object")
    return _TOOL_SCREEN_BUILDERS[pattern](data)


_CSS["tool-screens.css"] = (
    "@layer components{"
    # 1 kanban
    ".ui-kanban{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;align-items:start;margin:8px 0}"
    ".ui-kanban-col{min-width:0}.ui-kanban-stack{display:grid;gap:8px}.ui-kanban-card{margin:0}"
    # 2 gantt
    ".ui-gantt{display:grid;gap:4px;margin:8px 0}.ui-gantt-axis,.ui-gantt-row{display:grid;grid-template-columns:minmax(96px,28%) minmax(0,1fr);gap:8px;align-items:center}"
    ".ui-gantt-label{min-width:0;overflow-wrap:anywhere;font-size:.9rem}.ui-gantt-ticks{display:flex;justify-content:space-between;color:var(--ui-muted);font-size:.75rem}"
    ".ui-gantt-track{display:grid;grid-template-columns:repeat(var(--ui-gantt-days),minmax(0,1fr));height:28px;background:color-mix(in srgb,var(--ui-muted) 18%,transparent);border:1px solid var(--ui-border);border-radius:var(--ui-radius)}"
    ".ui-gantt-bar{min-width:0;margin-block:4px;background:var(--ui-accent);border-radius:2px}"
    # 3 calendar
    ".ui-calendar{margin:8px 0}.ui-cal-grid th,.ui-cal-grid td{width:14.28%;vertical-align:top}.ui-cal-day{min-height:4.5rem}"
    ".ui-cal-day time{display:block;font-weight:600;margin-bottom:4px}.ui-cal-events{list-style:none;margin:0;padding:0;font-size:.75rem}"
    ".ui-cal-events li{margin:2px 0;overflow-wrap:anywhere}.ui-cal-empty{background:transparent}"
    # 4 timeline
    ".ui-activity{margin:8px 0}.ui-activity-list{list-style:none;margin:0;padding:0;border-left:2px solid var(--ui-border)}"
    ".ui-activity-item{display:grid;grid-template-columns:minmax(64px,max-content) minmax(0,1fr);gap:8px 16px;margin:0;padding:8px 0 8px 16px;position:relative}"
    ".ui-activity-item::before{content:\"\";position:absolute;left:-5px;top:1.1em;width:8px;height:8px;border-radius:50%;background:var(--ui-accent)}"
    # 5 master-detail
    ".ui-master-detail{display:grid;grid-template-columns:minmax(160px,32%) minmax(0,1fr);gap:12px;margin:8px 0;align-items:start}"
    ".ui-md-list{display:grid;gap:4px;min-width:0}.ui-md-row{display:block;margin:0}.ui-md-input{position:absolute;inline-size:1px;block-size:1px;margin:0;overflow:hidden;clip-path:inset(50%);opacity:0}"
    ".ui-md-pick{display:grid;gap:2px;padding:8px 12px;border:1px solid var(--ui-border);border-radius:var(--ui-radius);cursor:pointer;min-height:44px}"
    ".ui-md-input:checked+.ui-md-pick{border-color:var(--ui-accent);outline:2px solid var(--ui-accent);outline-offset:-2px}"
    ".ui-md-input:focus-visible+.ui-md-pick{outline:2px solid var(--ui-accent);outline-offset:2px}"
    ".ui-md-detail{min-width:0;border:1px solid var(--ui-border);border-radius:var(--ui-radius);padding:12px;background:var(--ui-panel)}"
    ".ui-md-panel{display:none}.ui-md-empty{margin:0}"
    "@media(max-width:600px){.ui-master-detail{grid-template-columns:1fr}}"
    # 7 inbox
    ".ui-inbox{display:grid;gap:8px;margin:8px 0}.ui-inbox-item{display:flex;flex-wrap:wrap;gap:12px;align-items:center;justify-content:space-between;margin:0}"
    ".ui-inbox-body{min-width:0;flex:1 1 200px}.ui-inbox-acts{display:flex;flex-wrap:wrap;gap:8px}"
    ".ui-inbox-acts .ui-button[data-ui-inbox-act=approve]{border-color:var(--ui-accent);font-weight:600}"
    # 8 wizard
    ".ui-wizard{margin:8px 0}.ui-wizard-marks{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:12px}"
    ".ui-wizard-mark{display:inline-block}.ui-wizard-input{position:absolute;inline-size:1px;block-size:1px;margin:0;overflow:hidden;clip-path:inset(50%);opacity:0}"
    ".ui-wizard-mark span{display:inline-block;padding:8px 12px;border:1px solid var(--ui-border);border-radius:var(--ui-radius);min-height:44px;box-sizing:border-box}"
    ".ui-wizard-input:checked+span{border-color:var(--ui-accent);font-weight:700;outline:2px solid var(--ui-accent);outline-offset:-2px}"
    ".ui-wizard-panel{display:none;border:1px solid var(--ui-border);border-radius:var(--ui-radius);padding:12px;background:var(--ui-panel)}"
    ".ui-wizard-next{margin:16px 0 0;text-align:end}.ui-wizard-next .ui-button{cursor:pointer}"
    # 9 dashboard
    ".ui-dashboard{margin:8px 0}"
    # 10 facets
    ".ui-facet-checks{border:1px solid var(--ui-border);border-radius:var(--ui-radius);padding:8px 12px;margin:8px 0}"
    ".ui-facet-checks legend{padding:0 4px}.ui-facet-checks .ui-check{display:flex;align-items:center;gap:8px;min-height:44px}"
    # 11 bulk (count via CSS counters: no script)
    ".ui-bulk{margin:8px 0;counter-reset:ui-bulk}.ui-bulk-check:checked{counter-increment:ui-bulk}"
    ".ui-bulk-bar{display:none;flex-wrap:wrap;align-items:center;gap:12px;margin-top:8px;padding:8px 12px;"
    "border:1px solid var(--ui-border);border-radius:var(--ui-radius);background:var(--ui-panel)}"
    ".ui-bulk:has(.ui-bulk-check:checked) .ui-bulk-bar{display:flex}"
    ".ui-bulk-n::before{content:counter(ui-bulk)}"
    ".ui-bulk-check{width:1.25rem;height:1.25rem;accent-color:var(--ui-accent)}"
    # 12 history
    ".ui-history{margin:8px 0}.ui-history-list{list-style:none;margin:0;padding:0;display:grid;gap:8px}"
    ".ui-history-item{border:1px solid var(--ui-border);border-radius:var(--ui-radius);padding:8px 12px;background:var(--ui-panel)}"
    ".ui-history-item header{display:flex;flex-wrap:wrap;gap:8px 16px;margin-bottom:4px}"
    "@media(forced-colors:active){.ui-gantt-bar{background:Mark}.ui-activity-item::before{background:CanvasText}}"
    "}\n")


def card(
    text: str = "", *, title: str | None = None, trusted_html: str | None = None, heading_level: int = 2
) -> str:
    """Escaped text or trusted HTML container using the stable v1 .ui-card class.

    ``heading_level`` (1-6) sets the title element so the card fits the page outline.
    Pass either ``text`` or ``trusted_html``, not both.
    """
    if type(heading_level) is not int or not 1 <= heading_level <= 6:
        raise ValueError("heading_level must be an integer from 1 to 6")
    if trusted_html is not None and text:
        raise ValueError("pass either text or trusted_html, not both")
    heading = f"<h{heading_level}>{escape(title)}</h{heading_level}>" if title else ""
    body = escape(text) if trusted_html is None else trusted_html
    return f'<article class="ui-card">{heading}{body}</article>'



def _spec_text(value: Any, label: str, *, limit: int = 4000, required: bool = False) -> str:
    """Plain text from a consumer's spec: bounded, no control characters or lone surrogates; never HTML."""
    if (not isinstance(value, str) or len(value) > limit
            or any(ord(c) < 32 and c not in "\n\t" for c in value)
            or any(0xD800 <= ord(c) <= 0xDFFF for c in value)
            or required and not value.strip()):
        raise ValueError(f"invalid {label}")
    return value


def _spec_href(value: Any) -> str:
    """A link from a consumer's spec: a path relative to the generated page, or HTTPS without credentials."""
    value = _spec_text(value, "link href", limit=2048, required=True)
    # Do not let browser URL preprocessing turn whitespace/backslashes into
    # an executable scheme or a protocol-relative external destination.
    if any(c.isspace() for c in value) or "\\" in value:
        raise ValueError("link href must not contain whitespace or backslashes")
    parsed = urlsplit(value)
    if parsed.scheme:
        if parsed.scheme != "https" or not parsed.hostname or parsed.username is not None or parsed.password is not None:
            raise ValueError("external links must be HTTPS without credentials")
        try:
            parsed.port
        except ValueError:
            raise ValueError("invalid HTTPS port") from None
    elif parsed.netloc or value.startswith("/") or ":" in parsed.path.split("/", 1)[0]:
        raise ValueError("local links must be relative to the generated page")
    return value


def study_validate(spec: Any) -> dict:
    """Generic study set: one stable id, ordered questions, plain text (not HTML).

    Optional example/formula/hint/bound are separate paragraphs. Answer indexes
    are zero-based. A result is a session result, not proof of mastery.
    """
    if not isinstance(spec, dict) or set(spec) - {"id", "questions", "title", "page_size"}:
        raise ValueError("study has id, questions and optional title and page_size")
    key = spec.get("id")
    if not isinstance(key, str) or not _SLUG40.fullmatch(key):
        raise ValueError("study id is 1..40 of a-z, 0-9 and -")
    questions = spec.get("questions")
    if not isinstance(questions, list) or not 1 <= len(questions) <= 200:
        raise ValueError("study has 1..200 questions")
    page_size = spec.get("page_size", 10)
    if type(page_size) is not int or not 1 <= page_size <= 200:
        raise ValueError("study page_size is 1..200")
    result = []
    for q in questions:
        if not isinstance(q, dict) or set(q) - {"question", "choices", "answer", "explain", "example", "formula", "hint", "bound"}:
            raise ValueError("unknown study question field")
        choices = q.get("choices")
        if not isinstance(choices, list) or not 2 <= len(choices) <= 8:
            raise ValueError("study question has 2..8 choices")
        choices = [_spec_text(c, "choice", limit=1000, required=True) for c in choices]
        if len({c.strip() for c in choices}) != len(choices):
            raise ValueError("study choices must be distinct")
        answer = q.get("answer")
        if type(answer) is not int or not 0 <= answer < len(choices):
            raise ValueError("study answer is a zero-based choice index")
        item = {"question": _spec_text(q.get("question"), "question", required=True),
                "choices": choices, "answer": answer,
                "explain": _spec_text(q.get("explain"), "explanation", required=True)}
        for field in ("example", "formula", "hint", "bound"):
            if field in q:
                item[field] = _spec_text(q[field], field, required=True)
        result.append(item)
    return {"id": key, "title": _spec_text(spec.get("title", "演習"), "study title", limit=200, required=True),
            "questions": result, "page_size": page_size}


def _study_paragraphs(value: str) -> str:
    return "".join(f"<p>{escape(p)}</p>" for p in value.split("\n\n") if p.strip())


def study_html(spec: Any) -> str:
    """Static-first question cards, native radio choices and collapsible solutions.

    No network or storage; a host supplies content. Formula text is Unicode
    (not executable TeX/HTML). Use component_parts("study", spec) for the script
    and styling, or a study block in page_document().
    """
    data = study_validate(spec)
    key = "ui-study-" + data["id"]
    questions = data["questions"]
    cards = []
    for i, q in enumerate(questions, 1):
        ident = f"{key}-{i}"
        example = ('<div class="ui-study-example"><strong>具体例</strong>'
                   + _study_paragraphs(q["example"]) + '</div>') if "example" in q else ""
        formula = f'<p class="ui-study-formula">{escape(q["formula"])}</p>' if "formula" in q else ""
        hint = ('<details><summary>ヒント</summary>' + _study_paragraphs(q["hint"]) + '</details>') if "hint" in q else ""
        choices = "".join(f'<label class="ui-study-choice"><input type="radio" name="{ident}" value="{j}">'
                          f'<span>{chr(65+j)}. {escape(c)}</span></label>' for j, c in enumerate(q["choices"]))
        bound = ('<div class="ui-study-bound"><strong>大小・上下限</strong>'
                 + _study_paragraphs(q["bound"]) + '</div>') if "bound" in q else ""
        cards.append(f'<article class="ui-card ui-study-card" data-study-answer="{q["answer"]}">'
                     f'{example}{formula}<fieldset><legend>{i}. {escape(q["question"])}</legend>'
                     f'{hint}{choices}</fieldset><p data-study-result role="status" hidden></p>'
                     f'<details data-study-solution><summary>正解・解説</summary>'
                     f'<p><strong>正解: {chr(65+q["answer"])}. {escape(q["choices"][q["answer"]])}</strong></p>'
                     f'{_study_paragraphs(q["explain"])}{bound}</details></article>')
    gauge = progress_html("回答済み", id=key + "-progress", value=0, maximum=len(cards))
    pages = -(-len(cards) // data["page_size"])
    navigation = ""
    if pages > 1:
        pager = pager_html(pages, variant="slider", label="問題の移動",
                           words={"page": "表示範囲"}, id=key + "-pager")
        navigation = '<div data-study-nav hidden>' + pager + '</div>'
    return (f'<section class="ui-study ui-panel" id="{key}" data-ui-study data-study-page-size="{data["page_size"]}" aria-labelledby="{key}-title">'
            f'<h2 id="{key}-title">{escape(data["title"])}</h2>'
            f'<div data-study-controls hidden>{gauge}<button type="button" data-study-grade>採点</button>'
            '<label><input type="checkbox" data-study-wrong disabled> 誤答のみ</label>'
            '<p data-study-score role="status"></p></div>' + "".join(cards)
            + '<p data-study-empty hidden role="status">表示する問題はありません。</p>'
            + navigation + '<p class="ui-muted">この演習での正解は習得確定を意味しません。</p></section>')


def study_css() -> str:
    """Only pages using a study set need these layout rules."""
    return ("@layer components{.ui-study,.ui-study-card,.ui-study fieldset{min-width:0}"
            ".ui-study fieldset{border:0;padding:0;margin:.5rem 0}"
            ".ui-study legend{font-weight:600;max-width:100%;overflow-wrap:anywhere}"
            ".ui-study p,.ui-study summary,.ui-study-choice span{overflow-wrap:anywhere}"
            ".ui-study-formula{white-space:pre-wrap;overflow-wrap:anywhere;font-variant-numeric:tabular-nums}"
            ".ui-study-choice{display:flex;align-items:center;gap:.6rem;min-height:44px;padding:.25rem .4rem;"
            "border-bottom:1px solid var(--ui-border);cursor:pointer}"
            ".ui-study-choice input{flex:none}.ui-study-choice span{min-width:0}"
            ".ui-study [data-study-controls]{display:flex;align-items:center;gap:.6rem;flex-wrap:wrap}"
            ".ui-study [data-study-nav][hidden],.ui-study [data-study-empty][hidden]{display:none}"
            ".ui-study [data-study-controls][hidden],.ui-study-card[hidden],.ui-study [data-study-result][hidden]{display:none}"
            ".ui-study [data-study-controls] [data-ui-progress],.ui-study [data-study-score]{flex-basis:100%}"
            ".ui-study [data-study-grade]{min-height:44px}.ui-study summary{cursor:pointer;min-height:32px}"
            ".ui-study-card[data-study-state=wrong] [data-study-result]{color:var(--ui-danger)}"
            ".ui-study-card[data-study-state=correct] [data-study-result]{color:var(--ui-accent)}}")


_JS["study.js"] = r"""// Study sessions: native radio groups, explicit grading and wrong-only review.
export function bindStudy(root=document){
  const sets=[...(root.matches?.("[data-ui-study]")?[root]:[]),...root.querySelectorAll("[data-ui-study]")];
  for(const set of sets){
    if(set.hasAttribute("data-study-mounted"))continue;
    set.setAttribute("data-study-mounted","");
    const cards=[...set.querySelectorAll(".ui-study-card")],controls=set.querySelector("[data-study-controls]");
    const wrong=set.querySelector("[data-study-wrong]"),score=set.querySelector("[data-study-score]");
    const picked=card=>card.querySelector("input:checked");
    const refresh=()=>{
      const count=cards.filter(picked).length;
      setProgress(set.querySelector("[data-ui-progress]"),count);
      return count;
    };
    const size=Number(set.dataset.studyPageSize),nav=set.querySelector("[data-study-nav]");
    const pager=nav?.querySelector("[data-ui-pager]"),empty=set.querySelector("[data-study-empty]");
    let page=0;
    const filter=()=>{
      const eligible=cards.filter(card=>!wrong.checked||card.dataset.studyState==="wrong");
      const pages=Math.ceil(eligible.length/size);
      page=Math.max(0,Math.min(page,pages-1));
      const shown=eligible.slice(page*size,(page+1)*size),visible=new Set(shown);
      for(const card of cards)card.hidden=!visible.has(card);
      // Pager owns navigation, bounds, labels and accessibility. Study only filters the cards.
      if(pager){pagerSet(pager,page,Math.max(1,pages));nav.hidden=pages<=1}
      empty.hidden=eligible.length!==0;
    };
    pager?.addEventListener("ui-pager",event=>{page=event.detail.index;filter()});
    const clear=()=>{
      const wasFiltered=wrong.checked;wrong.checked=false;wrong.disabled=true;score.textContent="";
      for(const card of cards){delete card.dataset.studyState;card.querySelector("[data-study-result]").hidden=true}
      if(wasFiltered)page=0;
      filter();refresh();
    };
    set.addEventListener("change",event=>{
      if(event.target===wrong){page=0;filter();return}
      if(event.target.matches("input[type=radio]"))clear();
    });
    set.querySelector("[data-study-grade]").addEventListener("click",()=>{
      let correct=0,missed=0,unanswered=0;
      for(const card of cards){
        const value=picked(card);
        const state=!value?"unanswered":value.value===card.dataset.studyAnswer?"correct":"wrong";
        card.dataset.studyState=state;
        if(state==="correct")correct++;else if(state==="wrong")missed++;else unanswered++;
        const out=card.querySelector("[data-study-result]");
        out.textContent=state==="correct"?"正解":state==="wrong"?"不正解":"未回答";out.hidden=false;
        if(value)card.querySelector("[data-study-solution]").open=true;
      }
      score.textContent=correct+" / "+cards.length+" 正解・誤答 "+missed+"・未回答 "+unanswered;
      wrong.disabled=missed===0;if(!missed)wrong.checked=false;filter();refresh();
      // The host may record completion or export this attempt. No storage or mastery judgment here.
      set.dispatchEvent(new CustomEvent("ui-study-graded",{bubbles:true,detail:{
        id:set.id.slice("ui-study-".length),correct,wrong:missed,unanswered,
        answers:cards.map((card,index)=>({index,choice:picked(card)?Number(picked(card).value):null,state:card.dataset.studyState}))
      }}));
    });
    controls.hidden=false;clear();
  }
  return sets;
}
if(typeof document!=="undefined"){bindStudy();document.addEventListener("ui-view",()=>bindStudy())}
"""


MODE_PANELS = ("simulation", "explanation", "quiz")
_MODE_PANEL_LABELS = {"simulation": "シミュレーション", "explanation": "解説", "quiz": "クイズ"}


def mode_panels_html(panels: Any, *, id: str, labels: Mapping[str, str] | None = None) -> str:
    """🗂️ One region that mounts simulation, explanation and quiz as radio tabs (no script).

    ``panels`` maps each of ``simulation``, ``explanation`` and ``quiz`` to trusted HTML.
    Hosts keep live canvases in the simulation panel and fill the quiz panel with ``quiz_html``.
    """
    if not isinstance(panels, Mapping) or set(panels) != set(MODE_PANELS):
        raise ValueError("mode panels need simulation, explanation and quiz")
    names = dict(_MODE_PANEL_LABELS)
    if labels is not None:
        if not isinstance(labels, Mapping) or set(labels) - set(MODE_PANELS):
            raise ValueError("mode panel labels name simulation, explanation or quiz")
        for key, value in labels.items():
            names[key] = _spec_text(value, "mode panel label", limit=100, required=True)
    if not isinstance(id, str) or not _SLUG40.fullmatch(id):
        raise ValueError("tabs id is 1..40 of a-z, 0-9 and -")
    return _tabs_markup([(names[mode], panels[mode]) for mode in MODE_PANELS], id=id,
                        container_class="ui-tabs ui-mode-panels", container_attrs=" data-ui-mode-panels",
                        panel_attrs=tuple(f' data-ui-mode="{mode}"' for mode in MODE_PANELS))


def mode_panels_css() -> str:
    """The tab rules, which the mode strip shares; not part of bundled_css()."""
    return tabs_css()


_JS["quiz.js"] = asset_text("quiz.js")



# Relative media time is independent of the UTC appointment timeline.
MEDIA_MAX_US = 86_400_000_000
MEDIA_MAX_CLIPS = 512


def media_timeline_spec(tracks: Any, *, duration_us: int) -> dict:
    """Validate a detached, display-only relative timeline (integer microseconds).

    Each track has id, label, clips. Each clip has id, label, start_us, duration_us.
    Tracks preserve their order, clips sort by time, gaps remain gaps. Use separate
    tracks for simultaneous clips; overlapping clips in one track are rejected.
    No audio/video files, playback, conversion or persistence are performed.
    """
    total = _bounded_int(duration_us, "timeline duration_us", 1, MEDIA_MAX_US)
    if not isinstance(tracks, list) or not 1 <= len(tracks) <= 16:
        raise ValueError("timeline needs 1..16 tracks")
    rows, track_ids, count = [], set(), 0
    for track in tracks:
        if not isinstance(track, dict) or set(track) != {"id", "label", "clips"}:
            raise ValueError("track needs id, label, clips")
        key = _element_id(track["id"])
        if len(key) > 80 or key in track_ids:
            raise ValueError("unique bounded track ids required")
        track_ids.add(key)
        label = _spec_text(track["label"], "track label", limit=120, required=True)
        clips = track["clips"]
        if not isinstance(clips, list) or count + len(clips) > MEDIA_MAX_CLIPS:
            raise ValueError("timeline clip limit")
        count += len(clips)
        items, clip_ids = [], set()
        for clip in clips:
            if not isinstance(clip, dict) or set(clip) != {"id", "label", "start_us", "duration_us"}:
                raise ValueError("clip needs id, label, start_us, duration_us")
            clip_id = _element_id(clip["id"])
            if len(clip_id) > 80 or clip_id in clip_ids:
                raise ValueError("unique bounded clip ids within a track required")
            clip_ids.add(clip_id)
            start = _bounded_int(clip["start_us"], "clip start_us", 0, total - 1)
            length = _bounded_int(clip["duration_us"], "clip duration_us", 1, total - start)
            items.append({"id": clip_id, "label": _spec_text(clip["label"], "clip label",
                          limit=120, required=True), "start_us": start, "duration_us": length})
        items.sort(key=lambda clip: clip["start_us"])
        end = 0
        for item in items:
            if item["start_us"] < end:
                raise ValueError("overlapping clips need separate tracks")
            end = item["start_us"] + item["duration_us"]
        rows.append({"id": key, "label": label, "clips": items})
    return {"duration_us": total, "tracks": rows}


def _media_active(spec, position_us):
    at = _bounded_int(position_us, "position_us", 0, spec["duration_us"])
    return {row["id"]: clip["id"] for row in spec["tracks"] for clip in row["clips"]
            if clip["start_us"] <= at < clip["start_us"] + clip["duration_us"]}


def media_timeline_at(tracks: Any, *, duration_us: int, position_us: int) -> dict[str, str]:
    """Active track ID → clip ID at one supplied time. Gaps and the exclusive end are empty."""
    return _media_active(media_timeline_spec(tracks, duration_us=duration_us), position_us)


def media_audio_track(notes: Any, *, id: str = "audio", label: str = "音符") -> dict:
    """Project a caller-supplied integer-microsecond score; retain exact note timing."""
    if not isinstance(notes, list) or len(notes) > MEDIA_MAX_CLIPS:
        raise ValueError("invalid note plan")
    clips = []
    for i, note in enumerate(notes):
        if not isinstance(note, dict) or not {"note", "start_us", "duration_us"} <= note.keys():
            raise ValueError("expected planned note")
        clips.append({"id": f"note-{i}", "label": note["note"],
                      "start_us": note["start_us"], "duration_us": note["duration_us"]})
    return media_timeline_spec([{"id": id, "label": label, "clips": clips}],
                               duration_us=MEDIA_MAX_US)["tracks"][0]


def media_frame_track(delays_ms: Any, *, order: str = "forward",
                      id: str = "video", label: str = "映像") -> dict:
    """Project requested frame holds using the existing gif_frame_order.

    These are scheduled source holds, not post-quantization/encoded GIF timing.
    """
    if not isinstance(delays_ms, list) or len(delays_ms) > MEDIA_MAX_CLIPS:
        raise ValueError("invalid frame holds")
    delays = [_bounded_int(d, "frame delay ms", 1, 60_000) for d in delays_ms]
    indices = gif_frame_order(len(delays), order)
    clips, start = [], 0
    for i, frame in enumerate(indices):
        duration = delays[frame] * 1000
        clips.append({"id": f"frame-{i}", "label": f"Frame {frame + 1}",
                      "start_us": start, "duration_us": duration})
        start += duration
    return media_timeline_spec([{"id": id, "label": label, "clips": clips}],
                               duration_us=MEDIA_MAX_US)["tracks"][0]


_MEDIA_TIMELINE_CSS = (
    ".ui-media-timeline{--ui-media-position:0%;margin:var(--ui-space) 0;min-width:0}"
    ".ui-media-track{display:grid;grid-template-columns:minmax(0,7rem) minmax(0,1fr);gap:.5rem;align-items:center;margin:.3rem 0}"
    ".ui-media-label{overflow-wrap:anywhere}"
    ".ui-media-lane{position:relative;min-width:0;height:2rem;margin:0;padding:0;list-style:none;background:var(--ui-panel);border:1px solid var(--ui-border)}"
    ".ui-media-clip{position:absolute;inset-block:.15rem;overflow:hidden;white-space:nowrap;text-overflow:ellipsis;"
    "border:1px solid var(--ui-accent);background:var(--ui-panel);color:var(--ui-fg);border-radius:.25rem;box-sizing:border-box}"
    ".ui-media-clip[aria-current=time]{box-shadow:inset 0 -3px var(--ui-accent);font-weight:700}"
    ".ui-media-lane::after{content:'';position:absolute;inset-block:0;left:var(--ui-media-position);border-left:2px solid var(--ui-danger);pointer-events:none}"
    ".ui-media-axis{display:flex;justify-content:space-between;gap:1rem;margin-left:7.5rem;font-size:.8em;color:var(--ui-muted)}"
    "@media(max-width:600px){.ui-media-track{grid-template-columns:minmax(0,4.5rem) minmax(0,1fr)}.ui-media-axis{margin-left:5rem}}"
)


def media_timeline_css() -> str:
    return _MEDIA_TIMELINE_CSS


def media_timeline_html(tracks: Any, *, duration_us: int, position_us: int = 0,
                        label: str = "タイムライン") -> str:
    """Static track/clip view; the caller owns the observed playback position."""
    spec = media_timeline_spec(tracks, duration_us=duration_us)
    total = spec["duration_us"]
    active = _media_active(spec, position_us)
    title = escape(_spec_text(label, "timeline label", limit=120, required=True), quote=True)
    def pct(value):
        return f"{value * 100 / total:.12f}%"
    def sec(value):
        return f"{value // 1_000_000}.{value % 1_000_000:06d}".rstrip("0").rstrip(".")
    parts = [f'<figure class="ui-media-timeline" data-ui-media-timeline data-duration-us="{total}" data-position-us="{position_us}"'
             f' style="--ui-media-position:{pct(position_us)}"><figcaption>{title}</figcaption>',
             f'<div class="ui-media-axis"><span>0 s</span><span>{sec(total)} s</span></div>']
    for track in spec["tracks"]:
        name = escape(track["label"], quote=True)
        parts.append(f'<div class="ui-media-track" data-track="{track["id"]}"><span class="ui-media-label">{name}</span>'
                     f'<ol class="ui-media-lane" aria-label="{name}">')
        for clip in track["clips"]:
            start, length = clip["start_us"], clip["duration_us"]
            text = escape(clip["label"], quote=True)
            description = f"{text}: {sec(start)}–{sec(start + length)} s"
            current = ' aria-current="time"' if active.get(track["id"]) == clip["id"] else ""
            parts.append(f'<li class="ui-media-clip" data-clip="{clip["id"]}" data-start-us="{start}" data-duration-us="{length}"{current}'
                         f' style="left:{pct(start)};width:{pct(length)}" title="{description}" aria-label="{description}">{text}</li>')
        parts.append("</ol></div>")
    parts.append("</figure>")
    return "".join(parts)


PAGE_SCHEMA = "pswb-page/1"
PAGE_BLOCKS = ("heading", "text", "output", "table", "card", "links", "image", "kv", "badges", "section", "tabs", "runbook", "journal", "stats", "progress", "details", "study", "quiz", "mode-panels", "media-timeline", "revision", "file-capacity", "params", "tool-screen", "notice", "stepper", "list", "face",
               "accordion", "bubbles", "breadcrumb", "checklist", "dialog", "divider", "filter", "gallery", "rating", "screen", "switch",
               "nav", "menu", "pager", "search")
_STATIC_PAGE_BLOCKS = frozenset({"heading", "text", "output", "table", "card", "links", "image", "kv",
                                 "badges", "section", "tabs", "mode-panels", "stats", "progress", "details", "media-timeline", "revision", "params", "tool-screen", "notice", "stepper", "list", "face",
                                 "accordion", "bubbles", "breadcrumb", "checklist", "dialog", "divider", "filter", "gallery", "rating", "screen", "switch",
                                 "nav", "menu", "pager", "search"})
# 🗂️ tabs: CSS-only radio tabs (no script), up to this many per block; page_document adds the rules below.
_TABS_MAX = 8
_TABS_CSS = (".ui-tabs{margin:var(--ui-space) 0}"
             # ↔️ the heads: one row that scrolls sideways; contain: its width never widens the page round it. A picked label is the
             # row's only snap point for a moment, so the row brings it to the middle and then scrolls freely again
             ".ui-tab-row{box-sizing:border-box;flex:0 0 100%;contain:inline-size;overflow-x:auto;overflow-y:hidden;"
             "overscroll-behavior-x:contain;scrollbar-width:thin;scroll-snap-type:x mandatory;white-space:nowrap}"
             ".ui-tab-row>span:has(:checked){animation:ui-tab-pick .1s}@keyframes ui-tab-pick{from,to{scroll-snap-align:center}}"
             # its far edge fades while more follow (a row that fits has no scroll timeline, so no fade)
             "@supports(animation-timeline:scroll()){@media not print{.ui-tab-row{animation:ui-tab-more linear both;animation-timeline:scroll(self inline);"
             "mask-image:linear-gradient(90deg,#000 calc(100% - var(--ui-tab-more,0px)),transparent)}}}@keyframes ui-tab-more{0%,96%{--ui-tab-more:48px}to{--ui-tab-more:0px}}"
             ".ui-tab-row>span{display:inline-block;position:relative;max-inline-size:88%;vertical-align:bottom}"
             ".ui-tab-input{position:absolute;inset:0;box-sizing:border-box;inline-size:100%;block-size:100%;margin:0;opacity:0;pointer-events:none}"
             ".ui-tab{display:flex;align-items:center;box-sizing:border-box;min-block-size:48px;padding:8px 16px;margin:0 8px 8px 0;"
             "white-space:break-spaces;overflow-wrap:anywhere;border:1px solid var(--ui-border);"
             "border-radius:var(--ui-radius);cursor:pointer;color:var(--ui-muted)}.ui-tab-input:checked+.ui-tab{color:var(--ui-fg);"
             "border-color:var(--ui-accent);background:var(--ui-panel)}.ui-tab-input:focus-visible+.ui-tab{outline:2px solid var(--ui-accent);"
             "outline-offset:-2px}.ui-tab-panel img{max-width:100%;height:auto}"
             # 🔽 look: select. Its panels carry their names, read where they are all shown: on paper, or without :has()
             ".ui-tab-row>select{box-sizing:border-box;min-inline-size:0;max-inline-size:100%;min-block-size:48px;padding:8px 16px;font:inherit;color:var(--ui-fg);"
             "background:var(--ui-panel);border:1px solid var(--ui-accent);border-radius:var(--ui-radius);cursor:pointer}.ui-tab-row>select:focus-visible{outline:2px solid var(--ui-accent);outline-offset:-2px}"
             ".ui-tabs>label.ui-tab-row{display:none}.ui-tab-panel[data-ui-tab]::before{content:attr(data-ui-tab);display:block;margin-block:16px 8px;font-weight:700}"
             "@supports selector(:has(*)){.ui-tab-panel{display:none}"
             "@media not print{.ui-tabs>label.ui-tab-row{display:flex;align-items:center;gap:8px;margin-block-end:8px}.ui-tab-panel[data-ui-tab]::before{content:none}}}"
             + "".join(f".ui-tabs:has(>.ui-tab-row>span:nth-child({k})>.ui-tab-input:checked,>.ui-tab-row>select>option:nth-child({k}):checked)>.ui-tab-panel:nth-child({k + 1}){{display:block}}" for k in range(1, _TABS_MAX + 1))
             + "@media print{.ui-tab-row{overflow:visible;white-space:normal}.ui-tab-panel[data-ui-tab]{display:block}}")


def tabs_css() -> str:
    """🗂️ The rules ``tabs_html`` needs (radio tabs, up to 8 per group): for a page that does not load them with ``page_document``."""
    return _TABS_CSS


def tabs_html(tabs: Any, *, id: str) -> str:
    """🗂️ Tabs with no script: ``tabs`` lists 2..8 ``(label, trusted_html)``, the first shown; ``id`` (1..40 of a-z, 0-9, -) names the group.
    The labels stay on one row, which scrolls sideways when they are wider than the page; the picked or focused one comes into view.
    Radio inputs and labels, so the keyboard and a page without JavaScript both work; the rules are ``tabs_css()`` (or ``component_parts("tabs", …)``).
    A panel's animations start each time it is shown (``display`` turns it on), so a bar can grow on its own when its tab opens."""
    if not isinstance(tabs, (list, tuple)) or not 2 <= len(tabs) <= _TABS_MAX or any(not isinstance(t, (list, tuple)) or len(t) != 2 for t in tabs):
        raise ValueError(f"tabs lists 2..{_TABS_MAX} (label, html)")
    if not isinstance(id, str) or not _SLUG40.fullmatch(id):
        raise ValueError("tabs id is 1..40 of a-z, 0-9 and -")
    return _tabs_markup(tabs, id=id)


def _tabs_markup(tabs: Any, *, id: str, container_class: str = "ui-tabs",
                 container_attrs: str = "", panel_attrs: tuple[str, ...] | None = None, select: str = "") -> str:
    """Shared radio-tab markup. Extra attributes are written on the container and each direct panel.
    ``select`` (its accessible name) puts a native pull-down in place of the row of labels."""
    name = f"ui-tabs-{id}"
    extras = panel_attrs if panel_attrs is not None else ("",) * len(tabs)
    if len(extras) != len(tabs):
        raise ValueError("tabs panel attributes match the tab list")
    labels = [escape(_spec_text(label, "tab label", limit=100, required=True)) for label, _ in tabs]
    if select:
        # autocomplete=off: a reload opens the first panel again, as the pull-down says
        heads = (f'<label class="ui-tab-row"><span aria-hidden="true">🗂️</span><select id="{name}" aria-label="{escape(select, quote=True)}" autocomplete="off">'
                 + "".join(f"<option>{label}</option>" for label in labels) + "</select></label>")
        extras = [f'{extra} data-ui-tab="{label}"' for extra, label in zip(extras, labels)]
    else:
        heads = '<div class="ui-tab-row">' + "".join(
            f'<span><input type="radio" class="ui-tab-input" name="{name}" id="{name}-{i}"{" checked" if i == 0 else ""}>'
            f'<label class="ui-tab" for="{name}-{i}">{label}</label></span>' for i, label in enumerate(labels)) + "</div>"
    panels = "".join(f'<div class="ui-tab-panel"{extra}>{body}</div>' for extra, (_, body) in zip(extras, tabs))
    return f'<div class="{container_class}" data-ui-tabs{container_attrs}>{heads}{panels}</div>'


def _page_stats_block(block: Mapping[str, Any]) -> str:
    items = block.get("items")
    if not isinstance(items, list) or not 1 <= len(items) <= 100:
        raise ValueError("stats has 1..100 items")
    checked = []
    for item in items:
        if not isinstance(item, list) or len(item) not in (2, 3):
            raise ValueError("stat items are [label, value, optional hint]")
        label, value, *hint = item
        if type(value) in (int, float):
            try:
                finite = math.isfinite(value)
            except OverflowError:
                finite = False
            if not finite:
                raise ValueError("stat number must be finite")
            value = str(value)
        value = _spec_text(value, "stat value", limit=1000)
        label = _spec_text(label, "stat label", limit=300, required=True)
        checked.append((label, value, *(_spec_text(h, "stat hint", limit=500) for h in hint)))
    return stat_tiles(tuple(checked))


def _page_face_block(block: Mapping[str, Any]) -> str:
    wear, colors = block.get("wear", []), block.get("colors", {})
    if not isinstance(wear, list) or not isinstance(colors, dict):
        raise ValueError("face wear is a list and colors a mapping")
    from pswlib.round_face import round_face_html   # 🙂 #711 Phase 3: the round face lives in pswlib/round_face.py

    return round_face_html(wear=wear, colors=colors, size=block.get("size", 96), label=block.get("label", ""),
                           expression=block.get("expression"), eyes=block.get("eyes"), mouth=block.get("mouth"),
                           cheeks=block.get("cheeks"), emoji=block.get("emoji", ""), style=block.get("style", "flat"),
                           shape=block.get("shape", "round"), badge=block.get("badge", ""))


def _stepper_steps(steps: Any) -> list[tuple[str, str]]:
    """Each step as (label, note): a step is text or ``{label, note?}``."""
    if not isinstance(steps, list) or not 2 <= len(steps) <= 8:
        raise ValueError("stepper has 2..8 steps")
    out = []
    for step in steps:
        note = ""
        if isinstance(step, dict):
            if step.keys() - {"label", "note"}:
                raise ValueError("a step is text or has label and optional note")
            note = _spec_text(step["note"], "step note", limit=100) if "note" in step else ""
            step = step.get("label")
        out.append((_spec_text(step, "step", limit=100, required=True), note))
    return out


def _page_stepper_block(block: Mapping[str, Any]) -> str:
    steps, current = _stepper_steps(block.get("steps")), block.get("current", 1)
    if type(current) is not int or not 1 <= current <= len(steps) + 1:   # one past the last step: every step is done
        raise ValueError("stepper current is a step number from 1")
    label = _spec_text(block.get("label", "手順"), "stepper label", limit=100, required=True)
    return (f'<ol class="ui-stepper" aria-label="{escape(label, quote=True)}">' + "".join(
        "<li" + (' data-state="done"' if n < current else ' aria-current="step"' if n == current else "") + ">"
        + escape(step)
        + ('<span class="ui-visually-hidden">（済）</span>' if n < current else "")
        + (f"<small>{escape(note)}</small>" if note else "") + "</li>"
        for n, (step, note) in enumerate(steps, 1)) + "</ol>")


def _list_value(value: Any) -> str:
    """A list row's trailing value: short text, or a finite number shown as written."""
    if type(value) in (int, float):
        try:
            finite = math.isfinite(value)
        except OverflowError:
            finite = False
        if not finite:
            raise ValueError("list value number must be finite")
        value = str(value)
    return _spec_text(value, "list value", limit=40, required=True)


_BLOCK_LOOKS = {"clear", "strong", "shadow"}   # 🪟 a see-through ground, a thick accent edge, a shadow: any box-like block, in any mix


def _block_look(block: Mapping[str, Any], *own: str) -> str:
    """🎨 ``look`` (words with spaces between) as the attribute parts.css reads; ``own`` are a kind's further words."""
    words = _spec_text(block.get("look", ""), "look", limit=80).split()
    if set(words) - _BLOCK_LOOKS - set(own) or len(set(words)) != len(words):
        raise ValueError(f"{block['type']} look is some of {', '.join(sorted(_BLOCK_LOOKS) + list(own))}, each once")
    return f' data-ui-look="{" ".join(words)}"' if words else ""


def _filled(row: Mapping[str, Any]) -> dict[str, Any]:
    """The fields that say something: an empty (or blank) cell is a field left out."""
    return {key: value for key, value in row.items() if not isinstance(value, str) or value.strip()}


def _block_rows(block: Mapping[str, Any], fields: Sequence[str], *, limit: int = 100) -> list[dict[str, Any]]:
    """The ``items`` of a block as mappings: the first field is required, the others optional. An empty cell is a field left
    out, so rows that differ still fit one TOON table (``items[3]{text,icon,href}``)."""
    kind, items = block["type"], block.get("items")
    if not isinstance(items, list) or not 1 <= len(items) <= limit:
        raise ValueError(f"{kind} has 1..{limit} items")
    rows = []
    for item in items:
        if not isinstance(item, dict) or item.keys() - set(fields):
            raise ValueError(f"a {kind} item has {fields[0]} and optional {', '.join(fields[1:-1])} and {fields[-1]}")
        row = _filled(item)
        _spec_text(row.get(fields[0]), f"{kind} {fields[0]}", limit=1000, required=True)
        rows.append(row)
    return rows


# 🖍️ How a block's sentences are written: the host's inline Markdown (``page_fence_html(source, inline=…)``), else plain text.
# A sentence is what a reader reads (text, note, a cell, a value); names, labels, icons and attributes stay plain text.
_INLINE: contextvars.ContextVar[Any] = contextvars.ContextVar("pswb_inline", default=None)
_SENTENCES = ("text", "note")


def _words(text: str, *, links: bool = True) -> str:
    """A block's checked text as HTML. ``links=False``: it stands in a link, a label or a summary, so its own links are only words."""
    inline = _INLINE.get()
    return escape(text) if inline is None else inline(text, links=links)


def _row_text(row: Mapping[str, Any], key: str, tag: str, *, limit: int = 300, attrs: str = "") -> str:
    if key not in row:
        return ""
    text = _spec_text(row[key], key, limit=limit, required=True)
    return f"<{tag}{attrs}>{_words(text, links=False) if key in _SENTENCES else escape(text)}</{tag}>"


def _row_flag(row: Mapping[str, Any], key: str) -> bool:
    if type(row.get(key, False)) is not bool:
        raise ValueError(f"{key} is true or false")
    return row.get(key, False)


def _block_id(block: Mapping[str, Any]) -> str:
    """The ``id`` a block names, else one made from what it holds (the same block, the same id)."""
    try:
        key = block["id"] if "id" in block else hashlib.sha1(json.dumps(block, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:8]
    except (TypeError, RecursionError):
        raise ValueError(f"{block['type']} holds plain JSON values") from None
    if not isinstance(key, str) or not _SLUG40.fullmatch(key):
        raise ValueError(f"{block['type']} id is 1..40 of a-z, 0-9 and -")
    return key


def _list_row(row: Mapping[str, Any], attrs: str = "") -> str:
    inner = (_row_text(row, "icon", "b", limit=8, attrs=' aria-hidden="true"') + _row_text(row, "text", "span")
             + _row_text(row, "note", "small", limit=100)
             + (f'<span class="ui-list-value">{_words(_list_value(row["value"]), links=False)}</span>' if "value" in row else ""))
    return (f'<li{attrs}><a class="ui-list-row" href="{escape(_spec_href(row["href"]), quote=True)}">{inner}</a></li>'
            if "href" in row else f'<li{attrs}><div class="ui-list-row">{inner}</div></li>')


def _page_list_block(block: Mapping[str, Any]) -> str:
    rows = "".join(map(_list_row, _block_rows(block, ("text", "icon", "note", "value", "href"))))
    return f'<ul class="ui-list"{_block_look(block)}>{rows}</ul>'


def _filter_rows(block: Mapping[str, Any]) -> tuple[list[str], list[tuple[dict[str, Any], list[str]]]]:
    """(the tags, rows of (row, its own tags)); a row's ``tags`` are words of the block's ``tags`` with ``|`` between."""
    tags = block.get("tags")
    if not isinstance(tags, list) or not 1 <= len(tags) <= _TABS_MAX:
        raise ValueError(f"filter has 1..{_TABS_MAX} tags")
    for tag in tags:
        if "|" in _spec_text(tag, "filter tag", limit=40, required=True):
            raise ValueError("a filter tag is text without |")
    if len(set(tags)) != len(tags):
        raise ValueError("filter names each tag once")
    rows = []
    for row in _block_rows(block, ("text", "icon", "note", "value", "href", "tags")):
        own = [tag.strip() for tag in _spec_text(row.get("tags", ""), "filter item tags", limit=400).split("|")] if "tags" in row else []
        if set(own) - set(tags) or len(set(own)) != len(own):
            raise ValueError("a filter item's tags are some of the filter's tags, each once, with | between")
        rows.append((row, own))
    return tags, rows


def _page_filter_block(block: Mapping[str, Any]) -> str:
    """🏷️ Chips that narrow the rows below by tag, by CSS alone: nothing chosen shows all, several show any of them, and ``one: true``
    makes them radios after すべて. CSS counts the rows still shown (out of all) and shows 🳈 when the chosen tags have no row; when
    every tag has a row that can't happen, so there is no 🳈 then. For the tags of one short list written in a page or a fence. Rows
    filtered by typed words, by a status, by several keys at once or built by a script are ``data-ui-filter``'s (``facet_filter``, ``tool-screen``)."""
    label = _spec_text(block.get("label", "絞り込み"), "filter label", limit=100, required=True)
    tags, rows = _filter_rows(block)
    one, used = _row_flag(block, "one"), {tag for _, own in rows for tag in own}
    kind = f'type="radio" name="ui-filter-{_block_id(block)}"' if one else 'type="checkbox"'
    chips = "".join(f'<label><input {kind} value="{n}"{" checked" if n == 0 else "" if tag in used else " data-ui-none"}>{escape(tag)}</label>'
                    for n, tag in enumerate(["すべて", *tags] if one else tags, 0 if one else 1))
    items = "".join(_list_row(row, f' data-ui-tags="{" ".join(str(tags.index(tag) + 1) for tag in own)}"') for row, own in rows)
    name = escape(label, quote=True)
    return (f'<div class="ui-filter"><p class="ui-filter-head"><b>{escape(label)}</b></p>'
            f'<div class="ui-filter-chips" role="{"radiogroup" if one else "group"}" aria-label="{name}">{chips}</div>'
            f'<ul class="ui-list" aria-label="{name}"{_block_look(block)}>{items}</ul>'
            + ("" if used.issuperset(tags) else '<p class="ui-filter-none"><span aria-hidden="true">🈳</span> 該当なし</p>')
            + f'<p class="ui-filter-count"> / {len(rows)}</p></div>')


def _page_checklist_block(block: Mapping[str, Any]) -> str:
    """☑️ Native checkboxes a reader can tick. CSS counts them (``済 1 / 3``); nothing is stored or sent."""
    title = _spec_text(block.get("title", "チェックリスト"), "checklist title", limit=100, required=True)
    rows = "".join(f'<li><label class="ui-list-row"><input type="checkbox"{" checked" if _row_flag(row, "checked") else ""}>'
                   f'{_row_text(row, "text", "span")}{_row_text(row, "note", "small")}</label></li>'
                   for row in _block_rows(block, ("text", "checked", "note")))
    return (f'<div class="ui-checklist"><p class="ui-checklist-head"><b>{escape(title)}</b></p>'
            f'<ul class="ui-list" aria-label="{escape(title, quote=True)}"{_block_look(block)}>{rows}</ul></div>')


def _page_gallery_block(block: Mapping[str, Any], inside: Any) -> str:
    """🖼 Cards in one row that scrolls sideways (scroll-snap, no script); a card with ``href`` is one link. A card may hold
    ``blocks``, so real parts sit in it: then its ``href`` is on the title alone. ``look: wide`` makes cards for reading, and
    shows a picture at its own aspect."""
    label = _spec_text(block.get("label", "一覧"), "gallery label", limit=100, required=True)
    cards = []
    for row in _block_rows(block, ("title", "note", "art", "src", "href", "blocks")):
        art = _row_text(row, "art", "span", limit=8, attrs=' class="ui-gallery-art" aria-hidden="true"')
        if "src" in row:
            art = f'<img src="{escape(_spec_href(row["src"]), quote=True)}" alt="" loading="lazy" decoding="async">'
        title, note, held = _row_text(row, "title", "b"), _row_text(row, "note", "small"), inside({"blocks": row["blocks"]}) if "blocks" in row else ""
        href = f' href="{escape(_spec_href(row["href"]), quote=True)}"' if "href" in row else ""
        if href and not held:
            cards.append(f'<li><a class="ui-gallery-card"{href}>{art}{title}{note}</a></li>')
            continue
        if href:
            title = title.replace("<b>", f"<b><a{href}>").replace("</b>", "</a></b>")
        cards.append(f'<li><div class="ui-gallery-card">{art}{title}{note}' + (f"<div>{held}</div>" if held else "") + "</div></li>")
    return (f'<section class="ui-gallery" tabindex="0" aria-label="{escape(label, quote=True)}"{_block_look(block, "wide")}>'
            f'<ul>{"".join(cards)}</ul></section>')


def _page_bubbles_block(block: Mapping[str, Any]) -> str:
    """💬 A conversation in reading order; ``side: right`` is the reader's own side (🙋 when it names no ``who``, so the side is not told by place alone)."""
    rows = []
    for row in _block_rows(block, ("text", "who", "side", "reaction")):
        if row.get("side", "left") not in ("left", "right"):
            raise ValueError("a bubbles side is left or right")
        mine = row.get("side") == "right"
        who = _row_text(row, "who", "small", limit=100) or ('<small role="img" aria-label="自分">🙋</small>' if mine else "")
        rows.append(f'<li{" data-ui-mine" if mine else ""}>{who}'
                    f'{_row_text(row, "text", "p", limit=1000)}{_row_text(row, "reaction", "span", limit=8)}</li>')
    return f'<ol class="ui-bubbles">{"".join(rows)}</ol>'


def _page_divider_block(block: Mapping[str, Any]) -> str:
    text = _spec_text(block.get("text", ""), "divider text", limit=100)
    return f'<p class="ui-rule"><span>{escape(text)}</span></p>' if text.strip() else '<hr class="ui-rule">'


SCREEN_CHROMES = ("window", "phone", "browser")


def _page_box_block(block: Mapping[str, Any], *, depth: int, static_only: bool) -> str:
    """🪟 The blocks that hold blocks: ``gallery`` (its cards), ``accordion`` (native ``<details>``; ``one: true`` keeps one open through its
    shared ``name``), ``dialog`` (a button and the ``popover`` it opens: Esc, outside and ✕ close it), ``screen`` (a frame)
    and ``switch`` (``switch_html``: ``blocks`` show while it is on, ``off`` while it is off; both, each under its word, in print and without ``:has()``).
    Two equal ones on a page share the id made from what they hold; an ``id`` of their own keeps them apart."""
    kind = block["type"]

    def inside(holder: Mapping[str, Any]) -> str:
        text = "".join(f"<p>{_words(line)}</p>" for line in _spec_text(holder.get("note", ""), f"{kind} note").split("\n\n") if line.strip())
        return text + "".join(_page_block(b, depth=depth + 1, static_only=static_only) for b in (_blocks(holder["blocks"], depth) if "blocks" in holder else ()))
    if kind == "gallery":
        return _page_gallery_block(block, inside)
    if kind == "accordion":
        name = f' name="ui-fold-{_block_id(block)}"' if _row_flag(block, "one") else ""
        return f'<div class="ui-accordion"{_block_look(block)}>' + "".join(
            f'<details{name}{" open" if _row_flag(row, "open") else ""}>{_row_text(row, "text", "summary")}<div>{inside(row)}</div></details>'
            for row in _block_rows(block, ("text", "note", "open", "blocks"))) + "</div>"
    if kind == "switch":
        label, note = _spec_text(block.get("label"), "switch label", limit=300, required=True), _row_text(_filled(block), "note", "small")
        panels = [(word, state, inside({"blocks": block.get(key, [])})) for word, state, key in (("オン", "on", "blocks"), ("オフ", "off", "off"))]
        if not any(html for *_, html in panels):
            raise ValueError("a switch has blocks to show while on, or off to show while off")   # else it would act on nothing
        return (f'<div class="ui-toggle"{_block_look(block)}><div class="ui-toggle-row">'
                f'{switch_html(label, id="ui-switch-" + _block_id(block), checked=_row_flag(block, "on"))}{note}</div>'
                + "".join(f'<div class="ui-toggle-panel" data-ui-state="{state}"><p class="ui-toggle-state"><b>{word}</b></p>{html}</div>'
                          for word, state, html in panels if html) + "</div>")
    title = escape(_spec_text(block.get("title"), f"{kind} title", limit=300, required=True))
    if kind == "dialog":
        key = "ui-dialog-" + _block_id(block)
        # Authored IDs allow hyphens, not colons: keep the label outside the popover ID namespace.
        label_id = f"{key}:title"
        label = escape(_spec_text(block.get("label", block["title"]), "dialog label", limit=100, required=True))
        return (f'<button type="button" class="ui-button" popovertarget="{key}">{label}</button>'
                f'<div class="ui-dialog" id="{key}" popover role="dialog" aria-labelledby="{label_id}"{_block_look(block)}>'
                f'<div class="ui-dialog-head"><b id="{label_id}">{title}</b><button type="button" class="ui-button" autofocus popovertarget="{key}" '
                f'popovertargetaction="hide" aria-label="閉じる">✕</button></div>{inside(block)}</div>')
    chrome = block.get("chrome", "window")
    if chrome not in SCREEN_CHROMES:
        raise ValueError(f"screen chrome is one of {', '.join(SCREEN_CHROMES)}")
    return (f'<section class="ui-screen" data-ui-frame="{chrome}" aria-label="{title}"{_block_look(block)}>'
            f'<p class="ui-screen-bar"><span aria-hidden="true">{"" if chrome == "phone" else "●●●"}</span><b>{title}</b></p>'
            f'<div class="ui-screen-body">{inside(block)}</div></section>')


def _breadcrumb_items(items: Any) -> list[tuple[str, str | None]]:
    """Each place as (label, href or None): text, or ``{label, href?}`` with the href checked as a list row's is."""
    if not isinstance(items, list) or not 2 <= len(items) <= 8:
        raise ValueError("breadcrumb has 2..8 items")
    out = []
    for item in items:
        href = None
        if isinstance(item, dict):
            if item.keys() - {"label", "href"}:
                raise ValueError("a breadcrumb item is text or has label and optional href")
            href = _spec_href(item["href"]) if item.get("href", "") != "" else None   # an empty cell: no link
            item = item.get("label")
        out.append((_spec_text(item, "breadcrumb label", limit=100, required=True), href))
    return out


def _page_nav_block(block: Mapping[str, Any]) -> str:
    """🧭 Links in one row that scrolls sideways; ``here: true`` marks the one you are at (it may have no ``href``)."""
    label, rows = _spec_text(block.get("label", "ナビゲーション"), "nav label", limit=100, required=True), _block_rows(block, ("label", "icon", "href", "here"))
    here = [_row_flag(row, "here") for row in rows]
    if sum(here) > 1 or any("href" not in row and not at for row, at in zip(rows, here)):
        raise ValueError("a nav item has an href, or is the one that is here")
    return (f'<nav class="ui-navbar" aria-label="{escape(label, quote=True)}"{_block_look(block, "sticky")}><ul>' + "".join(
        "<li><a" + (f' href="{escape(_spec_href(row["href"]), quote=True)}"' if "href" in row else "") + (' aria-current="page"' if at else "") + ">"
        + _row_text(row, "icon", "span", limit=8, attrs=' aria-hidden="true"') + _row_text(row, "label", "span", limit=100) + "</a></li>"
        for row, at in zip(rows, here)) + "</ul></nav>")


def _page_menu_block(block: Mapping[str, Any]) -> str:
    """☰ A button and the list of links it opens beside itself (HTML's ``popover``: Esc, outside or the button closes it)."""
    label, rows = _spec_text(block.get("label", "メニュー"), "menu label", limit=100, required=True), _block_rows(block, ("text", "icon", "note", "href"))
    if any("href" not in row for row in rows):
        raise ValueError("a menu item has an href")
    key = "ui-menu-" + _block_id(block)
    return (f'<button type="button" class="ui-button" popovertarget="{key}">{escape(label)}</button>'
            f'<nav class="ui-menu" id="{key}" popover aria-label="{escape(label, quote=True)}">{_page_list_block({"type": "list", "items": rows})}</nav>')


def _pager_links(block: Mapping[str, Any]) -> list[tuple[str, str, str]]:
    """The links a series pager has, as (prev | next | up, title, href): a title and its href come together."""
    row = _filled(block)
    out = [(way, _spec_text(row.get(way), f"pager {way}", limit=300, required=True), _spec_href(row.get(way + "_href")))
           for way in ("prev", "next", "up") if way in row or way + "_href" in row]
    if not out or out[0][0] == "up":
        raise ValueError("pager has prev or next, each with its href")
    return out


_PAGER_WAYS = {"prev": ("← 前へ", ' rel="prev"'), "next": ("次へ →", ' rel="next"'), "up": ("↑ 上へ", "")}


def _page_pager_block(block: Mapping[str, Any]) -> str:
    """📖 前へ / 次へ of a series of pages, and the page above them. (``pager_html`` turns the pages of one screen, with a script.)"""
    return '<nav class="ui-series" aria-label="前後のページ">' + "".join(
        f'<a{_PAGER_WAYS[way][1]} href="{escape(href, quote=True)}"><small>{_PAGER_WAYS[way][0]}</small><b>{escape(title)}</b></a>'
        for way, title, href in _pager_links(block)) + "</nav>"


def _search_form(block: Mapping[str, Any]) -> dict[str, Any]:
    """A search block's fields, checked; ``hidden`` as (name, value) pairs. A GET form drops the action's own query, so one there is refused."""
    row = _filled(block)
    action = _spec_href(row.get("action"))
    if not action.startswith("https://") or "?" in action or "#" in action:
        raise ValueError("search action is an https address with no query (put it in hidden)")
    hidden = [] if row.get("hidden", []) == [] else _block_rows({"type": "search hidden", "items": row["hidden"]}, ("name", "value"), limit=20)
    return {"action": action, "label": _spec_text(row.get("label", "検索"), "search label", limit=100, required=True),
            "name": _spec_text(row.get("name", "q"), "search name", limit=100, required=True), "button": _spec_text(row.get("button", ""), "search button", limit=40),
            **{key: _spec_text(row.get(key, ""), f"search {key}", limit=300) for key in ("placeholder", "value")},
            "hidden": [(pair["name"], _spec_text(pair.get("value", ""), "search hidden value", limit=1000)) for pair in hidden]}


def _page_search_block(block: Mapping[str, Any]) -> str:
    """🔍 A native GET form to another site's search, in a new tab; it names the site the words go to. No script, nothing kept here."""
    raw = _search_form(block)
    form = {key: escape(value, quote=True) for key, value in raw.items() if key != "hidden"}
    extra = "".join(f' {key}="{form[key]}"' for key in ("value", "placeholder") if form[key])
    return (f'<form class="ui-search" role="search" method="get" action="{form["action"]}" target="_blank" rel="noopener noreferrer">'
            f'<label><span>{form["label"]}</span><input class="ui-input" type="search" name="{form["name"]}"{extra} required></label>'
            f'<small>↗ 入力した言葉を {escape(urlsplit(raw["action"]).netloc)} へ送り、新しいタブで開きます</small>'
            + (f'<button class="ui-button">{form["button"]}</button>' if form["button"] else '<button class="ui-button" aria-label="検索">🔍</button>')
            + "".join(f'<input type="hidden" name="{escape(name, quote=True)}" value="{escape(value, quote=True)}">' for name, value in raw["hidden"]) + "</form>")


def _page_breadcrumb_block(block: Mapping[str, Any]) -> str:
    items = _breadcrumb_items(block.get("items"))
    label = _spec_text(block.get("label", "パンくずリスト"), "breadcrumb label", limit=100, required=True)
    last = len(items) - 1   # the page itself: marked, never a link (its href is checked and not used)
    return (f'<nav class="ui-breadcrumb" aria-label="{escape(label, quote=True)}"><ol>' + "".join(
        f'<li aria-current="page">{escape(text)}</li>' if n == last
        else f'<li><a href="{escape(href, quote=True)}">{escape(text)}</a></li>' if href else f"<li>{escape(text)}</li>"
        for n, (text, href) in enumerate(items)) + "</ol></nav>")


def _rating_rows(block: Mapping[str, Any]) -> tuple[int, list[tuple[str, int | float, str]]]:
    """(maximum, rows of (label, value, note)): values are 0..maximum in steps of 0.5, whole ones as int."""
    items, maximum = block.get("items"), block.get("maximum", 5)
    if type(maximum) is not int or not 3 <= maximum <= 10:
        raise ValueError("rating maximum is an integer 3..10")
    if not isinstance(items, list) or not 1 <= len(items) <= 10:
        raise ValueError("rating has 1..10 items")
    rows = []
    for item in items:
        if not isinstance(item, dict) or item.keys() - {"label", "value", "note"}:
            raise ValueError("a rating item has label, value and optional note")
        value = item.get("value")
        if type(value) not in (int, float) or not 0 <= value <= maximum or value * 2 != int(value * 2):   # NaN fails the range
            raise ValueError(f"rating value is 0..{maximum} in steps of 0.5")
        rows.append((_spec_text(item.get("label"), "rating label", limit=100, required=True),
                     int(value) if value == int(value) else value,
                     _spec_text(item["note"], "rating note", limit=100) if "note" in item else ""))
    return maximum, rows


def _page_rating_block(block: Mapping[str, Any]) -> str:
    maximum, rows = _rating_rows(block)
    return ('<ul class="ui-rating">' + "".join(
        f'<li><label><span>{escape(label)}</span><meter min="0" max="{maximum}" value="{value}">{value} / {maximum}</meter></label>'
        f'<b aria-hidden="true">{"★" * int(value)}{"☆" * (maximum - int(value))}</b>'
        f'<data value="{value}">{value} / {maximum}</data>' + (f"<small>{escape(note)}</small>" if note else "") + "</li>"
        for label, value, note in rows) + "</ul>")


def _page_tabs_block(block: Mapping[str, Any], *, depth: int, static_only: bool) -> str:
    """🗂️ 2..8 panels, one shown: a row of labels (``look: segments`` joins them) or, with ``look: select``, a native pull-down."""
    tabs = block.get("tabs")
    if not isinstance(tabs, list) or not 2 <= len(tabs) <= _TABS_MAX:
        raise ValueError(f"tabs has 2..{_TABS_MAX} tabs")
    key = _block_id(block)
    if any(not isinstance(tab, dict) or tab.keys() - {"label", "blocks"} for tab in tabs):
        raise ValueError("a tab has label and blocks")
    look = _block_look(block, "segments", "select")
    return _tabs_markup([(_spec_text(tab.get("label"), "tab label", limit=100, required=True),
                          "".join(_page_block(b, depth=depth + 1, static_only=static_only) for b in _blocks(tab.get("blocks", []), depth))) for tab in tabs],
                        id=key, container_attrs=look, select="表示の切り替え" if "select" in block.get("look", "").split() else "")


def _page_mode_panels_block(block: Mapping[str, Any], *, depth: int, static_only: bool) -> str:
    panels = block.get("panels")
    if not isinstance(panels, list) or len(panels) != 3:
        raise ValueError("mode-panels has simulation, explanation and quiz")
    key = block.get("id")
    if not isinstance(key, str) or not _SLUG40.fullmatch(key):
        raise ValueError("mode-panels id is 1..40 of a-z, 0-9 and -")
    mapped = {}
    for panel in panels:
        if not isinstance(panel, dict) or panel.keys() - {"mode", "blocks"} or panel.get("mode") not in MODE_PANELS:
            raise ValueError("a mode panel has mode and blocks")
        if panel["mode"] in mapped:
            raise ValueError("mode-panels names each mode once")
        mapped[panel["mode"]] = "".join(_page_block(b, depth=depth + 1, static_only=static_only)
                                        for b in _blocks(panel.get("blocks", []), depth))
    if set(mapped) != set(MODE_PANELS):
        raise ValueError("mode-panels has simulation, explanation and quiz")
    labels = block.get("labels")
    if labels is not None and (not isinstance(labels, dict) or set(labels) - set(MODE_PANELS)):
        raise ValueError("mode panel labels name simulation, explanation or quiz")
    return mode_panels_html(mapped, id=key, labels=labels)


_PAGE_BLOCK_FIELDS: dict[str, frozenset[str]] = {
    kind: frozenset(fields) | {"type"}
    for kind, fields in {
        "heading": {"text", "level"}, "text": {"text", "muted"}, "output": {"text", "theme"}, "table": {"headers", "rows", "caption"},
        "card": {"title", "text", "note", "action", "href", "look", "blocks"}, "links": {"items", "look"}, "image": {"src", "alt", "width", "height"},
        "kv": {"rows"}, "badges": {"items"}, "section": {"title", "look", "blocks", "_feature_source"}, "tabs": {"tabs", "id", "look"},
        "runbook": {"books", "choice", "id", "env", "notice", "layout"},
        "journal": {"id", "title", "fields", "ratios", "pairs", "entries", "file"},
        "stats": {"items"}, "progress": {"id", "label", "value", "maximum", "shape", "indeterminate"},
        "media-timeline": {"tracks", "duration_us", "position_us", "label"},
        "file-capacity": {"id", "label"},
        "notice": {"text", "tone", "title"}, "stepper": {"steps", "current", "label"}, "list": {"items", "look"},
        "accordion": {"items", "one", "id", "look"}, "bubbles": {"items"}, "checklist": {"items", "title", "look"},
        "dialog": {"title", "label", "note", "id", "look", "blocks"}, "divider": {"text"},
        "filter": {"items", "tags", "label", "one", "id", "look"}, "switch": {"label", "on", "note", "blocks", "off", "id", "look"}, "gallery": {"items", "label", "look"},
        "breadcrumb": {"items", "label"}, "rating": {"items", "maximum"}, "screen": {"title", "chrome", "note", "look", "blocks"},
        "nav": {"items", "label", "look"}, "menu": {"items", "label", "id"}, "pager": {"prev", "prev_href", "next", "next_href", "up", "up_href"},
        "search": {"label", "action", "name", "placeholder", "value", "button", "hidden"},
        "face": {"wear", "colors", "size", "label", "expression", "eyes", "mouth", "cheeks", "emoji", "style", "shape", "badge"},
        "revision": {"old", "new", "old_label", "new_label", "id"},
        "details": {"summary", "open", "look", "blocks"},
        "study": {"id", "title", "questions", "page_size"},
        "quiz": {"id", "title", "questions"},
        "mode-panels": {"id", "panels", "labels"},
        "params": {"controls", "choices", "buttons", "metrics", "fields", "note", "note_id", "title", "id"},
        "tool-screen": {"pattern", "id", "label", "columns", "rows", "start", "end", "ticks", "year", "month",
                        "events", "weekdays", "entries", "items", "selected", "list_label", "empty", "headers",
                        "caption", "approve_label", "reject_label", "steps", "current", "next_label", "stats",
                        "html", "target", "key", "options", "list_html", "action_label", "selected_label"},
    }.items()
}


def _page_table_block(block: dict[str, Any]) -> str:
    headers, rows = block.get("headers"), block.get("rows")
    if not isinstance(headers, list) or not isinstance(rows, list) or len(rows) > 2000:
        raise ValueError("table has headers and up to 2000 rows")
    headers = [_spec_text(h, "table header", limit=200) for h in headers]
    rows = [[_spec_text("" if c is None else (str(c) if isinstance(c, (int, float)) else c), "table cell", limit=2000) for c in r]
            if isinstance(r, list) else _raise("a table row is a list") for r in rows]
    caption = _spec_text(block["caption"], "caption", limit=300) if "caption" in block else None
    # ↔️ in its own sideways scroll box, as a Markdown table is, so a wide table never widens a phone's page
    shown = table(headers, rows, caption=caption) if _INLINE.get() is None else table(
        [_words(h) for h in headers], [[_words(c) for c in r] for r in rows], caption=caption, trusted_html=True, trusted_headers=True)
    return scroll_html(shown, label=caption or "表", kind="table")


def _page_links_block(block: dict[str, Any]) -> str:
    items = block.get("items")
    if not isinstance(items, list) or not items or len(items) > 200:
        raise ValueError("links has 1..200 items")
    parts = []
    for item in items:
        if not isinstance(item, dict) or item.keys() - {"label", "href"} or "href" not in item:
            raise ValueError("a link has label and href")
        href = _spec_href(item["href"])
        label = _spec_text(item.get("label", href), "link label", limit=300, required=True)
        parts.append(f'<a href="{escape(href, quote=True)}">{escape(label)}</a>')
    look = _block_look(block, "buttons")
    return f'<p class="ui-links"{look}>{(" " if "buttons" in look else " · ").join(parts)}</p>'


def _page_image_block(block: dict[str, Any]) -> str:
    src = _spec_href(block.get("src"))
    alt = _spec_text(block.get("alt", ""), "image alt", limit=300)
    size = ""
    for key in ("width", "height"):
        if key in block:
            if type(block[key]) is not int or not 1 <= block[key] <= 8192:
                raise ValueError(f"image {key} is 1..8192 px")
            size += f' {key}="{block[key]}"'
    return f'<img src="{escape(src, quote=True)}" alt="{escape(alt, quote=True)}"{size} loading="lazy" decoding="async">'


def _page_kv_block(block: dict[str, Any]) -> str:
    rows = block.get("rows")
    if not isinstance(rows, list) or not rows or len(rows) > 500 or any(not isinstance(r, list) or len(r) != 2 for r in rows):
        raise ValueError("kv rows are [key, value] pairs")
    return ('<dl class="ui-kv">' + "".join(f"<dt>{_words(_spec_text(k, 'key', limit=300, required=True))}</dt>"
                                          f"<dd>{_words(_spec_text(str(v) if isinstance(v, (int, float)) else v, 'value', limit=4000))}</dd>"
                                          for k, v in rows) + "</dl>")


def _page_badges_block(block: dict[str, Any]) -> str:
    items = block.get("items")
    if not isinstance(items, list) or not items or len(items) > 100:
        raise ValueError("badges has 1..100 items")
    parts = []
    for item in items:
        status = ""
        if isinstance(item, dict):
            if item.keys() - {"text", "status"} or item.get("status") not in (None, "pass", "fail"):
                raise ValueError("a badge is text or {text, status: pass|fail}")
            status = f' ui-{item["status"]}' if item.get("status") else ""
            item = item.get("text")
        parts.append(f'<span class="ui-tag{status}">{escape(_spec_text(item, "badge", limit=100, required=True))}</span>')
    return f'<p class="ui-badges">{" ".join(parts)}</p>'


_PART_BLOCKS = {"list": _page_list_block, "checklist": _page_checklist_block, "breadcrumb": _page_breadcrumb_block,
                "bubbles": _page_bubbles_block, "rating": _page_rating_block, "divider": _page_divider_block,
                "filter": _page_filter_block,
                "nav": _page_nav_block, "menu": _page_menu_block, "pager": _page_pager_block, "search": _page_search_block}


def _page_block(block: Any, *, depth: int, static_only: bool = False) -> str:
    """One block of a ``pswb-page/1`` spec as HTML; every string is escaped, links go through ``_spec_href``."""
    if not isinstance(block, dict) or block.get("type") not in PAGE_BLOCKS:
        raise ValueError(f"a block is an object with type in {', '.join(PAGE_BLOCKS)}")
    kind = block["type"]
    if static_only and kind not in _STATIC_PAGE_BLOCKS:
        raise ValueError(f"{kind} requires a page host; not a static fragment block")
    allowed = _PAGE_BLOCK_FIELDS[kind]
    if block.keys() - allowed:
        raise ValueError(f"{kind}: unknown field {sorted(block.keys() - allowed)}")
    if kind == "heading":
        level = block.get("level", 2)
        if type(level) is not int or not 1 <= level <= 6:
            raise ValueError("heading level is 1..6")
        classes = ' class="ui-title"' if level == 1 else ""
        return f'<h{level}{classes}>{_words(_spec_text(block.get("text"), "heading", limit=300, required=True))}</h{level}>'
    if kind == "text":
        classes = ' class="ui-muted"' if block.get("muted") is True else ""
        return "".join(f"<p{classes}>{_words(line)}</p>" for line in _spec_text(block.get("text"), "text", required=True).split("\n\n"))
    if kind == "output":
        theme = _spec_text(block.get("theme", "auto"), "output theme", limit=16)
        if theme != "auto" and theme not in output_palettes():
            raise ValueError(f"output theme is auto, {', '.join(output_palettes())}")
        ground = "" if theme == "auto" else f' data-ui-ground="{theme}"'   # auto: the page's own tokens, dark or light
        return f'<pre class="ui-output"{ground}>{escape(_spec_text(block.get("text"), "output", limit=64000))}</pre>'
    if kind == "revision":
        return revision_html(_spec_text(block.get("old"), "revision old"),
                             _spec_text(block.get("new"), "revision new"),
                             old_label=_spec_text(block.get("old_label", "旧"), "revision old label", limit=100, required=True),
                             new_label=_spec_text(block.get("new_label", "新"), "revision new label", limit=100, required=True),
                             id=block.get("id"))
    if kind == "tool-screen":
        pattern = block.get("pattern")
        if pattern not in TOOL_SCREEN_PATTERNS:
            raise ValueError(f"tool-screen pattern is one of {', '.join(TOOL_SCREEN_PATTERNS)}")
        return tool_screen_html(pattern, {k: v for k, v in block.items() if k not in ("type", "pattern")})
    if kind == "table":
        return _page_table_block(block)
    if kind == "card":
        inner = "".join(_page_block(b, depth=depth + 1, static_only=static_only) for b in _blocks(block.get("blocks", []), depth))
        body = f"<p>{_words(_spec_text(block['text'], 'card text'))}</p>" if "text" in block else ""
        title = f"<h3>{escape(_spec_text(block['title'], 'card title', limit=300, required=True))}</h3>" if "title" in block else ""
        if ("action" in block) != ("href" in block):
            raise ValueError("a card's action and href go together")
        foot = _row_text(_filled(block), "note", "small", attrs=' class="ui-muted"')
        if "action" in block:
            foot += " " + _page_links_block({"type": "links", "look": "buttons", "items": [{"label": block["action"], "href": block["href"]}]})
        return f'<section class="ui-card"{_block_look(block)}>{title}{body}{inner}{foot}</section>'
    if kind == "links":
        return _page_links_block(block)
    if kind == "image":
        return _page_image_block(block)
    if kind == "kv":
        return _page_kv_block(block)
    if kind == "badges":
        return _page_badges_block(block)
    if kind == "stats":
        return _page_stats_block(block)
    if kind == "progress":
        return progress_html(_spec_text(block.get("label"), "progress label", limit=300, required=True),
                             id=_element_id(block["id"]) if "id" in block else "ui-progress-" + _block_id(block), value=block.get("value"),
                             maximum=block.get("maximum", 1), shape=block.get("shape", "bar"),
                             indeterminate=_spec_text(block.get("indeterminate", "不定"),
                                                      "progress indeterminate", limit=100, required=True))
    if kind == "notice":
        title = _spec_text(block["title"], "notice title", limit=300, required=True) if "title" in block else None
        text = _spec_text(block.get("text"), "notice", required=True)
        return notice(text, tone=block.get("tone", "info"), title=title, trusted_html=None if _INLINE.get() is None else _words(text))
    if kind == "face":
        return _page_face_block(block)
    if kind == "stepper":
        return _page_stepper_block(block)
    if kind in _PART_BLOCKS:
        return _PART_BLOCKS[kind](block)
    if kind in ("accordion", "dialog", "gallery", "screen", "switch"):
        return _page_box_block(block, depth=depth, static_only=static_only)
    if kind == "media-timeline":
        return media_timeline_html(block.get("tracks"), duration_us=block.get("duration_us"),
                                   position_us=block.get("position_us", 0),
                                   label=block.get("label", "タイムライン"))
    if kind == "file-capacity":
        return file_capacity_html(id=block.get("id"), label=block.get("label", "ファイルを選択"))
    if kind == "params":
        return parameter_controls_html(
            block.get("controls", ()),
            choices=block.get("choices", ()),
            buttons=block.get("buttons", ()),
            metrics=block.get("metrics", ()),
            fields=block.get("fields", ()),
            note=block.get("note"),
            note_id=block.get("note_id"),
            title=block.get("title"),
            id=block.get("id"),
        )
    if kind == "details":
        opened = block.get("open", False)
        if type(opened) is not bool:
            raise ValueError("details open must be boolean")
        body = "".join(_page_block(b, depth=depth + 1, static_only=static_only)
                       for b in _blocks(block.get("blocks", []), depth))
        made = details(_spec_text(block.get("summary"), "details summary", limit=300, required=True), open=opened, trusted_html=body)
        return made.replace("<details", "<details" + _block_look(block), 1)
    if kind == "runbook":
        return runbook_html(block)
    if kind == "journal":
        from pswlib.journal import journal_html   # 🧾 #711 Phase 4: the journal lives in pswlib/journal.py

        return journal_html(block)
    if kind == "study":
        return study_html({k: v for k, v in block.items() if k != "type"})
    if kind == "quiz":
        from pswlib.quiz import quiz_html   # ❓ #711 Phase 4: the quiz lives in pswlib/quiz.py

        return quiz_html({k: v for k, v in block.items() if k != "type"})
    if kind == "mode-panels":
        return _page_mode_panels_block(block, depth=depth, static_only=static_only)
    if kind == "tabs":
        return _page_tabs_block(block, depth=depth, static_only=static_only)
    # section
    title = _spec_text(block.get("title"), "section title", limit=300, required=True)
    inner = "".join(_page_block(b, depth=depth + 1, static_only=static_only) for b in _blocks(block.get("blocks", []), depth))
    return f'<section class="ui-panel"{_block_look(block)}><h2>{escape(title)}</h2>{inner}</section>'


def page_fragment(blocks: list) -> str:
    """Render existing static page blocks as a fragment, not a second page engine.

    Cards, stats, progress, revisions, disclosure and tabs reuse their normal helpers.
    Script-dependent runbooks/journals require page_document instead. The host
    supplies the core theme and page_fragment_css() for the rendered fragment.
    """
    return "".join(_page_block(block, depth=1, static_only=True)
                   for block in _blocks(blocks, 0))


def _page_fence_blocks(source: str) -> list:
    """Apply the page fence's text budget before Ironmate decodes the JSON or TOON 📜 body."""
    import pswlib   # 🏷 a source checkout finds the held ironlib (vendor/ironlib) through pswlib
    from ironlib.json_structure import parse_json_or_toon

    if not isinstance(source, str):
        raise ValueError("page fence must be JSON or TOON text")
    try:
        if len(source.encode("utf-8")) > 256 * 1024:
            raise ValueError("page fence exceeds 256 KiB")
    except UnicodeError as exc:
        raise ValueError("page fence must be UTF-8") from exc

    return parse_json_or_toon(source)


def page_fence_html(source: str, *, inline: Any = None) -> str:
    """Strict JSON or TOON list of existing static page blocks for Markdown delegation.

    ``inline(text, links=True)`` is the host's inline Markdown → HTML (markdown's ``markdown_inline_to_html``): the
    sentences of the blocks (text, notes, cells, values) are then written as the document around them is. Without it
    they are plain text. It returns trusted HTML and escapes what it does not read."""
    token = _INLINE.set(inline)
    try:
        return page_fragment(_page_fence_blocks(source))
    finally:
        _INLINE.reset(token)


def _terminal_show(value: Any) -> str:
    return "" if value is None else str(value)


def _terminal_box(title: str, inner: list[str], room: int) -> list[str]:
    from pswlib.ascii_artist import _cell_width   # 🏷 terminal cells are ascii_artist's (fixed-SHA vendor), emoji-aware
    top = f"┌─ {title} " if title else "┌"
    lines = [top + "─" * max(1, room - _cell_width(top) - 1) + "┐"]
    lines += [f"│ {line}" for line in inner]
    return lines + ["└" + "─" * (room - 2) + "┘"]


def _terminal_table_block(block: dict[str, Any]) -> list[str]:
    from pswlib.ascii_artist import render_table   # 🏷 text tables are ascii_artist's (fixed-SHA vendor), emoji-aware cells

    def cells(row):
        return [" ".join(_terminal_show(c).splitlines()) for c in row]   # render_table takes single-line cells
    text = render_table([cells(r) for r in block["rows"]], headers=cells(block["headers"]) or None, style="single")
    return ([block["caption"]] if "caption" in block else []) + (text.split("\n") if text else [])


def _terminal_face_block(block: dict[str, Any]) -> list[str]:
    from pswlib.round_face import (   # 🙂 #711 Phase 3: the round face lives in pswlib/round_face.py
        _round_face_look, _round_face_wear_by_id, _round_face_worn, round_face_emoji, round_face_kaomoji)

    worn_by_id = _round_face_wear_by_id()
    named = block.get("badge", "") + (" " + block["label"] if block.get("label") else "")
    if block.get("style") == "kaomoji":           # the same text as the page shows
        drawn = round_face_emoji().get(block.get("emoji"), (block.get("expression"), ()))
        return [round_face_kaomoji(expression=drawn[0], eyes=block.get("eyes"), mouth=block.get("mouth"),
                                   wear=[*drawn[1], *block.get("wear", ())]) + named]
    head = block.get("emoji") or _round_face_look(block.get("expression"), block.get("eyes"), block.get("mouth"))[2]
    return [head + "".join(worn_by_id[item]["label"] for item, _ in _round_face_worn(block.get("wear", ()))) + named]


def _terminal_media_timeline_block(block: dict[str, Any], room: int) -> list[str]:
    from pswlib.ascii_artist import _cell_clusters, _cell_width
    spec = media_timeline_spec(block["tracks"], duration_us=block["duration_us"])
    at = block.get("position_us", 0)
    active = _media_active(spec, at)
    lines = [block.get("label", "タイムライン"), f'{at} / {spec["duration_us"]} µs', '* 現在  [開始,終了)']
    for row in spec["tracks"]:
        lines.append(f'{row["label"]} ({row["id"]})' + ("" if row["clips"] else " —"))
        for clip in row["clips"]:
            start = clip["start_us"]
            mark = "*" if active.get(row["id"]) == clip["id"] else " "
            lines.append(f'{mark} [{start},{start + clip["duration_us"]}) {clip["label"]} ({clip["id"]})')
    # A narrow terminal must still retain both IDs and exact intervals.
    out = []
    for line in lines:
        part, used = "", 0
        line = "".join("\ufffd" if unicodedata.category(c) == "Cc" else c for c in line.replace("\n", " ").replace("\t", " "))
        for char in _cell_clusters(line):   # a glyph (emoji sequence, flag, marked letter) is never split
            size = _cell_width(char)
            if part and used + size > room:
                out.append(part)
                part, used = "", 0
            part += char
            used += size
        out.append(part)
    return out


def _terminal_row(row: Mapping[str, Any], text: str, lead: str = "") -> str:
    """One item on one line: its text, then — note, its value and <href> when it has them."""
    return lead + row[text] + (f" — {row['note']}" if row.get("note") else "") + (f"  {_list_value(row['value'])}" if "value" in row else "") + (f" <{row['href']}>" if row.get("href") else "")


def _terminal_bubbles_block(block: dict[str, Any]) -> list[str]:
    return [("        " if row.get("side") == "right" else "") + (row["who"] + "：" if "who" in row else "🙋：" if row.get("side") == "right" else "") + "「" + row["text"] + "」" + row.get("reaction", "")
            for row in block["items"]]


def _terminal_search_block(block: dict[str, Any]) -> list[str]:
    form = _search_form(block)   # the address the form opens: type the words at its end
    return [f"🔍 {form['label']} <{form['action']}?{urlencode([*form['hidden'], (form['name'], form['value'])])}>"]


# 🖥️ a part's items as lines: an empty cell is a field left out, as on the page
_TERMINAL_PARTS = {
    "list": lambda b: [_terminal_row(r, "text", (r.get("icon") or "•") + " ") for r in b["items"]],
    "checklist": lambda b: [f"{b.get('title', 'チェックリスト')} {sum(r.get('checked') is True for r in b['items'])} / {len(b['items'])}"]
    + [_terminal_row(r, "text", "☑ " if r.get("checked") else "☐ ") for r in b["items"]],
    "filter": lambda b: [f"🏷️ {b.get('label', '絞り込み')}  " + " ".join(f"[{tag}]" for tag in b["tags"])]
    + [_terminal_row(r, "text", (r.get("icon") or "•") + " ") + "".join(f"  [{tag}]" for tag in own) for r, own in _filter_rows(b)[1]],
    "bubbles": _terminal_bubbles_block,
    "nav": lambda b: [b.get("label", "ナビゲーション")] + [_terminal_row(r, "label", ("▶ " if r.get("here") else "  ") + (r["icon"] + " " if "icon" in r else "")) for r in b["items"]],
    "menu": lambda b: ["▾ " + b.get("label", "メニュー")] + [_terminal_row(r, "text", "  " + (r.get("icon") or "•") + " ") for r in b["items"]],
    "pager": lambda b: [f"{_PAGER_WAYS[way][0]} {title} <{href}>" for way, title, href in _pager_links(b)],
    "search": _terminal_search_block,
    "divider": lambda b: [f"── {b['text']} ──" if b.get("text", "").strip() else "─" * 24],
}


def _terminal_box_block(block: dict[str, Any], room: int) -> list[str]:
    def inside(holder: Mapping[str, Any]) -> list[str]:
        return (holder["note"].split("\n") if holder.get("note", "").strip() else []) + _terminal_nested(holder.get("blocks") or [], room - 2)
    if block["type"] == "gallery":
        return [block.get("label", "一覧")] + [line for row in map(_filled, block["items"]) for line in [
            *_terminal_row(row, "title", (row.get("art") or "•") + " ").split("\n"), *("  " + inner for inner in _terminal_nested(row.get("blocks") or [], room - 2))]]
    if block["type"] == "accordion":
        return [line for row in map(_filled, block["items"]) for line in [*("▾ " + row["text"]).split("\n"), *("  " + inner for inner in inside(row))]]
    if block["type"] == "switch":   # both states, as tabs are, the one it starts in named after the label
        return [_terminal_row({**_filled(block), "label": block["label"] + ("：オン" if block.get("on") else "：オフ")}, "label", "🔘 ")] + [
            line for word, key in (("オン", "blocks"), ("オフ", "off")) if block.get(key)
            for line in ("▸ " + word, *("  " + inner for inner in _terminal_nested(block[key], room - 2)))]
    return _terminal_box(("🪟 " if block["type"] == "dialog" else "") + " ".join(block["title"].split()), inside(block), room)


def _terminal_draw_block(block: dict[str, Any], room: int) -> list[str]:
    from pswlib.ascii_artist import _cell_width, _pad_align
    kind = block["type"]
    if kind == "heading":
        text = block["text"]
        level = block.get("level", 2)
        if level <= 2:
            return [text, ("═" if level == 1 else "─") * min(room, _cell_width(text))]
        return ["▸ " + text]
    if kind == "text":
        return "\n\n".join(block["text"].split("\n\n")).split("\n")
    if kind == "output":
        return ["  " + line for line in block.get("text", "").split("\n")]
    if kind == "table":
        return _terminal_table_block(block)
    if kind in ("card", "section"):
        inner = ([block["text"]] if "text" in block else []) + _terminal_nested(block.get("blocks", []), room - 2)
        inner += (block["note"].split("\n") if block.get("note", "").strip() else []) + ([f"[{block['action']}] <{block['href']}>"] if "action" in block else [])
        return _terminal_box(block.get("title", ""), inner, room)
    if kind == "details":
        return ["▾ " + block["summary"]] + ["  " + line for line in _terminal_nested(block.get("blocks", []), room - 2)]
    if kind == "tabs":
        out = []
        for tab in block["tabs"]:
            out += ["▸ " + tab["label"]] + ["  " + line for line in _terminal_nested(tab.get("blocks", []), room - 2)]
        return out
    if kind == "links":
        return [f"🔗 {item.get('label', item['href'])} <{item['href']}>" for item in block["items"]]
    if kind == "image":
        return [f"🖼️ {block.get('alt') or block['src']} <{block['src']}>"]
    if kind == "kv":
        key_w = max(_cell_width(k) for k, _ in block["rows"])
        return [f"{_pad_align(k, key_w, 'left', _cell_width)}  {_terminal_show(v)}" for k, v in block["rows"]]
    if kind == "badges":
        parts = []
        for item in block["items"]:
            status = item.get("status") if isinstance(item, dict) else None
            text = item["text"] if isinstance(item, dict) else item
            parts.append({"pass": "✅ ", "fail": "❌ "}.get(status, "") + f"[{text}]")
        return [" ".join(parts)]
    if kind == "stats":
        label_w = max(_cell_width(item[0]) for item in block["items"])
        return [f"{_pad_align(item[0], label_w, 'left', _cell_width)}  {_terminal_show(item[1])}" + (f"  ({item[2]})" if len(item) > 2 else "")
                for item in block["items"]]
    if kind == "progress":
        value, maximum = block.get("value"), block.get("maximum", 1)
        if value is None:
            return [f"{block['label']} ▕{'╱' * 10}▏ {block.get('indeterminate', '不定')}"]
        filled = round(value / maximum * 20) if maximum else 0
        return [f"{block['label']} ▕{'█' * filled}{'░' * (20 - filled)}▏ {_terminal_show(value)} / {_terminal_show(maximum)}"]
    if kind == "revision":
        return [f"✏️ {block.get('old_label', '旧')}: {block['old']} → {block.get('new_label', '新')}: {block['new']}"]
    if kind == "tool-screen":
        return [f"🖥 tool-screen:{block.get('pattern', '?')}"]
    if kind == "notice":
        mark = {"warn": "⚠️", "block": "⛔"}.get(block.get("tone"), "ℹ️")
        return [f"{mark} " + (block["title"] + "：" if "title" in block else "") + block["text"]]
    if kind == "face":
        return _terminal_face_block(block)
    if kind == "stepper":
        current = block.get("current", 1)
        return [("✓" if n < current else "▶" if n == current else " ") + f" {n} {step}" + (f" — {note}" if note else "")
                for n, (step, note) in enumerate(_stepper_steps(block["steps"]), 1)]
    if kind == "breadcrumb":
        items = _breadcrumb_items(block["items"])   # the page itself (last) shows no address, as it is no link on the page
        return [" › ".join(text + (f" <{href}>" if href and n < len(items) - 1 else "") for n, (text, href) in enumerate(items))]
    if kind == "rating":
        maximum, rows = _rating_rows(block)   # ★ per whole point; a half shows in the number only (3.5/5)
        shown = [f"{value}/{maximum}" for _, value, _ in rows]
        return [f"{'★' * int(value)}{'☆' * (maximum - int(value))} {_pad_align(text, max(map(len, shown)), 'left', _cell_width)}  {label}"
                + (f" — {note}" if note else "") for text, (label, value, note) in zip(shown, rows)]
    if kind in _TERMINAL_PARTS:
        items = [_filled(row) if isinstance(row, dict) else row for row in block.get("items", ())]
        return "\n".join(_TERMINAL_PARTS[kind]({**block, "items": items})).split("\n")
    if kind in ("accordion", "dialog", "gallery", "screen", "switch"):
        return _terminal_box_block(block, room)
    if kind == "media-timeline":
        return _terminal_media_timeline_block(block, room)
    # params
    counts = [(name, len(block.get(key) or ())) for name, key in (
        ("スライダー", "controls"), ("選択", "choices"), ("ボタン", "buttons"), ("指標", "metrics"))]
    summary = ", ".join(f"{name} {n}" for name, n in counts if n)
    return ([f"🎛️ {block.get('title') or 'パラメータ'}" + (f": {summary}" if summary else "")]
            + [f"  {label}: {value}" for _, label, value, _ in _native_parameter_fields(block.get("fields", ()))])


def _terminal_nested(items: list, room: int) -> list[str]:
    out = []
    for index, block in enumerate(items):
        if index:
            out.append("")
        out += _terminal_draw_block(block, room)
    return out


def _drawn_sentences(value: Any, inline: Any, key: str = "") -> Any:
    """The same blocks with the marks of their sentences read by ``inline``, for the terminal's boxes."""
    if isinstance(value, dict):
        if value.get("type") in ("output", "revision"):
            return value
        return {name: _drawn_sentences(item, inline, name) for name, item in value.items()}
    if isinstance(value, list):
        return [_drawn_sentences(item, inline, key) for item in value]
    return inline(value) if isinstance(value, str) and key in (*_SENTENCES, "rows", "headers", "value") else value


def page_fence_text(source: str, *, width: int = 80, inline: Any = None) -> str:
    """🖥️ The same ``pswb-blocks`` fence as terminal text (no script; color only what ``inline`` paints).

    Both targets pass the decoded blocks to page_fragment, so the same fields and
    limits are accepted. Headings are underlined, cards and sections are boxes,
    tables are ruled, links show their address, progress is a ▕██░░▏ bar and
    disclosure, tabs and revisions are all shown open. ``inline(text)`` draws the sentences
    page_fence_html(inline=…) draws, in plain words or with ANSI colors. Not a second page engine.
    """
    if type(width) is not int or width < 24:
        raise ValueError("page text width must be an integer >= 24")
    blocks = _page_fence_blocks(source)
    page_fragment(blocks)
    if inline is None:
        return "\n".join(_terminal_nested(blocks, width)) + "\n"
    # 🎨 While the boxes are measured, each color code is one zero-width character: the last variation selectors, which no kanji has.
    codes: dict[str, str] = {}
    def drawn(text: str) -> str:
        return re.sub(r"\x1b\[[\d;]*m", lambda code: codes.setdefault(code[0], chr(0xE01EF - len(codes))), inline(text))
    shown = "\n".join(_terminal_nested(_drawn_sentences(blocks, drawn), width)) + "\n"
    return shown.translate({ord(held): code for code, held in codes.items()})


_PAGE_FRAGMENT_CSS = ".ui-kv{display:grid;grid-template-columns:max-content 1fr;gap:.25rem var(--ui-space)}.ui-kv dt{color:var(--ui-muted)}.ui-kv dd{margin:0}.ui-badges .ui-tag{margin-right:.25rem}"

def page_fragment_css(fragment: str) -> str:
    """Only the existing styles needed by page blocks in this fragment.

    Append to core_css(theme). No script, imports, storage or theme override.
    """
    css = _PAGE_FRAGMENT_CSS
    if 'class="ui-revision"' in fragment:
        css += css_source("shared.css") + css_source("revision.css")
    if "data-ui-tool-screen" in fragment:
        css += css_source("shared.css") + css_source("records.css") + css_source("tool-screens.css")
        if "ui-revision" in fragment or 'data-ui-tool-screen="history"' in fragment:
            css += css_source("revision.css")
    if "data-ui-media-timeline" in fragment:
        css += media_timeline_css()
    if "data-ui-tabs" in fragment:
        css += tabs_css()
    if "data-ui-mode-panels" in fragment:
        css += mode_panels_css()
    if any(name in fragment for name in ("data-ui-choices", "ui-stats", "ui-callout", "ui-stepper", "ui-list", "ui-breadcrumb", "ui-rating")):
        css += css_source("records.css")
    if any(name in fragment for name in ("ui-accordion", "ui-bubbles", "ui-checklist", "ui-dialog", "ui-gallery", "ui-rule",
                                         "ui-screen", "ui-toggle-row", "ui-filter-chips", "ui-navbar", "ui-menu", "ui-series", "ui-search", "data-ui-look")):
        css += css_source("parts.css")
    if "data-ui-ground" in fragment:
        css += css_source("output.css")
    if "ui-toggle-row" in fragment:
        css += css_source("switch.css")
    if any(name in fragment for name in ("ui-stepper", "ui-toggle-row", "ui-filter-chips")):
        css += css_source("shared.css")                # .ui-visually-hidden for the words read after a done step; the focus ring
    if "data-ui-progress" in fragment:
        css += css_source("busy.css")
    if "ui-params" in fragment:
        css += css_source("params.css")
    if "data-ui-keyboard" in fragment:
        css += css_source("keyboard.css")
    if "data-ui-trackpad" in fragment:
        css += css_source("trackpad.css")
    return _css_once(css)


def _raise(message: str) -> Any:
    raise ValueError(message)


def _blocks(value: Any, depth: int) -> list:
    if depth >= 4:
        raise ValueError("blocks nest at most 4 deep")
    if not isinstance(value, list) or len(value) > 500:
        raise ValueError("blocks is a list of at most 500 entries")
    return value


def _back_links(back: Any) -> Any:
    """``OWNER/REPO`` as its two links (🏠 the owner's portfolio, 🐙 the repository); a list of links as it is."""
    if isinstance(back, str):
        parts = back.split("/")
        if len(parts) != 2 or not all(p and p not in {".", ".."} and all(c.isalnum() or c in "._-" for c in p) for p in parts):
            raise ValueError("the way back is OWNER/REPO or a list of links")
        back = [{"label": "🏠 ポートフォリオ", "href": f"https://{parts[0].lower()}.github.io/"},
                {"label": "🐙 GitHub リポジトリ", "href": f"https://github.com/{parts[0]}/{parts[1]}"}]
    return back


def back_nav_html(back: Any, *, test_id: str | None = None) -> str:
    """🏠 The way back, before a page's content: ``OWNER/REPO`` gives 🏠 the owner's portfolio (``https://OWNER.github.io/``)
    · 🐙 the repository on GitHub; or pass a ``links`` block's items (``[{"label", "href"}]``) for another way back. It is
    marked ``data-ui-back``; ``test_id`` adds ``data-testid`` for a consumer's browser tests."""
    back = _back_links(back)
    test = f' data-testid="{escape(_spec_text(test_id, "test id", limit=80, required=True), quote=True)}"' if test_id is not None else ""
    return f'<nav class="ui-back" aria-label="関連リンク" data-ui-back{test}>{_page_block({"type": "links", "items": back}, depth=0)}</nav>'


_PORTFOLIO_HOME_LINKS = (
    ("#tools", "🧰", ("ツール", "Toolbox", "Boîte à outils", "Caja de herramientas", "Caixa de ferramentas", "صندوق الأدوات", "工具箱", "Набор инструментов", "Kotak alat", "Werkzeugkasten", "Sanduku la zana")),
    ("#projects", "🗂️", ("プロジェクト", "Projects", "Projets", "Proyectos", "Projetos", "المشاريع", "项目", "Проекты", "Proyek", "Projekte", "Miradi")),
)


def add_back_nav(page: str, back: Any, *, test_id: str | None = None, chrome: bool = False, doors: Any = None) -> str:
    """🏠 Put ``back_nav_html(back)`` right after the opening ``<main>`` (else ``<body>``) of a built page (a page that
    already has a way back keeps it). With ``chrome=True``, put the links in the new common header instead of adding a second
    navigation block, and ``doors`` (📜 ``repository_oss``'s rows) after the page's own in the side's 🚪. From the shell:
    ``--page spec.json --repository OWNER/REPO``."""
    if "data-ui-back" in page:
        return page
    if chrome and '<footer class="ui-door-foot">' not in page:
        links = _back_links(back)
        top = links[0]["href"] if links and links[0]["label"] == "🏠 ポートフォリオ" else None   # 🏠 the portfolio's top, then its 🧰 Tools and projects
        site = None
        if top:
            home = [{"label": "🏠 ポートフォリオ", "href": top}]
            for fragment, mark, words in _PORTFOLIO_HOME_LINKS:
                home.append({"label": f"{mark} {words[0]}", "href": top + fragment,
                             "labels": {code: f"{mark} {word}" for (code, _), word in zip(CHROME_LANGS[1:], words[1:])}})
            site = {"home": home}
        if doors:
            site = {**(site or {}), "doors": list(doors)}
        return add_site_chrome(page, links, site=site, _back_nav=True, _test_id=test_id)
    nav = back_nav_html(back, test_id=test_id)
    for tag in ("<main", "<body"):
        start = page.find(tag)
        end = page.find(">", start) if start >= 0 else -1
        if end >= 0:
            return page[:end + 1] + nav + page[end + 1:]
    raise ValueError("page has no <main> or <body> to put the way back in")


def page_language(page: str) -> str:
    """``ja`` or ``en``: the language of a built page's own words, by its text outside scripts, styles, code and form fields (a
    page is ``ja`` once its Japanese letters reach half its Latin ones: a Japanese letter says about as much as a few Latin ones)."""
    body = re.search(r"<body[^>]*>(.*)</body>", page, re.S)
    text = re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style|pre|code|template|textarea|select)\b.*?</\1>", " ", body[1] if body else page, flags=re.S))
    return "ja" if len(re.findall(r"[\u3040-\u30ff\u3400-\u9fff]", text)) * 2 >= len(re.findall(r"[A-Za-z]", text)) else "en"


def board_sentences(text: str, limit: int = 3) -> list[dict[str, str]]:
    """📟 A description as a board's lines (``chrome_validate``'s items): a sentence each (after 。！？, or . ! ? and a space), ``limit`` at
    most, 120 characters each (a longer one ends in …). What a page says of itself (its ``<meta name="description">``) reads this way."""
    parts = (p.strip() for p in re.split(r"(?<=[。！？])|(?<=[.!?])\s+", unescape(text)))
    return [{"text": part if len(part) <= 120 else part[:119] + "…"} for part in parts if part][:limit]


def _site_chrome_doors(site: dict[str, Any], page: str, home: Any, places: list[tuple[str, str, str]]) -> list[dict[str, Any]]:
    from pswlib.doors import page_doors   # 🚪 #710: Door-to-Door lives in pswlib/doors.py
    tops = [home] if isinstance(home, str) else [r["href"] for r in home] if isinstance(home, list) else []
    own = {urlsplit(h).netloc for h in tops if h.startswith(("http://", "https://"))}
    known = {*tops, *(href for _, _, href in places)}
    declared = {}
    for d in site.get("doors", []):                                        # 📜 reserve room for the site's OSS rows
        if isinstance(d, dict) and d.get("href") not in known:
            declared.setdefault(d.get("href"), d)
            if len(declared) == 32:
                break
    cited = [{"label": f'{d["emoji"]} {d["label"]}'[:40], "href": d["href"]} for d in page_doors(page)
             if d["href"].startswith(("http://", "https://")) and d["href"] not in known
             and urlsplit(d["href"]).netloc not in own]
    other = [d["href"] for d in cited if d["href"] not in declared]
    included = set(other[:32 - len(declared)]) | declared.keys()
    doors = [d for d in cited if d["href"] in included]
    cited_hrefs = {d["href"] for d in doors}
    doors.extend(d for href, d in declared.items() if href not in cited_hrefs)
    return doors


def add_site_chrome(page: str, links: Any, *, title: str = "GUIDE", site: Any = None, views: dict[str, str] | None = None,
                    svg_icons: bool = False, _back_nav: bool = False, _test_id: str | None = None) -> str:
    """🧰 The header, side and foot every page of a site carries, on a built page (one that has them keeps them). ``links`` are the
    places it leads to (``[{"label": "🏠 ポートフォリオ", "href": …}, …]``, 1 to 8, each label an emoji and words): the first is 🏠.

    Header: the chrome (``chrome_html``) — 📟 a board named ``title`` that says what the page is (its ``<meta name="description">``,
    else the muted line under its heading, else a line any page can carry: its title and where 🚪 🏠 lead) and where the links lead,
    🫧 the round face that follows the pointer, 🏠, the other links by their emoji, ⭐ ⚙️. Side: 🗒️ the page's own sections, ⋯.
    Foot: the door (``door_html(foot=True)``) — 🚪 the links and 📌 this page as a pull-down, ``site['foot']``'s icons (a link, or 🐦 a card
    that opens over the page), 📦 the page's size. ⭐ and 🌐 are kept
    under the chrome's default id, so every page of one origin shares them, as 🎨 (⚙️'s colors, bindTheme's choice) is. Set ``svg_icons=True`` to render local SVGs on the common chrome and the footer only. A page whose
    CSP lists its scripts or styles gets the parts' hashes listed (``add_part``).

    🌐 Every word these parts put on the page follows ⚙️'s language: the chrome's own, 🫧's, the foot's, a link named by a catalogue
    word (the way back's ポートフォリオ and GitHub リポジトリ, found by its words) and the stand-in line of a page that says nothing of
    itself; the page's own words stay as they are. The page's ``<html lang>`` says the language of its own words (``page_language``),
    and the chrome starts in it. Colors a page does not carry yet (the token-only themes, github-like) come with the chrome.

    What the page declares for the header (``chrome_rows_script``) is placed (``chrome_hosting``), and ``views``, a screen's panels
    (name → document), bring theirs while they show. ``site`` is what a site of its own says instead (all optional, data only):
    ``home`` (🏠's href, or false: none; default the first link), ``tools`` (the header's emoji, ``_chrome_tools``), ``items`` (the
    board's lines after the page's own; default the links), ``words`` (its names in 🌐's languages), ``door`` (🚪's pages, each
    ``{emoji, label, href}``; without it the foot has no 🚪, since the links are already the header's), ``here`` (with ``door``: the href, among them, of the page itself,
    which 🚪 then shows as the current one — a site of several pages says it on each) and ``foot`` (links after the pull-down, as
    ``door_html``'s), ``doors`` (more rows for the side's 🚪 after the page's own outside links, each ``{label, href}``: 📜 the OSS
    its modules are built from, as MAKIMONO's ``oss()`` lists them), ``spell`` (the site’s explicit recovery scope and storage keys, see ``chrome_validate``) and ``settings`` (⚙️ rows every page of
    the site has, before the page's own; a row with ``on`` is listed under 🔘: a switch such as ``{"label": "🧭 SI base units", "key": "si", "on": True}``)."""
    from pswlib.doors import stamp_page_size   # 🚪 #710: Door-to-Door lives in pswlib/doors.py
    if '<footer class="ui-door-foot">' in page:
        return page
    site = {} if site is None else site
    if not isinstance(site, dict) or set(site) - {"home", "tools", "items", "words", "door", "doors", "here", "foot", "spell", "settings", "page_formats", "artifact_spell"} or ("here" in site and "door" not in site):
        raise ValueError("site has home, tools, items, words, door (and here, one of its hrefs), doors, foot, spell, page_formats and artifact_spell")
    least = 0 if "door" in site else 1
    if not isinstance(links, list) or not least <= len(links) <= 8 or any(not isinstance(l, dict) or set(l) != {"label", "href"} for l in links):
        raise ValueError(f"links lists {least} to 8 {{label, href}}")
    places = [(mark, words or mark, link["href"]) for link in links for mark, _, words in [str(link["label"]).strip().partition(" ")]]
    heading = re.search(r"<title>(.*?)</title>", page, re.S)
    name = unescape(heading[1]).strip() if heading else ""
    said = re.search(r'<meta name="description" content="([^"]*)"', page) or re.search(r'<h1 class="ui-title">[^<]*</h1><p class="ui-muted">([^<]*)</p>', page)
    lines = board_sentences(said[1] if said else "")                       # 📟 what the page says of itself
    if not lines:                                                          # the stand-in: this module's words, in every language
        lines = [{"text": row[0].format((name or title)[:60]), "labels": dict(zip(codes[1:], (w.format((name or title)[:60]) for w in row[1:])))}
                 for codes in [[code for code, _ in CHROME_LANGS]] for row in (_CHROME_WORDS["about"], _CHROME_WORDS["about2"])]
    lang = page_language(f"<body>{escape(name)} {said[1]}</body>" if said else page)   # 🌐 what the page says of itself, not its tables
    home = site.get("home", places[0][2] if places else None)
    items = site.get("items", [{"text": f"{mark} {words}"[:120]} for mark, words, _ in places])
    # 🚪 the side's doors: where the page itself points outside the site (the papers and OSS it cites), so a link added is a door
    doors = _site_chrome_doors(site, page, home, places)
    spec = {"lang": lang, **({"home": home} if home else {}), **({"doors": doors} if doors else {}),
            "tools": {**{mark: {"label": words, "href": href} for mark, words, href in places[1:]}, **site.get("tools", {})},
            "words": site.get("words", {}), "spell": site.get("spell"), **{k: site[k] for k in ("settings", "page_formats", "artifact_spell") if k in site}, "board": {"title": title, "items": (lines + list(items))[:12]}}
    face, head = component_parts("gaze-avatar", label=_CHROME_WORDS["blink"][0]), component_parts("chrome", chrome_hosting(spec, page, views), svg_icons=svg_icons)
    face["html"] = face["html"].replace(' aria-label="', ' data-t="blink" aria-label="', 1)
    tools_nav = '<nav class="ui-world-tools">'
    guide_nav = tools_nav
    if _back_nav:
        test = f' data-testid="{escape(_spec_text(_test_id, "test id", limit=80, required=True), quote=True)}"' if _test_id is not None else ""
        guide_nav = f'<nav class="ui-world-tools" aria-label="{_CHROME_WORDS["links"][0]}" data-t="links" data-ui-back{test}>'
    head["html"] = head["html"].replace(tools_nav, face["html"] + guide_nav, 1)                   # 🫧 after the board
    linked = re.search(r'<link rel="stylesheet" href="[^"]*bundle\.css"', page)   # 🎨 a page on PySaiyanWeBoo's bundle (write_bundle_css) has them
    themes = "" if linked else ("" if 'body[data-ui-theme="green"]' in page else _token_theme_css()) + ("" if 'body[data-ui-theme="github-like"]' in page else
              _unlayer(_CSS["themes/github-like.css"]))
    page = add_part(page, {"css": face["css"] + ".ui-world-head .ui-gaze{flex:none;margin:0 4px}" + themes, "js": face["js"]})
    page = add_part(page, head, at="top")
    if lang == "ja":                                                       # render_document says en; a page in Japanese says so
        page = re.sub(r'<html lang="en"', '<html lang="ja"', page, count=1)
    # 🚪 only for a site that names its pages: by default it would list the header's own 🏠 🐙 again, so the foot keeps 📦 alone
    door = component_parts("door", {"schema": DOOR_SCHEMA, "k": 0, "pages": site["door"], **({"current": site["here"]} if "here" in site else {})}
                           if site.get("door") else None, foot=True, size=True, lang=lang, svg_icons=svg_icons, **({"links": site["foot"]} if site.get("foot") else {}))
    if not site.get("door"):
        door["js"] = ""                                                    # no pull-down: door.js has nothing to bind
    return stamp_page_size(add_part(page, door))


def _unlayer(css: str) -> str:
    """The rules of ``css`` without their ``@layer NAME{…}`` wrappers (a plain sheet: a page's own plain rules no longer outrank them)."""
    out, i = [], 0
    for m in re.finditer(r"@layer\s+[\w.-]+\s*\{", css):
        if m.start() < i:
            continue
        depth, j = 1, m.end()
        while j < len(css) and depth:
            depth += (css[j] == "{") - (css[j] == "}")
            j += 1
        out += [css[i:m.start()], css[m.end():j - 1]]
        i = j
    return "".join(out) + css[i:]


def _js_once(js: str, page: str) -> str:
    """``js`` without what a module script of ``page`` (outside a ``<template>``) already runs: all of it when it is that script, else
    each browser module (``js_modules()``) such a script carries whole, or carries but for the helpers it already says (``_js_join``: the
    views' module, sheet.js then coachmark.js, says ``once`` once). Of that module stay only the functions the rest of ``js`` calls
    (a helper ``_js_join`` said once, such as ``once``), or all of it when the rest names one of its other top-level names. Parts that each
    bring sheet.js (a manual's ❓ and the header's 💬) then bind the page once; a ``<template>``'s copy is its own (#689)."""
    held = re.findall(r'<script type="module"[^>]*>(.*?)</script>', re.sub(r"<template\b.*?</template>", "", page, flags=re.S), re.S)
    if js.strip() in (h.strip() for h in held):
        return ""
    for text in js_modules().values():
        if text not in js or not any(text in h or (at := h.find(text.partition("\n")[0])) >= 0
                                     and h.startswith(_js_join([h[:at], text])[at:], at) for h in held):   # joined after what it follows
            continue
        rest = js.replace(text, "\0", 1)
        names = re.findall(r"^(?:export )?(?:async )?(?:function\*? ?|class |const |let |var )(\w+)", text, re.M)
        blocks = {m[1]: m[0].removeprefix("export ") for m in re.finditer(r"^(?:export )?(?:async )?function (\w+)\(.*(?:\n[ \t].*)*(?:\n\})?\n", text, re.M)}
        kept, said = [], rest
        while todo := [n for n in names if n not in kept and re.search(rf"\b{n}\b", said)]:
            kept += todo
            said += "".join(blocks.get(n, "") for n in todo)
        if all(n in blocks for n in kept):
            js = rest.replace("\0", "".join(blocks[n] for n in names if n in kept), 1)
    return js if js.strip() else ""


def add_part(page: str, part: dict[str, str], *, at: str = "bottom", scope: str | None = None) -> str:
    """🧩 A built page with one more component (``component_parts(...)``, or any ``{"html", "css", "js"}``): its HTML right after
    ``<body>`` (``at="top"``) or at the end of ``<body>`` (``at="bottom"``), its CSS in ``<head>``, its module last in ``<body>``.
    A page that already holds the part (its HTML's first tag) keeps it, so running it twice adds the part once.

    🎨 A page that does not carry this module's tokens (no tokens.css, no ``:root{--ui-bg…}``: another repository's own sheet) gets
    them under ``scope`` (the part's root, such as ``.ui-door-foot``), and the part's rules out of ``@layer``, so the page's own
    plain rules neither recolour nor outrank it.
    🧹 Its module goes without what a module script of the page already runs (``_js_once``: sheet.js once on a page). The chrome's
    module on a page whose 🔬 runbook module (``_runbook_module``: a guide's) is not in a ``<template>`` joins it (``_js_join``), last in ``<body>``:
    its copies of ui.js's and records.js's helpers are then said once on the page (#689).
    🔒 A page whose Content-Security-Policy lists its scripts or styles without ``'unsafe-inline'`` gets the hashes of the part's
    module and sheet added to that list, and nothing wider.
    🌐 The chrome's module (``component_parts("chrome")``) keeps, of the words this module writes into a page's body, only those the
    page holds (``_chrome_catalogue(page)``)."""
    if at not in ("top", "bottom"):
        raise ValueError("at is top or bottom")
    html, css, js = part.get("html", ""), part.get("css", ""), part.get("js", "")
    if "CHROME_TEXT=" in js:                                           # 🌐 the chrome's module: only the body's words this page holds
        js = js.replace(_chrome_catalogue(), _chrome_catalogue(page), 1)
    opening = re.match(r"<[^>]+>", html)
    if opening and opening[0] in page:                      # the part's first tag: still found after its text changed (📦)
        return page
    body = re.search(r"<body[^>]*>", page)
    if not body or page.count("</head>") != 1 or "</body>" not in page:
        raise ValueError("page has no single <head> and <body> to put the part in")
    head = page[:page.index("</head>")]
    js = _js_once(js, page) if js else js                              # 🧹 a module the page already runs: once (#689)
    if "CHROME_TEXT=" in js:                                           # 🧹 the chrome joins the page's runbook module: its helpers once (#689)
        templates = [m.span() for m in re.finditer(r"<template\b.*?</template>", page, re.S)]
        for held in re.finditer(r'<script type="module">(.*?)</script>', page, re.S):
            if held[1] == _runbook_module() and not any(a <= held.start() < b for a, b in templates):
                js, page = _js_join([held[1], js]), page[:held.start()] + page[held.end():]
                break
    if scope and css and "tokens.css" not in head and not re.search(r":root\s*\{[^}]*--ui-bg\s*:", head):
        # A prior layered sheet cannot replace this foreign host's scoped tokens and plain rules.
        css = _css_once(css)
        tokens = re.search(r":root\s*\{([^}]*)\}", css_source("tokens.css"))[1]
        css = f"{scope}{{{tokens}}}" + _unlayer(css)
    elif css:
        css = _css_once(css, _PageStyles(head).sheets)
    if at == "top":
        page = page[:body.end()] + html + page[body.end():]
    end = page.rindex("</body>")
    page = page[:end] + (html if at == "bottom" else "") + (module_script(js) if js else "") + page[end:]
    if css:
        page = page.replace("</head>", f"<style>{css}</style></head>", 1)
    for directive, block in (("script-src", js), ("style-src", css)):
        listed = re.search(r'Content-Security-Policy"\s+content="[^"]*?\b' + directive + r'([^;"]*)', page.partition("</head>")[0])
        if block and listed and "'unsafe-inline'" not in listed[1]:
            page = page[:listed.end()] + " " + module_csp_hash(block) + page[listed.end():]
    return page


def _runbook_module() -> str:
    """🔬 A page's embedded runbook as one module: ui.js (with ``bindCopy()``) and records.js, their shared helpers (keeper, once) said
    once (``_js_join``). The chrome joins it on a guide (``add_part``), so a guide runs each helper once (#689)."""
    return _js_join([EMBEDDED_UI_JS + "\nbindCopy();\n", js_source("records.js")])


_RUNBOOK_PAGE_CSS = (
    ".ui-ran summary,.ui-runbook summary,.ui-reproduce>summary{cursor:pointer}"
    ".ui-ran pre{max-height:24rem;overflow:auto}.ui-results .ui-ran pre{max-height:12rem}"
    ".ui-tab-panel:has(.ui-runbook),.ui-results,.ui-runbook{overflow-wrap:anywhere}.ui-results .ui-ran{margin:8px 0 16px}"
    ".ui-results .ui-tag{max-width:100%;white-space:normal}.ui-results summary b{margin-right:8px}"
    ".ui-runbook .ui-records-io{flex-wrap:wrap}.ui-runbook .ui-step{min-width:0}"
    # 🧭 layout side (olnm's guide): the pulldowns in a sticky column beside the steps; one column on a phone
    ".ui-runbook[data-layout=side]{display:grid;grid-template-columns:272px minmax(0,1fr);gap:24px;align-items:start}"
    ".ui-runbook-side{position:sticky;top:16px}.ui-runbook-side .ui-card{margin:0}.ui-runbook-side label{display:block;margin-top:8px}"
    ".ui-runbook-side select{width:100%}.ui-runbook-main>.ui-choice-panel>h3:first-child{margin-top:0}"
    "@media(max-width:960px){.ui-runbook[data-layout=side]{grid-template-columns:1fr}.ui-runbook-side{position:static}}"
)


def page_document(spec: Any, *, layouts: Any = None, module_base: str | None = None, url: str | None = None) -> str:
    """Render one page from a ``pswb-page/1`` spec. The consumer supplies the data. Its ``description`` is also the head's
    ``<meta name="description">`` and Open Graph card; ``url`` (the page's own HTTPS address) its canonical link (``render_document``).

    Runbooks embed their scripts by default. With ``module_base`` (relative to the final document or site-root relative),
    the host serves the matching ``js/ui.js`` and ``js/records.js`` and the runbook imports them.

    ``{"schema", "title", "theme"?, "description"?, "icon"?, "favicon"?, "blocks": [...]}``. Blocks are ``heading``,
    ``text`` (paragraphs; ``muted``), ``output`` (preformatted), ``table`` (headers, rows, caption), ``card`` /
    ``section`` (title, text, nested blocks), ``links``, ``image``, ``kv`` (key–value rows), ``badges``
    (``{text, status: pass|fail}``), ``revision`` (old, new, optional old_label, new_label and id),
    ``stats`` (items [label, value, optional hint]), ``notice`` (text, optional title and tone info|warn|block: a callout), ``face`` (the round face: optional wear from
    ``round_face_wear``, colors by part or worn item, an expression from ``round_face_expressions`` or eyes and mouth from
    ``round_face_looks`` (eyes, mouth, and cheeks ``round`` or ``none``), size 32..256 and label; or an emoji, drawn when ``round_face_emoji`` has it and shown as text otherwise),
    ``stepper`` (2..8 steps, each text or ``{label, note?}``, and the current step number from 1; earlier steps show ✓, one past the last
    means all done), ``list`` (1..100 rows of text with an optional icon, note, trailing value and href; a row with href is one link),
    ``breadcrumb`` (2..8 items, each text or ``{label, href?}``, and an optional label: a ``nav``; the last item is the page itself),
    ``rating`` (1..10 items ``{label, value, note?}`` and an optional maximum 3..10, default 5; values in steps of 0.5 on a ``<meter>``),
    ``checklist`` (rows of text, checked and note a reader can tick; counted, not stored), ``accordion`` (items of text, note, open and blocks; ``one: true``
    keeps one open), ``dialog`` (a button ``label`` that opens title, note and blocks: HTML's popover), ``gallery`` (cards of title, note, art or src, and href in one row
    that scrolls sideways), ``switch`` (label, on, note; ``blocks`` show while on, ``off`` while off), ``filter`` (chips from ``tags`` that narrow items of a ``list`` row and
    its ``tags`` "a|b"; ``one: true`` picks one), ``bubbles`` (a conversation: text, who, side, reaction), ``divider`` (a rule, with a word), ``nav`` (a row of links with icon, label, href, and here for the one you are at;
    ``look: sticky`` keeps it at the top), ``menu`` (a button that opens a list of links beside it), ``pager`` (prev, next and up of a series, each with its ``_href``), ``search`` (a GET form to an
    https site's search: label, action, name, placeholder, value, button and hidden name–value pairs; it opens in a new tab), ``screen`` (window, phone or browser around a note and blocks). ``look`` (clear, strong, shadow) dresses a box-like block;
    ``tabs`` also take ``segments`` and ``links`` ``buttons``. In ``items``, an empty cell is a field left out,
    ``progress`` (id, label, value, maximum, shape), ``media-timeline`` (relative tracks and clips in microseconds), ``details`` (summary, open, nested blocks), ``tabs`` (2..8 ``{label, blocks}`` switched by radios without a script — e.g.
    🎞 GIF demo / 🧩 features; optional ``id`` when two tabs blocks on a page are identical) and ``runbook`` (🔬 a verification
    guide, see ``runbook_html``), ``journal``, ``study`` (interactive question cards), ``quiz`` (choice or number items with
    immediate grading), ``mode-panels`` (simulation / explanation / quiz in one tabbed region), and ``file-capacity``
    (id, label; selected file metadata and standard padded Base64 length, without reading or uploading the file).
    Text is never HTML; links and images are relative paths or HTTPS. The theme is one
    of ours, ``auto`` or a brand registered with ``theme_css`` (its CSS is appended when registered in this process);
    ``layouts`` adds switchable presets. The same from the shell or Node: ``python -S pysaiyanweboo.py --page spec.json``.
    🏠 ``home`` (written by ``home_screen``) links the square icons and the manifest next to the page, so "Add to Home
    Screen" and shortcuts show the repository's own icon and short name.
    """
    if not isinstance(spec, dict) or spec.get("schema") != PAGE_SCHEMA:
        raise ValueError(f"expected schema {PAGE_SCHEMA}")
    if spec.keys() - {"schema", "title", "theme", "description", "icon", "favicon", "home", "blocks"}:
        raise ValueError("page has schema, title, blocks and optional theme, description, icon, favicon, home")
    home = _home_spec(spec["home"]) if "home" in spec else None
    title = _spec_text(spec.get("title"), "title", limit=200, required=True)
    theme = spec.get("theme", "modern")
    if not _theme_name(theme):
        raise ValueError("unknown theme")
    body = [f'<main class="ui-page">']
    if "icon" in spec:
        body.append(f'<img src="{escape(_spec_href(spec["icon"]), quote=True)}" width="80" height="80" alt="">')
    body.append(f'<h1 class="ui-title">{escape(title)}</h1>')
    if "description" in spec:
        body.append(f'<p class="ui-muted">{escape(_spec_text(spec["description"], "description", limit=2000))}</p>')
    if layouts is not None:
        body.append(layout_switch_html(layouts))
    body += [_page_block(block, depth=1) for block in _blocks(spec.get("blocks"), 0)]
    body.append("</main>")
    body_html = "".join(body)
    css = core_css(theme if theme in THEMES or theme in CANDIDATE_THEMES or theme == AUTO_THEME else "modern")
    css += _REGISTERED_THEME_CSS.get(theme, "") + (layout_presets_css(layouts) if layouts is not None else "")
    css += page_fragment_css(body_html)
    scripts: list[str] = []
    if "data-ui-choices" in body_html:   # 🔬 a runbook: its CSS, the copy buttons and records.js (drafts, states, filters, the pulldown)
        css += _RUNBOOK_PAGE_CSS
        if module_base is None:
            script = module_script(_runbook_module())
        else:
            # A joined view can mount after records.js has already run, or after its first view event.
            imports = "".join(_shared_module_import(module_base, name, bindings)
                              for name, bindings in _RUNBOOK_IMPORTS.items())
            script = module_script(imports + "bindCopy();\nmount();\n")
        scripts.append(script)
    if "data-ui-journal=" in body_html:   # 🧾 a journal: its CSS and journal.js
        css += css_source("journal.css")
        scripts.append(module_script(js_source("journal.js")))
    if "data-ui-study" in body_html:
        css += css_source("pager.css") + study_css()
        scripts.append(module_script(js_source("busy.js") + "\n" + js_source("pager.js") + "\n" + js_source("study.js")))
    if "data-ui-quiz" in body_html:
        from pswlib.quiz import quiz_css   # ❓ #711 Phase 4: the quiz lives in pswlib/quiz.py

        css += quiz_css()
        scripts.append(module_script(js_source("busy.js") + "\n" + js_source("quiz.js")))
    if " data-ui-file-capacity>" in body_html:
        part = COMPONENTS["file-capacity"]
        css += "".join(css_source(name) for name in part["css"])
        scripts.append(module_script(_component_source(part, module_base) + "\n" + part["mount"] + "\n"))
    trusted_html = "".join([*body[:-1], *scripts, body[-1]]) if scripts else body_html
    page = render_document(trusted_html=trusted_html, title=title, theme=theme, css=css,
                           favicon=_spec_href(spec["favicon"]) if "favicon" in spec else None,
                           touch_icon=None if home or "icon" not in spec else _spec_href(spec["icon"]),
                           description=_spec_text(spec["description"], "description", limit=2000) if spec.get("description") else None, url=url)
    if home is None:
        return page
    head = (f'<link rel="apple-touch-icon" sizes="180x180" href="./icon-180.png">'
            f'<link rel="icon" type="image/png" sizes="192x192" href="./icon-192.png">'
            f'<link rel="manifest" href="./{HOME_MANIFEST}">'
            f'<meta name="apple-mobile-web-app-title" content="{escape(home["short_name"], quote=True)}">')
    return page.replace("</head>", head + "</head>", 1)


# 🏠 Home screen: what "Add to Home Screen" (iOS: apple-touch-icon 180) and Android / desktop shortcuts (manifest 192 · 512)
# need, made from the page's own icon. Square and opaque, scaled by nearest neighbour without Pillow (pixel icons stay crisp).
HOME_SIZES = (180, 192, 512)
HOME_MANIFEST = "manifest.webmanifest"


def _home_spec(home: Any) -> dict[str, Any]:
    if not isinstance(home, dict) or home.keys() - {"short_name", "source_sha256", "icons"}:
        raise ValueError("home has short_name, source_sha256 and icons")
    short = _spec_text(home.get("short_name"), "home short_name", limit=32, required=True)
    icons = home.get("icons")
    if not isinstance(icons, dict) or set(icons) != {str(s) for s in HOME_SIZES} or not all(isinstance(v, str) for v in icons.values()):
        raise ValueError(f"home icons are Base64 PNGs keyed {', '.join(map(str, HOME_SIZES))}")
    return {"short_name": short, "source_sha256": str(home.get("source_sha256", "")), "icons": icons}


def home_screen_icon(png: bytes, size: int) -> bytes:
    """One square, opaque ``size`` px PNG from an 8-bit PNG: padded to a square and its transparency flattened onto its
    top-left colour (white if that is see-through — iOS would paint it black), scaled by nearest neighbour."""
    from pswlib.studio import studio_png_decode   # 🖌️ #717: the studio lives in pswlib/studio.py
    from pswlib.cacherecycle import resize_pixels

    return resize_pixels(*studio_png_decode(png), size, opaque=True, nearest=True)


def home_screen(spec: Any, root: Path | str) -> tuple[dict[str, Any], dict[str, bytes]]:
    """🏠 For a ``pswb-page/1`` spec whose ``icon`` is a local PNG under ``root``: the spec with ``home`` filled in
    (short name, the source's SHA-256 and each size as Base64 — a cache Python can read back without decoding again;
    kept when the source is unchanged) and the files to write next to the page: ``icon-180/192/512.png`` and the manifest.
    An ``icon-<size>.png`` already under ``root`` (e.g. made by CaChereCyCle's ``sync``, which averages when shrinking)
    is used as it is; only missing sizes are made here. The short name is ``home.short_name`` when given, else the
    title without " 利用ガイド"."""
    if not isinstance(spec, dict) or not isinstance(spec.get("icon"), str):
        raise ValueError("home_screen needs a page spec with an icon")
    source = (Path(root) / _spec_href(spec["icon"])).read_bytes()
    digest = hashlib.sha256(source).hexdigest()
    title = _spec_text(spec.get("title"), "title", limit=200, required=True)
    given = spec.get("home") if isinstance(spec.get("home"), dict) else {}
    short = given.get("short_name") or title.replace(" 利用ガイド", "").strip()[:32]
    cached = given.get("icons") if given.get("source_sha256") == digest else None
    cached = cached if isinstance(cached, dict) and set(cached) == {str(s) for s in HOME_SIZES} else {}
    icons = {}
    for s in HOME_SIZES:
        made = Path(root) / f"icon-{s}.png"
        icons[str(s)] = (base64.b64encode(made.read_bytes()).decode("ascii") if made.is_file() else
                         cached.get(str(s)) or base64.b64encode(home_screen_icon(source, s)).decode("ascii"))
    home = _home_spec({"short_name": short, "source_sha256": digest, "icons": icons})
    manifest = {"name": title, "short_name": home["short_name"], "start_url": "./", "scope": "./", "display": "browser",
                "icons": [{"src": f"icon-{s}.png", "sizes": f"{s}x{s}", "type": "image/png", "purpose": "any"} for s in HOME_SIZES]}
    files = {f"icon-{s}.png": base64.b64decode(icons[str(s)]) for s in HOME_SIZES}
    files[HOME_MANIFEST] = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    return {**spec, "home": home}, files


_FEATURES_SHIM = r'''
import argparse, json, runpy, sys
from pathlib import Path

class _Parsed(BaseException):
    pass

def _stop(self, args=None, namespace=None):
    raise _Parsed(self)

argparse.ArgumentParser.parse_known_args = _stop
argparse.ArgumentParser.parse_known_intermixed_args = _stop
path = Path(sys.argv[1]).resolve()
sys.argv = [str(path), *sys.argv[2:]]
sys.path.insert(0, str(path.parent))
parser = None
try:
    runpy.run_path(str(path), run_name="__main__")
except _Parsed as stopped:
    parser = stopped.args[0]
except SystemExit:
    pass

def options(p):
    fmt, out = p._get_formatter(), []
    for a in p._actions:
        if isinstance(a, (argparse._HelpAction, argparse._SubParsersAction)) or a.help == argparse.SUPPRESS:
            continue
        try:
            text = " ".join(fmt._expand_help(a).split()) if a.help else ""
        except (KeyError, TypeError, ValueError):
            text = " ".join(str(a.help).split())
        if a.option_strings:   # 🏷 the longest flag, with its choices: --format {text,json}
            short = max(a.option_strings, key=len) + (" {" + ",".join(map(str, a.choices)) + "}" if a.choices and a.nargs != 0 else "")
        else:
            short = fmt._format_action_invocation(a)
        out.append([fmt._format_action_invocation(a), text, short])
    return out

def walk(p, prefix, out):
    subs = [a for a in p._actions if isinstance(a, argparse._SubParsersAction)]
    if not subs:
        return
    helps = {c.dest: " ".join((c.help or "").split()) for c in subs[0]._choices_actions}
    by_parser = {}
    for name, sub in subs[0].choices.items():
        by_parser.setdefault(sub, []).append(name)
    for sub, (name, *aliases) in by_parser.items():
        text = helps.get(name) or " ".join((sub.description or "").strip().split("\n")[0].split())
        out.append([" ".join(prefix + [name]), text, options(sub), aliases])
        walk(sub, prefix + [name], out)

result = None
if parser is not None:
    found = []
    walk(parser, [], found)
    result = {"prog": Path(parser.prog).name, "options": options(parser), "commands": found}
print(json.dumps(result, ensure_ascii=False))
'''


def _features_api(source: str, *, namespaces: bool = False) -> tuple[str, list[list[str]]]:
    tree = ast.parse(source)
    defs: dict[str, tuple[str, str]] = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            kind = "🧱" if isinstance(node, ast.ClassDef) else "🔧"
            defs[node.name] = (kind, (ast.get_docstring(node) or "").strip().split("\n", 1)[0])
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            for target in node.targets if isinstance(node, ast.Assign) else [node.target]:
                if isinstance(target, ast.Name):
                    defs.setdefault(target.id, ("📦", ""))
    names: list[str] | None = None
    for node in tree.body:
        value = node.value if isinstance(node, (ast.Assign, ast.AugAssign, ast.AnnAssign)) else None
        target = (node.targets[0] if isinstance(node, ast.Assign) else getattr(node, "target", None)) if value is not None else None
        if isinstance(target, ast.Name) and target.id == "__all__" and isinstance(value, (ast.List, ast.Tuple)):
            listed = [e.value for e in value.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
            names = (names or []) + listed if isinstance(node, ast.AugAssign) else listed
    if names is None:
        label = "feat-public"
        names = [n for n, (kind, _) in defs.items() if not n.startswith("_") and kind != "📦"]
    else:
        label = "feat-all"
    rows = []
    for name in dict.fromkeys(names):
        kind, doc = defs.get(name, ("↪️", ""))
        rows.append([f"{kind} {name}" + ("()" if kind == "🔧" else ""), doc])
    if namespaces:
        exported = set(names) if label == "__all__" else None
        for node in tree.body:
            if not isinstance(node, ast.Assign) or not isinstance(node.value, ast.Call):
                continue
            if not isinstance(node.value.func, ast.Name) or node.value.func.id != "SimpleNamespace":
                continue
            for target in node.targets:
                if not isinstance(target, ast.Name) or target.id.startswith("_"):
                    continue
                if exported is not None and target.id not in exported:
                    continue
                if exported is None:
                    rows.append([f"📦 {target.id}", ""])
                for keyword in node.value.keywords:
                    if keyword.arg and not keyword.arg.startswith("_"):
                        value = keyword.value
                        kind, doc = defs.get(value.id, ("↪️", "")) if isinstance(value, ast.Name) else ("📦", "")
                        name = f"{target.id}.{keyword.arg}" + ("()" if kind == "🔧" else "")
                        rows.append([f"{kind} {name}", doc])
    return label, rows


def feature_modules(name: str, root: Any = ".") -> list[Path]:
    """🔍 The Python file a repository's 機能全一覧 reads when none is named: ``<name>.py`` (lower case, - as _), else the initials
    (search_seq_including_spaces → ssis.py, CaChereCyCle → cccc.py), the first that is there under ``root``; none: ``[]``."""
    words = re.findall(r"[A-Z]?[a-z0-9]+|[A-Z]+(?![a-z])", name)
    for guess in (name.lower().replace("-", "_") + ".py", "".join(w[0] for w in words).lower() + ".py"):
        if (Path(root) / guess).is_file():
            return [Path(root) / guess]
    return []


_GUIDE_INPUT = re.compile(r"^\s+(guide_page|guide_assets|guide_brand|guide_features|guide_features_config|guide_dir|guide_hosted_modules):[ \t]*(.*?)[ \t]*(?:#.*)?$", re.M)


def guide_inputs(root: Any = ".") -> dict[str, Any]:
    """📘 What a repository tells the Pages workflow about its guide: the ``guide_*`` inputs of the job in ``.github/workflows/``
    that calls ``reusable-pages-static.yml`` — ``page``, ``assets`` (``SRC=DEST`` pairs), ``features`` (a list; ``["-"]``: none),
    ``features_config``, ``dir``, ``hosted_modules`` and ``brand`` (a CaChereCyCle id) — so a laptop builds the guide from the same words CI does (``guide_site(**guide_inputs())``).
    ``{}`` when no workflow builds one."""
    for path in sorted((Path(root) / ".github" / "workflows").glob("*.y*ml")):
        text = path.read_text(encoding="utf-8")
        if "reusable-pages-static.yml" not in text:
            continue
        found, lines = {}, text.splitlines()
        for at, line in enumerate(lines):
            m = _GUIDE_INPUT.match(line)
            if not m:
                continue
            value = m[2]
            if value in (">", ">-", "|", "|-"):                         # a block scalar: the more-indented lines below it
                indent, value = len(line) - len(line.lstrip()), []
                for more in lines[at + 1:]:
                    if more.strip() and len(more) - len(more.lstrip()) <= indent:
                        break
                    value.append(more.split("#", 1)[0].strip() if more.lstrip().startswith("#") else more.strip())
                value = " ".join(v for v in value if v)
            found[m[1][6:]] = value.strip("'\"")
        if "page" not in found:
            continue
        return {"page": Path(root) / found["page"], **({"assets": found["assets"].split()} if found.get("assets") else {}),
                **({"features": found["features"].split()} if found.get("features") else {}),
                **({"features_config": Path(root) / found["features_config"]} if found.get("features_config") else {}),
                **({"hosted_modules": True} if found.get("hosted_modules") == "true" else {}),
                **({"dir": found["dir"]} if found.get("dir") else {}), **({"brand": found["brand"]} if found.get("brand") else {})}
    return {}


def _spec_file(path: Any) -> Any:
    """📜 A page or features-config file: ``*.toon`` through Ironmate's pinned TOON reader, any other name as JSON (unchanged)."""
    text = Path(path).read_text(encoding="utf-8")
    if Path(path).suffix != ".toon":
        return json.loads(text)
    import pswlib   # 🏷 a source checkout finds the held ironlib (vendor/ironlib) through pswlib
    from ironlib.json_structure import parse_toon
    return parse_toon(text)


def _copy_guide_assets(assets: Any, root: Path, site: Path) -> None:
    for pair in assets or []:
        source, _, target = str(pair).partition("=")
        if not target:
            raise ValueError(f"an asset is SRC=DEST: {pair}")
        (site / target).parent.mkdir(parents=True, exist_ok=True)
        if (root / source).is_dir():
            shutil.copytree(root / source, site / target, dirs_exist_ok=True)
        else:
            shutil.copy2(root / source, site / target)


def _normalize_guide_tabs(spec: dict[str, Any], *, root: Path, site: Path, repository: str | None) -> None:
    guide = next((b for b in spec["blocks"] if b.get("type") == "tabs" and b.get("id") == "guide"), None)
    if not guide:
        return
    tabs = guide["tabs"]
    # The published spec, tab and overlay model must agree. Keep instructions-only tabs as guides.
    for tab in tabs:
        if tab["label"] == _PAGE_WORDS["guide-verify"][0] and any(
            step.get("ran") is not None for block in tab["blocks"] if block.get("type") == "runbook"
            for book in block.get("books", []) for step in book.get("runbook", {}).get("steps", [])
        ):
            tab["label"] = _PAGE_WORDS["guide-results"][0]
    labels = {tab["label"] for tab in tabs}
    workflow = Path(root) / ".github/workflows/ci.yml"
    if repository and workflow.is_file() and len(tabs) < _TABS_MAX and labels.isdisjoint(
            {_PAGE_WORDS["guide-verify"][0], _PAGE_WORDS["guide-results"][0]}):
        tabs.append({"label": _PAGE_WORDS["guide-verify"][0], "blocks": [{"type": "links", "items": [
            {"label": "CI の検証結果", "href": f"https://github.com/{repository}/actions/workflows/ci.yml"}]}]})
    # 🎞 every guide has the tab: the GIF when there is one, else PSWB's words that wait for it (a spec that still carries
    # those words gets the GIF in their place; a tab of the repository's own words stays as written)
    demo = next((tab for tab in tabs if tab["label"] == "🎞 GIF デモ"), None)
    wait = [{"type": "text", "text": "🎞 まだ GIF はありません。ブラウザテストや実行の様子を GIF にしたら、ここに並びます。", "muted": True}]
    shown = [{"type": "image", "src": "./demos/browser.gif", "alt": "ブラウザの操作例"}] if (site / "demos/browser.gif").is_file() else wait
    if demo is None and len(tabs) < _TABS_MAX:
        tabs.append({"label": "🎞 GIF デモ", "blocks": shown})
    elif demo is not None and [{**b, "muted": True} for b in demo["blocks"]] == wait:      # muted or not, as the specs wrote them
        demo["blocks"] = shown
    tabs.sort(key=_guide_rank)
    if _guide_rank(tabs[0]) == 0:                                   # 🧩 opens with 📥 取得 · ▶️ 実行, the repository's own after
        tabs[0]["blocks"].sort(key=_guide_rank)


def guide_site(page: Any, site: Any, *, repository: str | None = None, features: Any = None, features_config: Any = None,
               root: Any = ".", layouts: Any = None, log: Any = None, assets: Any = None, dir: str = "", brand: str | None = None,
               cacherecycle: Any = None, hosted_modules: bool = False, overlay: Path | str | None = None,
               overlay_root: Path | str | None = None, model_output: Path | str | None = None) -> list[Path]:
    """📘 A repository's guide, the one the Pages workflow publishes, in one call (CLI: ``--page page.json --site DIR``): the page
    (``index.html``) and its effective spec (``guide.page.json``) under ``site``, everything decided as CI decides it, so it builds
    the same on a laptop. The published spec includes generated features, tabs and runbook results even without an icon;
    ``guide_model`` can read it for a later overlay without rebuilding or rerunning commands. The source spec is left unchanged.

    🧩 the 機能全一覧 reads ``features`` (Python files; ``["-"]``: none), the sources and invocations of ``features_config``, or, when
    neither is given, the repository's own module (``feature_modules``); 🤖 runbook steps marked ``run: true`` run in ``root`` first;
    📲 a spec with an ``icon`` gets icon-180/192/512.png, the manifest and its Base64 cache (``home_screen``); ``repository`` puts
    the way back first (🏠 the owner's portfolio · 🐙 the repository). ``assets`` (``SRC=DEST`` pairs, SRC under ``root``) are copied
    in first, a folder whole, as the workflow's ``guide_assets``; the guide's tabs come in one order (``_guide_rank``) with 🔬 a link to
    CI when it has ``ci.yml`` and 🎞 always — ``demos/browser.gif`` when it is there, else words that wait for it; ``dir`` puts the guide
    one folder down (``guide_dir``);
    ♻️ ``brand`` (``guide_brand``) writes icon.png, favicon.png and icon-180/192/512.png from CaChereCyCle's store as the workflow
    does, with ``cacherecycle`` (its ``cacherecycle.py``), else the one in ``root``, ``root/.cacherecycle`` or a ``CaChereCyCle``
    checkout beside ``root``, else a shallow clone of it. With ``hosted_modules``, publish the runbook and used component modules under
    ``vendor/pswb/js/`` next to the guide and import them from there. 🧪 ``overlay`` (a folder, not the site's) lays the guide's 型
    (``guide_model``) over the page just built (``page_overlay``) and writes ``overlay-<width>.png`` and ``overlay.md`` (a line
    ``- …`` each place they do not lie on each other, or ⚠️ why they could not be laid) there. BrowserTestKit serves the public tree
    from ``overlay_root`` (default: ``site`` before ``dir`` is appended), including the guide's relative assets. ``model_output``
    saves that same model HTML outside the site without opening a browser, after features, runbook results and generated tabs
    are known. Later builders can finish the site before ``guide_overlay`` compares it, without building the guide twice.
    Returns the files written."""
    page, root = Path(page), Path(root)
    overlay_root = Path(overlay_root) if overlay_root is not None else Path(site)
    site = Path(site) / dir if dir else Path(site)
    if dir and (dir.startswith("/") or ".." in Path(dir).parts):
        raise ValueError("dir is a folder inside the site")
    if model_output is not None and not site.resolve().is_relative_to(overlay_root.resolve()):
        raise ValueError("site must be inside overlay_root when saving a model")
    if model_output is not None and Path(model_output).resolve().is_relative_to(overlay_root.resolve()):
        raise ValueError("model_output must be outside the public site")
    _copy_guide_assets(assets, root, site)
    if brand:
        _brand_icons(brand, site, cacherecycle, root, log)
    spec = _spec_file(page)
    if features and features_config:
        raise ValueError("give features or features_config, not both")
    if features_config:
        spec = _put_features(spec, _feature_config_sections(_spec_file(features_config)),
                             source_key=Path(features_config).name)     # 🧩 the hand-written sections stay beside the full lists
    else:
        modules = [Path(m) for m in features or []]
        if not modules:
            modules = feature_modules((repository or root.resolve().name).rpartition("/")[2], root)
        for module in modules if modules != [Path("-")] else []:
            spec = add_features(spec, module)
    if '"run": true' in json.dumps(spec):
        spec = run_steps(spec, cwd=root, log=log)
    _normalize_guide_tabs(spec, root=root, site=site, repository=repository)
    site.mkdir(parents=True, exist_ok=True)
    _size_images(spec["blocks"], site)                                  # 📐 each local GIF/PNG keeps its box while it loads (#687)
    files = {}
    icon = spec.get("icon")
    if isinstance(icon, str) and not (site / _spec_href(icon)).is_file():   # 📲 a laptop without the brand's icon builds the rest
        if log:
            print(f"📲 {icon} is not under {site}: no home-screen icons", file=log)
    elif isinstance(icon, str):
        spec, files = home_screen(spec, site)
    files["guide.page.json"] = (json.dumps(spec, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    module_base = "./vendor/pswb" if hosted_modules else None
    built = page_document(spec, layouts=layouts, module_base=module_base)
    if module_base is not None:
        js_dir = f"{module_base}/js"
        (site / js_dir).mkdir(parents=True, exist_ok=True)
        imports = dict(_RUNBOOK_IMPORTS)
        if " data-ui-file-capacity>" in built:
            imports.update(COMPONENTS["file-capacity"]["imports"])
        files.update((f"{js_dir}/{name}", js_source(name).encode("utf-8")) for name in imports)
    files["index.html"] = (add_back_nav(built, repository, chrome=True, doors=repository_oss(root, repository))
                           if repository else built).encode("utf-8")
    for name, data in files.items():
        (site / name).write_bytes(data)
    written = [site / name for name in files]
    if model_output is not None or overlay is not None:
        model = guide_model(spec, repository, module_base=module_base)
        if model_output is not None:
            target = Path(model_output)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(model, encoding="utf-8")
            written.append(target)
        if overlay is not None:
            guide_overlay(model, site / "index.html", site_root=overlay_root, output_dir=overlay, title=spec["title"])
            written += sorted(Path(overlay).glob("overlay-*.png")) + [Path(overlay) / "overlay.md"]
    return written


def _size_images(blocks: Any, site: Path) -> None:
    """📐 Each ``image`` block of a spec (in tabs, cards, sections, details, accordions and galleries too) whose GIF or PNG is a file under ``site`` and that
    says neither ``width`` nor ``height`` gets both from the file's header, so the page keeps its place while the image loads."""
    for block in blocks if isinstance(blocks, list) else []:
        if not isinstance(block, dict):
            continue
        for inner in [block.get("blocks"), *(held.get("blocks") for key in ("tabs", "items") for held in block.get(key) or [] if isinstance(held, dict))]:
            _size_images(inner, site)
        src = block.get("src")
        if block.get("type") != "image" or "width" in block or "height" in block or not isinstance(src, str) or "://" in src:
            continue
        try:
            with open(site / src.partition("#")[0].partition("?")[0], "rb") as file:
                head = file.read(24)
        except OSError:
            continue
        box = (struct.unpack("<HH", head[6:10]) if head[:6] in (b"GIF87a", b"GIF89a") and len(head) >= 10 else
               struct.unpack(">II", head[16:24]) if head[:8] == b"\x89PNG\r\n\x1a\n" and head[12:16] == b"IHDR" and len(head) == 24 else None)
        if box and all(1 <= n <= 8192 for n in box):
            block["width"], block["height"] = box


def repository_oss(root: Any = ".", repository: str | None = None) -> list[dict[str, str]]:
    """📜 The OSS a repository's checkout says it uses, as the side's 🚪 rows (``{label, href}``: ``📜 name`` and where the OSS is
    developed): each repository ``vendor.lock.json`` (``vendor-lock/1``) pins (``repository`` itself left out), then the direct npm
    packages ``package-lock.json`` locks, at the source their ``package.json`` names (``node_modules``' copy, else the npm registry's
    for the locked version): its ``repository`` on GitHub, GitLab, Bitbucket or any git host, else its ``homepage``. A package that
    names neither is left out rather than guessed. One row per source, 32 at most; none without those files. The guide's 🚪
    (``guide_site``) lists them, so a lock that changes changes the guide on its next build."""
    root, rows = Path(root), {}
    hosts = {"github": "github.com", "gitlab": "gitlab.com", "bitbucket": "bitbucket.org"}

    def read(name):
        try:
            return json.loads((root / name).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def source(name, version):                                          # 🐙 (label, page) where the package says it is developed
        said = read(f"node_modules/{name}/package.json")
        if not (said.get("repository") or said.get("homepage")):
            try:
                request = urllib.request.Request(f"https://registry.npmjs.org/{name.replace('/', '%2F')}/{version}",
                                                 headers={"User-Agent": "PySaiyanWeBoo/1.0 (guide OSS)"})
                with urllib.request.urlopen(request, timeout=5) as response:
                    said = json.loads(response.read(1 << 20))
            except (OSError, ValueError):
                said = {}
        place = said.get("repository")
        place = str(place.get("url", "") if isinstance(place, dict) else place or "").strip()
        found = (re.fullmatch(r"(?:(github|gitlab|bitbucket):)?([\w.-]+/[\w.-]+?)(?:\.git)?", place)
                 or re.fullmatch(r"(?:git\+)?(?:https?|git|ssh)://(?:[^@/]+@)?([\w.-]+)(?::\d+)?/([^#?]+?)(?:\.git)?/?(?:[#?].*)?", place)
                 or re.fullmatch(r"(?:[\w.-]+@)?([\w.-]+):([^#?/][^#?]*?)(?:\.git)?", place))
        if found:
            host, path = hosts.get(found[1] or "github", found[1]), found[2]
            return path.rstrip("/").rpartition("/")[2], f"https://{host}/{path.rstrip('/')}"
        homepage = said.get("homepage")
        if isinstance(homepage, str) and homepage.startswith(("https://", "http://")):
            return name, homepage.partition("#")[0].rstrip("/")
        return None

    def row(name, href):
        rows.setdefault(href, {"label": f"📜 {name}"[:40], "href": href})

    for owner in dict.fromkeys(entry["repository"] for entry in read("vendor.lock.json").get("files", [])
                               if isinstance(entry, dict) and entry.get("repository") and entry["repository"] != repository):
        row(owner.rpartition("/")[2], f"https://github.com/{owner}")
    packages = read("package-lock.json").get("packages", {})
    top = packages.get("", {}) if isinstance(packages, dict) else {}
    for name in sorted({**top.get("dependencies", {}), **top.get("devDependencies", {})}):
        version = packages.get(f"node_modules/{name}", {}).get("version")
        found = version and source(name, version)
        if found:
            row(*found)
    return list(rows.values())[:32]


def guide_overlay(model: str, actual: Path, *, output_dir: Path | str, site_root: Path | str | None = None,
                  title: str | None = None) -> list[str]:
    """🧪 Compare an already built guide with a saved model, without regenerating HTML, assets or runbook results.
    ``page_overlay`` serves the public tree through BrowserTestKit once; its findings (including unavailable browser tooling)
    go to ``overlay.md`` beside ``overlay-<width>.png`` in ``output_dir``. Returns the findings for strict/report callers."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    try:
        found = page_overlay(model, actual, site_root=site_root, pictures=output_dir)
    except Exception as exc:                                            # no Playwright, no Chromium: not laid is a finding too
        found = [f"⚠️ 重ねられない: {type(exc).__name__}: {str(exc).splitlines()[0] if str(exc) else ''}"]
    if title is None:
        heading = re.search(r"<title\b[^>]*>(.*?)</title>", model, re.S | re.I)
        title = unescape(re.sub(r"<[^>]+>", "", heading[1])) if heading else actual.name
    (output_dir / "overlay.md").write_text(
        f"## 🧪 型 × 実物: {title}\n\n" + ("".join(f"- {line}\n" for line in found) or "✅ 重なる\n"), encoding="utf-8")
    return found


def _guide_rank(part: dict) -> int:
    """🗂 Where a guide's tab, or a block of its 🧩 tab, stands: the tabs 🧩 機能一覧 (or 📚 機能全一覧) · 🔬 検証ガイド · 🎞 GIF デモ, the
    sections 📥 取得 · ▶️ 実行 (every 🧩 opens with them), each in ``_PAGE_WORDS``'s words; then the repository's own, in their order."""
    keys = ("guide-features", "guide-verify", "guide-gif") if "label" in part else ("guide-get", "guide-run")
    name = part.get("label", part.get("title") if part.get("type") == "section" else None)
    if "label" in part and name == _PAGE_WORDS["guide-results"][0]:
        return 1
    words = [_PAGE_WORDS[key][0] for key in keys]
    return 0 if name == "📚 機能全一覧" else words.index(name) if name in words else len(words)


def guide_model(spec: Any, repository: str | None = None, *, module_base: str | None = None) -> str:
    """🧱 The 型 of a guide: what PSWB places for ``spec`` the same way for every repository — the icon, title, description and badges
    (what the guide says of itself), the tabs in the guide's order (``_guide_rank``: 🧩 first, there even when the spec has none)
    with the 🧩 tab's sections — 📥 取得 · ▶️ 実行 (there even when the spec lacks them), then the spec's own (titles only: a section's
    content, and the other tabs', is the repository's) — then what stands below the tabs (the links; a page without the guide's tabs keeps its blocks, the badges first), with the way
    back for ``repository``. ``page_overlay`` lays it over the guide
    ``guide_site`` built from the same spec (its ``guide.page.json``)."""
    if not isinstance(spec, dict) or spec.get("schema") != PAGE_SCHEMA or not isinstance(spec.get("blocks"), list):
        raise ValueError(f"expected schema {PAGE_SCHEMA} with blocks")
    blocks = spec["blocks"]
    tabs = next((b for b in blocks if isinstance(b, dict) and b.get("type") == "tabs" and b.get("id") == "guide"), None)
    placed = [b for b in blocks if isinstance(b, dict) and b.get("type") == "badges"][:1]
    if tabs:
        ordered, dots = sorted(tabs["tabs"], key=_guide_rank), [{"type": "text", "text": "…"}]
        if _guide_rank(ordered[0]):
            ordered = [{"label": _PAGE_WORDS["guide-features"][0], "blocks": []}, *ordered][:_TABS_MAX]
        opens = [_PAGE_WORDS[key][0] for key in ("guide-get", "guide-run")]
        titles = opens + [b["title"] for b in sorted(ordered[0]["blocks"], key=_guide_rank) if b.get("type") == "section" and b["title"] not in opens]
        placed.append({"type": "tabs", "id": "guide", "tabs": [{"label": tab["label"], "blocks": dots} for tab in ordered]})
        placed[-1]["tabs"][0]["blocks"] = [{"type": "section", "title": title, "blocks": dots} for title in titles]
        placed += blocks[blocks.index(tabs) + 1:]
    else:                                                               # no guide tabs: the page is its blocks, the badges first
        placed += [b for b in blocks if b not in placed]
    page = page_document({**{k: spec[k] for k in ("schema", "title", "theme", "description", "icon", "favicon") if k in spec}, "blocks": placed}, module_base=module_base)
    return add_back_nav(page, repository, chrome=True) if repository else page


def name_overlay(name: str, page: str) -> list[str]:
    """🏷 Where a page's names do not lie on ``name``, the one definition (a ``COMPONENTS`` title, a guide's title, a 🧰 card): its
    ``<title>`` holds it and its own heading (the first h1, else the h2 a tool's panel opens with) is it, each read without emoji, marks
    and spaces. [] when they agree."""
    bare = lambda text: re.sub(r"[\W_]+", "", unescape(re.sub(r"<[^>]+>", "", text)))
    title = re.search(r"<title>(.*?)</title>", page, re.S)
    heading = re.search(r"<h1\b[^>]*>(.*?)</h1>", page, re.S) or re.search(r'class="ui-panel\b[^"]*"[^>]*>\s*<h2\b[^>]*>(.*?)</h2>', page, re.S)
    said = lambda m: " ".join(unescape(re.sub(r"<[^>]+>", "", m[1])).split()) if m else ""
    found = []
    if not title or bare(name) not in bare(title[1]):
        found.append(f"🏷 <title>「{said(title)}」≠「{name}」")
    if heading and bare(heading[1]) != bare(name):
        found.append(f"🏷 見出し「{said(heading)}」≠「{name}」")
    return found


def _overlay_inspect_page(
    context: Any, url: str, model: str, *, is_model: bool, origin: str, timeout_error: type[Exception],
) -> tuple[Any, dict, list[str]]:
    def asset_url(value: str) -> str:
        return value.removeprefix(origin)    # stable diagnostics, without the temporary loopback port

    last, errors = context.new_page(), []
    if is_model:
        def model_document(route):
            request = route.request
            if request.is_navigation_request() and request.frame == last.main_frame:
                route.fulfill(status=200, content_type="text/html; charset=utf-8", body=model)
            else:
                route.continue_()
        context.route(lambda target: target == url, model_document)
    last.on("response", lambda response: errors.append(f"⚠️ 資産 HTTP {response.status} {asset_url(response.url)}")
            if response.status >= 400 else None)
    last.on("requestfailed", lambda request: errors.append(f"⚠️ 資産 requestfailed {asset_url(request.url)}: {request.failure}"))
    last.on("pageerror", lambda error: errors.append(f"⚠️ JavaScript {error}"))
    last.add_init_script("""window.__pswbLoadErrors = [];
      addEventListener("error", event => {
        const el = event.target;
        if (el instanceof HTMLScriptElement || el instanceof HTMLLinkElement)
          window.__pswbLoadErrors.push(el.src || el.href);
      }, true);""")
    try:
        last.goto(url, wait_until="load", timeout=15000)
        last.evaluate("() => { for (const img of document.images) img.loading = 'eager'; }")
        last.wait_for_function("document.fonts.status === 'loaded' && [...document.images].every(img => img.complete)", timeout=10000)
        last.wait_for_load_state("networkidle", timeout=10000)
    except timeout_error as exc:
        errors.append(f"⚠️ 読み込み未完了: {str(exc).splitlines()[0]}")
    broken = last.evaluate("""() => [...document.images].filter(img => (img.currentSrc || img.getAttribute('src') || img.srcset)
      && (!img.complete || img.naturalWidth === 0)).map(img => img.currentSrc || img.src || img.srcset)""")
    errors += [f"⚠️ 資産 画像を読み込めない {asset_url(src)}" for src in broken]
    errors += [f"⚠️ 資産 resource load {asset_url(src)}" for src in last.evaluate("window.__pswbLoadErrors")]
    return last, overlay_frame(last), errors


def page_overlay(model: str, actual: str | Path, *, site_root: Path | str | None = None,
                 widths: Sequence[int] = (360, 1280), pictures: Path | str | None = None) -> list[str]:
    """🧪 Lay the 型 ``model`` (the page PSWB places for the definition, e.g. ``guide_model``) over the 実物 ``actual`` (the page as built)
    in Chromium (``launch_chromium``) at each width, each page in its own browser context (nothing kept between them), and say where they do not lie on each other: 🌐 the
    language, 🧱 the order of the parts (the header, the icon, the heading, the description, the badges, each tab, the open tab's sections,
    what stands below, the foot), 🏷 each part's words as shown (a tab, a section's heading, the door's current page), 📐 each part's box beyond 8 px (above the open tab and
    the fixed parts whole, the rest by their left and right edges) and 🏷 a ``<title>`` that does not hold the heading (``name_overlay``),
    and 💥 where the 実物 lays two parts on each other (``overlay_collisions``: the children of one parent in the flow). [] when they
    coincide. A ``Path`` actual is served with its assets by BrowserTestKit's ``btk.serve_static`` from ``site_root`` (default:
    its parent). The model replaces only that URL's document in its own context: relative URLs, existing <base> and location.pathname
    keep their published meaning. HTML strings still work as standalone pages. HTTP errors, failed requests, JavaScript exceptions,
    broken images and incomplete loading are findings even when both pages fail alike. ``pictures``: a folder for
    ``overlay-<width>.png``, the 実物 with the 型's boxes on it (🟩 dashed lies on it, 🟥 off) and the 実物's own extra parts (🟥).
    Playwright and BrowserTestKit are optional browser-test dependencies, imported only here."""
    if site_root is not None and not isinstance(actual, Path):
        raise ValueError("site_root requires actual to be a Path")
    source = actual.resolve() if isinstance(actual, Path) else None
    root = Path(site_root).resolve() if site_root is not None else source.parent if source is not None else None
    if source is not None:
        if not source.is_relative_to(root):
            raise ValueError("actual must be inside site_root")
        if not source.is_file():
            raise ValueError("actual must be an existing HTML file")
    from btk import serve_static
    from btklib.element_overlay import overlay_collisions
    from btklib.gif_recorder import launch_chromium
    from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError
    found = []
    with tempfile.TemporaryDirectory(prefix="pswb-overlay-") as tmp:
        if source is None:
            root, source = Path(tmp), Path(tmp) / "index.html"
            source.write_text(actual, encoding="utf-8")
        with serve_static(root) as origin, sync_playwright() as pw:
            url = origin + "/" + quote(source.relative_to(root).as_posix(), safe="/")
            browser = launch_chromium(pw)
            try:
                for width in widths:
                    frames = []
                    for name in ("型", "実物"):
                        context = browser.new_context(viewport={"width": width, "height": 800})
                        try:
                            last, frame, errors = _overlay_inspect_page(
                                context, url, model, is_model=(name == "型"),
                                origin=origin, timeout_error=PlaywrightTimeoutError,
                            )
                            frames.append(frame)
                            found += [f"{width}px {name} {line}" for line in dict.fromkeys(errors)]
                            if name == "型":
                                continue
                            said, marks = _overlay_compare(*frames)
                            bumped, crashes = overlay_collisions(frames[1]["groups"])
                            found += [f"{width}px {line}" for line in said + bumped]
                            marks += crashes
                            if pictures is not None:
                                Path(pictures).mkdir(parents=True, exist_ok=True)
                                last.evaluate("""marks => { for (const [[x, y, w, h, fixed], bad] of marks) { const d = document.createElement("div");
                                  Object.assign(d.style, {position: fixed ? "fixed" : "absolute", left: x + "px", top: y + "px", width: w + "px", height: h + "px",
                                    boxSizing: "border-box", border: bad ? "3px solid #d32f2f" : "2px dashed #2e7d32", pointerEvents: "none", zIndex: 2147483647});
                                  document.documentElement.append(d); } }""", marks)
                                last.screenshot(path=str(Path(pictures) / f"overlay-{width}.png"))
                        finally:
                            context.close()
            finally:
                browser.close()
    return found


def overlay_frame(page: Any) -> dict:
    """📐 What ``page_overlay`` reads from a page open in Playwright (``page``, as it stands: a page that needs its Python answered or a
    case chosen first is read after that): ``lang``, ``title``, the top of the open tab (``panel``), the ``slots`` it lays the 型 by
    (``[{key, name, box}]``, box ``[x, y, w, h, fixed]`` in page pixels) and the ``groups`` of boxes that sit beside each other
    (``[[name, box], …]``: one parent's children in the flow) that ``overlay_collisions`` looks at."""
    return page.evaluate(_OVERLAY_READ)


_OVERLAY_READ = r"""() => {
      const shown = e => e && getComputedStyle(e).display !== "none" && e.getClientRects().length > 0;
      const said = e => e ? (e.innerText || e.textContent || "").replace(/\s+/g, " ").trim().slice(0, 80) : "";
      const box = e => { const r = e.getBoundingClientRect(), fixed = ["fixed", "sticky"].includes(getComputedStyle(e).position);
        return [r.left, r.top + (fixed ? 0 : scrollY), r.width, r.height, fixed]; };
      const slots = [], add = (key, e, name = "") => { if (shown(e)) slots.push({key, name, box: box(e)}); };
      add("header", document.querySelector("body > [data-ui-chrome]"));
      let panel = null;
      for (const e of document.querySelector("main")?.children || []) {
        const tag = e.tagName.toLowerCase();
        if (["script", "style", "template", "input"].includes(tag) || !shown(e)) continue;
        if (e.matches(".ui-tabs")) {
          for (const label of e.querySelectorAll(":scope > .ui-tab-row > span > .ui-tab")) add("tab", label, said(label));
          const open = [...e.querySelectorAll(":scope > .ui-tab-panel")].find(shown);
          if (open && panel === null) {
            panel = open.getBoundingClientRect().top + scrollY;
            for (const h of open.querySelectorAll(":scope > section.ui-panel > h2")) add("section", h.parentElement, said(h));
          }
          continue;
        }
        const key = tag === "img" ? "icon" : tag === "h1" ? "heading" : e.matches(".ui-badges") ? "badges" : e.matches(".ui-links") ? "links"
          : e.matches(".ui-muted") && e.previousElementSibling?.tagName === "H1" ? "description" : tag + (e.classList[0] ? "." + e.classList[0] : "");
        add(key, e, ["heading", "description", "badges"].includes(key) ? said(e) : said(e.querySelector("h2")));
      }
      const foot = document.querySelector(".ui-door-foot");
      add("foot", foot, said(foot?.querySelector("select option:checked")));
      // 💥 every box that sits beside others: the children of one parent in the flow (block, flex and grid items; not inline text, not
      // what a page places over the rest itself: position absolute, fixed or sticky — a bar that floats over the page is #321's hit test —
      // nor the inside of a drawing: SVG places every mark by its own coordinates, and the <svg> itself is the box in the flow)
      const name = e => e.tagName.toLowerCase() + (e.id ? "#" + e.id : "") + (e.classList[0] ? "." + e.classList[0] : "")
        + (said(e) ? " 「" + said(e).slice(0, 24) + "」" : "");
      const flow = e => { const c = getComputedStyle(e); return shown(e) && !e.ownerSVGElement && !["absolute", "fixed", "sticky"].includes(c.position)
        && !["inline", "contents", "none"].includes(c.display) && !["SCRIPT", "STYLE", "TEMPLATE"].includes(e.tagName); };
      const groups = [];
      for (const parent of [document.body, ...document.body.querySelectorAll("*")]) {
        const kids = [...parent.children].filter(flow).map(e => [name(e), box(e)]).filter(([, b]) => b[2] > 0 && b[3] > 0);
        if (kids.length > 1) groups.push(kids);
      }
      return {lang: document.documentElement.lang, title: document.title, panel, slots, groups};
    }"""


def _overlay_compare(model: dict, actual: dict) -> tuple[list[str], list]:
    """``page_overlay``'s reading of two frames: its lines, and the boxes to draw on the 実物 — each of the 型's parts with whether it is
    off (one below the open tab at the 実物's height: only its edges are the 型's) and each of the 実物's own parts the 型 has not (off)."""
    said, marks = [], []
    if model["lang"] != actual["lang"]:
        said.append(f"🌐 言語 型 {model['lang']} · 実物 {actual['lang']}")
    keys = [[slot["key"] for slot in frame["slots"]] for frame in (model, actual)]
    if keys[0] != keys[1]:
        said.append(f"🧱 並び 型 {' › '.join(keys[0])} · 実物 {' › '.join(keys[1])}")
    seen, pairs = {}, {}
    for j, slot in enumerate(actual["slots"]):
        seen[slot["key"]] = seen.get(slot["key"], -1) + 1
        pairs[(slot["key"], seen[slot["key"]])] = j
    seen, used = {}, set()
    for slot in model["slots"]:
        seen[slot["key"]] = seen.get(slot["key"], -1) + 1
        j = pairs.get((slot["key"], seen[slot["key"]]))
        if j is None:
            marks.append([slot["box"], True])
            continue
        used.add(j)
        other, bad = actual["slots"][j], False
        if slot["name"] != other["name"]:
            bad = True
            said.append(f"🏷 {slot['key']} 型「{slot['name']}」· 実物「{other['name']}」")
        (x, y, w, h, fixed), (ox, oy, ow, oh, _) = slot["box"], other["box"]
        whole = fixed or model["panel"] is None or y + h <= model["panel"]
        if any(abs(a - b) > 8 for a, b in [(x, ox), (x + w, ox + ow)] + ([(y, oy), (y + h, oy + oh)] if whole else [])):
            bad = True
            said.append(f"📐 {slot['key']}{' ' + slot['name'] if slot['name'] else ''} 型 {[round(v) for v in (x, y, w, h)]} · 実物 {[round(v) for v in (ox, oy, ow, oh)]}")
        marks.append([slot["box"] if whole else [x, oy, w, oh, fixed], bad])
    heading = next((slot["name"] for slot in actual["slots"] if slot["key"] == "heading"), None)
    if heading:
        said += [line for line in name_overlay(heading, f"<title>{escape(actual['title'])}</title>") if line.startswith("🏷 <title>")]
    return said, marks + [[slot["box"], True] for j, slot in enumerate(actual["slots"]) if j not in used]


def _brand_icons(brand: str, site: Path, cacherecycle: Any, root: Path, log: Any) -> None:
    """♻️ guide_site's ``brand``: CaChereCyCle's ``sync`` of the icon and favicon into ``site``, the workflow's own command."""
    import tomllib

    def declared_cli(provider: Path) -> Path | None:
        manifest = provider / "pyproject.toml"
        if not manifest.is_file():
            return None
        with manifest.open("rb") as config:
            entry = tomllib.load(config).get("project", {}).get("scripts", {}).get("cacherecycle")
        if entry is None:
            return None
        module, sep, function = entry.partition(":")
        if not sep or not module.isidentifier() or function != "main":
            raise ValueError("Invalid CaChereCyCle console entry")
        path = provider / (module + ".py")
        if not path.is_file():
            raise FileNotFoundError(path)
        return path

    with tempfile.TemporaryDirectory(prefix="pswb-cacherecycle-") as clone:
        if cacherecycle:
            explicit = Path(cacherecycle)
            cli = explicit if explicit.is_file() else None
        else:
            near = (root, root / ".cacherecycle", root.resolve().parent / "CaChereCyCle")
            cli = next((path for provider in near if (path := declared_cli(provider)) is not None), None)
            if cli is None:
                fetched = subprocess.run(["git", "clone", "-q", "--depth", "1", "https://github.com/myon-bioinformatics/CaChereCyCle", clone],
                                         capture_output=True)
                cli = declared_cli(Path(clone)) if fetched.returncode == 0 else None
        if cli is None:
            if log:
                print(f"♻️ {brand}: no declared CaChereCyCle console entry: no brand icons", file=log)
            return
        site.mkdir(parents=True, exist_ok=True)
        subprocess.run([sys.executable, "-S", str(cli), "sync", f"icon.png={brand}.icon", f"favicon.png={brand}.favicon",
                        *(f"icon-{n}.png={brand}.icon@{n}:opaque" for n in (180, 192, 512)), "--cache", str(site)],
                       check=True, stdout=subprocess.DEVNULL)
        (site / ".cacherecycle.json").unlink(missing_ok=True)


def add_features(spec: Any, module: str | os.PathLike[str], *, timeout: float = 30) -> dict:
    """🧩 ``spec`` (pswb-page/1) whose 🧩 機能一覧 tab starts with every feature of the Python file ``module``.

    ⌨️ CLI: each argparse command with its help and options, read by running the file only up to its first
    ``parse_args`` (nothing after it runs; no CLI → no section). 🐍 Python: every name in ``__all__`` (or, without it,
    each public function and class) with the first line of its docstring, read without importing. One tab holds it all:
    the sections (titled "全 N …") go at the top of the hand-written 🧩 機能一覧 tab (any tab whose label has 機能), above
    its highlights, after the sections of files added before, and replace this file's own on a second call — unless the
    tab already names every command and name, which needs no full list. Without such a tab they become a 🧩 機能一覧 tab;
    a page without tabs gets them at its end, titled 🧩 機能一覧. Returns a new spec; ``spec`` is not changed."""
    path = Path(module)
    resolved = path.resolve()
    try:
        display = resolved.relative_to(Path.cwd().resolve()).as_posix()
        source_key = display
    except ValueError:
        display = path.name
        source_key = "sha256:" + hashlib.sha256(os.fsencode(resolved)).hexdigest()
    sections, names = _feature_module(path, timeout=timeout, display=display)
    return _put_features(spec, sections, names=names, source_key=source_key)


def _feature_cli(path: Path, argv: list[str], *, timeout: float, required: bool) -> dict | None:
    try:
        done = subprocess.run(
            [sys.executable, "-c", _FEATURES_SHIM, str(path.resolve()), *argv],
            capture_output=True, text=True, encoding="utf-8", timeout=timeout,
            stdin=subprocess.DEVNULL, cwd=None if required else path.resolve().parent, check=False,
        )
        if done.returncode:
            raise ValueError(done.stderr.strip().splitlines()[-1] if done.stderr.strip() else f"exit {done.returncode}")
        cli = json.loads(done.stdout.strip().splitlines()[-1]) if done.stdout.strip() else None
        if not cli:
            raise ValueError("no argparse parser captured")
        return cli
    except (subprocess.TimeoutExpired, OSError, ValueError, IndexError) as exc:
        if required:
            invocation = " ".join([str(path), *argv])
            raise ValueError(f"feature CLI extraction failed for {invocation}: {exc}") from exc
        return None


def _feature_cli_section(cli: dict, prog: str, *, qualify: bool) -> dict:
    if cli["commands"]:
        def cell(text: str, opts: list, aliases: list[str]) -> str:
            flags = " ".join(full if qualify else short for full, _, short in opts)
            alias_text = "別名: " + ", ".join(aliases) if qualify and aliases else ""
            return " ".join(part for part in (text, alias_text, f"⚙️ {flags}" if flags else "") if part)

        rows = [[name, cell(text, opts, aliases)] for name, text, opts, aliases in cli["commands"]]
        if cli["options"]:
            rows.insert(0, [_PAGE_WORDS["feat-shared"][0], cell("", cli["options"], [])])
        return {"type": "section", "title": _PAGE_WORDS["feat-commands"][0].format(prog, len(cli["commands"])),
                "blocks": [{"type": "table", "headers": [_PAGE_WORDS["feat-command"][0], _PAGE_WORDS["feat-about-options"][0]], "rows": rows}]}
    if cli["options"]:
        return {"type": "section", "title": _PAGE_WORDS["feat-options"][0].format(prog, len(cli["options"])),
                "blocks": [{"type": "table", "headers": [_PAGE_WORDS["feat-option"][0], _PAGE_WORDS["feat-about"][0]],
                            "rows": [[full, text] for full, text, _ in cli["options"]]}]}
    return {"type": "section", "title": _PAGE_WORDS["feat-none"][0].format(prog), "blocks": []}


def _feature_module(path: Path, *, timeout: float, cli_argv: list[list[str]] | None = None,
                    entry: Path | None = None, namespaces: bool = False,
                    display: str, qualify: bool = False) -> tuple[list[dict], list[str]]:
    label, rows = _features_api(path.read_text(encoding="utf-8"), namespaces=namespaces)
    sections, names = [], []
    for argv in ([[]] if cli_argv is None else cli_argv):
        cli = _feature_cli(entry or path, argv, timeout=timeout, required=cli_argv is not None)
        if cli is None:
            continue
        prog = " ".join([entry.as_posix() if entry else display, *argv])
        if cli["commands"] or cli["options"] or qualify:
            sections.append(_feature_cli_section(cli, prog, qualify=qualify))
        names.extend([name for name, _, _, _ in cli["commands"]] or
                     [short.split()[0] for _, _, short in cli["options"]])
    if rows:
        module = f"Python · {display}" if qualify else display
        sections.append({"type": "section", "title": _PAGE_WORDS[label][0].format(module, len(rows)),
                         "blocks": [{"type": "table", "headers": [_PAGE_WORDS["feat-name"][0], _PAGE_WORDS["feat-about"][0]], "rows": rows}]})
        names.extend(row[0].split(" ", 1)[1].removesuffix("()") for row in rows)
    return sections, names


def _put_features(spec: Any, sections: list[dict], *, names: list[str] | None = None,
                  source_key: str | None = None) -> dict:
    spec = json.loads(json.dumps(spec))
    if not isinstance(spec, dict) or not isinstance(spec.get("blocks"), list):
        raise ValueError("add_features: spec is a pswb-page/1 object with blocks")
    if not sections:
        return spec
    if source_key is not None:
        for section in sections:
            section["_feature_source"] = source_key

    def keep(block: Any) -> bool:
        return not isinstance(block, dict) or (source_key is not None and block.get("_feature_source") != source_key)

    def put(blocks: list) -> list:
        """This file's sections where its old ones were, else after the full lists already at the top."""
        old = next((i for i, b in enumerate(blocks) if not keep(b)), None)
        blocks = [b for b in blocks if keep(b)]
        at = old if old is not None else next((i for i, b in enumerate(blocks) if not (isinstance(b, dict) and "_feature_source" in b)), len(blocks))
        return blocks[:at] + sections + blocks[at:]

    tabs = next((b for b in spec["blocks"] if isinstance(b, dict) and b.get("type") == "tabs"), None)
    if tabs is None:
        for section in sections:
            section["title"] = f"🧩 機能一覧 · {section['title']}"
        spec["blocks"] = [b for b in spec["blocks"] if keep(b)] + sections
        return spec
    every = tabs.setdefault("tabs", [])
    labels = [str(t.get("label", "")) if isinstance(t, dict) else "" for t in every]
    hand = next((i for i, label in enumerate(labels) if "機能" in label), None)
    if hand is None:
        every.append({"label": _PAGE_WORDS["guide-features"][0], "blocks": sections})
        return spec
    tab = every[hand]
    if names is not None and not any("_feature_source" in b for b in tab.get("blocks", []) if isinstance(b, dict)):
        if all(name in json.dumps(tab, ensure_ascii=False) for name in names):   # ✅ the hand-written list names everything
            return spec
    tab["blocks"] = put(tab.get("blocks", []))
    return spec


def _feature_config_path(value: Any) -> Path:
    if not isinstance(value, str) or not value:
        raise ValueError("features config requires a repository-relative Python path")
    path = Path(value)
    if path.is_absolute() or path.suffix != ".py" or not path.resolve().is_relative_to(Path.cwd()):
        raise ValueError(f"invalid features config path: {value}")
    return path


def _feature_config_sections(config: Any, *, timeout: float = 30) -> list[dict]:
    if not isinstance(config, list) or not config:
        raise ValueError("features config must be a non-empty list of sources")
    sections = []
    for item in config:
        if not isinstance(item, dict) or set(item) - {"source", "cli", "entry", "namespaces"}:
            raise ValueError("invalid features config source")
        path = _feature_config_path(item.get("source"))
        cli = item.get("cli", [])
        namespaces = item.get("namespaces", False)
        if (not isinstance(cli, list) or any(not isinstance(argv, list) or
                any(not isinstance(arg, str) for arg in argv) for argv in cli)
                or not isinstance(namespaces, bool) or ("entry" in item and not cli)):
            raise ValueError(f"invalid features config options for {path}")
        entry = _feature_config_path(item["entry"]) if "entry" in item else None
        found, _ = _feature_module(path, timeout=timeout, cli_argv=cli, entry=entry,
                                   namespaces=namespaces, display=path.as_posix(), qualify=True)
        if not found:
            raise ValueError(f"no public API or CLI extracted from {path}")
        sections.extend(found)
    return sections


PARTS_THEMES = (*THEMES, *CANDIDATE_THEMES, AUTO_THEME)


def parts_document(*, spec: Any = None, layouts: Any = None, themes: Sequence[str] = PARTS_THEMES) -> str:
    """The visual-regression baseline: one page showing every block of a ``pswb-page/1`` spec (default: the ``page``
    example, which uses every block kind) under every theme, each in its own sandboxed ``srcdoc`` frame with the
    layout presets (default: ``page-layouts``) switchable inside. BrowserTestKit screenshots it per commit and a
    consumer compares its own page against the frame that uses its theme. No network, no scripts."""
    spec = EXAMPLES["page"] if spec is None else spec
    layouts = EXAMPLES["page-layouts"] if layouts is None else layouts
    frames = []
    for theme in themes:
        if theme not in PARTS_THEMES and theme not in REGISTERED_THEMES:
            raise ValueError(f"unknown theme: {theme!r}")
        inner = page_document({**spec, "theme": theme}, layouts=layouts)
        frames.append(f'<section class="ui-parts-frame" id="theme-{theme}"><h2>{escape(theme)}</h2>'
                      f'<iframe title="{escape(theme, quote=True)}" sandbox="allow-same-origin" loading="lazy" '
                      f'srcdoc="{escape(inner, quote=True)}"></iframe></section>')
    nav = " · ".join(f'<a href="#theme-{escape(theme, quote=True)}">{escape(theme)}</a>' for theme in themes)
    body = ('<main class="ui-page ui-parts"><h1 class="ui-title">Parts × themes × layouts</h1>'
            f'<p class="ui-muted">Every block of <code>pswb-page/1</code> under every theme; the layout radios inside each frame '
            f'switch its presets. Screenshot this page to see a change before it reaches a consumer.</p><p>{nav}</p>'
            + "".join(frames) + "</main>")
    css = (bundled_css() + ".ui-parts{--ui-max:1280px}.ui-parts-frame{margin:var(--ui-space) 0}.ui-parts-frame h2{margin:0 0 .25rem}"
           ".ui-parts-frame iframe{width:100%;height:720px;border:1px solid var(--ui-border);background:#fff}")
    return render_document(trusted_html=body, title="PySaiyanWeBoo parts", css=css)


STATE_COMPONENTS = ("card", "field", "list")
STATE_NAMES = ("empty", "error", "long-title", "narrow")
STATE_NARROW_WIDTH = 320
_STATE_LONG_TITLE = ("Quarterly_report_of_the_regional_sequencing_consortium_without_any_break "
                     "とても長い日本語のタイトルでも途中で折り返して最後まで読める見本です")
_STATE_TITLES = {"card": "Inbox", "field": "Display name", "list": "Reading list"}
_STATE_NOTES = {
    "card": {"empty": "Nothing here yet.", "error": "Could not load the inbox: the server did not answer.",
             "long-title": "Three messages are waiting.", "narrow": "Three messages are waiting."},
    "field": {"empty": "Nothing entered yet.", "error": "Enter a name before saving.",
              "long-title": "Shown on your profile.", "narrow": "Shown on your profile."},
    "list": {"empty": "No links saved yet.", "error": "Could not load the links: the server did not answer.",
             "long-title": "", "narrow": ""},
}
_STATE_LIST_LINKS = ("Read later", "Archive")
_STATE_ACTIONS = {"empty": "Add the first item", "error": "Try again"}      # the other states: Save on a field, Open elsewhere
_STATE_SUMMARIES = {
    "empty": "Nothing to show yet: the sample says so and offers the first action.",
    "error": "Something failed: the sample says what and offers a retry.",
    "long-title": "A very long title, Japanese included, wraps instead of overflowing.",
    "narrow": "A 320px frame: nothing is wider than the frame.",
}


def state_samples() -> list[dict[str, Any]]:
    """The component state samples as data: one entry per component and state, in the order they are drawn.

    Each entry names the sample's element (``id`` and the same ``selector``, ``data-ui-component`` and ``data-ui-state``) and
    its ``width`` (``STATE_NARROW_WIDTH`` for the narrow state, else ``None``: the sample takes the width it is given). A
    checker walks this list instead of scraping the page; every sample holds real controls and text (a button, an input, links,
    a heading and a message) that a contrast or tap-target check can measure."""
    return [{"id": f"state-{component}-{state}", "selector": f"#state-{component}-{state}", "component": component,
             "state": state, "width": STATE_NARROW_WIDTH if state == "narrow" else None}
            for component in STATE_COMPONENTS for state in STATE_NAMES]


def state_sample_html(component: str, state: str, *, heading_level: int = 3) -> str:
    """One component in one state: ``component`` is one of ``STATE_COMPONENTS`` (card, field, list) and ``state`` one of
    ``STATE_NAMES`` (empty, error, long-title, narrow). The element is ``id="state-COMPONENT-STATE"`` with
    ``data-ui-component`` and ``data-ui-state`` (and ``data-ui-width="320"`` for narrow, whose frame is 320px wide at most).
    The error message is an alert, the field's input is marked invalid and points at its message, and every control is at
    least 44px high."""
    if component not in STATE_COMPONENTS or state not in STATE_NAMES:
        raise ValueError(f"unknown state sample: {component!r} {state!r}")
    key = f"state-{component}-{state}"
    title = _STATE_LONG_TITLE if state == "long-title" else _STATE_TITLES[component]
    note = _STATE_NOTES[component][state]
    action = button(_STATE_ACTIONS.get(state, "Save" if component == "field" else "Open"))
    if state == "error":
        shown = "" if component == "field" else status_html(note, tone="error")       # a field's message is its input's own
    else:
        shown = f'<p class="ui-muted">{escape(note)}</p>' if state == "empty" else (f"<p>{escape(note)}</p>" if note else "")
    if component == "card":
        body = card(title=title, trusted_html=shown + action, heading_level=heading_level)
    elif component == "field":
        field = input_field(id=f"{key}-input", label=title, value="" if state in ("empty", "error") else "Mika",
                            error=note if state == "error" else None)
        body = f'<div class="ui-state-field">{field}{shown}{action}</div>'
    else:
        links = ('<ul class="ui-state-list">' + "".join(f'<li><a href="#{key}">{escape(label)}</a></li>' for label in _STATE_LIST_LINKS)
                 + "</ul>") if state in ("long-title", "narrow") else action
        body = f"<h{heading_level}>{escape(title)}</h{heading_level}>{shown}{links}"
    width = f' data-ui-width="{STATE_NARROW_WIDTH}"' if state == "narrow" else ""
    return (f'<div class="ui-state-sample" id="{key}" role="group" aria-label="{component} · {state}" '
            f'data-ui-component="{component}" data-ui-state="{state}"{width}>'
            f'<div class="ui-state-frame{" ui-state-narrow" if state == "narrow" else ""}">'
            f'<p class="ui-state-name ui-muted">{component} · {state}</p>{body}</div></div>')


def state_samples_html(*, heading_level: int = 3) -> str:
    """Every state sample under one heading, with an index of links to them (``data-ui-state-index``; each link names its
    sample in ``data-ui-sample``) and the samples in a grid. Script-free; the sheet is ``css_source("states.css")``."""
    samples = state_samples()
    index = "".join(f'<li><a href="#{sample["id"]}" data-ui-sample="{sample["id"]}">{sample["component"]} · {sample["state"]}</a></li>'
                    for sample in samples)
    return (f'<section class="ui-states" id="states" data-ui-state-samples><h{heading_level}>Component states</h{heading_level}>'
            '<p class="ui-muted">Each component empty, in error, with a very long title (Japanese too) and in a 320px frame. Every sample has a stable '
            'id and data-ui-component / data-ui-state, so a check can find it and measure its text, contrast and tap targets.</p>'
            f'<nav aria-label="Component states"><ul class="ui-state-index" data-ui-state-index>{index}</ul></nav>'
            '<div class="ui-state-grid">'
            + "".join(state_sample_html(sample["component"], sample["state"], heading_level=heading_level + 1) for sample in samples)
            + "</div></section>")


def state_catalog() -> dict[str, Any]:
    """The state samples as a ``pswb-catalog/1`` spec: one item per component and state, naming it (``component``, ``state``),
    for ``catalog_document``."""
    return {"schema": "pswb-catalog/1", "title": "Component states",
            "description": "Each component empty, in error, with a very long title and in a 320px frame.",
            "items": [{"id": sample["id"], "title": f'{sample["component"]} · {sample["state"]}', "category": sample["component"],
                       "summary": _STATE_SUMMARIES[sample["state"]], "component": sample["component"], "state": sample["state"]}
                      for sample in state_samples()]}


_CSS["states.css"] = (
    "@layer components{.ui-states,.ui-state-grid,.ui-state-sample,.ui-state-frame{min-width:0;overflow-wrap:anywhere}"
    ".ui-state-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,20rem),1fr));gap:.75rem}"
    ".ui-state-frame{max-width:100%;padding:.5rem .75rem;border:1px dashed var(--ui-border)}.ui-state-narrow{width:320px}"
    ".ui-state-name{margin:0 0 .25rem;font-size:.875rem}.ui-state-field{display:grid;gap:.5rem}"
    ".ui-state-sample .ui-card{margin:0}"
    ".ui-state-sample .ui-button,.ui-state-sample .ui-input{min-height:44px;max-width:100%}"
    ".ui-state-sample .ui-input{width:100%}"
    ".ui-state-index{display:flex;flex-wrap:wrap;gap:.25rem .75rem;margin:0;padding:0;list-style:none}"
    ".ui-state-list{margin:.5rem 0;padding:0;list-style:none}"
    ".ui-state-index a,.ui-state-list a,.ui-catalog a{display:inline-flex;align-items:center;min-height:44px}}\n")


def _catalog_mapping(value: Any, required: set[str], optional: set[str], label: str) -> dict:
    if not isinstance(value, dict) or not required <= value.keys() or value.keys() - required - optional:
        raise ValueError(f"invalid {label} fields")
    return value


def _catalog_item_html(item: Any, seen: set[str], samples: list[str]) -> tuple[str, str]:
    _catalog_mapping(item, {"id", "title"}, {"summary", "category", "details", "links", "component", "state"}, "item")
    identity = _element_id(_spec_text(item["id"], "item id", limit=128, required=True))
    if identity in seen:
        raise ValueError("duplicate item id")
    seen.add(identity)
    heading = _spec_text(item["title"], "item title", limit=200, required=True)
    summary = _spec_text(item.get("summary", ""), "summary")
    category = _spec_text(item.get("category", ""), "category", limit=100)
    extra = _spec_text(item.get("details", ""), "details", limit=16000)
    links = item.get("links", [])
    if not isinstance(links, list) or len(links) > 32:
        raise ValueError("links must be a list of at most 32 entries")
    if ("component" in item) != ("state" in item):
        raise ValueError("component and state go together")
    sample = ""
    if "component" in item:
        sample = state_sample_html(item["component"], item["state"])
        if sample in samples:
            raise ValueError("duplicate state sample")
        samples.append(sample)
    rendered_links = []
    for link in links:
        _catalog_mapping(link, {"label", "href"}, set(), "link")
        label = _spec_text(link["label"], "link label", limit=200, required=True)
        target = _spec_href(link["href"])
        rendered_links.append(f'<li><a href="{escape(target, quote=True)}">{escape(label)}</a></li>')
    content = ((badge(category) if category else "") + f'<p>{escape(summary)}</p>' + sample
               + (details(heading, extra) if extra else "")
               + ("<ul>" + "".join(rendered_links) + "</ul>" if rendered_links else ""))
    # Prefix consumer IDs so names like 'top' cannot collide with our index.
    article = (f'<section id="catalog-item-{identity}" tabindex="-1">'
               + card(title=heading, trusted_html=content) + '</section>')
    nav_item = f'<li><a href="#catalog-item-{identity}">{escape(heading)}</a></li>'
    return nav_item, article


def catalog_document(spec: Any, *, theme: str = "modern") -> str:
    """Build a self-contained, script-free catalog from consumer-owned data.

    ``pswb-catalog/1`` accepts title, optional description and items. Each
    item has id/title and optional summary/category/details/links. Links have
    label/href. Text is never HTML; links are relative paths or HTTPS URLs.
    An item may instead name a state sample, ``component`` and ``state`` together (``state_catalog()`` lists
    them all): its card then holds that component in that state (``state_sample_html``).
    File writing, data collection and publication remain consumer-owned.
    """
    _catalog_mapping(spec, {"schema", "title", "items"}, {"description"}, "catalog")
    if spec["schema"] != "pswb-catalog/1":
        raise ValueError("expected pswb-catalog/1")
    title = _spec_text(spec["title"], "title", limit=200, required=True)
    description = _spec_text(spec.get("description", ""), "description")
    items = spec["items"]
    if not isinstance(items, list) or len(items) > 512:
        raise ValueError("items must be a list of at most 512 entries")
    seen: set[str] = set()
    samples: list[str] = []
    navigation, articles = [], []
    for item in items:
        nav_item, article = _catalog_item_html(item, seen, samples)
        navigation.append(nav_item)
        articles.append(article)
    body = (f'<main class="ui-page ui-catalog"><header><h1>{escape(title)}</h1>'
            f'<p>{escape(description)}</p></header>'
            f'<nav aria-label="{escape(title, quote=True)}"><ul>{"".join(navigation)}</ul></nav>'
            + "".join(articles) + '</main>')
    # Only the three shared core sheets and selected theme, not every feature's
    # CSS or JavaScript. No images, remote fonts, fetches or storage are needed.
    names = (*_CSS_CORE, f"themes/{theme}.css") if theme in THEMES else _CSS_CORE
    css = "@layer base,components,theme;" + "".join(css_source(name) for name in names)
    css += ".ui-catalog{overflow-wrap:anywhere}.ui-catalog section{scroll-margin-top:1rem}"
    css += css_source("states.css") if samples else ""
    return render_document(title=title, theme=theme, css=css, trusted_html=body)

def table(headers: Sequence[str], rows: Sequence[Sequence[Any]], *, caption: str | None = None, id: str | None = None,
          trusted_html: bool = False, row_classes: Sequence[str | None] | None = None, row_headers: bool = False,
          missing: str | None = None, row_statuses: Sequence[str | None] | None = None,
          row_ids: Sequence[str] | None = None, row_facets: Sequence[dict[str, Sequence[str]]] | None = None,
          trusted_headers: bool = False) -> str:
    """A ``.ui-table``: header cells and rows, every cell escaped unless ``trusted_html`` (then cells are HTML the
    caller already built, e.g. an ``<img>``; ``trusted_headers`` says the same of the header cells). ``row_classes`` gives one class (or None) per row, such as ``ui-pass`` /
    ``ui-fail``; the status classes ``ui-changed`` / ``ui-pass`` / ``ui-fail`` are styled by components.css on any element (a cell, a row, a ``.ui-tag`` badge).

    For report pages (a browser matrix, a parity report): ``row_headers`` makes each row's first cell its ``<th scope="row">``; ``missing`` is
    the text of a ``None`` cell (marked ``data-missing``, muted; without it a ``None`` cell stays empty); and a cell may be
    ``{text, href, image: {src, alt, width, height}, status, num}`` (``href`` and ``src`` relative or http(s), ``status`` a token written as
    ``data-status``, ``num`` right-aligns it). ``row_statuses`` gives each row a state token (``data-status`` on its ``<tr>``) for
    ``status_filter()``, ``row_ids`` sets ``data-ui-row`` on each body row so a script can address one record, and ``row_facets`` gives
    each row ``{key: values}`` written as ``data-facet-KEY`` (``facet_value``) for ``facet_filter()`` / ``facet_toggle()``.
    ``table_html(spec)`` is the same table from a JSON spec."""
    if row_classes is not None and len(row_classes) != len(rows):
        raise ValueError("row_classes must have one entry per row")
    if row_ids is not None and len(row_ids) != len(rows):
        raise ValueError("row_ids must have one entry per row")
    if row_facets is not None and len(row_facets) != len(rows):
        raise ValueError("row_facets must have one entry per row")
    marks = [(f' data-ui-row="{escape(row_ids[i], quote=True)}"' if row_ids is not None else "") + mark
             + ("".join(f' data-facet-{_facet_key(k)}="{facet_value(v)}"' for k, v in row_facets[i].items()) if row_facets is not None else "")
             for i, mark in enumerate(_row_statuses(row_statuses, len(rows)))]

    def cell(value: Any, header: bool = False) -> str:
        tag = "th" if header else "td"
        scope = ' scope="row"' if header else ""
        if trusted_html:
            return f"<{tag}{scope}>{value}</{tag}>"
        if value is None and missing is not None and not header:
            return f"<td data-missing>{escape(missing)}</td>"
        if not isinstance(value, dict):
            return f"<{tag}{scope}>{escape('' if value is None else str(value))}</{tag}>"
        part = _table_cell(value)
        attrs = (f' data-status="{part["status"]}"' if "status" in part else "") + (" data-num" if part["num"] else "")
        image = ""
        if "image" in part:
            size = "".join(f' {k}="{part["image"][k]}"' for k in ("width", "height") if k in part["image"])
            image = f'<img src="{escape(part["image"]["src"], quote=True)}" alt="{escape(part["image"]["alt"], quote=True)}"{size} loading="lazy">'
        inner = image + escape(part["text"])
        if "href" in part:
            inner = f'<a href="{escape(part["href"], quote=True)}">{inner}</a>'
        return f"<{tag}{scope}{attrs}>{inner}</{tag}>"

    head = "".join(f"<th scope=\"col\">{h if trusted_headers else escape(str(h))}</th>" for h in headers)
    body = []
    for index, row in enumerate(rows):
        if len(row) != len(headers):
            raise ValueError(f"row {index} has {len(row)} cells, expected {len(headers)}")
        cls = row_classes[index] if row_classes else None
        body.append(f"<tr{marks[index]}" + (f' class="{escape(cls, quote=True)}">' if cls else ">")
                    + "".join(cell(v, row_headers and i == 0) for i, v in enumerate(row)) + "</tr>")
    attrs = f' id="{_element_id(id)}"' if id else ""
    return (f'<table class="ui-table"{attrs}>' + (f"<caption>{escape(caption)}</caption>" if caption else "")
            + f"<thead><tr>{head}</tr></thead><tbody>{''.join(body)}</tbody></table>")


def button(label: str, *, id: str | None = None, type: str = "button", disabled: bool = False) -> str:
    """An escaped native button; custom actions remain consumer-owned."""
    if type not in ("button", "submit", "reset"):
        raise ValueError("unknown button type")
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    return f'<button class="ui-button" type="{type}"{identity}{" disabled" if disabled else ""}>{escape(label)}</button>'


def select(options: tuple[tuple[str, str], ...], *, id: str, label: str,
           selected: str | None = None, disabled: bool = False) -> str:
    """Labeled native dropdown. Values must be unique; labels stay plain text."""
    identity = _element_id(id)
    values = [value for value, _ in options]
    if len(set(values)) != len(values) or (selected is not None and selected not in values):
        raise ValueError("options require unique values and an existing selection")
    items = ''.join(f'<option value="{escape(value, quote=True)}"{" selected" if value == selected else ""}>{escape(text)}</option>'
                    for value, text in options)
    return (f'<label for="{identity}">{escape(label)}</label> '
            f'<select class="ui-input" id="{identity}" name="{identity}"{" disabled" if disabled else ""}>{items}</select>')


def file_capacity_html(*, id: str, label: str = "ファイルを選択") -> str:
    """Select one local file and display its name, byte size and Base64 lengths.

    Only File.name and File.size are used; no file read, upload or encoding occurs.
    The PNG data URI estimate explicitly includes the existing 22-character prefix.
    Use component_parts("file-capacity", ...) or the file-capacity page block to bind it.
    """
    key = _element_id(id)
    text = escape(_spec_text(label, "file label", limit=200, required=True))
    return (f'<div class="ui-file-capacity" id="{key}" data-ui-file-capacity>'
            f'<label for="{key}-file">{text}</label>'
            f'<input class="ui-input" type="file" id="{key}-file" aria-describedby="{key}-result">'
            f'<output class="ui-output" id="{key}-result" for="{key}-file" '
            'data-ui-file-capacity-output aria-live="polite">ファイル未選択</output></div>')


_CSS["file-capacity.css"] = (
    ".ui-file-capacity{display:grid;gap:.5rem;min-width:0}"
    ".ui-file-capacity label{overflow-wrap:anywhere}"
    ".ui-file-capacity input{box-sizing:border-box;min-width:0;max-width:100%;width:100%;font:inherit}"
    ".ui-file-capacity output{display:block;min-width:0;margin:0;white-space:pre-wrap;overflow-wrap:anywhere}\n")


_JS["file-capacity.js"] = r"""/* File metadata only. The host supplies the canonical pixel-grid.js base64Length. */
export function bindFileCapacity(root,length){
 if(typeof length!=="function")throw new TypeError("base64Length provider required");
 const selector="[data-ui-file-capacity]";
 const boxes=[...(root.matches?.(selector)?[root]:[]),...root.querySelectorAll(selector)];
 for(const box of boxes){
  const input=box.querySelector('input[type="file"]'),out=box.querySelector("[data-ui-file-capacity-output]");
  if(!input||!out)throw new Error("file capacity needs its input and output");
  if(!once("file-capacity",input))continue;
  const update=()=>{
   const file=input.files?.[0];
   out.textContent=file?`${file.name}\n元データ: ${file.size} bytes\nBase64: ${length(file.size)} 文字\nPNG data URIなら: ${length(file.size,true)} 文字`:"ファイル未選択";
  };
  input.addEventListener("change",update);
  update();
 }
}
"""


def input_enterkeyhint(hint: str | None = None) -> str:
    """Native soft-keyboard hint; does not change focus or intercept keyboard events."""
    if hint is None:
        return ""
    if hint not in ("next", "done"):
        raise ValueError("input keyboard hint must be next or done")
    return f' enterkeyhint="{hint}"'


def input_field(*, id: str, label: str, value: str = "", type: str = "text",
                required: bool = False, error: str | None = None,
                enterkeyhint: str | None = None) -> str:
    """Labeled native text/search/email/URL/number/date/password input.

    ``error`` (optional) is the message shown next to the field (#269 投稿 2-12): the input gets ``aria-invalid="true"`` and
    ``aria-describedby`` pointing at that message. There is no shake. input.js ``setInputError(input, message)`` (or a
    ``ui-input-error`` event, ``detail: {message}``) sets or clears it on a live page.
    """
    if type not in ("text", "search", "email", "url", "number", "date", "password"):
        raise ValueError("unknown input type")
    if error is not None and (not isinstance(error, str) or not error.strip()):
        raise ValueError("an input error is some text")
    identity = _element_id(id)
    field = (f'<label for="{identity}">{escape(label)}</label> '
             f'<input class="ui-input" id="{identity}" name="{identity}" type="{type}" '
             f'value="{escape(value, quote=True)}"{" required" if required else ""}{input_enterkeyhint(enterkeyhint)}')
    if error is None:
        return field + ">"
    key = f"{identity}-error"
    return (f'<div class="ui-field">{field} aria-invalid="true" aria-describedby="{key}">'
            f'<p class="ui-field-error" id="{key}">{escape(error)}</p></div>')


_CSS["input.css"] = (
    # ⚠️ input_field error (#269 投稿 2-12): a message next to the field, no shake.
    "@layer components{.ui-field{display:grid;gap:4px;margin:.5rem 0;max-width:100%}"
    ".ui-field-error{margin:0;color:var(--ui-danger);overflow-wrap:anywhere}"
    '.ui-input[aria-invalid="true"]{border-color:var(--ui-danger)}'
    "@media(forced-colors:active){.ui-input[aria-invalid=true]{border-color:Mark}.ui-field-error{color:Mark}}}\n")

_JS["input.js"] = r"""/* ⚠️ input_field (#269 投稿 2-12): setInputError(input, message) and the ui-input-error event (detail: {message}) for pages that do not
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
"""


def textarea(*, id: str, label: str, value: str = "", rows: int = 8) -> str:
    """Labeled, escaped multiline input."""
    if isinstance(rows, bool) or not isinstance(rows, int) or rows < 1:
        raise ValueError("rows must be a positive integer")
    identity = _element_id(id)
    return (f'<label for="{identity}">{escape(label)}</label> '
            f'<textarea class="ui-input" id="{identity}" name="{identity}" rows="{rows}">{escape(value)}</textarea>')


def bubble_html(text: str = "", *, trusted_html: str | None = None, speaker: str | None = None, side: str = "end",
                id: str | None = None) -> str:
    """💬 A speech bubble that stands beside the body text (#269 投稿3-15). It is a frame with one slot (``data-ui-slot``): escaped
    ``text``, or any ``trusted_html`` — a card, an image, a text frame, a list — and ``speaker`` names who says it (escaped). On a PC
    (wider than 600px) bubble.css floats it to the ``side`` of the text that follows ("end" or "start" of the line, so right and left in a
    left-to-right page and the other way round in a right-to-left one; about 40% wide) with its tail toward
    the text; on a phone it takes the full width between paragraphs with its tail up toward the text above. Wide content (images, tables)
    is scaled or wrapped inside the slot. No script and no motion; anything focusable in the slot stays in the Tab order. Other code
    (for example a face that speaks) writes into ``[data-ui-slot]`` of the bubble by ``id`` without knowing it is a bubble."""
    if trusted_html is not None and text:
        raise ValueError("pass either text or trusted_html, not both")
    if side not in ("end", "start"):
        raise ValueError('a bubble side is "end" or "start"')
    if speaker is not None and (not isinstance(speaker, str) or not speaker.strip()):
        raise ValueError("a bubble speaker is nonempty text (or None)")
    who = "" if speaker is None else f'<p class="ui-bubble-who">{escape(speaker)}</p>'
    body = escape(text) if trusted_html is None else trusted_html
    ident = "" if id is None else f' id="{_element_id(id)}"'
    label = "" if speaker is None else f' aria-label="{escape(speaker, quote=True)}"'
    return f'<div class="ui-bubble" role="note" data-ui-side="{side}"{ident}{label}>{who}<div class="ui-bubble-slot" data-ui-slot>{body}</div></div>'


_CSS["bubble.css"] = (
    "@layer components{.ui-bubble{--ui-bubble-edge:var(--ui-border);position:relative;background:var(--ui-panel);color:var(--ui-fg);"
    "border:1px solid var(--ui-border);border-radius:var(--ui-radius);padding:.75rem 1rem;margin:1.25rem 0 1rem;overflow-wrap:anywhere}"
    ".ui-bubble::before{content:\"\";position:absolute;width:.9rem;height:.9rem;background:inherit;border:1px solid transparent;"
    "border-block-start-color:var(--ui-bubble-edge);border-inline-start-color:var(--ui-bubble-edge);transform:rotate(45deg);"
    "top:-.5rem;inset-inline-start:1.5rem}.ui-bubble:dir(rtl)::before{transform:rotate(-45deg)}"
    ".ui-bubble-who{margin:0 0 .25rem;font-weight:600;color:var(--ui-muted)}"
    ".ui-bubble-slot>:first-child{margin-top:0}.ui-bubble-slot>:last-child{margin-bottom:0}"
    ".ui-bubble-slot img,.ui-bubble-slot video,.ui-bubble-slot svg,.ui-bubble-slot canvas{max-width:100%;height:auto}"
    ".ui-bubble-slot table{display:block;max-width:100%;overflow-x:auto}"
    "@media not all and (max-width:600px){.ui-bubble{float:inline-end;clear:inline-end;width:min(40%,24rem);margin-block:.25rem 1rem;margin-inline:1.5rem 0}"
    ".ui-bubble::before{top:1rem;inset-inline-start:-.5rem;border-block-start-color:transparent;border-block-end-color:var(--ui-bubble-edge)}"
    ".ui-bubble[data-ui-side=start]{float:inline-start;clear:inline-start;margin-inline:0 1.5rem}"
    ".ui-bubble[data-ui-side=start]::before{inset-inline-start:auto;inset-inline-end:-.5rem;border-color:transparent;"
    "border-block-start-color:var(--ui-bubble-edge);border-inline-end-color:var(--ui-bubble-edge)}}"
    "@media(forced-colors:active){.ui-bubble{--ui-bubble-edge:CanvasText}.ui-bubble::before{forced-color-adjust:none;background:Canvas}}}\n")


def checkbox(label: str, *, id: str, checked: bool = False) -> str:
    """Native checkbox with an associated text label."""
    identity = _element_id(id)
    return (f'<label for="{identity}"><input type="checkbox" id="{identity}" name="{identity}"'
            f'{" checked" if checked else ""}> {escape(label)}</label>')


def switch_html(label: str, *, id: str, checked: bool = False, disabled: bool = False, on: str = "オン", off: str = "オフ") -> str:
    """🔘 An on/off switch (#269 02): a native checkbox with ``role="switch"``, so a click, a tap and Space toggle it and a form sends it
    with no script, and the browser reports its state as ``aria-checked`` (ARIA in HTML leaves that to the checkbox: no attribute is written).
    The whole label is the touch target; ``on`` / ``off`` are the words shown beside the track, so the state is not colour alone.
    switch.js (it binds itself) adds Enter, which a checkbox ignores; switch.css draws the track. Text is escaped."""
    identity = _element_id(id)
    if not all(isinstance(text, str) and text.strip() for text in (label, on, off)):
        raise ValueError("a switch needs a label and on/off words")
    if type(checked) is not bool or type(disabled) is not bool:
        raise ValueError("a switch's checked and disabled are booleans")
    return (f'<label class="ui-switch" for="{identity}"><input class="ui-switch-input" type="checkbox" role="switch" id="{identity}" name="{identity}"'
            f'{" checked" if checked else ""}{" disabled" if disabled else ""}><span>{escape(label)}</span>'
            f'<span class="ui-switch-state" aria-hidden="true" data-on="{escape(on, quote=True)}" data-off="{escape(off, quote=True)}"></span></label>')


_CSS["switch.css"] = (
    # 🔘 switch_html: the checkbox itself is the track (appearance:none) and its ::before the knob; nothing moves over time, so there is no motion
    # to reduce. The label row is at least 44px high for a finger; the on/off word comes from data-on / data-off.
    "@layer components{.ui-switch{display:inline-flex;align-items:center;gap:8px;min-height:44px;cursor:pointer;touch-action:manipulation}"
    ".ui-switch-input{appearance:none;-webkit-appearance:none;flex:0 0 auto;position:relative;box-sizing:border-box;width:44px;height:24px;margin:0;"
    "border:2px solid var(--ui-muted);border-radius:12px;background:var(--ui-panel);cursor:pointer}"
    '.ui-switch-input::before{content:"";position:absolute;top:2px;left:2px;width:16px;height:16px;border-radius:50%;background:var(--ui-muted)}'
    ".ui-switch-input:checked{border-color:var(--ui-accent);background:var(--ui-accent)}.ui-switch-input:checked::before{left:22px;background:var(--ui-bg)}"
    ""
    ".ui-switch:has(.ui-switch-input:disabled){opacity:.5;cursor:default}.ui-switch-input:disabled{cursor:default}"
    ".ui-switch-state{min-width:2em;color:var(--ui-muted);font-size:.875em}.ui-switch-state::before{content:attr(data-off)}"
    ".ui-switch-input:checked~.ui-switch-state::before{content:attr(data-on)}"
    "@media(forced-colors:active){.ui-switch-input{border-color:CanvasText}.ui-switch-input::before{background:CanvasText}"
    ".ui-switch-input:checked{background:Highlight}}}\n")

_JS["switch.js"] = r"""/* 🔘 switch_html (#269 02): the switch is a native checkbox with role="switch", so a click, a tap and Space already toggle it without this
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
"""


def conclusion_html(text: str = "", *, trusted_html: str | None = None, title: str = "Conclusion", tone: str = "accent") -> str:
    """📌 A conclusion box that closes a post (#269 投稿3-16): a bold ``title`` line and the body — escaped ``text`` or ``trusted_html``
    (a list, a card, a link). conclusion.css draws a thick bar on the starting edge and a light wash of the theme's accent (``tone="warn"``:
    ``--ui-danger``) behind readable text in every theme; it takes the full width on a phone and a PC. ``role="note"`` named by the title.
    CSS only, nothing moves."""
    if trusted_html is not None and text:
        raise ValueError("pass either text or trusted_html, not both")
    if not text and not trusted_html:
        raise ValueError("a conclusion needs text or trusted_html")
    if not isinstance(title, str) or not title.strip():
        raise ValueError("a conclusion title is nonempty text")
    if tone not in ("accent", "warn"):
        raise ValueError('a conclusion tone is "accent" or "warn"')
    body = f"<p>{escape(text)}</p>" if trusted_html is None else trusted_html
    warn = ' data-ui-tone="warn"' if tone == "warn" else ""
    return (f'<div class="ui-conclusion" role="note" aria-label="{escape(title, quote=True)}"{warn}>'
            f'<p class="ui-conclusion-title"><strong>{escape(title)}</strong></p>{body}</div>')


_CSS["conclusion.css"] = (
    "@layer components{.ui-conclusion{--ui-conclusion:var(--ui-accent);background:color-mix(in srgb,var(--ui-conclusion) 10%,var(--ui-bg));"
    "border:1px solid var(--ui-conclusion);border-inline-start-width:.4rem;border-radius:var(--ui-radius);padding:.75rem 1rem;margin:1.5rem 0;overflow-wrap:anywhere}"
    ".ui-conclusion[data-ui-tone=warn]{--ui-conclusion:var(--ui-danger)}"
    ".ui-conclusion-title{margin:0 0 .35rem;font-size:1.05em}.ui-conclusion>:last-child{margin-bottom:0}}\n")


def details(summary: str, text: str = "", *, open: bool = False, trusted_html: str | None = None) -> str:
    """Native disclosure, without JS. Pass renderer output via trusted_html explicitly."""
    body = f'<pre class="ui-output">{escape(text)}</pre>' if trusted_html is None else trusted_html
    return f'<details class="ui-panel"{" open" if open else ""}><summary>{escape(summary)}</summary>{body}</details>'


def stat_tiles(items: tuple[tuple[str, object], ...] | tuple[tuple[str, object, str], ...]) -> str:
    """Escaped grid of (label, value[, hint]) tiles using .ui-card; values are shown as text."""
    tiles = []
    for item in items:
        if len(item) not in (2, 3):
            raise ValueError("a stat tile is (label, value) or (label, value, hint)")
        label, value, *rest = item
        hint = f'<span class="ui-stat-hint">{escape(rest[0])}</span>' if rest else ""
        tiles.append(f'<article class="ui-card ui-stat"><b class="ui-stat-value">{escape(str(value))}</b>'
                     f'<span class="ui-stat-label">{escape(label)}</span>{hint}</article>')
    return f'<div class="ui-grid ui-stats">{"".join(tiles)}</div>'


def skeleton_html(*, lines: int = 3, media: bool = False, label: str = "読み込み中…", id: str | None = None) -> str:
    """🦴 A loading placeholder that keeps the outline of what is coming (#269 06): ``lines`` bars of text height (the last one shorter) and,
    with ``media``, a 16:9 block above them, so the page does not jump when the content lands. The box is ``aria-busy`` and says ``label``
    (visually hidden) to a screen reader; the bars are ``aria-hidden``. Nothing shimmers, so there is no motion to reduce. The page replaces
    the box with its content (or empties it and drops ``aria-busy``). CSS only (skeleton.css): no module."""
    if type(lines) is not int or not 1 <= lines <= 20:
        raise ValueError("a skeleton has 1 to 20 lines")
    if type(media) is not bool:
        raise ValueError("a skeleton's media is a boolean")
    if not isinstance(label, str) or not label.strip():
        raise ValueError("a skeleton needs a label")
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    block = '<span class="ui-skeleton-media" aria-hidden="true"></span>' if media else ""
    return (f'<div class="ui-skeleton" aria-busy="true"{identity}><span class="ui-visually-hidden">{escape(label)}</span>{block}'
            + '<span class="ui-skeleton-line" aria-hidden="true"></span>' * lines + '</div>')


_CSS["skeleton.css"] = (
    # 🦴 skeleton_html: a bar is one text line (1em high, .6em apart: the 1.6 line height of base.css), the last one 60% wide; a faint --ui-muted, no shimmer.
    "@layer components{.ui-skeleton{position:relative;display:flex;flex-direction:column;gap:.6em;min-width:0;max-width:100%;padding:.3em 0}"
    ""
    ".ui-skeleton-line{display:block;height:1em;border-radius:4px;background:var(--ui-muted);opacity:.35}.ui-skeleton-line+.ui-skeleton-line:last-child{width:60%}"
    ".ui-skeleton-media{display:block;width:100%;aspect-ratio:16/9;border-radius:var(--ui-radius);background:var(--ui-muted);opacity:.35}"
    "@media(forced-colors:active){.ui-skeleton-line,.ui-skeleton-media{border:1px solid GrayText}}}\n")


def _row_statuses(row_statuses: Sequence[str | None] | None, count: int) -> list[str]:
    """`` data-status="token"`` (or "") per row; tokens are lowercase (a-z, 0-9, -), up to 32 characters."""
    if row_statuses is None:
        return [""] * count
    if len(row_statuses) != count:
        raise ValueError("row_statuses must have one entry per row")
    if any(s is not None and (not isinstance(s, str) or not _TABLE_STATUS.fullmatch(s)) for s in row_statuses):
        raise ValueError("a row status is a lowercase token (a-z, 0-9, -) of up to 32 characters")
    return [f' data-status="{s}"' if s else "" for s in row_statuses]


# 🌐 The words this module writes into a page's own body (a runbook's labels and states, the 🧩 full list's titles and headers, the
# tabs and headings every guide shares), in the chrome's eleven languages (ja en fr es pt ar zh ru id de sw). The chrome's 🌐 finds them
# in the page by their words (a {0} {1} format by its shape) and writes them in the visitor's language; the page's own words stay.
_PAGE_WORDS = {key: tuple(words) for key, words in json.loads(asset_text("page-words.json")).items()}   # 📦 #710: pswlib/assets/page-words.json

def filter_input(table_id: str, *, id: str = "filter", label: str = _PAGE_WORDS["filter-box"][0],
                 count_id: str | None = None, empty: str | None = None, clear: str | None = None) -> str:
    """Search box that records.js binds to ``#table_id``; ``count_id`` names an element that shows the row count.
    ``empty`` is the words shown only when nothing matches; ``clear`` labels a button that empties the filter."""
    target = _element_id(table_id)
    identity = _element_id(id)
    count = f' data-ui-filter-count="#{_element_id(count_id)}"' if count_id else ""
    note = f'<p class="ui-muted" data-ui-filter-empty="#{target}" hidden>{escape(empty)}</p>' if empty else ""
    button = (f' <button class="ui-button" type="button" data-ui-filter-clear="#{target}">{escape(clear)}</button>'
              if clear else "")
    return (f'<label for="{identity}">{escape(label)}</label> '
            f'<input class="ui-input" id="{identity}" name="{identity}" type="search" data-ui-filter="#{target}"{count}>'
            f'{button}{note}')


def _draft_key(key: str) -> str:
    if not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9_.:/#@-]{1,200}", key):
        raise ValueError("draft key must be a short ASCII identifier")
    return key


def draft_textarea(*, key: str, id: str, label: str, value: str = "", rows: int = 3) -> str:
    """textarea() whose value records.js keeps as a browser-local draft under ``key``."""
    return textarea(id=id, label=label, value=value, rows=rows).replace(
        "<textarea ", f'<textarea data-ui-draft="{_draft_key(key)}" ', 1)


def draft_select(options: tuple[tuple[str, str], ...], *, key: str, id: str, label: str,
                 selected: str | None = None, status: bool = False) -> str:
    """select() whose choice records.js keeps as a browser-local draft under ``key``; ``status`` makes it the state of its card or table row
    (``data-ui-status``: the item's ``data-status`` follows it, so ``status_filter()`` sees the change)."""
    return select(options, id=id, label=label, selected=selected).replace(
        "<select ", f'<select{" data-ui-status" if status else ""} data-ui-draft="{_draft_key(key)}" ', 1)


def _load_portable_save(raw: bytes) -> Any:
    def number(token: str, parse: Any) -> int | float:
        value = parse(token)
        if not -(2**53 - 1) <= value <= 2**53 - 1:
            raise ValueError("use text for numbers outside the portable JSON range")
        return value

    return json.loads(raw, parse_int=lambda token: number(token, int),
                      parse_float=lambda token: number(token, float),
                      parse_constant=lambda token: number(token, float))


def save_text(state: Any, kinds: int | str | None = None) -> str:
    """📦 Portable JSON as one base64url line to copy or keep in a file: a 16-bit check, then its compact UTF-8 JSON. With ``kinds``
    (64, "kana", 128 or 4096) a spell instead (``spell_text``): a format/compression byte and the JSON, deflated when shorter — as all (4096) a
    long JSON is a fraction of the line's characters, to paste into notes or let the browser remember. ``save_state`` (and records.js's
    ``saveState``) read it back. So a page can go on where it stopped on another device or after its storage is gone. Use strings for
    exact numbers outside JavaScript’s safe range."""
    raw = json.dumps(state, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")
    _load_portable_save(raw)
    if kinds:
        small = zlib.compress(raw, 9)
        tag = 2 if kinds == "kana" else 0
        return spell_text(bytes((tag + 1,)) + small if len(small) < len(raw) else bytes((tag,)) + raw, kinds)
    return base64.urlsafe_b64encode(binascii.crc_hqx(raw, 0xFFFF).to_bytes(2, "big") + raw).decode("ascii").rstrip("=")


def save_state(text: str, kinds: int | str | None = None) -> Any:
    """📦 The value ``save_text`` (or records.js's ``saveText``) wrote with the same ``kinds``; ValueError when the text was cut or
    changed. Spaces and line breaks in it are ignored."""
    try:
        if kinds:
            data = spell_bytes(text, kinds)
            tag = 2 if kinds == "kana" else 0
            if not data or data[0] not in (tag, tag + 1):
                raise ValueError
            return _load_portable_save((zlib.decompress(data[1:]) if data[0] == tag + 1 else data[1:]).decode("utf-8"))
        line = re.sub(r"[ \t\r\n]", "", text)
        raw = base64.b64decode(line + "=" * (-len(line) % 4), altchars=b"-_", validate=True)
        if len(raw) < 2 or binascii.crc_hqx(raw[2:], 0xFFFF) != int.from_bytes(raw[:2], "big"):
            raise ValueError
        return _load_portable_save(raw[2:].decode("utf-8"))
    except (TypeError, ValueError, zlib.error) as exc:
        raise ValueError("the save text is cut or changed") from exc


def _spell_kinds(kinds: int | str) -> str:
    """Use the records.js kana alphabets. The 4096 mode adds JIS kanji to the 128 alphabet."""
    from pswlib.cacherecycle import spell_alphabet

    if kinds == "kana":
        extra = re.search(r'const KANA_ONLY_EXTRA="([^"]{26})"', _JS["records.js"])[1]
        return spell_alphabet(128)[:102] + extra
    if kinds not in (64, 128, 4096):
        raise ValueError("kinds is 64, kana, 128 or 4096")
    return spell_alphabet(kinds)


def spell_text(data: bytes, kinds: int | str = 64) -> str:
    """📜 ``data`` as a spell (ふっかつのじゅもん) in lines of 5 7 5. ``kinds`` selects 64 (hiragana, 6 bits),
    "kana" (hiragana and katakana, 7 bits), 128 (kana and A–Z, 7 bits) or 4096 (the 128 alphabet plus JIS kanji, 12 bits).
    12 bytes are 19, 17, 17 or 10 characters. A spell of 64 is a 16-bit check and the bytes;
    the other modes use the bytes, the check and a 1 (so their end is known). The check is CRC-16/CCITT-FALSE: in a spell of
    64 or 128, one wrong character or two swapped neighbours never pass; any other change passes once in 65,536. records.js's
    ``spellText`` is the twin; ``spell_bytes`` reads it back and ``bits_pack`` makes the bytes."""
    from pswlib.cacherecycle import spell

    return spell(data, _spell_kinds(kinds))


def spell_bytes(text: str, kinds: int | str = 64) -> bytes:
    """📜 The bytes ``spell_text`` (or records.js's ``spellText``) wrote with the same ``kinds``. Spaces and line breaks are ignored,
    and in a spell of 64 katakana reads as hiragana; a spell that is not one (a character off, two swapped, one missing) is
    ValueError("じゅもんが ちがいます")."""
    from pswlib.cacherecycle import unspell

    # records.js accepts only these five spaces. The numeric 64 mode enables katakana folding.
    if not isinstance(text, str) or re.search(r"[^\S \t\r\n\u3000]", text):
        raise ValueError("じゅもんが ちがいます")
    return unspell(text, 64 if kinds == 64 else _spell_kinds(kinds))


def _layout_bits(layout: Sequence[tuple[str, int]]) -> int:
    if any(not isinstance(name, str) or type(width) is not int or not 1 <= width <= 32 for name, width in layout):
        raise ValueError("a layout is (name, width in bits (1 to 32)) pairs")
    if len({name for name, _ in layout}) != len(layout):
        raise ValueError("a layout names each field once")
    return sum(width for _, width in layout)


def bits_pack(layout: Sequence[tuple[str, int]], values: dict[str, int]) -> bytes:
    """🧮 Whole numbers packed by ``layout`` (``[("version", 4), ("level", 7), ("gold", 16)]``: name and width in bits, first field
    first), zero-padded to whole bytes: what a spell carries, because JSON is too long to type. A missing value is 0; a value that does
    not fit its width, or a name the layout lacks, is a ValueError. records.js's ``bitsPack`` is the twin."""
    total = _layout_bits(layout)
    if unknown := sorted(set(values) - {name for name, _ in layout}):
        raise ValueError(f"no field {unknown[0]}")
    bits = ""
    for name, width in layout:
        value = values.get(name, 0)
        if not isinstance(value, int) or not 0 <= value < 1 << width:
            raise ValueError(f"{name} does not fit {width} bits")
        bits += f"{int(value):0{width}b}"
    bits += "0" * (-total % 8)
    return bytes(int(bits[i:i + 8], 2) for i in range(0, len(bits), 8))


def bits_unpack(layout: Sequence[tuple[str, int]], data: bytes) -> dict[str, int]:
    """🧮 The numbers ``bits_pack`` (or records.js's ``bitsPack``) packed by the same layout; ValueError when the bytes are not that
    layout's (another length, or padding that is not zero)."""
    total, bits = _layout_bits(layout), "".join(f"{byte:08b}" for byte in bytes(data))
    if len(bits) != -(-total // 8) * 8 or "1" in bits[total:]:
        raise ValueError("the bytes are not this layout's")
    out, at = {}, 0
    for name, width in layout:
        out[name], at = int(bits[at:at + width], 2), at + width
    return out


def records_io(*, export_label: str = "↓ JSON", import_label: str = "↑ JSON", filename: str = "records.json") -> str:
    """Export/import controls for the drafts on a records board (records.js); under a chrome they are its 💾 and 📂 rows (``data-chrome-io``)."""
    if not re.fullmatch(r"[A-Za-z0-9_.-]+\.json", filename):
        raise ValueError("filename must be a plain .json name")
    return (f'<span class="ui-records-io"><button class="ui-button" type="button" data-ui-export="{escape(filename, quote=True)}" '
            f'data-chrome-io="{escape(export_label, quote=True)}">{escape(export_label)}</button><label class="ui-button">{escape(import_label)}'
            f'<input type="file" accept="application/json" data-ui-import data-chrome-io="{escape(import_label, quote=True)}" hidden></label></span>')


def records_board(trusted_html: str, *, id: str = "records", source: str | None = None) -> str:
    """Section marked data-ui-records so that loading records.js binds its filters, drafts and JSON controls. ``source`` (a commit or version) goes
    into every exported file; a file from another source is still read, but its states (``select[data-ui-status]``) go back to their first option."""
    tag = ""
    if source is not None:
        if not isinstance(source, str) or not re.fullmatch(r"[A-Za-z0-9_.:/+-]{1,80}", source):
            raise ValueError("source is a commit or version of up to 80 plain characters")
        tag = f' data-ui-records-source="{source}"'
    return f'<section class="ui-records" id="{_element_id(id)}" data-ui-records{tag}>{trusted_html}</section>'


NOTICE_TONES = ("info", "warn", "block")
STEP_STATUSES = tuple((token, _PAGE_WORDS["state-" + token][0]) for token in ("todo", "doing", "pass", "hold", "block"))   # a step's state; the first is where every step starts
STEP_LABELS = {**{key: row[0] for key, row in _PAGE_WORDS.items() if "-" not in key}, "filter": _PAGE_WORDS["status"][0]}


def notice(text: str, *, tone: str = "info", title: str | None = None, trusted_html: str | None = None) -> str:
    """A callout (``.ui-callout``; ``.ui-notice`` is notice_html's band): plain text with an optional bold title; ``tone`` is ``info``, ``warn`` or ``block`` (the edge's colour)."""
    if tone not in NOTICE_TONES:
        raise ValueError("tone is info, warn or block")
    head = f"<b>{escape(title)}</b> " if title else ""
    return f'<p class="ui-callout" data-tone="{tone}">{head}{escape(text) if trusted_html is None else trusted_html}</p>'


def page_heading(title: str, *, eyebrow: str | None = None, lead: str | None = None, chips: Sequence[str | tuple[str, str]] = (),
                 stamp: dict[str, str] | None = None, level: int = 1, id: str | None = None) -> str:
    """A page or view heading (``.ui-heading``): an ``eyebrow`` line above the title, a ``lead`` below, ``chips`` (plain labels, or
    ``(label, href)`` links: relative or http(s)) and a ``stamp`` beside it, ``{"label", "value", "note"}`` such as the date the evidence
    was checked (``note`` keeps its line breaks). Everything is escaped. The Observatory and Component Ops headings, without their CSS."""
    if level not in (1, 2, 3):
        raise ValueError("level is 1, 2 or 3")
    ident = f' id="{_element_id(id)}"' if id else ""
    parts = [f'<p class="ui-eyebrow">{escape(eyebrow)}</p>' if eyebrow else "", f"<h{level}{ident}>{escape(title)}</h{level}>",
             f'<p class="ui-heading-lead">{escape(lead)}</p>' if lead else ""]
    links = []
    for chip in chips:
        if isinstance(chip, str):
            links.append(f"<span>{escape(chip)}</span>")
        elif isinstance(chip, (tuple, list)) and len(chip) == 2 and all(isinstance(x, str) for x in chip):
            links.append(f'<a href="{escape(_door_href(chip[1]), quote=True)}">{escape(chip[0])}</a>')
        else:
            raise ValueError("a chip is a label or a (label, href) pair")
    if links:
        parts.append('<div class="ui-chips">' + "".join(links) + "</div>")
    aside = ""
    if stamp is not None:
        if not isinstance(stamp, dict) or set(stamp) - {"label", "value", "note"} or not isinstance(stamp.get("value"), str) or not stamp["value"] \
                or any(not isinstance(v, str) or len(v) > 200 for v in stamp.values()):
            raise ValueError("a stamp is {label, value, note} of text, with a value")
        aside = ('<aside class="ui-stamp">' + (f'<small>{escape(stamp["label"])}</small>' if stamp.get("label") else "")
                 + f'<b>{escape(stamp["value"])}</b>' + (f'<small>{escape(stamp["note"])}</small>' if stamp.get("note") else "") + "</aside>")
    return '<header class="ui-heading"><div>' + "".join(parts) + "</div>" + aside + "</header>"


def download_json(data: Any, *, id: str, filename: str, label: str = _PAGE_WORDS["save-json"][0]) -> str:
    """A button that saves ``data`` (anything ``json.dumps`` takes) as ``filename``: the data travels inside the page as
    ``<script type="application/json">`` (every ``<`` written as ``\\u003c``, so it can neither close the tag nor open a comment)
    and records.js downloads it.
    For data the page was built from (an audit snapshot, the decisions shown); what a reader types is ``records_io()``'s."""
    if not isinstance(filename, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}\.json", filename):
        raise ValueError("filename is a plain name ending in .json")
    text = script_json(data, indent=2)
    source = _element_id(id)
    return (f'<script type="application/json" id="{source}">{text}</script>'
            f'<button class="ui-button" type="button" data-ui-download="{filename}" data-ui-download-source="#{source}">{escape(label)}</button>')


def code_block(text: str, *, copy_label: str = STEP_LABELS["copy"], copied_label: str = STEP_LABELS["copied"],
               failed_label: str = STEP_LABELS["copy_failed"]) -> str:
    """A command or code as escaped text in a ``<pre>``, with 📋 (``copy_label`` its name) that ui.js's ``bindCopy`` copies it with; for a
    moment it says ``copied_label`` (or ``failed_label``). Without JS the text stays selectable."""
    said = escape(copy_label, quote=True)
    return (f'<div class="ui-code"><pre class="ui-output">{escape(text)}</pre><button class="ui-button" type="button" data-ui-copy aria-label="{said}" title="{said}" '
            f'data-ui-copied="{escape(copied_label, quote=True)}" data-ui-copy-failed="{escape(failed_label, quote=True)}">📋</button></div>')


def draft_input(*, key: str, id: str, label: str, value: str = "", type: str = "text") -> str:
    """input_field() whose value records.js keeps as a browser-local draft under ``key`` (a date, a version, a short note)."""
    return input_field(id=id, label=label, value=value, type=type).replace("<input ", f'<input data-ui-draft="{_draft_key(key)}" ', 1)


_FACET_KEY = _SLUG40


def _facet_key(key: str) -> str:
    if not isinstance(key, str) or not _FACET_KEY.fullmatch(key):
        raise ValueError("a facet key is 1..40 of a-z, 0-9 and -")
    return key


def facet_value(values: Sequence[str]) -> str:
    """An item's ``data-facet-KEY``: its values with "|" between them (records.js ``filterItems`` matches one of them); a value has no "|"."""
    if any(not isinstance(v, str) or "|" in v for v in values):
        raise ValueError("a facet value is text without |")
    return escape("|".join(values), quote=True)


def facet_filter(target_id: str, key: str, options: Sequence[str | tuple[str, str]], *, id: str, label: str, all_label: str = STEP_LABELS["all"]) -> str:
    """🏷️ A select records.js binds to ``#target_id``: only the items whose ``data-facet-KEY`` (``facet_value``) lists the chosen value stay shown,
    together with the text box, the status and the other facets of the same target. ``options`` are values, or (value, label) pairs."""
    _facet_key(key)
    pairs = [o if isinstance(o, tuple) else (o, o) for o in options]
    return (select((("", all_label), *pairs), id=id, label=label)
            .replace("<select ", f'<select data-ui-filter-facet="#{_element_id(target_id)}" data-ui-facet="{key}" ', 1))


def facet_toggle(target_id: str, key: str, *, id: str, label: str, off: str, on: str = "") -> str:
    """🏷️ A checkbox facet of ``#target_id``: unchecked, only the items whose ``data-facet-KEY`` lists ``off`` stay shown; checked, ``on``
    (empty: no limit). "Show the past too" is ``off="now"``."""
    _facet_key(key)
    return (f'<label class="ui-check"><input type="checkbox" id="{_element_id(id)}" data-ui-filter-facet="#{_element_id(target_id)}" data-ui-facet="{key}" '
            f'value="{escape(on, quote=True)}" data-ui-facet-off="{escape(off, quote=True)}"> {escape(label)}</label>')


def status_filter(target_id: str, statuses: Sequence[tuple[str, str]] = STEP_STATUSES, *, id: str = "status-filter",
                  label: str = STEP_LABELS["filter"], all_label: str = STEP_LABELS["all"]) -> str:
    """A select records.js binds to ``#target_id``: only the items (rows or ``[data-ui-item]`` cards) whose ``data-status`` is the chosen one stay shown."""
    return select((("", all_label), *statuses), id=id, label=label).replace("<select ", f'<select data-ui-filter-status="#{_element_id(target_id)}" ', 1)


_STEP_ID = _SLUG40


def _step_text(value: Any, name: str, limit: int = 1000, required: bool = False) -> str:
    if value is None and not required:
        return ""
    if not isinstance(value, str) or (required and not value.strip()) or len(value) > limit:
        raise ValueError(f"{name} is text of up to {limit} characters" + (" (required)" if required else ""))
    return value


def _step_ran(value: Any) -> dict[str, Any]:
    """🤖 What ``run_steps`` recorded for a step: ``exit`` (an int, or ``"timeout"``), ``output`` (its tail), ``seconds``, ``at`` (a UTC date),
    ``commit`` and ``where`` (system and Python)."""
    if not isinstance(value, dict) or set(value) - {"exit", "output", "seconds", "at", "commit", "where", "stdout_matches"}:
        raise ValueError("ran is {exit, output, seconds, at, commit, where, stdout_matches}")
    match = value.get("stdout_matches")
    if "stdout_matches" in value and type(match) is not bool:
        raise ValueError("ran.stdout_matches is true or false")
    code = value.get("exit")
    if not (type(code) is int or code == "timeout"):
        raise ValueError("ran.exit is an exit code or timeout")
    seconds = value.get("seconds", 0)
    if type(seconds) not in (int, float) or not 0 <= seconds < 86400:
        raise ValueError("ran.seconds is a duration")
    return {"exit": code, "output": _step_text(value.get("output", ""), "ran output", 8000), "seconds": round(float(seconds), 1),
            **{k: _step_text(value.get(k, ""), f"ran {k}", 80) for k in ("at", "commit", "where")},
            **({"stdout_matches": match} if match is not None else {})}


def steps_validate(spec: Any) -> dict[str, Any]:
    """Checked copy of a runbook: ``key`` (the drafts' prefix, such as ``olnm/uvfile``), ``steps`` (1..32 of ``id``, ``title``, ``command`` and
    optional ``expect``, ``needs`` and ``trouble: {seen, check, fix}``), optional ``statuses`` (``[[token, label], ...]`` over
    todo/doing/pass/hold/block, the first is the start), ``source`` (the version the records belong to), ``record`` (default true: a state, a date,
    the actual output and a note per step), ``toolbar`` (default true: search, state filter, JSON save/load) and ``labels`` (STEP_LABELS keys).
    ``expect_stdout_contains`` optionally checks for a literal fragment in stdout.
    🤖 A step with ``run: true`` is one ``run_steps`` executes (in CI); it then carries ``ran`` (see ``_step_ran``)."""
    if not isinstance(spec, dict) or set(spec) - {"key", "steps", "statuses", "source", "record", "toolbar", "labels"}:
        raise ValueError("a runbook is {key, steps, statuses, source, record, toolbar, labels}")
    key = _draft_key(spec.get("key", ""))
    statuses = [tuple(pair) for pair in spec.get("statuses", STEP_STATUSES)]
    tokens = [t for t, _ in statuses] if all(len(pair) == 2 for pair in statuses) else []
    if not 2 <= len(statuses) <= len(STEP_STATUSES) or len(set(tokens)) != len(statuses) or set(tokens) - {t for t, _ in STEP_STATUSES} \
            or any(not isinstance(label, str) or not label or len(label) > 40 for _, label in statuses):
        raise ValueError("statuses are 2..5 [token, label] pairs over todo, doing, pass, hold and block")
    flags = {name: spec.get(name, True) for name in ("record", "toolbar")}
    if any(type(v) is not bool for v in flags.values()):
        raise ValueError("record and toolbar are true or false")
    labels = spec.get("labels", {})
    if not isinstance(labels, dict) or set(labels) - set(STEP_LABELS) or any(not isinstance(v, str) or len(v) > 120 for v in labels.values()):
        raise ValueError("labels override STEP_LABELS keys with text")
    steps_in = spec.get("steps")
    if not isinstance(steps_in, list) or not 1 <= len(steps_in) <= 32:
        raise ValueError("a runbook has 1..32 steps")
    steps, seen = [], set()
    for step in steps_in:
        if not isinstance(step, dict) or set(step) - {"id", "title", "command", "expect", "needs", "trouble", "run", "ran", "expect_stdout_contains"}:
            raise ValueError("a step is {id, title, command, expect, needs, trouble, run, ran, expect_stdout_contains}")
        if type(step.get("run", False)) is not bool:
            raise ValueError("run is true or false")
        expected = step.get("expect_stdout_contains")
        if "expect_stdout_contains" in step:
            expected = _step_text(expected, "expect_stdout_contains", required=True)
        sid = step.get("id")
        if not isinstance(sid, str) or not _STEP_ID.fullmatch(sid) or sid in seen:
            raise ValueError("a step id is a distinct lowercase token")
        if sid in ("search", "state", "list"):   # the toolbar's ids are steps-<key>-search / -state / -list
            raise ValueError(f"step id {sid!r} is the toolbar's; name the step otherwise")
        seen.add(sid)
        trouble = step.get("trouble", {})
        if not isinstance(trouble, dict) or set(trouble) - {"seen", "check", "fix"}:
            raise ValueError("trouble is {seen, check, fix}")
        steps.append({"id": sid, "title": _step_text(step.get("title"), "title", 120, True), "command": _step_text(step.get("command"), "command", 4000, True),
                      "expect": _step_text(step.get("expect"), "expect"), "needs": _step_text(step.get("needs"), "needs"),
                      "trouble": {k: _step_text(trouble.get(k), k) for k in ("seen", "check", "fix") if trouble.get(k)},
                      "run": step.get("run", False), "ran": _step_ran(step["ran"]) if step.get("ran") is not None else None,
                      **({"expect_stdout_contains": expected} if expected is not None else {})})
    source = spec.get("source")
    if source is not None and (not isinstance(source, str) or not re.fullmatch(r"[A-Za-z0-9_.:/+-]{1,80}", source)):
        raise ValueError("source is a commit or version of up to 80 plain characters")
    return {"key": key, "steps": steps, "statuses": statuses, "source": source, **flags, "labels": {**STEP_LABELS, **labels}}


def _step_outcome(step: dict[str, Any]) -> str:
    ran = step["ran"]
    if ran is None:
        return "missing" if step["run"] else "manual"
    if ran["exit"] != 0 or ran.get("stdout_matches") is False:
        return "fail"
    if "expect_stdout_contains" in step and "stdout_matches" not in ran:
        return "missing"
    return "pass"


def _run_stamp(ran: dict[str, Any]) -> str:
    return " · ".join(value for value in (ran["at"], ran["commit"], ran["where"]) if value)


def _ran_html(step: dict[str, Any], text: dict[str, str], *, report: bool = False, shared_stamp: bool = False) -> str:
    """A recorded result is independent of the visitor's local verification status."""
    ran = step["ran"]
    if ran is None:
        return f'<p class="ui-badges"><span class="ui-tag">{escape(text["run"])}</span></p>' if step["run"] else ""
    outcome = _step_outcome(step)
    icon = {"pass": "✅", "fail": "❌", "missing": "—"}[outcome]
    code = "⏱ timeout" if ran["exit"] == "timeout" else f'exit {ran["exit"]}'
    match = ran.get("stdout_matches")
    status = {True: "result-match", False: "result-mismatch"}.get(match)
    if outcome == "missing":
        status = "result-missing"
    check = f' · <span>{_PAGE_WORDS[status][0]}</span>' if status else ""
    stamp = "" if shared_stamp else _run_stamp(ran)
    title = step["title"] if report else text["ran"]
    output = (f'<pre class="ui-output">{escape(ran["output"])}</pre>' if ran["output"]
              else f'<p class="ui-muted">{_PAGE_WORDS["result-empty"][0]}</p>')
    return (f'<details class="ui-ran" open data-ran="{outcome}"><summary><b>{escape(title)}</b> '
            f'<span class="ui-tag ui-{outcome}">{icon} {code}{check}</span> · {ran["seconds"]:g} s'
            f'{" · " + escape(stamp) if stamp else ""}</summary>{output}</details>')


def _runbook_results(books: list[tuple[str, dict[str, Any]]]) -> str:
    """Keep all methods visible together, including failures outside the selected local method."""
    counts = dict.fromkeys(("pass", "fail", "missing", "manual"), 0)
    stamps = {_run_stamp(step["ran"]) for _, book in books for step in book["steps"] if step["ran"]}
    common = next(iter(stamps)) if len(stamps) == 1 else ""
    groups = [f'<p class="ui-muted">{escape(common)}</p>'] if common else []
    for label, book in books:
        rows = []
        for step in book["steps"]:
            outcome = _step_outcome(step)
            counts[outcome] += 1
            if step["ran"] is not None:
                rows.append(_ran_html(step, book["labels"], report=True, shared_stamp=bool(common)))
            elif outcome == "missing":
                rows.append(f'<p data-ran="missing">{escape(step["title"])} · {badge(_PAGE_WORDS["result-missing"][0])}</p>')
        if rows:
            groups.append(f'<h3>{escape(label)}</h3>' + "".join(rows))
    summary = " ".join(f'<span class="ui-tag{" ui-" + state if count else ""}"><span>{_PAGE_WORDS["result-" + state][0]}</span> <b>{count}</b></span>'
                      for state, count in counts.items() if count or state in ("pass", "fail"))
    return f'<section class="ui-results"><p class="ui-badges">{summary}</p>{"".join(groups)}</section>'


def steps_html(spec: Any) -> str:
    """A runbook as a records board: one card per step with its command (copy button), what to expect, what it needs and what to check when it
    fails (``<details>``), and a record kept in this browser (state, date, actual output, note: drafts under ``key:id:field``). The toolbar
    searches the cards, filters them by state and saves or loads the records as JSON; with ``source`` a file from another version comes back
    with its states reset. Everything is escaped; ui.js (``bindCopy``) and records.js bind it, and without JS it is a readable list."""
    return _steps_board(steps_validate(spec), guide=False)


def _steps_board(book: dict[str, Any], *, guide: bool) -> str:
    text, key = book["labels"], book["key"]
    eid = "steps-" + re.sub(r"[^A-Za-z0-9_-]", "-", key)
    first_token, first_label = book["statuses"][0]

    def facts(pairs: Sequence[tuple[str, str]]) -> str:
        rows = "".join(f"<dt>{escape(text[name])}</dt><dd>{escape(value)}</dd>" for name, value in pairs if value)
        return f'<dl class="ui-facts">{rows}</dl>' if rows else ""

    cards = []
    for n, step in enumerate(book["steps"], 1):
        sid, base = step["id"], f"{eid}-{step['id']}"
        trouble = facts([(k, step["trouble"].get(k, "")) for k in ("seen", "check", "fix")])
        record = ""
        if book["record"]:
            heading = "" if guide else f'<h4>{escape(text["record"])}</h4>'
            record = (f'<div class="ui-step-record">{heading}'
                      + draft_select(tuple(book["statuses"]), key=f"{key}:{sid}:status", id=f"{base}-status", label=text["status"], status=True)
                      + draft_input(key=f"{key}:{sid}:date", id=f"{base}-date", label=text["date"], type="date")
                      + draft_textarea(key=f"{key}:{sid}:actual", id=f"{base}-actual", label=text["actual"], rows=2)
                      + draft_textarea(key=f"{key}:{sid}:note", id=f"{base}-note", label=text["note"], rows=2) + "</div>")
        marker = "🤖 " if guide and step["ran"] and step["run"] else ""
        tag = f'<span class="ui-tag" data-ui-status-tag>{escape(first_label)}</span>'
        if guide and record:
            record = details(text["record"], trusted_html=record)
        cards.append(f'<article class="ui-card ui-step" id="{base}" data-ui-item data-status="{first_token}">'
                     f'<header class="ui-step-head"><h3>{n}. {marker}{escape(step["title"])}</h3>{"" if guide else tag}</header>'
                     + code_block(step["command"], copy_label=text["copy"], copied_label=text["copied"], failed_label=text["copy_failed"])
                     + facts([("expect", step["expect"]), ("needs", step["needs"])]) + ("" if guide and step["ran"] else _ran_html(step, text))
                     + (details(text["trouble"], trusted_html=trouble) if trouble else "") + record + "</article>")
    toolbar = ""
    if book["toolbar"] and (not guide or book["record"]):
        filters = "" if guide else filter_input(f"{eid}-list", id=f"{eid}-search", label=text["search"])
        if book["record"] and not guide:
            filters += status_filter(f"{eid}-list", tuple(book["statuses"]), id=f"{eid}-state", label=text["filter"], all_label=text["all"])
        toolbar = ('<div class="ui-records-bar">' + filters
                   + (records_io(export_label=text["export"], import_label=text["import"], filename=re.sub(r"[^A-Za-z0-9_.-]", "-", key) + ".json") if book["record"] else "")
                   + '</div>' + (f'<p class="ui-muted" role="status" data-ui-records-message data-ui-msg-loaded="{escape(text["loaded"], quote=True)}" '
                                 f'data-ui-msg-stale="{escape(text["stale"], quote=True)}" data-ui-msg-bad="{escape(text["bad"], quote=True)}"></p>' if book["record"] else ""))
    body = f'<div class="ui-steps" id="{eid}-list">' + "".join(cards) + "</div>"
    return records_board(body + toolbar if guide else toolbar + body, id=eid, source=book["source"])


def _runbook_env_html(env: Any, name: str, pulldown: Any) -> str:
    if not isinstance(env, dict) or set(env) - {"label", "options"} or not isinstance(env.get("options"), list) or not 2 <= len(env["options"]) <= 8:
        raise ValueError("runbook env is {label, options} with 2..8 options")
    notes = []
    for j, opt in enumerate(env["options"]):
        if not isinstance(opt, dict) or set(opt) - {"label", "note"}:
            raise ValueError("an env option is {label, note}")
        notes.append((str(j), _spec_text(opt.get("label"), "env label", limit=100, required=True),
                      _spec_text(opt["note"], "env note", limit=1000) if "note" in opt else ""))
    return (pulldown("env", [(v, label) for v, label, _ in notes],
                     _spec_text(env.get("label", STEP_LABELS["env"]), "env label", limit=60, required=True))
            + "".join(f'<p class="ui-muted" data-ui-choice-panel="{name}-env" data-ui-choice-value="{v}">{escape(note)}</p>' for v, _, note in notes if note))


def runbook_html(block: Any) -> str:
    """🔬 A verification guide: ``books`` is 1..8 ``{label, intro?, runbook}`` (``runbook`` a ``steps_validate`` spec, each with its own ``key``).
    Recorded results from all books appear first. For local reproduction with multiple books, a pulldown
    (``choice``, default 実行方法; kept as a draft) shows one book at a time — without JS they all show, one after another.
    ``env`` (``{label?, options: [{label, note?}]}``, 2..8; label default 環境) adds a second pulldown whose option shows its note, ``notice``
    a note next to them, and ``layout: "side"`` puts the pulldowns in a sticky side column on a wide screen (olnm's guide; one column on a
    phone). Colours come from the theme. In a ``pswb-page/1`` spec it is the ``runbook`` block (``page_document`` then carries ui.js's copy
    buttons and records.js)."""
    books = block.get("books") if isinstance(block, dict) else None
    if not isinstance(books, list) or not 1 <= len(books) <= 8:
        raise ValueError("runbook has 1..8 books")
    choice = _spec_text(block.get("choice", STEP_LABELS["choice"]), "runbook choice", limit=60, required=True)
    key = block.get("id", hashlib.sha1(json.dumps(block, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:8])
    if not isinstance(key, str) or not _SLUG40.fullmatch(key):
        raise ValueError("runbook id is 1..40 of a-z, 0-9 and -")
    name, options, panels, keys = f"runbook-{key}", [], [], set()
    checked = []
    for i, book in enumerate(books):
        if not isinstance(book, dict) or set(book) - {"label", "intro", "runbook"} or not isinstance(book.get("runbook"), dict):
            raise ValueError("a book is {label, intro, runbook}")
        label = _spec_text(book.get("label"), "book label", limit=100, required=True)
        if book["runbook"].get("key") in keys:
            raise ValueError("every book's runbook has its own key")
        keys.add(book["runbook"].get("key"))
        intro = f'<p class="ui-muted">{escape(_spec_text(book["intro"], "book intro", limit=1000))}</p>' if "intro" in book else ""
        options.append((str(i), label))
        validated = steps_validate(book["runbook"])
        checked.append((label, validated))
        panels.append(f'<section class="ui-choice-panel" data-ui-choice-panel="{name}" data-ui-choice-value="{i}"><h3>{escape(label)}</h3>{intro}'
                      f'{_steps_board(validated, guide=True)}</section>')
    layout = block.get("layout", "stack")
    if layout not in ("stack", "side"):
        raise ValueError("runbook layout is stack or side")

    def pulldown(field: str, opts: list[tuple[str, str]], label: str) -> str:
        return draft_select(tuple(opts), key=f"{name}:{field}", id=f"{name}-{field}", label=label).replace(
            "<select ", f'<select data-ui-choice="{name}{"" if field == "choice" else "-" + field}" ', 1)

    controls = [pulldown("choice", options, choice)] if len(books) > 1 else []
    if "env" in block:
        controls.append(_runbook_env_html(block["env"], name, pulldown))
    if "notice" in block:
        controls.append(notice(_spec_text(block["notice"], "runbook notice", limit=2000, required=True)))
    main = "".join(panels)
    if layout == "side":
        local = (f'<div class="ui-runbook" data-ui-choices data-layout="side"><aside class="ui-runbook-side"><div class="ui-card">{"".join(controls)}</div></aside>'
                 f'<div class="ui-runbook-main">{main}</div></div>')
    else:
        bar = f'<div class="ui-records-bar">{"".join(controls)}</div>' if controls else ""
        local = f'<div class="ui-runbook" data-ui-choices>{bar}{main}</div>'
    if not any(step["ran"] for _, book in checked for step in book["steps"]):
        return local
    return (_runbook_results(checked) + f'<details class="ui-reproduce"><summary>{_PAGE_WORDS["guide-reproduce"][0]}</summary>{local}</details>')


def _run_step(command: str, *, cwd: Any, timeout: float, shell: str, expected_stdout: str | None) -> dict[str, Any]:
    start = time.monotonic()
    result: dict[str, Any] = {}
    # Keep the combined transcript for legacy steps. Assertions need a separate stdout stream.
    stderr = subprocess.STDOUT if expected_stdout is None else subprocess.PIPE
    try:
        done = subprocess.run([shell, "-e", "-o", "pipefail", "-c", command], cwd=cwd, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=stderr, timeout=timeout,
                              env={**os.environ, "PYTHONUTF8": "1", "NO_COLOR": "1"})
        code, data, errors = done.returncode, done.stdout, done.stderr
        if code == 0 and expected_stdout is not None:
            result["stdout_matches"] = expected_stdout in data.decode("utf-8", "replace")
    except subprocess.TimeoutExpired as exc:
        code, data, errors = "timeout", exc.stdout, exc.stderr
    except OSError as exc:
        code, data, errors = 127, None, str(exc).encode("utf-8", "replace")
    text = "\n".join(stream.decode("utf-8", "replace").rstrip() for stream in (data, errors) if stream)
    return {**result, "exit": code, "output": text if len(text) <= 4000 else "…" + text[-3999:],
            "seconds": round(time.monotonic() - start, 1)}


def run_steps(spec: Any, *, cwd: Any = ".", timeout: float = 120, log: Any = None) -> Any:
    """🤖 Run the steps marked ``run: true`` in a page's runbooks — in ``cwd``, one ``bash -e -o pipefail -c`` each, in order, stdin empty — and return a copy of the spec
    whose steps carry ``ran``: the exit code (or ``timeout``), the last 4000 characters of stdout and stderr together, the seconds, the UTC date,
    the short commit and the machine. A step that fails is recorded, not raised. ``--page spec.json --run-steps`` does this before rendering;
    the Pages workflow runs it in CI, so the guide shows what really came out. ``log`` (a text stream; the CLI passes stderr) gets one
    ✅/❌ line per step."""
    out = json.loads(json.dumps(spec))
    shell = shutil.which("bash") or "bash"
    try:
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=cwd, capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        commit = ""
    stamp = {"at": datetime.now(timezone.utc).strftime("%Y-%m-%d"), "commit": commit[:40], "where": f"{platform_name()} · Python {sys.version.split()[0]}"}

    def walk(blocks: Any) -> None:
        for block in blocks if isinstance(blocks, list) else []:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "runbook":
                for book in block.get("books", []) if isinstance(block.get("books"), list) else []:
                    for step in (book.get("runbook") or {}).get("steps", []) if isinstance(book, dict) else []:
                        if isinstance(step, dict) and step.get("run") is True and isinstance(step.get("command"), str):
                            expected = step.get("expect_stdout_contains")
                            if "expect_stdout_contains" in step:
                                _step_text(expected, "expect_stdout_contains", required=True)
                            step["ran"] = ran = {**_run_step(step["command"], cwd=cwd, timeout=timeout, shell=shell,
                                                           expected_stdout=expected), **stamp}
                            if log:   # 📜 one line per step, so a CI log says what the guide will show
                                code = ran["exit"]
                                mismatch = ran.get("stdout_matches") is False
                                status = "✅" if code == 0 and not mismatch else "❌"
                                detail = " · stdout mismatch" if mismatch else ""
                                log.write(f'🤖 {status} {book.get("label", "")} · {step.get("id")} · exit {code}{detail} · {ran["seconds"]:g} s\n')
            walk(block.get("blocks"))
            for tab in block.get("tabs", []) if isinstance(block.get("tabs"), list) else []:
                walk(tab.get("blocks") if isinstance(tab, dict) else None)

    walk(out.get("blocks") if isinstance(out, dict) else None)
    return out


def platform_name() -> str:
    """The system the steps ran on, for ``run_steps``: an os-release ``PRETTY_NAME`` (Linux) or ``sys.platform``."""
    try:
        for line in Path("/etc/os-release").read_text(encoding="utf-8").splitlines():
            if line.startswith("PRETTY_NAME="):
                return line.split("=", 1)[1].strip().strip('"')[:40]
    except OSError:
        pass
    return sys.platform


def section_browser(sections: tuple[tuple[str, str], ...], *, id: str = "sections",
                    label: str = "Heading", full_text: str = "", full_label: str = "(full extract)") -> str:
    """Text-only section dropdown; opt in to controls.js to enable switching.

    Sections are (label, body) pairs, so duplicate titles keep distinct values.
    No Markdown parsing or provider grammar lives in this presentation helper.
    Without JavaScript the full text is still visible and the select is disabled.
    """
    identity = _element_id(id)
    items = [{"value": str(index), "label": title, "body": body}
             for index, (title, body) in enumerate(sections)]
    payload = json.dumps({"items": items, "fullText": full_text, "fullLabel": full_label}, ensure_ascii=True)
    payload = payload.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    control = select((("", full_label),), id=identity, label=label, disabled=True)
    return (f'<section class="ui-panel" data-ui-section-browser>{control}'
            f'<pre class="ui-output" data-ui-section-output aria-live="polite">{escape(full_text)}</pre>'
            f'<script type="application/json" data-ui-section-data>{payload}</script></section>')








def source_link(input_id: str, *, link_id: str = "source-open", label: str = "取得元サイトを新しいタブで開く ↗") -> str:
    """Link to a visitor-selected HTTP(S) input. No request until clicked.

    Pair with opt-in pinned navigation.js; invalid/empty inputs stay hidden.
    """
    return (f'<a id="{_element_id(link_id)}" class="ui-button" '
            f'data-ui-source-for="{_element_id(input_id)}" target="_blank" '
            f'rel="noopener noreferrer" referrerpolicy="no-referrer" hidden>'
            f'{escape(label)}</a>')


def view_tabs(views: tuple[tuple[str, str], ...], *, grouped: bool = False) -> str:
    """🗂️ Escaped tabs for views.js: pair with ``<section id="name" data-ui-view>`` panels (the first, or ``#home``, shows by default);
    the open view's tab is marked ``aria-current``."""
    names = [_element_id(name) for name, _ in views]
    if not names or len(set(names)) != len(names):
        raise ValueError("views require unique names")
    attrs = f' class="ui-view-tabs" data-ui-view-group="{escape(names[0], quote=True)}" hidden' if grouped else ""
    return f'<nav aria-label="Views"{attrs}>' + ' '.join(
        f'<a class="ui-button" href="#{escape(name)}" data-ui-nav="{escape(name)}">{escape(label)}</a>'
        for name, label in views) + '</nav>'


_ROUTE_PATH = re.compile(r"/[^\s#?\\]*\Z")


def route_table(registry) -> list[dict]:
    """Validate a route table: ``{"/route": key}`` or ``[{"route", "key"|"emoji", "label"?}]``.

    Same rules as ``navigation.js`` ``routeTable`` (and BrowserTestKit
    ``route_trail.py`` registries): routes are absolute app paths, keys are
    nonempty tokens, the identity drops U+FE0F, and a key naming two routes or a
    repeated route is an error. Returns rows with ``route``, ``key``, ``identity``, ``label``.
    """
    rows = registry if isinstance(registry, list) else [{"route": r, "key": k} for r, k in dict(registry).items()]
    seen_routes, seen_keys, out = set(), {}, []
    for row in rows:
        route, key = row.get("route"), row.get("key", row.get("emoji"))
        if not isinstance(route, str) or not _ROUTE_PATH.match(route) or "//" in route:
            raise ValueError(f"route must be an absolute app path such as /map: {route!r}")
        if not isinstance(key, str) or not key.strip() or any(c.isspace() for c in key):
            raise ValueError(f"route key must be a nonempty token: {route}")
        identity = key.replace("\ufe0f", "")
        if route in seen_routes:
            raise ValueError(f"duplicate route: {route}")
        if identity in seen_keys:
            raise ValueError(f"route key names two routes: {key}")
        seen_routes.add(route)
        seen_keys[identity] = route
        label = row.get("label")
        out.append({"route": route, "key": key, "identity": identity, "label": label if isinstance(label, str) else None})
    if not out:
        raise ValueError("route table is empty")
    return out


def route_links(registry, *, routing: str = "hash", label: str = "Pages") -> str:
    """Escaped links for a route table plus the table as inert JSON for ``navigation.js``.

    ``routing="hash"`` (``#/route``) works from ``file://`` and static hosting;
    ``"path"`` needs a server that serves each path. Each link carries
    ``data-ui-go`` with its key, so ``pswbNavigation.bindRouteTable`` (bound
    automatically by ``bindNavigation``) marks the current page and
    ``go("<key>")`` navigates by emoji or name. Without JavaScript the
    ``href`` still navigates.
    """
    if routing not in ("hash", "path"):
        raise ValueError("routing must be hash or path")
    rows = route_table(registry)
    payload = script_json([{k: r[k] for k in ("route", "key", "label") if r[k] is not None} for r in rows])
    links = " ".join(
        f'<a class="ui-button" href="{escape(("#" if routing == "hash" else "") + r["route"])}" '
        f'data-ui-go="{escape(r["key"])}">{escape(r["key"] + (" " + r["label"] if r["label"] else ""))}</a>'
        for r in rows)
    return (f'<nav aria-label="{escape(label)}">{links}</nav>'
            f'<script type="application/json" id="ui-route-table" data-ui-routing="{routing}">{payload}</script>')




# --- Shared field checks (ids, tokens, text, emoji, bounded ints), WCAG contrast, the rotary dial and the theme wall --------------------
# (the world that first used them now lives in the portfolio's scripts/world.py)
_ID_RE = re.compile(r"[a-z][a-z0-9-]{0,31}")  # the world itself: it prefixes element ids, so it starts with a letter

_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9-]{0,31}")  # floors, shots, spots, categories (1f is fine)

def _luminance(color: str) -> float:
    channels = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]

def contrast_ratio(foreground: str, background: str) -> float:
    """WCAG contrast ratio of two #rrggbb colors."""
    light, dark = sorted((_luminance(foreground), _luminance(background)), reverse=True)
    return (light + 0.05) / (dark + 0.05)

def _text_field(value: Any, label: str, limit: int, *, required: bool = True) -> str:
    if not isinstance(value, str) or (required and not value.strip()) or len(value) > limit:
        raise ValueError(f"{label} must be {1 if required else 0}..{limit} characters")
    return value

def _id_field(value: Any, label: str, seen: set[str]) -> str:
    if not isinstance(value, str) or not _TOKEN_RE.fullmatch(value) or value in seen:
        raise ValueError(f"{label} must be a unique lowercase token: {value!r}")
    seen.add(value)
    return value

def _emoji_field(value: Any) -> str:
    """An emoji (or any short non-ASCII symbol string); plain ASCII is refused so text cannot pose as a character."""
    if not isinstance(value, str) or not 1 <= len(value) <= 16 or any(c.isascii() for c in value):
        raise ValueError("emoji must be 1..16 non-ASCII characters")
    return value

def _bounded_int(value: Any, label: str, low: int, high: int) -> int:
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{label} must be an integer from {low} to {high}")
    return value

DIAL_CSS = (
    # A rotary dial over a range input: the input keeps the value, the keys, the form and the accessibility; the dial is the drawing and the drag.
    ".ui-dial{position:relative;display:inline-block;width:48px;height:48px;border-radius:50%;border:2px solid var(--ui-border);background:var(--ui-panel);"
    "box-sizing:border-box;touch-action:none;cursor:grab;vertical-align:middle}.ui-dial[data-ui-dial-drag]{cursor:grabbing}"
    ".ui-dial::after{content:\"\";position:absolute;left:50%;top:4px;width:4px;height:16px;border-radius:2px;background:var(--ui-accent);"
    "transform-origin:50% 18px;transform:translateX(-50%) rotate(var(--ui-dial-angle,-135deg))}"
    ".ui-dial>input{position:absolute;inset:0;width:100%;height:100%;margin:0;opacity:0;pointer-events:none}"
    ".ui-dial:focus-within{outline:2px solid var(--ui-accent);outline-offset:2px}")

DIAL_JS = r"""/* A rotary dial over a range input (dial_html): drag around its centre, turn the wheel, or use the range's own keys. Value and events stay the input's. */
export function dialAngle(value,min,max){const span=max-min;const t=span>0?(Number(value)-min)/span:0;return -135+270*Math.min(1,Math.max(0,t))}
export function dialValue(angle,min,max,step){const t=(Math.min(135,Math.max(-135,angle))+135)/270,raw=min+t*(max-min),s=step>0?step:1;
 const v=min+Math.round((raw-min)/s)*s;return Math.min(max,Math.max(min,Number(v.toFixed(6))))}
export function bindDial(root=document){
 for(const dial of root.querySelectorAll("[data-ui-dial]")){const input=dial.querySelector('input[type="range"]');if(!input||dial.dataset.uiDialBound)continue;dial.dataset.uiDialBound="";
  const num=k=>Number(input[k])||0,paint=()=>dial.style.setProperty("--ui-dial-angle",dialAngle(input.value,num("min"),num("max"))+"deg");
  const turn=(x,y)=>{const r=dial.getBoundingClientRect(),a=Math.atan2(x-(r.left+r.width/2),(r.top+r.height/2)-y)*180/Math.PI;
   const v=dialValue(a,num("min"),num("max"),Number(input.step)||0);if(String(v)===input.value)return;input.value=v;input.dispatchEvent(new Event("input",{bubbles:true}));input.dispatchEvent(new Event("change",{bubbles:true}))};
  dial.addEventListener("pointerdown",e=>{if(e.button)return;e.preventDefault();dial.setPointerCapture(e.pointerId);dial.dataset.uiDialDrag="";input.focus({preventScroll:true});turn(e.clientX,e.clientY)});
  dial.addEventListener("pointermove",e=>{if("uiDialDrag"in dial.dataset)turn(e.clientX,e.clientY)});
  for(const t of["pointerup","pointercancel","lostpointercapture"])dial.addEventListener(t,()=>{delete dial.dataset.uiDialDrag});
  dial.addEventListener("wheel",e=>{e.preventDefault();e.deltaY<0?input.stepUp():input.stepDown();input.dispatchEvent(new Event("input",{bubbles:true}));input.dispatchEvent(new Event("change",{bubbles:true}))},{passive:false});
  input.addEventListener("input",paint);paint()}}
if(typeof document!=="undefined")bindDial();
"""

_WALL_CSS = (
    ".ui-wall{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:16px}"
    ".ui-wall-cell{border:1px solid var(--ui-border);padding:16px;border-radius:var(--ui-radius);background:var(--ui-bg);color:var(--ui-fg)}"
    ".ui-wall-cell h3{margin:0 0 8px}"
)

TABLE_MAX_COLUMNS, TABLE_MAX_ROWS, TABLE_MAX_TEXT = 64, 10000, 1000
_TABLE_STATUS = re.compile(r"[a-z0-9][a-z0-9-]{0,31}")


def _table_cell(cell: Any) -> Any:
    if cell is None or _finite_number(cell):
        return cell
    if isinstance(cell, str):
        if len(cell) > TABLE_MAX_TEXT:
            raise ValueError(f"a cell is text of up to {TABLE_MAX_TEXT} characters")
        return cell
    if not isinstance(cell, dict) or not cell or set(cell) - {"text", "href", "image", "status", "num"}:
        raise ValueError("a cell is text, a finite number, null, or {text, href, image: {src, alt, width, height}, status, num}")
    out: dict[str, Any] = {"text": cell.get("text", "")}
    if not isinstance(out["text"], str) or len(out["text"]) > TABLE_MAX_TEXT:
        raise ValueError(f"a cell's text is up to {TABLE_MAX_TEXT} characters")
    if "href" in cell:
        out["href"] = _door_href(cell["href"])
    if "image" in cell:
        image = cell["image"]
        if not isinstance(image, dict) or not {"src", "alt"} <= set(image) <= {"src", "alt", "width", "height"} \
                or not isinstance(image["alt"], str) or len(image["alt"]) > 200 \
                or any(type(image.get(k, 1)) is not int or not 1 <= image.get(k, 1) <= 4096 for k in ("width", "height")):
            raise ValueError("a cell image is {src, alt, width, height}: alt text of up to 200 characters, sizes of 1..4096 px")
        out["image"] = {"src": _door_href(image["src"]), "alt": image["alt"], **{k: image[k] for k in ("width", "height") if k in image}}
    if "status" in cell:
        if not isinstance(cell["status"], str) or not _TABLE_STATUS.fullmatch(cell["status"]):
            raise ValueError("a cell status is a lowercase token (a-z, 0-9, -) of up to 32 characters")
        out["status"] = cell["status"]
    if not isinstance(cell.get("num", False), bool):
        raise ValueError("a cell's num is true or false")
    out["num"] = cell.get("num", False)
    return out


def table_validate(spec: Any) -> dict[str, Any]:
    """Checked copy of a table: ``columns`` (header texts), ``rows`` (lists as wide as ``columns``), optional ``caption``, ``row_headers``
    (the first cell of each row is its ``<th scope="row">``) and ``missing`` (the text of a null cell, default "—"). A cell is text, a finite
    number (right-aligned), null (missing) or ``{text, href, image: {src, alt, width, height}, status, num}``; hrefs and image sources are relative paths or
    http(s) addresses, ``status`` a token written as ``data-status`` for the page to color. The showcase's section tables are its 1..6 × 16 text subset."""
    if not isinstance(spec, dict) or set(spec) - {"columns", "rows", "caption", "row_headers", "missing"}:
        raise ValueError("a table is {columns, rows, caption, row_headers, missing}")
    columns, rows = spec.get("columns"), spec.get("rows")
    if not isinstance(columns, list) or not 1 <= len(columns) <= TABLE_MAX_COLUMNS \
            or any(not isinstance(c, str) or len(c) > TABLE_MAX_TEXT for c in columns):
        raise ValueError(f"columns is a list of 1..{TABLE_MAX_COLUMNS} header texts")
    if not isinstance(rows, list) or len(rows) > TABLE_MAX_ROWS or any(not isinstance(r, list) or len(r) != len(columns) for r in rows):
        raise ValueError(f"rows is a list of up to {TABLE_MAX_ROWS} rows, each as wide as columns")
    caption, missing = spec.get("caption", ""), spec.get("missing", "—")
    if not isinstance(caption, str) or len(caption) > TABLE_MAX_TEXT or not isinstance(missing, str) or len(missing) > 80:
        raise ValueError("caption is text, missing is text of up to 80 characters")
    if not isinstance(spec.get("row_headers", False), bool):
        raise ValueError("row_headers is true or false")
    return {"columns": list(columns), "rows": [[_table_cell(c) for c in r] for r in rows], "caption": caption,
            "row_headers": spec.get("row_headers", False), "missing": missing}


def table_html(spec: Any) -> str:
    """``table()`` from a JSON spec (``table_validate``), in its horizontal scroller: for the CLI, Node and the showcase sections. Numbers are
    right-aligned (``data-num``); everything is escaped and there is no script."""
    t = table_validate(spec)
    rows = [[{"text": format(c, "g"), "num": True} if isinstance(c, (int, float)) and not isinstance(c, bool) else c for c in row] for row in t["rows"]]
    return ('<div class="ui-shell-scroll">' + table(t["columns"], rows, caption=t["caption"] or None, row_headers=t["row_headers"], missing=t["missing"])
            + "</div>")


def random_theme(seed: int) -> dict[str, str]:
    """A seeded palette plus corner radius as ``--ui-*`` tokens; every text pair meets WCAG AA by construction."""
    rng = random.Random(seed)
    hue, dark, sat = rng.random(), rng.random() < 0.5, 0.15 + rng.random() * 0.35
    bg_l = 0.07 + rng.random() * 0.07 if dark else 0.92 + rng.random() * 0.06
    bg, panel = _hsl(hue, sat, bg_l), _hsl(hue, sat, min(1.0, bg_l + (0.05 if dark else 0.04)))
    grounds = (bg, panel)
    return {
        "--ui-bg": bg, "--ui-panel": panel,
        "--ui-fg": _readable(hue + (rng.random() - 0.5) * 0.1, 0.25, grounds, 7),
        "--ui-muted": _readable(hue, 0.12, grounds, 4.5),
        "--ui-border": _hsl(hue, 0.2, bg_l + (0.16 if dark else -0.16)),
        "--ui-accent": _readable(hue + 0.15 + rng.random() * 0.5, 0.55 + rng.random() * 0.3, grounds, 4.5),
        "--ui-danger": _readable(rng.random() * 0.03, 0.7, grounds, 4.5),
        "--ui-radius": ("0", ".25rem", ".5rem", "1rem")[int(rng.random() * 4)],
    }


def theme_palette(hue: float, *, dark: bool = False, sat: float = 0.3, radius: str = ".5rem") -> dict[str, str]:
    """A palette for one hue (0..1): not random, and every text pair meets WCAG AA by construction.

    The same recipe as random_theme(), with the choices fixed: any hue gives a theme, so red, blue or any other color
    needs no hand-tuning. ``dark`` flips the grounds."""
    bg_l = 0.1 if dark else 0.95
    bg, panel = _hsl(hue, sat, bg_l), _hsl(hue, sat, min(1.0, bg_l + (0.05 if dark else 0.04)))
    grounds = (bg, panel)
    return {"--ui-bg": bg, "--ui-panel": panel, "--ui-fg": _readable(hue, 0.25, grounds, 7),
            "--ui-muted": _readable(hue, 0.12, grounds, 4.5), "--ui-border": _hsl(hue, 0.2, bg_l + (0.16 if dark else -0.16)),
            "--ui-accent": _readable(hue, 0.6, grounds, 4.5), "--ui-danger": _readable(0.0, 0.7, grounds, 4.5),
            "--ui-radius": radius}


def theme_palettes() -> dict[str, dict[str, str]]:
    """The token-only themes by name. ``green`` is the one first built by hand in Ironmate's studio (measured against its
    palette), ``purple`` is flutter_navigation_basic's Material 3 baseline; red and blue are theme_palette(hue). Add a theme by adding
    its name to CANDIDATE_THEMES and a line here."""
    return {
        "green": {"--ui-bg": "#edf0ec", "--ui-panel": "#ffffff", "--ui-fg": "#163b3b", "--ui-muted": "#546a61",
                  "--ui-border": "#ccdcd4", "--ui-accent": "#126d66", "--ui-danger": "#a73528", "--ui-radius": ".5rem"},
        "red": theme_palette(0.0), "blue": theme_palette(0.6),
        # purple: flutter_navigation_basic's Material 3 baseline (seed #6750A4: surface, on-surface, outline variant, error),
        # kept here before that repository is archived.
        "purple": {"--ui-bg": "#fffbfe", "--ui-panel": "#f7f2fa", "--ui-fg": "#1c1b1f", "--ui-muted": "#49454f",
                   "--ui-border": "#cac4d0", "--ui-accent": "#6750a4", "--ui-danger": "#b3261e", "--ui-radius": ".5rem"},
        # terminal: MAKIMONO's terminal-lite (dark ASCII presentation, borders instead of shadows), returned here
        # so every repository can pick it. 🔤 Text keeps UI_FONT (Meiryo) under every theme; only code is mono.
        "terminal": {"--ui-bg": "#0a0e10", "--ui-panel": "#11171a", "--ui-fg": "#d5dee0", "--ui-muted": "#7c8a8d",
                     "--ui-border": "#2b3436", "--ui-accent": "#5fd7a7", "--ui-danger": "#ff8080", "--ui-radius": "0"},
    }


def theme_css(name: str, tokens: dict[str, str]) -> str:
    """A consumer's own palette as one ``@layer theme`` block for ``body[data-ui-theme=NAME]`` — the same shape
    as the candidate themes in tokens.css, so ``render_document(theme=name, css=core_css() + theme_css(name, …))``
    gives a brand its colours without a stylesheet of its own. ``tokens`` are ``--ui-*`` custom properties
    (``--ui-bg`` is required: it decides ``color-scheme``). Calling it registers ``name`` for ``render_document``
    in this process (a page renderer calls it once, even if the bundle was written elsewhere)."""
    if not re.fullmatch(r"[a-z][a-z0-9-]*", name):
        raise ValueError("theme name must be lowercase letters, digits and hyphens")
    if "--ui-bg" not in tokens or any(not key.startswith("--ui-") for key in tokens):
        raise ValueError("tokens are --ui-* custom properties and include --ui-bg")
    if not _PART_HEX6.fullmatch(tokens["--ui-bg"]):
        raise ValueError("--ui-bg must be #rrggbb (it decides color-scheme)")
    scheme = "dark" if _luminance(tokens["--ui-bg"]) < 0.18 else "light"
    declarations = ";".join(f"{k}:{v}" for k, v in tokens.items())
    REGISTERED_THEMES.add(name)  # render_document(theme=name) is now accepted in this process
    css = f'@layer theme{{body[data-ui-theme="{name}"]{{{declarations};color-scheme:{scheme}}}}}\n'
    _REGISTERED_THEME_CSS[name] = css
    return css


TEXT_TOKENS = ("--ui-fg", "--ui-muted", "--ui-accent", "--ui-danger")


def check_theme(tokens: dict[str, str], *, minimum: float = 4.5, border_minimum: float = 1.2) -> list[str]:
    """Why a palette would not read (empty when it does): every text token (``TEXT_TOKENS``) must reach ``minimum``
    contrast (WCAG AA 4.5) on both grounds, ``--ui-bg`` and ``--ui-panel``; ``--ui-border`` must be visible against
    them (``border_minimum``); colours are ``#rrggbb``. Palettes from ``theme_palette()`` pass by construction; a
    hand-picked brand is checked here before ``theme_css`` / ``write_bundle`` ship it — run it in the consumer's tests."""
    problems = []
    for key in ("--ui-bg", "--ui-panel", *TEXT_TOKENS, "--ui-border"):
        if key not in tokens:
            problems.append(f"{key}: missing")
        elif not _PART_HEX6.fullmatch(tokens[key]):
            problems.append(f"{key}: {tokens[key]!r} is not #rrggbb")
    if problems:
        return problems
    grounds = {"--ui-bg": tokens["--ui-bg"], "--ui-panel": tokens["--ui-panel"]}
    for key in TEXT_TOKENS:
        for ground, colour in grounds.items():
            ratio = contrast_ratio(tokens[key], colour)
            if ratio < minimum:
                problems.append(f"{key} {tokens[key]} on {ground} {colour}: contrast {ratio:.2f} < {minimum}")
    for ground, colour in grounds.items():
        ratio = contrast_ratio(tokens["--ui-border"], colour)
        if ratio < border_minimum:
            problems.append(f"--ui-border {tokens['--ui-border']} on {ground} {colour}: contrast {ratio:.2f} < {border_minimum}")
    return problems


LAYOUT_PRESETS_SCHEMA = "pswb-layout-presets/1"
LAYOUT_CANDIDATES_SCHEMA = "pswb-layout-candidates/1"
_LAYOUT_ID = re.compile(r"[a-z][a-z0-9-]{0,31}")
_LAYOUT_VAR = re.compile(r"--ui-[a-z][a-z0-9-]{0,47}")
_LAYOUT_VALUE = re.compile(r"(?:0|\d{1,4}(?:\.\d{1,3})?(?:px|rem|em|%|vw|fr))")
MAX_LAYOUT_PRESETS = 12


def validate_layout_presets(spec: Any) -> dict[str, Any]:
    """Checked ``pswb-layout-presets/1``: ``{"default", "presets": [{"id", "label", "vars", "note"?}]}``; every preset
    sets the same ``--ui-*`` variables and values are plain lengths only (the core reads ``--ui-text``, ``--ui-space``
    and ``--ui-max``; see ``EXAMPLES["page-layouts"]``)."""
    if not isinstance(spec, dict) or spec.get("schema") != LAYOUT_PRESETS_SCHEMA:
        raise ValueError(f"expected schema {LAYOUT_PRESETS_SCHEMA}")
    presets = spec.get("presets")
    if not isinstance(presets, list) or not 1 <= len(presets) <= MAX_LAYOUT_PRESETS:
        raise ValueError(f"presets must list 1..{MAX_LAYOUT_PRESETS} entries")
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    names = None
    for preset in presets:
        if not isinstance(preset, dict) or set(preset) - {"id", "label", "vars", "note"}:
            raise ValueError("a preset has id, label, vars and an optional note")
        pid, label, values = preset.get("id"), preset.get("label"), preset.get("vars")
        if not isinstance(pid, str) or not _LAYOUT_ID.fullmatch(pid) or pid in seen:
            raise ValueError(f"preset id must be a unique lowercase token: {pid!r}")
        if not isinstance(label, str) or not label.strip() or len(label) > 60:
            raise ValueError(f"preset {pid}: label must be 1..60 characters")
        if not isinstance(values, dict) or not values:
            raise ValueError(f"preset {pid}: vars must be a nonempty object")
        for name, value in values.items():
            if not _LAYOUT_VAR.fullmatch(name) or not isinstance(value, str) or not _LAYOUT_VALUE.fullmatch(value):
                raise ValueError(f"preset {pid}: {name}: {value!r} is not a --ui-* length")
        if names is not None and set(values) != names:
            raise ValueError(f"preset {pid}: every preset must set the same variables")
        names = set(values)
        note = preset.get("note", "")
        if not isinstance(note, str) or len(note) > 120:
            raise ValueError(f"preset {pid}: note must be at most 120 characters")
        seen.add(pid)
        out.append({"id": pid, "label": label, "vars": dict(values), "note": note})
    default = spec.get("default", out[0]["id"])
    if default not in seen:
        raise ValueError(f"default preset {default!r} is not listed")
    return {"default": default, "presets": out}


def layout_presets_css(spec: Any) -> str:
    """CSS for switchable presets: the default on ``:root``, then one
    ``body:has(input[name=ui-layout][value=ID]:checked)`` rule per preset, so choosing a radio re-lays the page at
    once with no reload and no JavaScript, also from ``file://``. Put it after ``core_css()``; the switch itself is
    ``layout_switch_html(spec)``."""
    data = validate_layout_presets(spec)
    default = next(p for p in data["presets"] if p["id"] == data["default"])
    def decls(values: Mapping[str, str]) -> str:
        return ";".join(f"{name}:{value}" for name, value in values.items())
    rules = [":root{" + decls(default["vars"]) + "}"]
    rules += [f'body:has(input[name="ui-layout"][value="{p["id"]}"]:checked){{{decls(p["vars"])}}}' for p in data["presets"]]
    rules.append(".ui-layout-switch{display:flex;flex-wrap:wrap;gap:8px;border:1px solid var(--ui-border);"
                 "padding:8px;margin:16px 0}.ui-layout-switch label{display:inline-flex;gap:4px;align-items:center}"
                 ".ui-layout-switch small{color:var(--ui-muted)}")
    return "\n".join(rules) + "\n"


DESIGN_PRESETS_SCHEMA = "pswb-design-presets/1"


def validate_design_presets(spec: Any, *, regions: Sequence[str], movable: Sequence[str], variables: Sequence[str]) -> dict[str, Any]:
    """A whole design preset: known region IDs in DOM reading order, label mode and checked layout lengths.
    The consumer supplies the closed region/variable sets and movable subset, never the manuscript."""
    if not isinstance(spec, dict) or spec.get("schema") != DESIGN_PRESETS_SCHEMA or set(spec) != {"schema", "scope", "default", "presets"}:
        raise ValueError(f"expected schema {DESIGN_PRESETS_SCHEMA}")
    scope = spec["scope"]
    if not isinstance(scope, str) or not _LAYOUT_ID.fullmatch(scope):
        raise ValueError("invalid design scope")
    if (not regions or len(set(regions)) != len(regions) or any(not isinstance(r, str) or not _LAYOUT_ID.fullmatch(r) for r in regions)
            or len(set(movable)) != len(movable) or not set(movable) < set(regions)):
        raise ValueError("invalid design region vocabulary")
    rows = spec["presets"]
    if not isinstance(rows, list) or not rows or not isinstance(spec["default"], str):
        raise ValueError("design presets and default must be listed")
    fixed = [r for r in regions if r not in movable]
    for row in rows:
        if (not isinstance(row, dict) or set(row) != {"id", "label", "labels", "regions", "vars"}
                or row["labels"] not in ("iconic", "words") or not isinstance(row["regions"], list)
                or any(not isinstance(r, str) for r in row["regions"]) or sorted(row["regions"]) != sorted(regions)
                or [r for r in row["regions"] if r not in movable] != fixed
                or not isinstance(row["vars"], dict) or set(row["vars"]) != set(variables)):
            raise ValueError("invalid design preset")
    checked = validate_layout_presets({"schema": LAYOUT_PRESETS_SCHEMA, "default": spec["default"],
                                       "presets": [{k: row[k] for k in ("id", "label", "vars")} for row in rows]})
    return {"scope": scope, "regions": list(regions), "movable": list(movable), "default": checked["default"],
            "presets": [{**p, "labels": row["labels"], "regions": row["regions"]} for p, row in zip(checked["presets"], rows, strict=True)]}


def design_presets_css(spec: Any, *, regions: Sequence[str], movable: Sequence[str], variables: Sequence[str]) -> str:
    """Scoped CSS from validated lengths only; other workshops and the global layout switch are unaffected."""
    data = validate_design_presets(spec, regions=regions, movable=movable, variables=variables)
    return "\n".join(f'[data-ui-design-scope="{data["scope"]}"][data-ui-design="{p["id"]}"]{{' +
                     ";".join(f"{key}:{value}" for key, value in p["vars"].items()) + "}" for p in data["presets"])


def _attr_text(value: object) -> str:
    """🎮 Escape a Canvas widget value for a double-quoted HTML attribute (and safe text reuse)."""
    return escape(str(value), quote=True)


def _attr_labels(words: Mapping) -> dict:
    """🎮 Escape every label in a Canvas widget's words mapping for attribute/text reuse."""
    return {key: _attr_text(value) for key, value in words.items()}


def _design_regions(design: bool, *, controls: str = "movable") -> tuple[str, str, str, str, str]:
    """🎮 A Canvas part's optional host design: the workspace's opening and closing tags and the head, stage and
    controls region attributes (controls ``movable`` or ``live``); five empty strings when ``design`` is False."""
    if type(design) is not bool:
        raise ValueError("design must be a boolean")
    if not design:
        return "", "", "", "", ""
    return ('<div data-ui-design-workspace>', "</div>", ' data-ui-design-region="head" data-ui-design-live',
            ' data-ui-design-region="stage" data-ui-design-live', f' data-ui-design-region="controls" data-ui-design-{controls}')


def _game_stage_css(eid: str) -> str:
    """🎮 The dark, centred stage a Canvas game part's scoped CSS opens with (tetris board, pyramid sort wave)."""
    return (
        f"#{eid}{{--bg:#07080d;--panel:#10131d;--line:#23283b;--text:#eef1f8;"
        "--muted:#98a2b8;--accent:#6ce5ff;display:flex;flex-direction:column;"
        "align-items:center;padding:20px 14px 32px;box-sizing:border-box;"
        "background:radial-gradient(circle at 50% 25%,#121728 0%,var(--bg) 68%);"
        "color:var(--text);"
        f"font-family:{UI_FONT}}}"
        f"#{eid} *{{box-sizing:border-box}}"
    )


def design_label_attrs(label: str) -> str:
    """One complete authored accessible label; strip only a leading non-alphanumeric symbolic token for words mode."""
    face, space, word = label.partition(" ")
    textual = word if space and word and any(ord(c) > 127 for c in face) and not any(c.isalnum() for c in face) else label
    return f' data-ui-design-iconic="{escape(label, quote=True)}" data-ui-design-words="{escape(textual, quote=True)}" aria-label="{escape(label, quote=True)}"'


def _layout_note(preset: dict[str, Any], candidates: dict[str, Any] | None) -> str:
    if candidates is None:
        return preset["note"]
    row = candidates.get("presets", {}).get(preset["id"])
    if not row:
        return "not checked"
    passed, failed = row.get("passed", []), row.get("failed", [])
    parts = []
    if passed:
        parts.append("ok at " + ", ".join(f"{w}px" for w in passed))
    if failed:
        parts.append("check at " + ", ".join(f"{w}px" for w in failed))
    return "; ".join(parts)


def layout_switch_html(spec: Any, candidates: dict[str, Any] | None = None, *, legend: str = "Layout") -> str:
    """Radio buttons, one per preset, the default checked; with a ``pswb-layout-candidates/1`` sweep result
    (BrowserTestKit btklib.layout_presets sweep) each is labelled with the widths where it held — none is disabled."""
    data = validate_layout_presets(spec)
    if candidates is not None and (not isinstance(candidates, dict) or candidates.get("schema") != LAYOUT_CANDIDATES_SCHEMA):
        raise ValueError(f"candidates must be {LAYOUT_CANDIDATES_SCHEMA}")
    items = []
    for p in data["presets"]:
        checked = " checked" if p["id"] == data["default"] else ""
        note = _layout_note(p, candidates)
        items.append(f'<label><input type="radio" name="ui-layout" value="{p["id"]}"{checked}> '
                     f'{escape(p["label"])}' + (f" <small>{escape(note)}</small>" if note else "") + "</label>")
    return f'<fieldset class="ui-layout-switch"><legend>{escape(legend)}</legend>' + "".join(items) + "</fieldset>"


def auto_theme_tokens(theme: str = AUTO_THEME) -> dict[str, dict[str, str]]:
    """🌗 The two palettes of a theme that follows the browser, by scheme. ``auto``: ``dark`` is the :root palette (modern),
    ``light`` the github-like token block. ``terminal``: its own dark palette, and a light one from ``theme_palette`` (paper,
    the same green). For something drawn once per scheme (a light and a dark SVG) that should match the pages."""
    if theme == "terminal":
        return {"light": theme_palette(0.42, sat=0.15, radius="0"), "dark": theme_palettes()["terminal"]}
    if theme != AUTO_THEME:
        raise ValueError(f"{theme!r} has one palette; auto and terminal follow the browser")
    def tokens(block: str) -> dict[str, str]:
        return {name: value.strip() for name, value in re.findall(r"(--ui-[\w-]+):([^;]+)", block)}
    root = re.match(r":root\{([^}]*)\}", _CSS["tokens.css"]).group(1)
    light = re.search(r'body\[data-ui-theme="github-like"\]\{([^}]*)\}', _CSS["themes/github-like.css"]).group(1)
    return {"light": tokens(light), "dark": tokens(root)}


def _light_theme_css(theme: str, scheme: str = "") -> str:
    """The light half of a theme that follows the browser: ``auto_theme_tokens(theme)["light"]`` while it prefers light."""
    tokens = ";".join(f"{name}:{value}" for name, value in auto_theme_tokens(theme)["light"].items())
    return f'@media(prefers-color-scheme:light){{body[data-ui-theme="{theme}"]{{{tokens}{scheme}}}}}'


def _auto_theme_css() -> str:
    """``data-ui-theme="auto"``: the dark :root palette (modern) unless the browser prefers light, then the
    github-like palette (the token block of themes/github-like.css, so the two never drift)."""
    return ('/* auto: dark, or the github-like palette when the browser prefers light. */\n'
            f'body[data-ui-theme="auto"]{{color-scheme:dark light}}{_light_theme_css(AUTO_THEME)}\n')


def _token_theme_css() -> str:
    blocks = [_auto_theme_css() + "/* Candidate themes, token-only: palettes, no theme files (see theme_palettes()). */"]
    for name in CANDIDATE_THEMES:
        tokens = theme_palettes()[name]
        scheme = "dark" if _luminance(tokens["--ui-bg"]) < 0.18 else "light"
        blocks.append(f'body[data-ui-theme="{name}"]{{' + ";".join(f"{k}:{v}" for k, v in tokens.items()) + f";color-scheme:{scheme}}}")
    blocks.append(_light_theme_css("terminal", ";color-scheme:light"))   # 🖥️ terminal follows the browser, as auto does
    # One @layer theme block, like themes/*.css and theme_css(): unlayered token rules would always
    # beat a consumer's layered theme, whichever source came first (#687).
    return "@layer theme{\n" + "\n".join(blocks) + "\n}\n"


def _hsl(hue: float, sat: float, light: float) -> str:
    r, g, b = colorsys.hls_to_rgb(hue % 1.0, min(max(light, 0.0), 1.0), min(max(sat, 0.0), 1.0))
    return f"#{round(r * 255):02x}{round(g * 255):02x}{round(b * 255):02x}"


def _readable(hue: float, sat: float, grounds: tuple[str, ...], minimum: float) -> str:
    """Start at mid lightness and move away from the grounds until the color reads on all of them."""
    step = -0.02 if sum(_luminance(g) for g in grounds) / len(grounds) > 0.18 else 0.02
    light = 0.5
    for _ in range(50):
        color = _hsl(hue, sat, light)
        if all(contrast_ratio(color, g) >= minimum for g in grounds):
            return color
        light += step
    return "#000000" if step < 0 else "#ffffff"


def theme_wall(seeds: Any) -> str:
    """One block of cells, each under its own random theme (inline ``--ui-*`` tokens): themes side by side for review."""
    cells = []
    for seed in seeds:
        theme = random_theme(int(seed))
        style = ";".join(f"{name}:{value}" for name, value in theme.items())
        cells.append(
            f'<section class="ui-wall-cell" data-seed="{int(seed)}" style="{style}"><h3>seed {int(seed)}</h3>'
            '<p class="ui-muted">Muted text on the panel.</p><span class="ui-tag">tag</span> '
            '<button class="ui-button" type="button">Button</button> <a href="#" style="color:var(--ui-accent)">Accent</a> '
            '<span style="color:var(--ui-danger)">Danger</span><div class="ui-card">Card</div></section>')
    return f'<div class="ui-wall">{"".join(cells)}</div>'


def theme_wall_document(count: int) -> str:
    if type(count) is not int or count < 0:
        raise ValueError("theme wall count must be a nonnegative integer")
    return render_document(trusted_html=theme_wall(range(count)), title="Theme wall", css=bundled_css() + _WALL_CSS)


# The seed dial: random_theme() is the reference, theme.js is Python's own generator written out for the page (CPython's Mersenne Twister, seeded the way
# random.Random(int) seeds it, then the same steps in the same order), so one seed gives the same tokens here and there (checked on thousands of seeds).
_JS["theme.js"] = r"""/* PSWB theme: a seeded palette in the page. Python (pysaiyanweboo.random_theme) is the reference: the same Mersenne Twister as random.Random(seed) and the same steps, so a seed gives the same tokens. */
const N=624;
function mersenne(seed){if(!Number.isSafeInteger(seed))throw new RangeError("seed must be a safe integer");const s=new Uint32Array(N),key=[];let n=Math.abs(seed),i,j,k;
 do{key.push(n%4294967296);n=Math.floor(n/4294967296)}while(n>0);
 s[0]=19650218;for(i=1;i<N;i++)s[i]=Math.imul(1812433253,s[i-1]^s[i-1]>>>30)+i;
 i=1;j=0;for(k=Math.max(N,key.length);k;k--){s[i]=(s[i]^Math.imul(s[i-1]^s[i-1]>>>30,1664525))+key[j]+j;i++;j++;if(i>=N){s[0]=s[N-1];i=1}if(j>=key.length)j=0}
 for(k=N-1;k;k--){s[i]=(s[i]^Math.imul(s[i-1]^s[i-1]>>>30,1566083941))-i;i++;if(i>=N){s[0]=s[N-1];i=1}}
 s[0]=0x80000000;let pos=N;
 const word=()=>{if(pos>=N){for(let a=0;a<N;a++){const y=s[a]&0x80000000|s[(a+1)%N]&0x7fffffff;s[a]=s[(a+397)%N]^y>>>1^(y&1?0x9908b0df:0)}pos=0}
  let y=s[pos++];y^=y>>>11;y^=y<<7&0x9d2c5680;y^=y<<15&0xefc60000;y^=y>>>18;return y>>>0};
 return()=>{const a=word()>>>5,b=word()>>>6;return(a*67108864+b)/9007199254740992}}
const roundEven=x=>{const f=Math.floor(x),d=x-f;return d<0.5?f:d>0.5?f+1:f%2?f+1:f};
const mod1=x=>{x%=1;return x<0?x+1:x};
const wave=(m1,m2,h)=>{h=mod1(h);return h<1/6?m1+(m2-m1)*h*6:h<0.5?m2:h<2/3?m1+(m2-m1)*(2/3-h)*6:m1};
function hsl(hue,sat,light){const h=mod1(hue),l=Math.min(Math.max(light,0),1),s=Math.min(Math.max(sat,0),1);let rgb;
 if(s===0)rgb=[l,l,l];else{const m2=l<=0.5?l*(1+s):l+s-l*s,m1=2*l-m2;rgb=[wave(m1,m2,h+1/3),wave(m1,m2,h),wave(m1,m2,h-1/3)]}
 return"#"+rgb.map(c=>roundEven(c*255).toString(16).padStart(2,"0")).join("")}
export function luminance(color){const lin=[1,3,5].map(i=>{const c=parseInt(color.slice(i,i+2),16)/255;return c<=0.04045?c/12.92:((c+0.055)/1.055)**2.4});return 0.2126*lin[0]+0.7152*lin[1]+0.0722*lin[2]}
export function contrast(a,b){const x=luminance(a),y=luminance(b);return(Math.max(x,y)+0.05)/(Math.min(x,y)+0.05)}
function readable(hue,sat,grounds,minimum){const step=grounds.reduce((t,g)=>t+luminance(g),0)/grounds.length>0.18?-0.02:0.02;let light=0.5;
 for(let i=0;i<50;i++){const c=hsl(hue,sat,light);if(grounds.every(g=>contrast(c,g)>=minimum))return c;light+=step}return step<0?"#000000":"#ffffff"}
/** The --ui-* tokens of a seed: the same object, in the same order, as pysaiyanweboo.random_theme(seed). Every text pair meets WCAG AA by construction. */
export function randomTheme(seed){const r=mersenne(seed),hue=r(),dark=r()<0.5,sat=0.15+r()*0.35,bgL=dark?0.07+r()*0.07:0.92+r()*0.06;
 const bg=hsl(hue,sat,bgL),panel=hsl(hue,sat,Math.min(1,bgL+(dark?0.05:0.04))),grounds=[bg,panel];
 const fg=readable(hue+(r()-0.5)*0.1,0.25,grounds,7),muted=readable(hue,0.12,grounds,4.5),border=hsl(hue,0.2,bgL+(dark?0.16:-0.16));
 const accent=readable(hue+0.15+r()*0.5,0.55+r()*0.3,grounds,4.5),danger=readable(r()*0.03,0.7,grounds,4.5),radius=["0",".25rem",".5rem","1rem"][Math.floor(r()*4)];
 return{"--ui-bg":bg,"--ui-panel":panel,"--ui-fg":fg,"--ui-muted":muted,"--ui-border":border,"--ui-accent":accent,"--ui-danger":danger,"--ui-radius":radius}}
/** Put a seed's tokens on an element (the <body> by default) as inline custom properties; clearSeed() takes them off again. */
export function applySeed(seed,target=document.body){const tokens=randomTheme(seed);for(const[name,value]of Object.entries(tokens))target.style.setProperty(name,value);
 target.style.colorScheme=luminance(tokens["--ui-bg"])<0.18?"dark":"light";target.dataset.uiSeeded=String(seed);return tokens}
export function clearSeed(target=document.body){for(const name of Object.keys(randomTheme(0)))target.style.removeProperty(name);target.style.removeProperty("color-scheme");delete target.dataset.uiSeeded}
/** The seed dial: [data-ui-seed] inputs (range or number), [data-ui-seed-roll], [data-ui-seed-off], [data-ui-seed-out], and any [data-seed] element to pick by tap.
    A named theme (bindTheme's controls) takes over again. The seed is remembered in this browser (keeper). Returns the seed in effect or null. */
export function bindSeed(root=document,{key="pswb-seed",target=document.body}={}){
 const dials=[...root.querySelectorAll("[data-ui-seed]")],outs=[...root.querySelectorAll("[data-ui-seed-out]")],picks=[...root.querySelectorAll("[data-seed]")];
 const top=Math.max(1,...dials.map(d=>Number(d.max)||0)),show=seed=>{for(const d of dials)d.value=seed===null?d.min||"0":String(seed);for(const o of outs)o.textContent=seed===null?"–":String(seed);
  for(const p of picks)p.toggleAttribute("data-picked",seed!==null&&Number(p.dataset.seed)===seed)};
 const[read,write]=keeper(key);
 const use=seed=>{applySeed(seed,target);show(seed);write(seed);return seed};
 const off=()=>{clearSeed(target);show(null);write(null);return null};
 const valid=text=>/^\d{1,10}$/.test(text)&&Number(text)<=2147483647;
 for(const d of dials)d.addEventListener("input",()=>valid(d.value)&&use(Number(d.value)));
 for(const b of root.querySelectorAll("[data-ui-seed-roll]"))b.addEventListener("click",()=>use(Math.floor(Math.random()*(top+1))));
 for(const b of root.querySelectorAll("[data-ui-seed-off]"))b.addEventListener("click",off);
 for(const p of picks)p.addEventListener("click",()=>use(Number(p.dataset.seed)));
 for(const c of root.querySelectorAll("[data-ui-theme-switch],input[name=ui-theme]"))c.addEventListener("change",off);
 const saved=read();
 return valid(saved)?use(Number(saved)):off()}
"""


def seed_roll_html(css: str = "") -> str:
    """The 🎲 button ``bindSeed()`` binds: one tap puts a random seed's palette on the page."""
    klass = f' class="{escape(css, quote=True)}"' if css else ""
    return f'<button{klass} type="button" data-ui-seed-roll aria-label="Random seed" title="Random seed">🎲</button>'


def labels_switch_html(*, face: str = "💻", word: str = "📱 To iconic", label: str = "💻 To textual ↔️ 📱 To iconic", id: str = "") -> str:
    """💻 ⇄ 📱 one button ``bindLabels()`` binds: it flips ``<body data-ui-labels>`` between ``emoji`` (the default, the face
    shown) and ``words`` (every ``data-ui-word`` element shows its short word, as on a PC). ``word`` is what the button itself
    says while words show, so it reads as the way back. A header row with ``key: "labels"`` does the same; see ``chrome_html``.

    Mark a control for it with ``data-ui-word="短い言葉"`` beside its emoji face, and a row of controls with
    ``data-ui-group="create"`` (any name): the groups after the first get a light dashed line above them. ``id`` lets a host whose
    header carries the same switch (a ``labels`` row) hide this one."""
    ident = f' id="{escape(id)}"' if id else ""
    return (f'<button type="button" class="ui-button"{ident} data-ui-labels-switch data-ui-word="{escape(word)}" '
            f'aria-pressed="false" aria-label="{escape(label)}" title="{escape(label)}">{escape(face)}</button>')


def theme_switch_html(*, legend: str = "Theme", control: str = "radio", page_option: str | None = None) -> str:
    """The named themes as radios (``bindTheme()`` binds them): modern is checked; the others are THEMES and CANDIDATE_THEMES.

    ``control="select"`` gives one labeled dropdown instead (a header has no room for seven radios). ``page_option`` is the
    label of an extra first choice, "the page's own theme": the palettes then recolour a page only when a visitor picks
    one, and a page whose own look changes (display modes) reports it with ``pageTheme()`` from ui.js."""
    if control not in ("radio", "select"):
        raise ValueError("control must be 'radio' or 'select'")
    themes = (*THEMES, *CANDIDATE_THEMES)
    if control == "select":
        marks = {name: ("⬛" if _luminance(tokens["--ui-bg"]) < 0.18 else "⬜") for name, tokens in theme_palettes().items()} | {"terminal": "🌗"}
        own = f'<option value="">{escape(page_option)}</option>' if page_option is not None else ""
        return (f'<label class="ui-layout-switch">{escape(legend)} <select data-ui-theme-switch>{own}'
                + "".join(f'<option value="{t}"{" selected" if t == "modern" and page_option is None else ""}>'
                          f'{marks.get(t, "🎨")} {t}</option>' for t in themes) + "</select></label>")
    if page_option is not None:
        raise ValueError("page_option needs control='select'")
    return (f'<fieldset class="ui-layout-switch"><legend>{escape(legend)}</legend>'
            + "".join(f'<label><input type="radio" name="ui-theme" value="{t}"{" checked" if t == "modern" else ""}> {t}</label>'
                      for t in themes) + "</fieldset>")


def output_palettes() -> dict[str, dict[str, str]]:
    """🖥️ The grounds an ``output`` block's ``theme`` names, as ``--ui-*`` tokens: the two of ``auto_theme_tokens()`` and three
    coloured dark ones from ``theme_palette`` (every text pair meets WCAG AA). ``auto`` is none of them: the page's own tokens."""
    grounds = {name: theme_palette(hue, dark=True, sat=0.6) for name, hue in (("green", 0.33), ("amber", 0.11), ("blue", 0.6))}
    return {**{scheme: auto_theme_tokens()[scheme] for scheme in ("dark", "light")}, **grounds}


_CSS["output.css"] = "@media screen{@layer components{" + "".join(   # on paper the page's own colours: a print drops the grounds
    f'.ui-output[data-ui-ground={name}]{{' + ";".join(f"{token}:{tokens[token]}" for token in ("--ui-panel", "--ui-fg", "--ui-border"))
    + f';color-scheme:{"light" if name == "light" else "dark"}}}' for name, tokens in output_palettes().items()) + "}}"
_CSS["dial.css"] = "@layer components{" + DIAL_CSS + "}"


# --- Scroll regions: a row or a table wider than its place gets ‹ › buttons, edge fades and (tables) a second scrollbar on top.
# Lifted from the parent repository's observatory (site/ui/scroll-controls.js and its rules), so no page keeps its own copy.
_CSS["scroll.css"] = (
    "@layer components{.ui-scroll{min-width:0;max-width:100%;position:relative}.ui-scroll-row{display:flex;align-items:center;gap:8px;width:100%}"
    '.ui-scroll-row>[data-ui-scroll]{display:flex;flex:1 1 auto;min-width:0;max-width:100%;overflow-x:auto;overflow-y:hidden;flex-wrap:nowrap;gap:8px;white-space:nowrap;'
    "overscroll-behavior-x:contain;scrollbar-width:thin;scrollbar-color:var(--ui-muted) var(--ui-bg)}.ui-scroll-row>[data-ui-scroll]>*{flex:0 0 auto}"
    ".ui-scroll-arrow{flex:0 0 32px;width:32px;height:40px;min-height:40px;padding:0;font-size:24px;line-height:1;color:var(--ui-accent);background:var(--ui-panel);"
    "border:1px solid var(--ui-border);border-radius:var(--ui-radius);cursor:pointer}.ui-scroll-arrow:disabled{opacity:.35;cursor:default}"
    '.ui-scroll-row.ui-scroll-left::before,.ui-scroll-row.ui-scroll-right::after{content:"";pointer-events:none;position:absolute;top:0;bottom:0;width:16px;z-index:1}'
    ".ui-scroll-row.ui-scroll-left::before{left:40px;background:linear-gradient(to right,var(--ui-bg),transparent)}"
    ".ui-scroll-row.ui-scroll-right::after{right:40px;background:linear-gradient(to left,var(--ui-bg),transparent)}"
    ".ui-scroll-table>[data-ui-scroll]{max-height:64vh;max-height:64dvh;overflow:auto;overscroll-behavior-x:contain;scrollbar-gutter:stable}"
    ".ui-scroll-table>[data-ui-scroll] thead th{position:sticky;top:0;z-index:2;box-shadow:0 1px 0 var(--ui-border)}"
    ".ui-scroll-bar{display:flex;align-items:center;gap:8px;padding:8px;background:var(--ui-panel);border:1px solid var(--ui-border);border-bottom:0;"
    "border-radius:var(--ui-radius) var(--ui-radius) 0 0}.ui-scroll-over>[data-ui-scroll]{border-top-left-radius:0;border-top-right-radius:0}"
    ".ui-scroll-bar .ui-scroll-arrow{height:32px;min-height:32px}.ui-scroll-hint{font-size:.75rem;white-space:nowrap;color:var(--ui-muted)}"
    ".ui-scroll-top{flex:1 1 auto;min-width:0;height:24px;overflow-x:scroll;overflow-y:hidden;overscroll-behavior-x:contain;scrollbar-color:var(--ui-muted) var(--ui-bg)}"
    ".ui-scroll-spacer{height:1px}.ui-scroll :focus-visible{outline:2px solid var(--ui-accent);outline-offset:-2px}"
    "@media(max-width:600px){.ui-scroll-hint{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}}"
    "@media(prefers-reduced-motion:reduce){[data-ui-scroll],.ui-scroll-top{scroll-behavior:auto}}}")

_JS["scroll.js"] = r"""/* PSWB scroll: ‹ › buttons, edge fades and (tables) a top scrollbar for every [data-ui-scroll="row"|"table"] (scroll_html). No dependencies, nothing stored or sent; scroll.css draws it. */
const states=new Set();
let identity=0,scheduled=false,watching=false;
const LABELS={row:"横スクロール",table:"表",suffix:"（横スクロール）",hint:"表を横に移動",top:"表ヘッダーの横スクロール",left:"を左へスクロール",right:"を右へスクロール"};
export function refreshScroll(){
  scheduled=false;
  for(const state of states){
    if(!state.viewport.isConnected){state.observer?.disconnect();states.delete(state);continue}
    const {viewport,shell,toolbar,top,spacer,previous,next}=state;
    const maximum=Math.max(0,viewport.scrollWidth-viewport.clientWidth),overflow=maximum>1;
    shell.classList.toggle("ui-scroll-over",overflow);
    shell.classList.toggle("ui-scroll-left",overflow&&viewport.scrollLeft>1);
    shell.classList.toggle("ui-scroll-right",overflow&&viewport.scrollLeft<maximum-1);
    previous.disabled=!overflow||viewport.scrollLeft<=1;
    next.disabled=!overflow||viewport.scrollLeft>=maximum-1;
    if(previous.hidden!==!overflow)previous.hidden=!overflow;
    if(next.hidden!==!overflow)next.hidden=!overflow;
    if(toolbar){
      if(toolbar.hidden!==!overflow)toolbar.hidden=!overflow;
      // Both scrollbars need the same range, even though the toolbar also holds the buttons.
      spacer.style.width=`${maximum+top.clientWidth}px`;
      if(Math.abs(top.scrollLeft-viewport.scrollLeft)>1)top.scrollLeft=viewport.scrollLeft;
    }
  }
}
const schedule=()=>{if(!scheduled){scheduled=true;requestAnimationFrame(refreshScroll)}};
function bindKeys(control,viewport){
  control.addEventListener("keydown",event=>{
    // Text fields, selects and other children keep their own arrow / Home / End keys.
    if(event.target!==control||event.altKey||event.ctrlKey||event.metaKey||event.shiftKey)return;
    if(event.key==="ArrowLeft"||event.key==="ArrowRight")viewport.scrollLeft+=event.key==="ArrowLeft"?-100:100;
    else if(event.key==="Home")viewport.scrollLeft=0;
    else if(event.key==="End")viewport.scrollLeft=viewport.scrollWidth;
    else return;
    event.preventDefault();
    if(control!==viewport)control.scrollLeft=viewport.scrollLeft;
    schedule();
  });
}
function enhance(viewport,labels){
  if(!once("scroll",viewport))return;
  const table=viewport.dataset.uiScroll==="table",label=viewport.dataset.scrollLabel||(table?labels.table:labels.row);
  const shell=document.createElement("div");
  shell.className=table?"ui-scroll ui-scroll-table":"ui-scroll ui-scroll-row";
  viewport.before(shell);shell.append(viewport);
  if(!viewport.id)viewport.id=`ui-scroll-${++identity}`;
  if(!viewport.hasAttribute("tabindex"))viewport.tabIndex=0;
  if(!viewport.hasAttribute("aria-label"))viewport.setAttribute("aria-label",label+labels.suffix);
  if(table)viewport.setAttribute("role","region");
  const state={viewport,shell};
  const arrow=direction=>{
    const button=document.createElement("button");
    button.type="button";button.className="ui-scroll-arrow";button.textContent=direction<0?"‹":"›";
    button.setAttribute("aria-label",label+(direction<0?labels.left:labels.right));
    button.setAttribute("aria-controls",viewport.id);
    button.addEventListener("click",()=>viewport.scrollBy({left:direction*Math.max(120,viewport.clientWidth*.7),behavior:"auto"}));
    return button;
  };
  state.previous=arrow(-1);state.next=arrow(1);
  if(table){
    const toolbar=document.createElement("div"),hint=document.createElement("span"),top=document.createElement("div"),spacer=document.createElement("div");
    toolbar.className="ui-scroll-bar";hint.className="ui-scroll-hint";hint.textContent=labels.hint;
    top.className="ui-scroll-top";top.tabIndex=0;top.setAttribute("role","region");top.setAttribute("aria-label",labels.top);top.setAttribute("aria-controls",viewport.id);
    spacer.className="ui-scroll-spacer";top.append(spacer);
    toolbar.append(hint,state.previous,top,state.next);shell.prepend(toolbar);
    Object.assign(state,{toolbar,top,spacer});
    top.addEventListener("scroll",()=>{if(Math.abs(viewport.scrollLeft-top.scrollLeft)>1)viewport.scrollLeft=top.scrollLeft;schedule()},{passive:true});
    bindKeys(top,viewport);
  }else{shell.prepend(state.previous);shell.append(state.next)}
  viewport.addEventListener("scroll",schedule,{passive:true});
  viewport.addEventListener("focusin",event=>{
    if(event.target===viewport)return;
    const bounds=viewport.getBoundingClientRect(),target=event.target.getBoundingClientRect();
    // Borders and a reserved scrollbar gutter are outside the visible client box.
    const style=getComputedStyle(viewport);
    const width=parseFloat(style.width)+(style.boxSizing==="border-box"?0:
      parseFloat(style.paddingLeft)+parseFloat(style.paddingRight)+viewport.offsetWidth-viewport.clientWidth);
    const scale=bounds.width/width||1;
    const left=bounds.left+viewport.clientLeft*scale,right=left+viewport.clientWidth*scale;
    if(target.left<left)viewport.scrollLeft+=Math.floor((target.left-left)/scale);
    else if(target.right>right)viewport.scrollLeft+=Math.ceil((target.right-right)/scale);
    schedule();
  });
  bindKeys(viewport,viewport);
  if(typeof ResizeObserver!=="undefined"){
    state.observer=new ResizeObserver(schedule);state.observer.observe(viewport);
    for(const child of viewport.children)state.observer.observe(child);
  }
  states.add(state);
}
/* Enhance every region under root, now and as the page adds more (one observer per page). labels overrides LABELS (another language). */
export function bindScroll(root=document,options={}){
  const labels={...LABELS,...(options.labels||{})};
  const mount=()=>{root.querySelectorAll('[data-ui-scroll="row"],[data-ui-scroll="table"]').forEach(v=>enhance(v,labels));schedule()};
  if(!watching){
    watching=true;
    new MutationObserver(mutations=>{if(mutations.some(m=>m.type==="childList"))mount();else schedule()})
      .observe(document.body,{childList:true,subtree:true,attributes:true,attributeFilter:["open","hidden"]});
    window.addEventListener("resize",schedule,{passive:true});
    document.addEventListener("toggle",schedule,true);
    document.addEventListener("load",schedule,true);
  }
  mount();
  return {mount,refresh:refreshScroll};
}
if(typeof document!=="undefined")bindScroll();
"""


def scroll_html(trusted_html: str, *, label: str, kind: str = "row", id: str | None = None) -> str:
    """A scroll region around trusted HTML: ``kind`` "row" (buttons, chips: one line that scrolls sideways) or "table" (a wide table, with a
    second scrollbar on top). scroll.js adds the ‹ › buttons and edge fades when the content is wider than its place; without it the region
    still scrolls. ``label`` names the region for screen readers and the buttons."""
    if kind not in ("row", "table"):
        raise ValueError('a scroll region is a "row" or a "table"')
    if not isinstance(label, str) or not label.strip():
        raise ValueError("a scroll region needs a label")
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    return f'<div class="ui-shell-scroll" data-ui-scroll="{kind}" data-scroll-label="{escape(label, quote=True)}"{identity}>{trusted_html}</div>'


def toast_html(*, label: str = "通知", close: str = "閉じる", id: str | None = None) -> str:
    """🍞 The place for transient notices (#269 07): one per page, near the end of ``<body>``. toast.js shows a notice with
    ``showToast(message, {tone, timeout})`` or a ``ui-toast`` event (``detail: {message, tone, timeout}``), and takes it away again.
    A notice is read from a live region that is always there (polite ``role="status"``, or ``role="alert"`` for ``tone: "error"``), and is
    shown in a list with a ✖️ button (``close``: its words, read with the message) that a tap, a click, Enter, Space or Escape takes away;
    nothing needs a hover. Info notices go after a time that grows with their length (6 to 20 s), paused while the pointer or the focus is
    on them or the page is hidden; errors stay until closed. Nothing slides or fades. Text is escaped."""
    if not all(isinstance(text, str) and text.strip() for text in (label, close)):
        raise ValueError("a toast region needs a label and the words of its close button")
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    return (f'<section class="ui-toasts" data-ui-toasts aria-label="{escape(label, quote=True)}" data-ui-toast-close="{escape(close, quote=True)}"{identity}>'
            '<p class="ui-visually-hidden" role="status" aria-live="polite" data-ui-toast-polite></p><p class="ui-visually-hidden" role="alert" data-ui-toast-alert></p>'
            '<ol class="ui-toast-list" data-ui-toast-list></ol></section>')


_CSS["toast.css"] = (
    # 🍞 toast_html: the notices stand at the foot (centred on a phone, at the right on a wide screen) and never take a click meant for the
    # page (only the notices themselves catch the pointer). The live regions are visually hidden; nothing moves, so nothing to reduce.
    "@layer components{.ui-toasts{position:fixed;z-index:50;left:8px;right:8px;bottom:max(8px,env(safe-area-inset-bottom));display:flex;"
    "flex-direction:column;align-items:center;pointer-events:none}"
    ""
    ".ui-toast-list{display:flex;flex-direction:column;gap:8px;width:min(28rem,100%);margin:0;padding:0;list-style:none}.ui-toast-list:empty{display:none}"
    ".ui-toast{pointer-events:auto;display:flex;align-items:center;gap:8px;padding:4px 4px 4px 12px;color:var(--ui-fg);background:var(--ui-panel);"
    "border:1px solid var(--ui-muted);border-left:4px solid var(--ui-accent);border-radius:var(--ui-radius);box-shadow:0 4px 12px rgb(0 0 0/.25)}"
    '.ui-toast[data-ui-tone=error]{border-left-color:var(--ui-danger)}.ui-toast[data-ui-tone=error] .ui-toast-text::before{content:"⛔ "}'
    ".ui-toast-text{flex:1 1 auto;min-width:0;overflow-wrap:anywhere}"
    ".ui-toast-close{flex:0 0 auto;min-width:44px;min-height:44px;padding:0;font-size:20px;line-height:1;color:inherit;background:transparent;border:0;"
    "border-radius:var(--ui-radius);cursor:pointer;touch-action:manipulation}.ui-toast-close:focus-visible{outline:2px solid var(--ui-accent);outline-offset:-2px}"
    "@media not all and (max-width:600px){.ui-toasts{left:auto;right:16px;bottom:16px;align-items:flex-end}}"
    "@media(forced-colors:active){.ui-toast{border-color:CanvasText}}}\n")

_JS["toast.js"] = r"""/* 🍞 toast_html (#269 07): showToast(message, {tone, timeout, root}) and the ui-toast event (detail: {message, tone, timeout}) for pages that do not
   import this module. The message is read from the region's live line (a new node each time, so the same words are read again) and shown with a ✖️
   button. Info goes after toastTimeout(message) ms, paused while the pointer or the focus is on it or the page is hidden; an error, or timeout 0,
   stays until closed. Escape on a notice closes it. Each close sends ui-toast-close from the region. Nothing stored or sent. */
const MIN_MS=6000,PER_CHARACTER_MS=80,MAX_MS=20000,open=new Set();
export function toastTimeout(message,tone="info"){return tone==="error"?0:Math.min(MAX_MS,Math.max(MIN_MS,PER_CHARACTER_MS*[...String(message)].length))}
export function showToast(message,{tone="info",timeout,root}={}){
  const box=root&&root.matches&&root.matches("[data-ui-toasts]")?root:document.querySelector("[data-ui-toasts]");
  if(!box)throw new Error("the page has no toast_html region");
  if(tone!=="info"&&tone!=="error")throw new RangeError('a toast\'s tone is "info" or "error"');
  const text=String(message),wait=timeout===undefined?toastTimeout(text,tone):timeout;
  if(typeof wait!=="number"||!Number.isFinite(wait)||wait<0)throw new RangeError("a toast's timeout is 0 (until closed) or more milliseconds");
  const item=document.createElement("li"),words=document.createElement("span"),shut=document.createElement("button"),said=document.createElement("span");
  item.className="ui-toast";item.dataset.uiTone=tone;
  words.className="ui-toast-text";words.textContent=text;
  shut.type="button";shut.className="ui-toast-close";shut.textContent="✖️";shut.setAttribute("aria-label",`${box.dataset.uiToastClose}: ${text}`);
  item.append(words,shut);
  box.querySelector("[data-ui-toast-list]").append(item);
  said.textContent=text;
  box.querySelector(tone==="error"?"[data-ui-toast-alert]":"[data-ui-toast-polite]").replaceChildren(said);
  let timer=0,left=wait,started=0,closed=false,hovered=false,focused=false;
  const pause=()=>{if(timer){clearTimeout(timer);timer=0;left-=Date.now()-started}};
  const resume=()=>{if(closed||wait===0||timer||hovered||focused||document.visibilityState==="hidden")return;started=Date.now();timer=setTimeout(close,Math.max(0,left))};
  const close=()=>{
    if(closed)return;
    closed=true;clearTimeout(timer);open.delete(control);
    const next=item.contains(document.activeElement)?(item.nextElementSibling||item.previousElementSibling):null;
    item.remove();
    if(said.isConnected)said.remove();
    if(next)next.querySelector("button").focus();
    box.dispatchEvent(new CustomEvent("ui-toast-close",{bubbles:true,detail:{message:text,tone}}));
  };
  const control={element:item,close,pause,resume};
  item.addEventListener("pointerenter",()=>{hovered=true;pause()});
  item.addEventListener("pointerleave",()=>{hovered=false;resume()});
  item.addEventListener("focusin",()=>{focused=true;pause()});
  item.addEventListener("focusout",event=>{if(!item.contains(event.relatedTarget)){focused=false;resume()}});
  item.addEventListener("keydown",event=>{if(event.key==="Escape"){event.preventDefault();close()}});
  shut.addEventListener("click",close);
  open.add(control);
  resume();
  return control;
}
if(typeof document!=="undefined"){
  document.addEventListener("visibilitychange",()=>{for(const toast of open)document.visibilityState==="hidden"?toast.pause():toast.resume()});
  document.addEventListener("ui-toast",event=>{
    const detail=event.detail||{},root=event.target instanceof Element?event.target.closest("[data-ui-toasts]"):null;
    showToast(detail.message,{tone:detail.tone,timeout:detail.timeout,root});
  });
}
"""


def dial_html(name: str, *, minimum: float = 0, maximum: float = 100, step: float = 1, value: float = 0, label: str = "", attrs: str = "") -> str:
    """A rotary dial (``bindDial()`` from dial.js turns it) over a range input named ``name``; DIAL_CSS draws it. The input is what forms, keys and screen
    readers see: ``label`` is its aria-label, ``attrs`` any further attributes (already escaped) for it."""
    if not isinstance(name, str) or not _TOKEN_RE.fullmatch(name):
        raise ValueError("a dial's name is a token")
    nums = (minimum, maximum, step, value)
    if any(type(v) not in (int, float) for v in nums) or not minimum < maximum or step <= 0 or not minimum <= value <= maximum:
        raise ValueError("a dial has minimum < maximum, a positive step and a value between them")
    aria = (f' aria-label="{escape(label, quote=True)}"' if label else "") + (f" {attrs}" if attrs else "")
    return (f'<span class="ui-dial" data-ui-dial><input type="range" name="{name}" min="{minimum:g}" max="{maximum:g}" step="{step:g}" value="{value:g}"{aria}></span>')


# --- 🗂️ Rows a person deletes (🗑️) and reorders (⬆️ ⬇️) with buttons (#269 09, 20): no swipe or drag needed, keys and taps reach every action ---
ROWS_WORDS = {"up": "Move up", "down": "Move down", "delete": "Delete", "moved": "Moved", "deleted": "Deleted"}
_ROW_KEY = re.compile(r"[A-Za-z0-9_-]+")


def rows_step(order: Any, action: str, index: int) -> list[Any]:
    """The rows' keys after one button, the steps of rows.js's ``rowsStep``: ``action`` "up", "down" or "delete" on the row at ``index``
    (from 0, top to bottom). ⬆️ on the first row and ⬇️ on the last change nothing (rows_html disables them)."""
    if not isinstance(order, (list, tuple)) or type(index) is not int or not 0 <= index < len(order):
        raise ValueError("a row step acts on one of the rows")
    out = list(order)
    if action == "delete":
        del out[index]
    elif action in ("up", "down"):
        to = index + (1 if action == "down" else -1)
        if 0 <= to < len(out):
            out[index], out[to] = out[to], out[index]
    else:
        raise ValueError('a row action is "up", "down" or "delete"')
    return out


def rows_html(items: Any, *, label: str, delete: bool = True, reorder: bool = True, words: dict[str, str] | None = None,
              id: str | None = None) -> str:
    """🗂️ A list whose rows a person deletes (🗑️, ``delete``) and moves (⬆️ ⬇️, ``reorder``) with buttons: a tap, a click or Tab and
    Enter/Space, never a swipe, a drag or a hover. ``items`` are text (escaped), or ``(key, text)`` with a ``[A-Za-z0-9_-]+`` key
    (default: the row's place from 0) that ``data-ui-row`` keeps when the row moves. ``words`` (up, down, delete, moved, deleted) are what
    the buttons say to screen readers and the tooltips, and what the live line under the list says after a change. rows.js (it binds
    itself) sends a cancelable ``ui-rows`` event (detail: {action, key, from, to, order}) before it changes anything, keeps the focus on
    the row's button (or the next row after a delete) and disables ⬆️ on the first row and ⬇️ on the last."""
    if not isinstance(items, (list, tuple)):
        raise ValueError("rows are a list of text or (key, text)")
    if not isinstance(label, str) or not label.strip():
        raise ValueError("a row list needs a label")
    if not (delete or reorder):
        raise ValueError("a row list deletes, reorders or both")
    say = {**ROWS_WORDS, **(words or {})}
    if len(say) != len(ROWS_WORDS) or not all(isinstance(v, str) and v.strip() for v in say.values()):
        raise ValueError("a row list's words are up, down, delete, moved and deleted, each some text")
    rows, keys = [], set()
    for place, item in enumerate(items):
        key, text = (str(place), item) if isinstance(item, str) else (item if isinstance(item, (list, tuple)) and len(item) == 2 else (None, None))
        if not isinstance(key, str) or not _ROW_KEY.fullmatch(key) or not isinstance(text, str) or key in keys:
            raise ValueError(f"a row is text or (key, text) with a unique [A-Za-z0-9_-]+ key: {item!r}")
        keys.add(key)
        rows.append((key, text))
    acts = (("up", "⬆️"), ("down", "⬇️")) * bool(reorder) + (("delete", "🗑️"),) * bool(delete)

    def button(act: str, glyph: str, text: str, still: bool) -> str:
        word = escape(say[act], quote=True)
        return (f'<button type="button" class="ui-row-act" data-ui-row-act="{act}" aria-label="{word}: {escape(text, quote=True)}" '
                f'title="{word}"{" disabled" if still else ""}>{glyph}</button>')

    last = len(rows) - 1
    body = "".join(f'<li class="ui-row" data-ui-row="{key}"><span class="ui-row-text">{escape(text)}</span><span class="ui-row-acts">'
                   + "".join(button(act, glyph, text, (act, i) in (("up", 0), ("down", last))) for act, glyph in acts) + "</span></li>"
                   for i, (key, text) in enumerate(rows))
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    return (f'<div class="ui-rows" data-ui-rows data-moved="{escape(say["moved"], quote=True)}" data-deleted="{escape(say["deleted"], quote=True)}"{identity}>'
            f'<ul class="ui-rows-list" aria-label="{escape(label, quote=True)}" tabindex="-1">{body}</ul>'
            '<p class="ui-rows-news" role="status" aria-live="polite" data-ui-rows-news></p></div>')


_CSS["rows.css"] = (
    "@layer components{.ui-rows-list{list-style:none;margin:0;padding:0;border:1px solid var(--ui-border);border-radius:var(--ui-radius)}"
    ".ui-row{display:flex;align-items:center;gap:8px;min-width:0;padding:4px 4px 4px 12px;border-top:1px solid var(--ui-border)}.ui-row:first-child{border-top:0}"
    ".ui-row-text{flex:1 1 auto;min-width:0;overflow-wrap:anywhere}.ui-row-acts{display:flex;flex:0 0 auto;gap:4px}"
    ".ui-row-act{display:inline-flex;align-items:center;justify-content:center;box-sizing:border-box;min-width:48px;min-height:48px;padding:0 8px;"
    "font:inherit;font-size:20px;line-height:1;color:var(--ui-fg);background:var(--ui-panel);border:1px solid var(--ui-border);border-radius:var(--ui-radius);"
    "cursor:pointer;touch-action:manipulation}.ui-row-act:disabled{opacity:.35;cursor:default}"
    ""
    ".ui-rows-news{min-height:1.5em;margin:.25rem 0;color:var(--ui-muted)}}\n")

_JS["rows.js"] = r"""/* PSWB rows (#269 09, 20): 🗑️ deletes a row, ⬆️ ⬇️ move it, all buttons (tap, click, Tab + Enter/Space), no swipe, drag or hover. rows_html builds the list; Python's rows_step is the reference for rowsStep. */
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
"""


# --- 🖼️ A fixed display area and 🧭 page controls in variants: the slide-on-a-phone parts Ironmate's slide editor drew by hand ----------------
STAGE_CSS = (
    # A stage keeps its ratio (--ui-stage-w / --ui-stage-h, which stage_html sets) and is never taller than --ui-stage-room, so the controls under
    # it stay in reach; data-ui-stage=pinned keeps it at the top while what is under it scrolls. svg, img, canvas and video children (or any child
    # marked data-ui-fill) fill it; any other child is an overlay the page places itself (a selection box in %, a badge).
    ".ui-stage{--ui-stage-w:16;--ui-stage-h:9;--ui-stage-room:64dvh;position:relative;flex:none;align-self:center;box-sizing:border-box;margin:0 auto;"
    "width:min(100%,calc(var(--ui-stage-room) * var(--ui-stage-w) / var(--ui-stage-h)));aspect-ratio:var(--ui-stage-w)/var(--ui-stage-h);"
    "overflow:hidden;background:var(--ui-panel);border:1px solid var(--ui-border)}"
    ".ui-stage[data-ui-stage=pinned]{position:sticky;top:0;z-index:1}"
    ".ui-stage>:is(svg,img,canvas,video,[data-ui-fill]){position:absolute;inset:0;width:100%;height:100%;display:block;object-fit:contain}"
    # A phone on its side: the stage may take the whole height, and the page puts its controls beside it.
    "@media(orientation:landscape) and (max-height:560px){.ui-stage{--ui-stage-room:100dvh}}")


def stage_html(trusted_html: str, *, label: str, ratio: tuple[int, int] = (16, 9), pin: bool = True, id: str | None = None) -> str:
    """🖼️ A fixed display area around trusted HTML (a slide's SVG, a canvas, a photo): it keeps ``ratio`` (width, height), is never taller than
    ``--ui-stage-room`` (64dvh; on a phone on its side, the whole height) and, with ``pin``, stays at the top while what is under it scrolls.
    svg / img / canvas / video children (or ``data-ui-fill``) fill it; other children are overlays the page places. STAGE_CSS only: no module.
    16:9 is the stylesheet's own default, so it carries no ``style`` attribute (a page whose CSP forbids inline styles can use it)."""
    w, h = ratio
    if type(w) is not int or type(h) is not int or w <= 0 or h <= 0:
        raise ValueError("a stage's ratio is two positive integers (width, height)")
    if not isinstance(label, str) or not label.strip():
        raise ValueError("a stage needs a label")
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    shape = "" if (w, h) == (16, 9) else f' style="--ui-stage-w:{w};--ui-stage-h:{h}"'
    return (f'<div class="ui-stage" role="region" aria-label="{escape(label, quote=True)}" data-ui-stage="{"pinned" if pin else "free"}"'
            f'{shape}{identity}>{trusted_html}</div>')


STATUS_CSS = (
    # One line of news about what the page just did (pinned, copied, saved) or what went wrong: it keeps one line of height
    # while empty, so what stands under it does not jump when a message lands or clears. data-ui-tone=error is the alert.
    ".ui-status{margin:.5rem 0;min-height:1.5em;color:var(--ui-fg)}"
    ".ui-status[data-ui-tone=error]{color:var(--ui-danger)}")


def status_html(text: str = "", *, tone: str = "info", id: str | None = None) -> str:
    """📣 One line that says what the page just did (pinned, copied, saved) or what went wrong: a polite live region
    (``role="status"``), or with ``tone="error"`` an alert (``role="alert"``, the danger colour). The text is data, never
    markup, and the line keeps its height while empty so the page does not jump. A page writes later messages with
    ``textContent`` on ``[data-ui-status-line]`` (ui.js ``setText`` takes a selector). STATUS_CSS only: no module.
    Pages used to each name their own (``map-status`` and the like); this is that line, generalised."""
    if not isinstance(text, str):
        raise ValueError("a status line's text is a string")
    if tone not in ("info", "error"):
        raise ValueError("a status line's tone is \"info\" or \"error\"")
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    if tone == "error":
        return f'<p class="ui-status" role="alert" data-ui-status-line data-ui-tone="error"{identity}>{escape(text)}</p>'
    return f'<p class="ui-status" role="status" aria-live="polite" data-ui-status-line{identity}>{escape(text)}</p>'


def busy_html(label: str = "読み込み中…", *, trusted_html: str = "", busy: bool = True, done: str = "", id: str | None = None) -> str:
    """⏳ A busy indicator for any part of a page (#269 04), not only the chat: a polite status line (``role="status"``) that says ``label`` while
    the work runs, beside the region it is about (``trusted_html``, optional), which carries ``aria-busy`` so a screen reader waits for it.
    The status line stands outside that region, so its words are still read. Nothing spins: the mark is a still ⏳, so there is no motion
    to reduce. busy.js turns it off and on: ``setBusy(box, on, text?)``, or a ``ui-busy`` event (``detail: {busy, text}``) on the box or inside
    it; off says ``done`` (or nothing). Text is escaped; ``trusted_html`` is the caller's markup."""
    if not all(isinstance(text, str) for text in (label, done, trusted_html)) or not label.strip():
        raise ValueError("a busy indicator needs a label, and its done text and trusted_html are strings")
    if type(busy) is not bool:
        raise ValueError("busy is a boolean")
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    return (f'<div class="ui-busy" data-ui-busy="{"on" if busy else "off"}" data-ui-busy-label="{escape(label, quote=True)}" '
            f'data-ui-busy-done="{escape(done, quote=True)}"{identity}><p class="ui-busy-status" role="status" aria-live="polite">'
            f'<span class="ui-busy-mark" aria-hidden="true"{"" if busy else " hidden"}>⏳</span><span data-ui-busy-text>{escape(label if busy else done)}</span></p>'
            f'<div class="ui-busy-body" aria-busy="{"true" if busy else "false"}" data-ui-busy-body>{trusted_html}</div></div>')


def _progress_number(value: float | int, what: str) -> str:
    """A progress number as it was given (``str``: never rounded); booleans, NaN and infinities are refused."""
    if not _finite_number(value):
        raise ValueError(f"a progress {what} is a finite number")
    return str(value)


PROGRESS_SHAPES = ("bar", "ring", "ticks", "tank", "waffle")


def progress_html(label: str, *, id: str, value: float | None = None, maximum: float = 1, shape: str = "bar", indeterminate: str = "不定") -> str:
    """📊 A progress display for any part of a page (#269 05, 投稿 2-04): a labelled native ``<progress>`` (``role="progressbar"``, whose
    value, 0 and maximum the browser reports as aria-valuenow / aria-valuemin / aria-valuemax). ``shape`` is ``bar`` (the default, a bar) or
    ``ring`` (a circle), ``ticks`` (a row of tick marks, the first ``value`` lit: 7 of 10), ``tank`` (a still liquid level in an upright tank) or
    ``waffle`` (dots in rows of ten, the first ``value`` filled: waffle_html). ``ticks`` and ``waffle`` count whole steps: the maximum is an
    integer from 1 to 100 and the value an integer; a lit mark is filled and an unlit one only outlined, so the two differ by more than colour.
    ``value=None`` is indeterminate (no value: the work has no known end); otherwise 0 <= value <= maximum, and
    "value / maximum" is written beside it exactly as given (never rounded or turned into a percentage), so the amount is not the bar's
    length or the ring's arc alone. Nothing moves over time (an indeterminate bar is still stripes; an indeterminate ring is a still dashed ring with ``indeterminate`` (default 不定) beside it, not a partial arc).
    busy.js updates it: ``setProgress(box, value, maximum?)``, or a ``ui-progress`` event (``detail: {value, max}``)."""
    identity = _element_id(id)
    if not isinstance(label, str) or not label.strip():
        raise ValueError("a progress bar needs a label")
    if shape not in PROGRESS_SHAPES:
        raise ValueError(f"a progress shape is one of {', '.join(PROGRESS_SHAPES)}")
    if not isinstance(indeterminate, str) or not indeterminate.strip():
        raise ValueError("an indeterminate label is some text")
    top = _progress_number(maximum, "maximum")
    if maximum <= 0:
        raise ValueError("a progress maximum is above 0")
    shown = "" if value is None else _progress_number(value, "value")
    if value is not None and not 0 <= value <= maximum:
        raise ValueError("a progress value is between 0 and the maximum")
    if shape in ("ticks", "waffle") and (type(maximum) is not int or maximum > 100 or value is not None and type(value) is not int):
        raise ValueError("ticks and a waffle count whole steps: an integer maximum from 1 to 100 and an integer value")
    text = f"{shown} / {top}" if shown else ""
    attrs = f' max="{top}"' + (f' value="{shown}"' if shown else "")
    bar = f'<progress class="ui-progress-bar" id="{identity}"{attrs}>{text}</progress>'
    out = f'<output class="ui-progress-text" for="{identity}" aria-hidden="true">{text}</output>'
    if shape == "bar":
        return (f'<div class="ui-progress" data-ui-progress><label for="{identity}">{escape(label)}</label>{bar}{out}</div>')
    if shape == "ring":
        # pathLength is the maximum as given, so the arc uses the same numbers and is never turned into a percentage.
        length, dash = ("24", "1 1") if value is None else (top, f"{shown} {top}")
        face = (f'<div class="ui-progress-ring-face">{bar}'
                f'<svg class="ui-progress-ring-svg" viewBox="0 0 36 36" aria-hidden="true" focusable="false">'
                f'<circle class="ui-progress-ring-track" cx="18" cy="18" r="14"/>'
                f'<circle class="ui-progress-ring-value" cx="18" cy="18" r="14" pathLength="{length}" '
                f'stroke-dasharray="{dash}" transform="rotate(-90 18 18)"/></svg></div>')
    elif shape == "tank":
        # 🫙 The viewBox is as tall as the maximum and the level as tall as the value, both as given (flipped, so it stands on the floor).
        face = (f'<div class="ui-progress-face">{bar}<svg class="ui-progress-tank" viewBox="0 0 1 {top}" preserveAspectRatio="none" aria-hidden="true" '
                f'focusable="false"><g transform="matrix(1 0 0 -1 0 {top})"><rect class="ui-progress-tank-fill" data-ui-progress-tank x="0" y="0" '
                f'width="1" height="{shown or 0}"/></g></svg></div>')
    else:
        lit = value or 0
        face = (f'<div class="ui-progress-face">{bar}<span class="ui-progress-dots" data-ui-progress-dots aria-hidden="true">'
                + "".join('<i class="ui-progress-dot" data-on></i>' if n < lit else '<i class="ui-progress-dot"></i>' for n in range(maximum))
                + "</span></div>")
    waiting = escape(indeterminate, quote=True)
    face_out = f'<output class="ui-progress-text" for="{identity}" aria-hidden="true">{text if shown else waiting}</output>'
    return (f'<div class="ui-progress" data-ui-progress data-ui-progress-shape="{shape}" '
            f'data-ui-progress-indeterminate="{escape(indeterminate, quote=True)}">'
            f'<label for="{identity}">{escape(label)}</label>{face}{face_out}</div>')


def waffle_html(label: str, *, id: str, value: int | None = None, maximum: int = 100, indeterminate: str = "不定") -> str:
    """🧇 A waffle: ``value`` of ``maximum`` (default 100, so 10x10) as dots in rows of ten, the first ``value`` filled (72 of 100), with
    "value / maximum" beside it as given. It is progress_html(shape="waffle"): the same labelled native ``<progress>`` for the accessibility tree,
    busy.js's ``setProgress`` and ``ui-progress`` update it. Whole steps only (an integer maximum from 1 to 100). Still: nothing moves."""
    return progress_html(label, id=id, value=value, maximum=maximum, shape="waffle", indeterminate=indeterminate)


_CSS["busy.css"] = (
    # ⏳ busy_html and 📊 progress_html: still marks only (no spin, no moving stripes), so there is nothing for prefers-reduced-motion to stop.
    "@layer components{.ui-busy-status{display:flex;align-items:center;gap:.5em;min-height:1.5em;margin:.5rem 0;color:var(--ui-fg)}"
    ".ui-busy-mark[hidden]{display:none}"
    ".ui-progress{display:grid;grid-template-columns:minmax(0,1fr) auto;align-items:center;gap:4px 8px;margin:.5rem 0;max-width:100%}"
    ".ui-progress>label{grid-column:1/-1}.ui-progress-text{min-width:3em;text-align:end;color:var(--ui-muted);font-variant-numeric:tabular-nums}"
    ".ui-progress-bar{appearance:none;-webkit-appearance:none;width:100%;min-width:0;height:12px;margin:0;border:1px solid var(--ui-muted);"
    "border-radius:6px;background:var(--ui-panel);color:var(--ui-accent);overflow:hidden}"
    ".ui-progress-bar::-webkit-progress-bar{background:transparent}.ui-progress-bar::-webkit-progress-value{background:var(--ui-accent)}"
    ".ui-progress-bar::-moz-progress-bar{background:var(--ui-accent)}"
    ".ui-progress-bar:indeterminate{background:repeating-linear-gradient(135deg,var(--ui-panel) 0 6px,var(--ui-muted) 6px 9px)}"
    ".ui-progress-bar:indeterminate::-moz-progress-bar{animation:none;background:transparent}"
    ".ui-progress-ring-face{position:relative;width:48px;height:48px;justify-self:start}.ui-progress[data-ui-progress-shape] .ui-progress-bar{position:absolute;width:1px;height:1px;margin:-1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap;border:0;appearance:none;-webkit-appearance:none}.ui-progress-ring-svg{display:block;width:48px;height:48px}.ui-progress-ring-track,.ui-progress-ring-value{fill:none;stroke-width:4}.ui-progress-ring-track{stroke:var(--ui-border)}.ui-progress-ring-value{stroke:var(--ui-accent)}"
    # 📏 ticks, 🧇 waffle and 🫙 tank: a lit mark is filled, an unlit one outlined; the tank's level is an SVG rect. Still, like the rest.
    ".ui-progress-face{position:relative;justify-self:start;min-width:0;max-width:100%}"
    ".ui-progress-dots{display:flex;flex-wrap:wrap;gap:3px}"
    ".ui-progress-dot{display:block;box-sizing:border-box;width:8px;height:20px;border:1px solid var(--ui-muted);border-radius:2px;background:transparent}"
    ".ui-progress-dot[data-on]{background:var(--ui-accent);border-color:var(--ui-accent)}"
    ".ui-progress[data-ui-progress-shape=waffle] .ui-progress-dots{display:grid;grid-template-columns:repeat(10,14px)}"
    ".ui-progress[data-ui-progress-shape=waffle] .ui-progress-dot{width:14px;height:14px;border-radius:50%}"
    ".ui-progress-tank{display:block;box-sizing:border-box;width:40px;height:96px;border:2px solid var(--ui-muted);border-radius:4px 4px 8px 8px;background:var(--ui-panel)}"
    ".ui-progress-tank-fill{fill:var(--ui-accent)}"
    "@media(forced-colors:active){.ui-progress-bar{border-color:CanvasText}.ui-progress-ring-track{stroke:GrayText}.ui-progress-ring-value{stroke:Highlight}"
    ".ui-progress-dot{forced-color-adjust:none;border-color:CanvasText;background:Canvas}.ui-progress-dot[data-on]{background:Highlight;border-color:Highlight}"
    ".ui-progress-tank{border-color:CanvasText}.ui-progress-tank-fill{fill:Highlight}}}\n")

_JS["busy.js"] = r"""/* ⏳ busy_html and 📊 progress_html (#269 04/05, 投稿 2-04): setBusy and setProgress, and the ui-busy / ui-progress events for pages that do not import
   this module (dispatch one on the box or inside it). Numbers are written as given, never rounded. A ring (data-ui-progress-shape=ring) keeps the
   same numbers on its arc (pathLength is the maximum). Nothing stored or sent. */
export function setBusy(box,on,text){
  const body=box.querySelector("[data-ui-busy-body]"),line=box.querySelector("[data-ui-busy-text]"),mark=box.querySelector(".ui-busy-mark");
  box.dataset.uiBusy=on?"on":"off";
  body.setAttribute("aria-busy",on?"true":"false");
  mark.hidden=!on;
  line.textContent=typeof text==="string"?text:(on?box.dataset.uiBusyLabel:box.dataset.uiBusyDone);
  return box;
}
function paintRing(box){
  const arc=box.querySelector(".ui-progress-ring-value");
  if(!arc)return;
  const bar=box.querySelector("progress");
  if(!bar.hasAttribute("value")){arc.setAttribute("pathLength","24");arc.setAttribute("stroke-dasharray","1 1");return}
  const top=bar.max;
  arc.setAttribute("pathLength",String(top));
  arc.setAttribute("stroke-dasharray",`${bar.value} ${top}`);
}
/* 📏🧇 ticks and a waffle: one mark per whole step (made or dropped when the maximum changes), the first value lit. */
function paintDots(box){
  const dots=box.querySelector("[data-ui-progress-dots]");
  if(!dots)return;
  const bar=box.querySelector("progress"),lit=bar.hasAttribute("value")?bar.value:0;
  while(dots.children.length<bar.max)dots.append(Object.assign(document.createElement("i"),{className:"ui-progress-dot"}));
  while(dots.children.length>bar.max)dots.lastElementChild.remove();
  for(const [n,dot] of [...dots.children].entries())dot.toggleAttribute("data-on",n<lit);
}
/* 🫙 the tank: the viewBox as tall as the maximum and the level as tall as the value, as given. */
function paintTank(box){
  const level=box.querySelector("[data-ui-progress-tank]");
  if(!level)return;
  const bar=box.querySelector("progress");
  level.ownerSVGElement.setAttribute("viewBox",`0 0 1 ${bar.max}`);
  level.parentNode.setAttribute("transform",`matrix(1 0 0 -1 0 ${bar.max})`);
  level.setAttribute("height",bar.hasAttribute("value")?String(bar.value):"0");
}
function paint(box){paintRing(box);paintDots(box);paintTank(box)}
export function setProgress(box,value,max){
  const bar=box.querySelector("progress"),out=box.querySelector("output"),whole=box.querySelector("[data-ui-progress-dots]");
  if(max!==undefined){
    if(!Number.isFinite(max)||max<=0)throw new RangeError("a progress maximum is a finite number above 0");
    if(whole&&!(Number.isInteger(max)&&max<=100))throw new RangeError("ticks and a waffle count 1 to 100 whole steps");
    bar.max=max;
  }
  if(value===null||value===undefined){bar.removeAttribute("value");bar.textContent="";out.textContent=box.hasAttribute("data-ui-progress-shape")?box.getAttribute("data-ui-progress-indeterminate"):"";paint(box);return box}
  if(!Number.isFinite(value)||value<0||value>bar.max)throw new RangeError("a progress value is between 0 and the maximum");
  if(whole&&!Number.isInteger(value))throw new RangeError("ticks and a waffle light whole steps");
  bar.value=value;
  out.textContent=bar.textContent=`${value} / ${bar.max}`;
  paint(box);
  return box;
}

if(typeof document!=="undefined"){
  document.addEventListener("ui-busy",event=>{const box=event.target.closest("[data-ui-busy]");if(box)setBusy(box,Boolean(event.detail&&event.detail.busy),event.detail&&event.detail.text)});
  document.addEventListener("ui-progress",event=>{const box=event.target.closest("[data-ui-progress]");if(box)setProgress(box,event.detail&&event.detail.value,event.detail&&event.detail.max)});
}
"""


def notice_html(text: str, *, label: str = "Notice", tone: str = "info", href: str | None = None, link_label: str = "Details",
                pinned: bool = False, id: str | None = None) -> str:
    """📣 A notice band (#269 投稿3-19): a bold ``label``, the ``text`` and, with ``href`` (a relative path or an http(s) address), a link
    ``link_label`` at least 44px tall to tap. It stands still — no marquee, no scrolling text: the text wraps onto more lines on a narrow
    screen. ``tone="warn"`` takes the danger colour instead of the accent; ``pinned`` keeps the band at the bottom of the window while the
    page scrolls. A ``region`` named by the label; everything is escaped. CSS only (notice.css)."""
    if tone not in ("info", "warn"):
        raise ValueError('a notice tone is "info" or "warn"')
    if not isinstance(text, str) or not text.strip():
        raise ValueError("a notice text is nonempty text")
    if not isinstance(label, str) or not label.strip():
        raise ValueError("a notice label is nonempty text")
    if href is not None and (not isinstance(link_label, str) or not link_label.strip()):
        raise ValueError("a notice link needs a nonempty link_label")
    if type(pinned) is not bool:
        raise ValueError("pinned is True or False")
    link = "" if href is None else f'<a class="ui-notice-link" href="{escape(_door_href(href), quote=True)}">{escape(link_label)}</a>'
    attrs = ("" if id is None else f' id="{_element_id(id)}"') + (' data-ui-tone="warn"' if tone == "warn" else "") + (" data-ui-pinned" if pinned else "")
    return (f'<section class="ui-notice" role="region" aria-label="{escape(label, quote=True)}"{attrs}>'
            f'<strong class="ui-notice-label">{escape(label)}</strong><span class="ui-notice-text">{escape(text)}</span>{link}</section>')


_CSS["notice.css"] = (
    "@layer components{.ui-notice{--ui-notice:var(--ui-accent);display:flex;flex-wrap:wrap;align-items:center;gap:.25rem .75rem;"
    "background:color-mix(in srgb,var(--ui-notice) 14%,var(--ui-bg));border:solid var(--ui-notice);border-width:2px 0;padding:.5rem 1rem;"
    "margin:1rem 0;overflow-wrap:anywhere}.ui-notice[data-ui-tone=warn]{--ui-notice:var(--ui-danger)}"
    ".ui-notice[data-ui-pinned]{position:sticky;bottom:0}.ui-notice-text{flex:1 1 12rem;min-width:0}"
    ".ui-notice-link{display:inline-flex;align-items:center;min-height:44px;min-width:44px;padding:0 .5rem;font-weight:600}"
    ".ui-notice-link:focus-visible{outline:3px solid var(--ui-fg);outline-offset:2px}}\n")


# One row per part of a pager: (part, emoji, action, the variants that show it), in the order they stand. Every variant is in the markup and the
# stylesheet shows one, so setting data-ui-pager switches it with no reload: ⬅️ 1/N ➡️ (arrows), ⏮️ ⬅️ 1/N ➡️ ⏭️ (ends), a cross-key with
# ⬆️ first and ⬇️ last around 1/N (dpad), one ● per page (dots), a range (slider) or a rotary dial (dial, turned by dial.js). A new variant is a word.
PAGER_PARTS = (("up", "⬆️", "first", "dpad"), ("first", "⏮️", "first", "ends"), ("prev", "⬅️", "prev", "arrows ends dpad"),
               ("dots", "", "", "dots"), ("slider", "", "", "slider"), ("dial", "", "", "dial"),
               ("page", "", "", "arrows ends dpad dots slider dial"), ("next", "➡️", "next", "arrows ends dpad"),
               ("last", "⏭️", "last", "ends"), ("down", "⬇️", "last", "dpad"))


def pager_variants() -> tuple[str, ...]:
    """The pager's variants, in the order PAGER_PARTS first names them (for a page that cycles through them, or a test that tries each)."""
    return tuple(dict.fromkeys(v for *_, shows in PAGER_PARTS for v in shows.split()))


def pager_index(index: int, count: int, action: str | int, *, wrap: bool = False) -> int:
    """The page a pager goes to, the steps of pager.js's ``pagerIndex``: ``action`` is "first", "prev", "next", "last" or a page number from 0,
    kept within the ``count`` pages; with ``wrap``, ⬅️ on the first page goes to the last and ➡️ on the last to the first."""
    last = max(0, count - 1)
    if type(action) is int:
        return min(last, max(0, action))
    if action in ("first", "last"):
        return 0 if action == "first" else last
    if action not in ("prev", "next"):
        raise ValueError(f"unknown pager action: {action}")
    target = index + (1 if action == "next" else -1)
    return target % count if wrap and count > 0 else min(last, max(0, target))


def pager_html(count: int, *, variant: str = "arrows", index: int = 0, label: str = "Pages", words: dict[str, str] | None = None,
               wrap: bool = False, keys: bool = False, id: str | None = None) -> str:
    """🧭 Page controls over ``count`` pages, showing ``variant`` (one of pager_variants()). The faces are emoji; ``words`` (first, prev, next,
    last, page) are what screen readers and the tooltips say. pager.js keeps n/N, the ends, the dots and the ranges in step and sends ``ui-pager``
    (detail: {index, count}) when the page changes; ``pagerSet(el, index, count)`` follows a change the page made itself (a page added).
    ``keys`` also takes ←/→/Home/End anywhere on the page but in a text field. A tap does not take the focus, so a text field being typed in
    keeps it and the layout does not move under the finger."""
    if type(count) is not int or count < 1 or type(index) is not int or not 0 <= index < count:
        raise ValueError("a pager has at least one page and starts on one of them")
    if variant not in pager_variants():
        raise ValueError(f"a pager variant is one of {', '.join(pager_variants())}")
    if not isinstance(label, str) or not label.strip():
        raise ValueError("a pager needs a label")
    say = {"first": "First page", "prev": "Previous page", "next": "Next page", "last": "Last page", "page": "Page", **(words or {})}
    if len(say) != 5 or not all(isinstance(v, str) and v.strip() for v in say.values()):
        raise ValueError("a pager's words are first, prev, next, last and page, each some text")
    page, top = escape(say["page"], quote=True), max(2, count)                     # a range needs two ends; one page disables it

    def part(name: str, glyph: str, action: str, shows: str) -> str:
        tag = f'data-ui-pager-part="{name}" data-ui-pager-in="{shows}"'
        if action:
            word, still = escape(say[action], quote=True), pager_index(index, count, action, wrap=wrap) == index
            return f'<button type="button" {tag} data-ui-pager-go="{action}" aria-label="{word}" title="{word}"{" disabled" if still else ""}>{glyph}</button>'
        if name == "page":
            return f'<output {tag} aria-live="polite">{index + 1}/{count}</output>'
        if name == "dots":
            return (f'<span {tag} data-ui-pager-word="{page}">' + "".join(
                f'<button type="button" data-ui-pager-to="{i}" aria-label="{page} {i + 1}" title="{page} {i + 1}"'
                + (' aria-current="page">●' if i == index else ">○") + "</button>" for i in range(count)) + "</span>")
        off = " disabled" if count < 2 else ""
        if name == "slider":
            return f'<input type="range" {tag} min="1" max="{top}" step="1" value="{index + 1}" aria-label="{page}"{off}>'
        return f'<span {tag}>{dial_html("page", minimum=1, maximum=top, value=index + 1, label=say["page"], attrs=off.strip())}</span>'

    flags = (" data-ui-pager-wrap" if wrap else "") + (" data-ui-pager-keys" if keys else "")
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    return (f'<div class="ui-pager" role="group" aria-label="{escape(label, quote=True)}" data-ui-pager="{variant}" data-ui-pager-index="{index}" '
            f'data-ui-pager-count="{count}"{flags}{identity}>' + "".join(part(*row) for row in PAGER_PARTS) + "</div>")


PAGER_CSS = (
    ".ui-pager{display:inline-flex;flex-wrap:wrap;align-items:center;justify-content:center;gap:8px;max-width:100%}"
    ".ui-pager button{box-sizing:border-box;min-width:48px;min-height:48px;padding:0 8px;font-size:24px;line-height:1;color:var(--ui-fg);"
    "background:var(--ui-panel);border:1px solid var(--ui-border);border-radius:var(--ui-radius);cursor:pointer;touch-action:manipulation}"
    ".ui-pager button:disabled{opacity:.32;cursor:default}"
    ".ui-pager output{min-width:48px;text-align:center;font-weight:700;font-variant-numeric:tabular-nums}"
    ".ui-pager>[data-ui-pager-part=dots]{display:flex;flex-wrap:wrap;justify-content:center;gap:8px;max-width:100%}"
    ".ui-pager>[data-ui-pager-part=dots] button{min-width:32px;min-height:32px;padding:0;font-size:16px;color:var(--ui-accent)}"
    ".ui-pager>input[type=range]{width:160px;max-width:100%;min-height:48px;margin:0;accent-color:var(--ui-accent)}"
    # The cross-key: a 3×3 grid with n/N in the middle.
    ".ui-pager[data-ui-pager=dpad]{display:inline-grid;grid-template-columns:repeat(3,48px);grid-template-rows:repeat(3,48px)}"
    "[data-ui-pager=dpad]>[data-ui-pager-part=up]{grid-area:1/2}[data-ui-pager=dpad]>[data-ui-pager-part=prev]{grid-area:2/1}"
    "[data-ui-pager=dpad]>[data-ui-pager-part=page]{grid-area:2/2;place-self:center}[data-ui-pager=dpad]>[data-ui-pager-part=next]{grid-area:2/3}"
    "[data-ui-pager=dpad]>[data-ui-pager-part=down]{grid-area:3/2}"
    # Each variant hides the parts it does not show (one selector per word in PAGER_PARTS).
    + ",".join(f".ui-pager[data-ui-pager={v}]>:not([data-ui-pager-in~={v}])" for v in pager_variants()) + "{display:none}")

PAGER_JS = r"""/* 🧭 Page controls (pager_html): every variant is in the markup and the stylesheet shows one, so data-ui-pager switches it with no reload.
 pagerIndex takes pager_index's steps; a change sends ui-pager {index, count}; pagerSet(el, index, count) follows a change the page made itself. */
export function pagerIndex(index,count,action,wrap=false){const last=Math.max(0,count-1);
 if(typeof action==="number")return Math.min(last,Math.max(0,Math.trunc(action)));
 if(action==="first"||action==="last")return action==="first"?0:last;
 if(action!=="prev"&&action!=="next")throw Error("unknown pager action: "+action);
 const target=index+(action==="next"?1:-1);return wrap&&count>0?((target%count)+count)%count:Math.min(last,Math.max(0,target))}
export function pagerSet(el,index=Number(el.dataset.uiPagerIndex)||0,count=Number(el.dataset.uiPagerCount)||1){
 count=Math.max(1,Math.trunc(count));index=pagerIndex(0,count,index);const wrap="uiPagerWrap"in el.dataset;el.dataset.uiPagerIndex=index;el.dataset.uiPagerCount=count;
 for(const b of el.querySelectorAll("[data-ui-pager-go]"))b.disabled=pagerIndex(index,count,b.dataset.uiPagerGo,wrap)===index;
 for(const o of el.querySelectorAll('output[data-ui-pager-part="page"]'))o.textContent=`${index+1}/${count}`;
 for(const dots of el.querySelectorAll('[data-ui-pager-part="dots"]')){const word=dots.dataset.uiPagerWord||"Page";
  while(dots.children.length<count)dots.append(Object.assign(document.createElement("button"),{type:"button"}));
  while(dots.children.length>count)dots.lastElementChild.remove();
  [...dots.children].forEach((d,i)=>{d.dataset.uiPagerTo=i;d.textContent=i===index?"●":"○";d.title=`${word} ${i+1}`;d.setAttribute("aria-label",d.title);
   i===index?d.setAttribute("aria-current","page"):d.removeAttribute("aria-current")})}
 for(const r of el.querySelectorAll('input[type="range"]')){r.max=Math.max(2,count);r.disabled=count<2;
  if(r.value!==String(index+1)){r.value=index+1;r.dispatchEvent(new Event("input"))}}}
export function bindPager(root=document){
 for(const el of root.querySelectorAll("[data-ui-pager]")){if("uiPagerBound"in el.dataset)continue;el.dataset.uiPagerBound="";
  const go=action=>{const index=Number(el.dataset.uiPagerIndex)||0,count=Number(el.dataset.uiPagerCount)||1,next=pagerIndex(index,count,action,"uiPagerWrap"in el.dataset);
   pagerSet(el,next,count);if(next!==index)el.dispatchEvent(new CustomEvent("ui-pager",{bubbles:true,detail:{index:next,count}}))};
  el.addEventListener("pointerdown",e=>{if(e.target.closest("button"))e.preventDefault()});
  el.addEventListener("click",e=>{const b=e.target.closest("[data-ui-pager-go],[data-ui-pager-to]");if(b&&!b.disabled)go(b.dataset.uiPagerGo??Number(b.dataset.uiPagerTo))});
  el.addEventListener("input",e=>{if(e.target.type==="range")go(Number(e.target.value)-1)});
  if("uiPagerKeys"in el.dataset)document.addEventListener("keydown",e=>{const action={ArrowLeft:"prev",ArrowRight:"next",Home:"first",End:"last"}[e.key];
   if(!action||e.defaultPrevented||e.altKey||e.ctrlKey||e.metaKey||!el.isConnected||e.target.closest?.("input,textarea,select,[contenteditable]"))return;e.preventDefault();go(action)});
  pagerSet(el)}}
if(typeof document!=="undefined")bindPager();
"""
_CSS["stage.css"] = "@layer components{" + STAGE_CSS + "}"
_CSS["status.css"] = "@layer components{" + STATUS_CSS + "}"
_CSS["pager.css"] = "@layer components{" + PAGER_CSS + "}"


# --- 🎠 An image slider (#269 12): ⬅️ ➡️ and one dot per slide, a swipe on a touch screen and ←/→/Home/End; pager_index is the reference ---
CAROUSEL_WORDS = {"prev": "Previous slide", "next": "Next slide", "slide": "Slide", "slides": "Slides"}


def carousel_html(slides: Any, *, label: str, index: int = 0, wrap: bool = False, words: dict[str, str] | None = None,
                  id: str | None = None, shelf: bool = False) -> str:
    """🎠 An image slider: one slide shown at a time, ⬅️ ➡️ and a dot per slide (●, the current one with ``aria-current``) under it,
    and ``n/N``. ``slides`` are ``{"src", "alt", "caption"?}`` (``src`` a relative path or an http(s) address); ``index`` is the first
    one shown and ``wrap`` lets ⬅️ on the first go to the last. carousel.js (it binds itself) also takes a horizontal swipe of 48px on the
    slide (a finger or a pen; the page still scrolls up and down) and ←/→/Home/End while the focus is in the slider, and sends
    ``ui-carousel`` (detail: {index, count}). The steps are pager_index's. ``words`` (prev, next, slide, slides) are what screen
    readers and the tooltips say. No motion: a slide replaces the last one.

    🎮 ``shelf=True`` is the other kind: every slide shown side by side as a handheld game console (✚ a pad, its screen, ●● keys,
    its name and a line under it) in one row the page swipes and scrolls sideways, each console a link to its own page. Its slides
    are ``{"title", "href", "text"?, "emoji"?, "src"?}`` (the screen shows ``src``, an image, else ``emoji``, else 🎮); only
    ``label`` and ``id`` apply. Plain HTML and CSS (scroll-snap), no script: a list of links any page reads as one, each said as its
    emoji and name (✚ and ●● are hidden from screen readers and 🚪 ``page_doors``), with ``text`` under the console, outside it."""
    if not isinstance(slides, (list, tuple)) or not slides:
        raise ValueError("a carousel has at least one slide")
    if shelf:
        return _console_shelf(slides, label=label, id=id)
    if type(index) is not int or not 0 <= index < len(slides):
        raise ValueError("a carousel starts on one of its slides")
    if not isinstance(label, str) or not label.strip():
        raise ValueError("a carousel needs a label")
    say = {**CAROUSEL_WORDS, **(words or {})}
    if len(say) != len(CAROUSEL_WORDS) or not all(isinstance(v, str) and v.strip() for v in say.values()):
        raise ValueError("a carousel's words are prev, next, slide and slides, each some text")
    count, figures = len(slides), []
    for i, slide in enumerate(slides):
        if not isinstance(slide, dict) or set(slide) - {"src", "alt", "caption"} or not isinstance(slide.get("alt"), str) \
                or not isinstance(slide.get("caption", ""), str):
            raise ValueError(f"a slide is {{src, alt, caption?}} with text alt and caption: {slide!r}")
        caption = f'<figcaption>{escape(slide["caption"])}</figcaption>' if slide.get("caption") else ""
        figures.append(f'<figure class="ui-carousel-slide" role="group" aria-roledescription="slide" aria-label="{i + 1} / {count}" data-ui-slide'
                       f'{"" if i == index else " hidden"}><img src="{escape(_door_href(slide.get("src")), quote=True)}" alt="{escape(slide["alt"], quote=True)}">'
                       f"{caption}</figure>")
    slide_word = escape(say["slide"], quote=True)

    def go(action: str, glyph: str) -> str:
        word, still = escape(say[action], quote=True), pager_index(index, count, action, wrap=wrap) == index
        return (f'<button type="button" class="ui-carousel-go" data-ui-carousel-go="{action}" aria-label="{word}" title="{word}"'
                f'{" disabled" if still else ""}>{glyph}</button>')

    dots = "".join(f'<button type="button" class="ui-carousel-dot" data-ui-carousel-to="{i}" aria-label="{slide_word} {i + 1}" title="{slide_word} {i + 1}"'
                   + (' aria-current="true">●' if i == index else ">○") + "</button>" for i in range(count))
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    return (f'<section class="ui-carousel" aria-roledescription="carousel" aria-label="{escape(label, quote=True)}" tabindex="0" data-ui-carousel'
            f'{" data-ui-carousel-wrap" if wrap else ""}{identity}><div class="ui-carousel-slides">{"".join(figures)}</div>'
            f'<div class="ui-carousel-bar">{go("prev", "⬅️")}<span class="ui-carousel-dots" role="group" aria-label="{escape(say["slides"], quote=True)}">{dots}</span>'
            f'{go("next", "➡️")}<output class="ui-carousel-at" aria-live="polite">{index + 1}/{count}</output></div></section>')


def _console_shelf(cards: Any, *, label: str, id: str | None) -> str:
    """🎮 carousel_html(shelf=True): one ``<li>`` per console in a ``<ul>`` the page scrolls sideways."""
    if not isinstance(label, str) or not label.strip():
        raise ValueError("a carousel needs a label")
    rows = []
    for card in cards:
        if not isinstance(card, dict) or set(card) - {"title", "href", "text", "emoji", "src"} \
                or not all(isinstance(card.get(k, ""), str) for k in ("title", "href", "text", "emoji", "src")) \
                or not card.get("title", "").strip() or not card.get("href", "").strip():
            raise ValueError(f"a console is {{title, href, text?, emoji?, src?}}, each some text: {card!r}")
        screen = (f'<img src="{escape(_door_href(card["src"]), quote=True)}" alt="" width="144" height="96" loading="lazy" decoding="async">'
                  if card.get("src") else escape(card.get("emoji") or "🎮"))   # 📐 an image sized as the screen's inner box: no shift as it loads
        text = f'<small class="ui-console-text">{escape(card["text"])}</small>' if card.get("text") else ""
        rows.append(f'<li><a class="ui-console" href="{escape(_door_href(card["href"]), quote=True)}">'
                    f'<span class="ui-console-pad" aria-hidden="true">✚</span><span class="ui-console-screen">{screen}</span> '
                    f'<span class="ui-console-keys" aria-hidden="true">●●</span><strong class="ui-console-name">{escape(card["title"])}</strong></a>{text}</li>')
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    return (f'<section class="ui-carousel ui-shelf" aria-label="{escape(label, quote=True)}"{identity}>'
            f'<ul class="ui-shelf-row">{"".join(rows)}</ul></section>')


_CSS["carousel.css"] = (
    "@layer components{.ui-carousel{max-width:100%;margin:var(--ui-space) 0}"
    ".ui-carousel-slides{touch-action:pan-y;user-select:none}.ui-carousel-slide{margin:0}.ui-carousel-slide[hidden]{display:none}"
    ".ui-carousel-slide img{display:block;width:100%;max-height:70vh;max-height:70dvh;object-fit:contain;-webkit-user-drag:none}"
    ".ui-carousel-slide figcaption{margin-top:.25rem;color:var(--ui-muted);overflow-wrap:anywhere}"
    ".ui-carousel-bar{display:flex;align-items:center;justify-content:center;gap:8px;margin-top:8px}"
    ".ui-carousel-dots{display:flex;flex-wrap:wrap;justify-content:center;gap:0}"
    ".ui-carousel-go,.ui-carousel-dot{display:inline-flex;align-items:center;justify-content:center;box-sizing:border-box;min-width:44px;min-height:44px;"
    "padding:0 6px;font:inherit;line-height:1;color:var(--ui-fg);background:transparent;border:1px solid transparent;border-radius:var(--ui-radius);"
    "cursor:pointer;touch-action:manipulation}.ui-carousel-go{font-size:22px;background:var(--ui-panel);border-color:var(--ui-border)}"
    ".ui-carousel-dot{font-size:16px;color:var(--ui-muted)}.ui-carousel-dot[aria-current]{color:var(--ui-accent)}"
    ".ui-carousel-go:disabled{opacity:.35;cursor:default}"
    ".ui-carousel-at{min-width:3em;text-align:center;color:var(--ui-muted)}"
    ".ui-shelf-row{display:flex;gap:16px;margin:0;padding:8px 0 16px;list-style:none;overflow-x:auto;overscroll-behavior-x:contain;"
    "scroll-snap-type:x mandatory;scroll-padding-inline:8px}.ui-shelf-row>li{display:grid;grid-template-rows:1fr;justify-items:center;gap:8px;flex:0 0 auto;width:256px;scroll-snap-align:start}"
    ".ui-console{display:grid;grid-template-columns:32px 160px 32px;grid-template-areas:'pad screen keys' 'name name name';"
    "align-items:center;gap:8px;box-sizing:border-box;width:256px;padding:16px 8px;border-radius:24px;color:var(--ui-fg);text-decoration:none;"
    "background:color-mix(in srgb,var(--ui-accent) 24%,var(--ui-panel));border:1px solid var(--ui-border)}"
    ".ui-console:focus-visible{border-color:var(--ui-accent)}"
    ".ui-console-pad{grid-area:pad;font-size:24px;text-align:center;color:var(--ui-muted)}"
    ".ui-console-keys{grid-area:keys;font-size:16px;letter-spacing:-2px;text-align:center;color:var(--ui-accent)}"
    ".ui-console-screen{grid-area:screen;display:grid;place-items:center;height:112px;overflow:hidden;font-size:48px;line-height:1;"
    "background:var(--ui-bg);border-radius:8px;border:8px solid color-mix(in srgb,var(--ui-fg) 24%,var(--ui-bg))}"
    ".ui-console-screen img{width:100%;height:100%;object-fit:cover}"
    ".ui-console-name{grid-area:name;text-align:center;overflow-wrap:anywhere}"
    ".ui-console-text{text-align:center;color:var(--ui-muted);overflow-wrap:anywhere}}\n")

_JS["carousel.js"] = r"""/* PSWB carousel (#269 12): ⬅️ ➡️, a dot per slide, a 48px horizontal swipe (finger or pen) and ←/→/Home/End in the slider; one slide shown, no motion. carousel_html builds it; Python's pager_index is the reference for carouselIndex. */
export function carouselIndex(index,count,action,wrap=false){
  const last=Math.max(0,count-1);
  if(Number.isInteger(action))return Math.min(last,Math.max(0,action));
  if(action==="first"||action==="last")return action==="first"?0:last;
  if(action!=="prev"&&action!=="next")throw new RangeError(`unknown carousel action: ${action}`);
  const target=index+(action==="next"?1:-1);
  return wrap&&count>0?((target%count)+count)%count:Math.min(last,Math.max(0,target));
}
/* Show slide `to` of root (a step word or a number from 0): the dots, ⬅️ ➡️, n/N and ui-carousel follow. Returns the slide shown. */
export function showSlide(root,to){
  const slides=[...root.querySelectorAll("[data-ui-slide]")],dots=[...root.querySelectorAll("[data-ui-carousel-to]")],count=slides.length;
  const wrap=root.hasAttribute("data-ui-carousel-wrap"),from=slides.findIndex(s=>!s.hidden),at=carouselIndex(from,count,to,wrap);
  slides.forEach((s,i)=>{s.hidden=i!==at});
  dots.forEach((d,i)=>{d.textContent=i===at?"●":"○";if(i===at)d.setAttribute("aria-current","true");else d.removeAttribute("aria-current")});
  for(const b of root.querySelectorAll("[data-ui-carousel-go]"))b.disabled=carouselIndex(at,count,b.dataset.uiCarouselGo,wrap)===at;
  root.querySelector(".ui-carousel-at").textContent=`${at+1}/${count}`;
  if(at!==from)root.dispatchEvent(new CustomEvent("ui-carousel",{bubbles:true,detail:{index:at,count}}));
  return at;
}
const KEYS={ArrowLeft:"prev",ArrowRight:"next",Home:"first",End:"last"};
export function bindCarousel(root=document){
  for(const el of root.querySelectorAll("[data-ui-carousel]")){
    if(!once("carousel",el))continue;
    el.addEventListener("click",event=>{
      const button=event.target.closest("[data-ui-carousel-go],[data-ui-carousel-to]");
      if(!button)return;
      showSlide(el,button.dataset.uiCarouselGo||Number(button.dataset.uiCarouselTo));
      if(button.disabled)el.focus();                     // ⬅️ or ➡️ turned off under the focus: the slider keeps it, so the keys still work
    });
    el.addEventListener("keydown",event=>{
      const step=KEYS[event.key];
      if(!step||event.altKey||event.ctrlKey||event.metaKey||event.target.closest("input,select,textarea,[contenteditable]"))return;
      event.preventDefault();
      showSlide(el,step);
    });
    const area=el.querySelector(".ui-carousel-slides");
    let start=null;
    area.addEventListener("pointerdown",event=>{start=event.isPrimary&&event.pointerType!=="mouse"?[event.clientX,event.clientY]:null});
    area.addEventListener("pointercancel",()=>{start=null});
    area.addEventListener("pointerup",event=>{
      if(!start)return;
      const dx=event.clientX-start[0],dy=event.clientY-start[1];
      start=null;
      if(Math.abs(dx)>=48&&Math.abs(dx)>Math.abs(dy))showSlide(el,dx<0?"next":"prev");
    });
  }
}
if(typeof document!=="undefined")bindCarousel();
"""


# --- 🔀 Before and after: two images, one native range reveals the before image over the after one (still, no hover) ---
COMPARE_WORDS = {"before": "Before", "after": "After"}


def compare_slider_html(before: Any, after: Any, *, label: str, value: int = 50, words: dict[str, str] | None = None, id: str | None = None) -> str:
    """🔀 Compare two images: ``after`` sets the frame (its own size, made smaller to fit the width and 70dvh but never enlarged, so the frame
    has no letterbox and a portrait or square photo is as wide as it is drawn) and ``before`` lies over it, cut off at ``value`` percent of
    the photo's width from its left edge (a still line marks the cut). Under them a native ``<input type="range">`` (0 to 100, step 1, ``label`` as its accessible name and the group's)
    moves the cut: a drag or a tap on its track, or ←/→/Home/End/PageUp/PageDown, so a touch screen and a keyboard reach it and nothing needs a
    hover. ``before`` and ``after`` are ``{"src", "alt"}`` (``src`` a relative path or an http(s) address, as carousel_html takes); the alt texts
    are both read. ``words`` (before, after) are the tags on the frame and the slider's value text ("Before 30% · After 70%"). compare.js
    (it binds itself) follows the slider (``setCompare(box, value?)``) and sends ``ui-compare`` (``detail: {value}``). The two images are
    best of one aspect ratio. Nothing transitions or animates; with no script the cut stays at ``value``."""
    if not isinstance(label, str) or not label.strip():
        raise ValueError("a compare slider needs a label")
    if type(value) is not int or not 0 <= value <= 100:
        raise ValueError("a compare slider's value is an integer from 0 to 100")
    say = {**COMPARE_WORDS, **(words or {})}
    if len(say) != len(COMPARE_WORDS) or not all(isinstance(v, str) and v.strip() for v in say.values()):
        raise ValueError("a compare slider's words are before and after, each some text")
    images = []
    for side, image in (("after", after), ("before", before)):
        if not isinstance(image, dict) or set(image) != {"src", "alt"} or not isinstance(image["alt"], str):
            raise ValueError(f"a compare slider's {side} image is {{src, alt}} with a text alt: {image!r}")
        images.append(f'<img class="ui-compare-{side}" src="{escape(_door_href(image["src"]), quote=True)}" alt="{escape(image["alt"], quote=True)}">')
    b, a = escape(say["before"], quote=True), escape(say["after"], quote=True)
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    split = "" if value == 50 else f' style="--ui-compare:{value}"'              # 50 is the stylesheet's own (a strict CSP page can use it)
    return (f'<figure class="ui-compare" role="group" aria-label="{escape(label, quote=True)}" data-ui-compare{split}{identity}>'
            f'<div class="ui-compare-frame">{"".join(images)}<span class="ui-compare-line" aria-hidden="true"></span>'
            f'<span class="ui-compare-tag" data-ui-compare-side="before" aria-hidden="true">{b}</span>'
            f'<span class="ui-compare-tag" data-ui-compare-side="after" aria-hidden="true">{a}</span></div>'
            f'<input class="ui-compare-range" type="range" min="0" max="100" step="1" value="{value}" aria-label="{escape(label, quote=True)}" '
            f'aria-valuetext="{b} {value}% · {a} {100 - value}%" data-ui-compare-range data-ui-compare-before="{b}" data-ui-compare-after="{a}"></figure>')


_CSS["compare.css"] = (
    # 🔀 The before image is cut with clip-path at --ui-compare percent (.ui-compare holds 50, a style attribute another value, and compare.js sets it from the slider).
    # The figure and the frame shrink to the after image as drawn (its own size, made smaller to fit the width and 70dvh, never larger), so
    # the frame has no letterbox: a percent of the frame is that percent of the photo, and the range below is as wide as the photo.
    "@layer components{.ui-compare{--ui-compare:50;box-sizing:border-box;width:fit-content;max-width:100%;margin:var(--ui-space) auto}"
    ".ui-compare-frame{position:relative;box-sizing:border-box;width:fit-content;max-width:100%;margin-inline:auto;overflow:hidden;line-height:0;user-select:none}"
    ".ui-compare-frame img{display:block;width:auto;height:auto;max-width:100%;max-height:70vh;max-height:70dvh;-webkit-user-drag:none}"
    ".ui-compare-frame .ui-compare-before{position:absolute;inset:0;width:100%;height:100%;max-height:none;object-fit:contain;clip-path:inset(0 calc(100% - var(--ui-compare) * 1%) 0 0)}"
    ".ui-compare-line{position:absolute;top:0;bottom:0;left:calc(var(--ui-compare) * 1%);width:2px;margin-left:-1px;background:var(--ui-accent);pointer-events:none}"
    ".ui-compare-tag{position:absolute;top:8px;padding:2px 8px;font-size:.875rem;line-height:1.5;color:var(--ui-fg);background:var(--ui-panel);"
    "border:1px solid var(--ui-border);border-radius:var(--ui-radius);pointer-events:none}"
    ".ui-compare-tag[data-ui-compare-side=before]{left:8px}.ui-compare-tag[data-ui-compare-side=after]{right:8px}"
    ".ui-compare-range{display:block;box-sizing:border-box;width:100%;min-height:44px;margin:8px 0 0;accent-color:var(--ui-accent);touch-action:manipulation}"
    "@media(forced-colors:active){.ui-compare-line{background:Highlight}.ui-compare-tag{border-color:CanvasText}}}\n")


_CSS["params.css"] = (
    "@layer components{"
    ".ui-params{display:grid;gap:12px;padding:16px;background:var(--ui-panel);border:1px solid var(--ui-border);"
    "border-radius:var(--ui-radius);box-sizing:border-box}"
    ".ui-params-choices{display:grid;gap:6px}"
    ".ui-params-choices .ui-button{width:100%;min-height:44px;text-align:left}"
    ".ui-params-actions{display:flex;flex-wrap:wrap;gap:8px}"
    ".ui-params-actions .ui-button{flex:1;min-height:44px}"
    ".ui-params-row{display:grid;gap:6px}"
    ".ui-params-head{display:flex;justify-content:space-between;align-items:baseline;gap:12px}"
    ".ui-params-label{color:var(--ui-muted);min-width:0}"
    ".ui-params-value{font-weight:700;font-variant-numeric:tabular-nums;white-space:nowrap}"
    ".ui-params-range{display:block;width:100%;min-height:44px;margin:0;accent-color:var(--ui-accent);touch-action:manipulation}"
    ".ui-params-metrics{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px 12px;"
    "padding-top:10px;border-top:1px solid var(--ui-border)}"
    ".ui-params-metric{display:grid;gap:2px;min-width:0}"
    ".ui-params-metric dt{color:var(--ui-muted);font-size:.85rem}"
    ".ui-params-metric dd{margin:0;font-weight:700;font-variant-numeric:tabular-nums}"
    ".ui-params-note{margin:0;color:var(--ui-muted);font-size:.85rem}"
    "}\n"
    # Keep the selected face above a theme's generic button background.
    "@layer theme{.ui-params-choices .ui-button[aria-pressed=true]{background:var(--ui-accent);"
    "color:var(--ui-bg);border-color:var(--ui-accent)}}\n"
)


def parameter_controls_css() -> str:
    """CSS for ``parameter_controls_html``."""
    return css_source("params.css")


def _native_parameter_fields(fields):
    """Validate and normalize the same field sequence for HTML and terminal."""
    import unicodedata

    if not isinstance(fields, (list, tuple)) or len(fields) > 100:
        raise ValueError("fields must be a sequence of up to 100 native inputs")
    for item in fields:
        if not isinstance(item, dict) or item.keys() - {"id", "label", "value", "type"}:
            raise ValueError("each native field has id, label, value and type")
        label, value, kind = item.get("label"), item.get("value", ""), item.get("type", "text")
        if kind not in ("text", "number"):
            raise ValueError("native parameter fields are text or number")
        if kind == "number" and _finite_number(value):
            value = str(value)
        if not isinstance(label, str) or not label.strip() or not isinstance(value, str):
            raise ValueError("native fields need a label and a text or finite numeric value")
        if len(label) > 300 or len(value) > 4000:
            raise ValueError("native parameter field exceeds text limits")
        if kind == "number" and value and (
            not re.fullmatch(r"-?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?", value)
            or not math.isfinite(float(value))
        ):
            raise ValueError("number fields need a finite HTML numeric value")
        if any(unicodedata.category(char) in {"Cc", "Cs"} for text in (label, value) for char in text):
            raise ValueError("native parameter fields cannot contain control characters")
        yield item.get("id"), label, value, kind


def _param_item_label(item: Any, kind: str) -> str:
    if not isinstance(item, dict) or not isinstance(item.get("label"), str) or not item["label"].strip():
        raise ValueError(f"each {kind} must have a non-empty label")
    return item["label"]


def _param_range_row_html(ctrl: dict[str, Any], claim_id: Any) -> str:
    label = _param_item_label(ctrl, "control")
    cid = claim_id(ctrl.get("id"))
    vid = claim_id(ctrl.get("value_id", f"{cid}-value"))
    for num_key in ("min", "max", "step", "value"):
        if not _finite_number(ctrl.get(num_key)):
            raise ValueError(f"control {cid} {num_key} must be a finite number")
    if ctrl["step"] <= 0 or ctrl["min"] >= ctrl["max"]:
        raise ValueError(f"control {cid} has invalid range or step")
    if not ctrl["min"] <= ctrl["value"] <= ctrl["max"]:
        raise ValueError(f"control {cid} value is outside its range")
    unit = f' {escape(ctrl["unit"])}' if ctrl.get("unit") else ""
    vtext = escape(str(ctrl.get("value_text", ctrl["value"])))
    return (
        f'<div class="ui-params-row">'
        f'<div class="ui-params-head">'
        f'<label class="ui-params-label" for="{cid}">{escape(label)}{unit}</label>'
        f'<output class="ui-params-value" id="{vid}" for="{cid}">{vtext}</output>'
        f'</div>'
        f'<input class="ui-params-range" id="{cid}" type="range" '
        f'min="{ctrl["min"]}" max="{ctrl["max"]}" step="{ctrl["step"]}" value="{ctrl["value"]}">'
        f'</div>'
    )


def parameter_controls_html(
    controls: Any = (),
    *,
    choices: Any = (),
    buttons: Any = (),
    metrics: Any = (),
    fields: Any = (),
    note: str | None = None,
    note_id: str | None = None,
    title: str | None = None,
    id: str | None = None,
) -> str:
    """Interactive parameter sliders, mode choices, action buttons, metric slots, and note."""
    if not isinstance(controls, (list, tuple)) or not isinstance(choices, (list, tuple)) or not isinstance(buttons, (list, tuple)) or not isinstance(metrics, (list, tuple)):
        raise ValueError("controls, choices, buttons, and metrics must be sequences")
    if not isinstance(fields, (list, tuple)) or len(fields) > 100:
        raise ValueError("fields must be a sequence of up to 100 native inputs")
    if not any((controls, choices, buttons, metrics, fields)):
        raise ValueError("parameter_controls_html requires at least one control, choice, button, or metric")
    identity = _element_id(id) if id is not None else None
    used_ids = {identity} if identity is not None else set()

    def claim_id(value):
        element = _element_id(value)
        if element in used_ids:
            raise ValueError(f"duplicate parameter element id: {element}")
        used_ids.add(element)
        return element

    parts = []
    if title is not None:
        if not isinstance(title, str) or not title.strip():
            raise ValueError("title must be non-empty text")
        parts.append(f'<h3 class="ui-title">{escape(title)}</h3>')
    if choices:
        c_html = []
        for choice in choices:
            label = _param_item_label(choice, "choice")
            cid_attr = f' id="{claim_id(choice["id"])}"' if choice.get("id") is not None else ""
            val = escape(str(choice.get("value", label)), quote=True)
            pressed = "true" if choice.get("selected") else "false"
            c_html.append(f'<button type="button" class="ui-button"{cid_attr} data-ui-choice="{val}" aria-pressed="{pressed}">{escape(label)}</button>')
        parts.append(f'<div class="ui-params-choices" role="group">{"".join(c_html)}</div>')
    if buttons:
        btn_html = []
        for btn in buttons:
            label = _param_item_label(btn, "button")
            bid = claim_id(btn.get("id"))
            cls = "ui-button ui-button-primary" if btn.get("primary") else "ui-button"
            btn_html.append(f'<button type="button" class="{cls}" id="{bid}">{escape(label)}</button>')
        parts.append(f'<div class="ui-params-actions">{"".join(btn_html)}</div>')
    for ctrl in controls:
        parts.append(_param_range_row_html(ctrl, claim_id))
    for index, (field_id, label, value, kind) in enumerate(_native_parameter_fields(fields)):
        parts.append('<div class="ui-params-row">' + input_field(
            id=claim_id(field_id), label=label, value=value, type=kind,
            enterkeyhint="next" if index + 1 < len(fields) else "done",
        ) + "</div>")
    if metrics:
        m_html = []
        for metric in metrics:
            label = _param_item_label(metric, "metric")
            mid = claim_id(metric.get("id"))
            mval = escape(str(metric.get("value", "-")))
            m_html.append(f'<div class="ui-params-metric"><dt>{escape(label)}</dt><dd id="{mid}">{mval}</dd></div>')
        parts.append(f'<dl class="ui-params-metrics">{"".join(m_html)}</dl>')
    if note is not None or note_id is not None:
        nid = f' id="{claim_id(note_id)}"' if note_id is not None else ""
        ntext = escape(note) if isinstance(note, str) else ""
        parts.append(f'<p class="ui-params-note"{nid}>{ntext}</p>')
    identity = f' id="{identity}"' if identity is not None else ""
    return f'<section class="ui-params"{identity}>{"".join(parts)}</section>'


DEFAULT_KEYBOARD_ROWS = (
    ("1", "2", "3", "4", "5", "6", "7", "8", "9", "0"),
    ("q", "w", "e", "r", "t", "y", "u", "i", "o", "p"),
    ("a", "s", "d", "f", "g", "h", "j", "k", "l"),
    ("Shift", "z", "x", "c", "v", "b", "n", "m", "Backspace"),
    ("Space", "Enter"),
)

_CSS["keyboard.css"] = (
    "@layer components{"
    ".ui-keyboard{display:grid;gap:6px;padding:10px;background:var(--ui-panel);border:1px solid var(--ui-border);"
    "border-radius:var(--ui-radius);box-sizing:border-box;user-select:none}"
    ".ui-keyboard-row{display:flex;gap:4px;justify-content:center}"
    ".ui-keyboard-key{flex:1 1 0;min-width:0;min-height:44px;padding:0 6px;border:1px solid var(--ui-border);"
    "border-radius:var(--ui-radius);background:var(--ui-bg);color:var(--ui-fg);font:inherit;font-weight:600;cursor:pointer}"
    ".ui-keyboard-key[data-ui-wide=true]{flex:2 1 0}"
    ".ui-keyboard-key[aria-pressed=true]{background:var(--ui-accent);color:#fff;border-color:var(--ui-accent)}"
    "}\n"
)


def keyboard_css() -> str:
    """CSS for ``keyboard_html``."""
    return css_source("keyboard.css")


def keyboard_html(
    rows: Any = None,
    *,
    target_id: str | None = None,
    label: str = "Keyboard",
    id: str | None = None,
) -> str:
    """⌨️ On-screen keyboard component with optional custom row layout and target input binding."""
    if not isinstance(label, str) or not label.strip():
        raise ValueError("keyboard_html requires a non-empty label")
    layout = DEFAULT_KEYBOARD_ROWS if rows is None else rows
    if not isinstance(layout, (list, tuple)) or not layout:
        raise ValueError("keyboard_html requires a non-empty list of rows")
    row_html = []
    for row in layout:
        if not isinstance(row, (list, tuple)) or not row:
            raise ValueError("each keyboard row must be non-empty")
        keys_html = []
        for item in row:
            if isinstance(item, str):
                key, text, wide = item, item, item in ("Space", "Shift", "Backspace", "Enter")
            elif isinstance(item, dict) and isinstance(item.get("key"), str) and item["key"]:
                key = item["key"]
                text = item.get("label", key)
                if not isinstance(text, str) or not text:
                    raise ValueError("keyboard key label must be non-empty text")
                wide = bool(item.get("wide", key in ("Space", "Shift", "Backspace", "Enter")))
            else:
                raise ValueError("each keyboard key must be a string or {key, label?}")
            ekey = escape(key, quote=True)
            etext = escape(text)
            w_attr = ' data-ui-wide="true"' if wide else ""
            p_attr = ' aria-pressed="false"' if key == "Shift" else ""
            keys_html.append(
                f'<button type="button" class="ui-keyboard-key" data-ui-key="{ekey}"{w_attr}{p_attr}>{etext}</button>'
            )
        row_html.append(f'<div class="ui-keyboard-row">{"".join(keys_html)}</div>')
    t_attr = f' data-ui-keyboard-target="{_element_id(target_id)}"' if target_id is not None else ""
    id_attr = f' id="{_element_id(id)}"' if id is not None else ""
    return (
        f'<section class="ui-keyboard" role="group" aria-label="{escape(label, quote=True)}"'
        f' data-ui-keyboard{t_attr}{id_attr}>{"".join(row_html)}</section>'
    )


_CSS["trackpad.css"] = (
    "@layer components{"
    ".ui-trackpad{--ui-cursor-x:50;--ui-cursor-y:50;display:grid;gap:8px;padding:12px;background:var(--ui-panel);"
    "border:1px solid var(--ui-border);border-radius:var(--ui-radius);box-sizing:border-box}"
    ".ui-trackpad-surface{position:relative;height:180px;background:var(--ui-bg);border:1px solid var(--ui-border);"
    "border-radius:var(--ui-radius);touch-action:none;overflow:hidden;cursor:crosshair}"
    ".ui-trackpad-cursor{position:absolute;left:calc(var(--ui-cursor-x) * 1%);top:calc(var(--ui-cursor-y) * 1%);"
    "width:14px;height:14px;margin:-7px 0 0 -7px;border-radius:50%;background:var(--ui-accent);"
    "border:2px solid var(--ui-bg);pointer-events:none}"
    ".ui-trackpad-bar{display:flex;justify-content:space-between;align-items:center;gap:8px}"
    ".ui-trackpad-pos{color:var(--ui-muted);font-size:.85rem;font-variant-numeric:tabular-nums}"
    "}\n"
)


def trackpad_css() -> str:
    """CSS for ``trackpad_html``."""
    return css_source("trackpad.css")


def trackpad_html(
    *,
    label: str = "Trackpad",
    x: int | float = 50,
    y: int | float = 50,
    id: str | None = None,
) -> str:
    """🖱️ Virtual trackpad / mousepad surface moving a cursor via pointer drag, mouse move, or arrow keys."""
    if not isinstance(label, str) or not label.strip():
        raise ValueError("trackpad_html requires a non-empty label")
    if not _finite_number(x) or not _finite_number(y) or not (0 <= float(x) <= 100 and 0 <= float(y) <= 100):
        raise ValueError("trackpad x and y must be finite numbers in [0, 100]")
    xf, yf = round(float(x), 2), round(float(y), 2)
    id_attr = f' id="{_element_id(id)}"' if id is not None else ""
    return (
        f'<section class="ui-trackpad" role="group" aria-label="{escape(label, quote=True)}"'
        f' style="--ui-cursor-x:{xf};--ui-cursor-y:{yf}" data-ui-trackpad{id_attr}>'
        f'<div class="ui-trackpad-surface" tabindex="0" role="application" aria-label="{escape(label, quote=True)}" data-ui-trackpad-surface>'
        f'<span class="ui-trackpad-cursor" data-ui-cursor aria-hidden="true"></span></div>'
        f'<div class="ui-trackpad-bar">'
        f'<span class="ui-trackpad-pos" data-ui-trackpad-pos>x: {xf:.0f}% · y: {yf:.0f}%</span>'
        f'<button type="button" class="ui-button" data-ui-trackpad-click>Click</button>'
        f'</div></section>'
    )

_JS["compare.js"] = r"""/* 🔀 compare_slider_html: the native range moves the cut (--ui-compare on the figure) and says both shares in aria-valuetext; each move sends
   ui-compare {value}. setCompare(box, value?) sets it from a script (0 to 100, whole numbers, as the range steps). Nothing stored or sent. */
export function setCompare(box,value){
  const range=box.querySelector("[data-ui-compare-range]");
  if(value!==undefined){
    if(!Number.isInteger(value)||value<0||value>100)throw new RangeError("a compare value is a whole number from 0 to 100");
    range.value=String(value);
  }
  const at=Number(range.value);
  box.style.setProperty("--ui-compare",String(at));
  range.setAttribute("aria-valuetext",`${range.dataset.uiCompareBefore} ${at}% · ${range.dataset.uiCompareAfter} ${100-at}%`);
  return at;
}
export function bindCompare(root=document){
  for(const box of root.querySelectorAll("[data-ui-compare]")){
    if(!once("compare",box))continue;
    box.querySelector("[data-ui-compare-range]").addEventListener("input",()=>{
      box.dispatchEvent(new CustomEvent("ui-compare",{bubbles:true,detail:{value:setCompare(box)}}));
    });
    setCompare(box);
  }
}
if(typeof document!=="undefined")bindCompare();
"""

_JS["keyboard.js"] = r"""/* ⌨️ keyboard_html: pressKey(box, key) updates target input/textarea and dispatches ui-key {key, value, shift}. */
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
"""

_JS["trackpad.js"] = r"""/* 🖱️ trackpad_html: moveCursor(box, x, y) moves cursor in [0..100]% via drag, mouse move, or arrow keys; dispatches ui-cursor. */
const clamp=v=>Math.max(0,Math.min(100,Math.round(v*100)/100));
export function moveCursor(box,x,y,clicked=false){
  const nx=clamp(x),ny=clamp(y);
  box.style.setProperty("--ui-cursor-x",String(nx));
  box.style.setProperty("--ui-cursor-y",String(ny));
  const pos=box.querySelector("[data-ui-trackpad-pos]");
  if(pos)pos.textContent=`x: ${Math.round(nx)}% · y: ${Math.round(ny)}%`;
  box.dispatchEvent(new CustomEvent("ui-cursor",{bubbles:true,detail:{x:nx,y:ny,clicked}}));
  return{x:nx,y:ny,clicked};
}
export function bindTrackpad(root=document){
  for(const box of root.querySelectorAll("[data-ui-trackpad]")){
    if(!once("trackpad",box))continue;
    const surface=box.querySelector("[data-ui-trackpad-surface]");
    const clickBtn=box.querySelector("[data-ui-trackpad-click]");
    const cur=()=>({x:Number(box.style.getPropertyValue("--ui-cursor-x")||50),y:Number(box.style.getPropertyValue("--ui-cursor-y")||50)});
    let last=null;
    surface.addEventListener("pointerdown",e=>{last={x:e.clientX,y:e.clientY};surface.setPointerCapture?.(e.pointerId);});
    surface.addEventListener("pointermove",e=>{
      const rect=surface.getBoundingClientRect();
      if(!rect.width||!rect.height)return;
      if(last){
        const dx=((e.clientX-last.x)/rect.width)*100,dy=((e.clientY-last.y)/rect.height)*100;
        last={x:e.clientX,y:e.clientY};
        const p=cur();moveCursor(box,p.x+dx,p.y+dy,false);
      }else if(e.pointerType==="mouse"){
        moveCursor(box,((e.clientX-rect.left)/rect.width)*100,((e.clientY-rect.top)/rect.height)*100,false);
      }
    });
    const end=()=>{last=null;};
    surface.addEventListener("pointerup",end);
    surface.addEventListener("pointercancel",end);
    surface.addEventListener("keydown",e=>{
      const p=cur(),step=e.shiftKey?10:2;
      if(e.key==="ArrowLeft"){e.preventDefault();moveCursor(box,p.x-step,p.y);}
      else if(e.key==="ArrowRight"){e.preventDefault();moveCursor(box,p.x+step,p.y);}
      else if(e.key==="ArrowUp"){e.preventDefault();moveCursor(box,p.x,p.y-step);}
      else if(e.key==="ArrowDown"){e.preventDefault();moveCursor(box,p.x,p.y+step);}
      else if(e.key==="Enter"||e.key===" "){e.preventDefault();moveCursor(box,p.x,p.y,true);}
    });
    if(clickBtn)clickBtn.addEventListener("click",()=>{const p=cur();moveCursor(box,p.x,p.y,true);});
  }
}
if(typeof document!=="undefined")bindTrackpad();
"""


# --- Repository diagnostics: the page ascii_artist, markdown and MAKIMONO each wrote by hand, as one builder ----------------------
# --- Components as a Python wrapper: one name gives the HTML builder, the stylesheet and the module, for pages here and in other repositories ---
def current_items_html(items: list[str] | tuple[str, ...], *, index: int | None = None,
                       label: str = "Steps", id: str | None = None) -> str:
    """Render an ordered list using the caller's contents and current position."""
    identifier = f' id="{escape(id, quote=True)}"' if id else ""
    rows = []
    for i, item in enumerate(items):
        current = ' aria-current="step"' if i == index else ""
        rows.append(f'<li{current}>{escape(item)}</li>')
    return f'<ol class="ui-current-items"{identifier} aria-label="{escape(label, quote=True)}">{"".join(rows)}</ol>'


_TOOL_ACT = re.compile(r"[a-z][a-z0-9-]*")


def toolbar_validate(groups: Any) -> list[tuple[str, list[dict[str, Any]]]]:
    """🧰 The data of a studio toolbar: ``[(group, [control, …]), …]``, the rows in order. A control is a dict:

    ``act`` (``[a-z][a-z0-9-]*``, unique in the toolbar: what ``bindToolbar``'s ``run`` is called with), ``face`` (what the button
    shows, an emoji by default), ``word`` (its short word for 💻 To textual, ``data-ui-word``), ``words`` (title and aria-label),
    and optionally ``href`` (a link instead of a button), ``candidates`` (``[{face, act?, words?, accept?, capture?}]``: one row of
    choices that opens under the button; a candidate with an ``act`` runs it, one without runs the button's act with the candidate's
    face, and one with ``accept`` (file types, as ``<input type="file" accept>``; ``capture``: "user" or "environment", a camera)
    opens a file chooser instead and runs its act with the chosen File) and ``close`` (true: a pick hides the row again, as for
    📥 📤). Returns ``[(group, [control with every key filled])]``; a ``ValueError`` names the first thing wrong."""
    if not isinstance(groups, (list, tuple)) or not groups:
        raise ValueError("a toolbar is a non-empty list of (group, controls)")
    seen, out = set(), []
    for entry in groups:
        if not (isinstance(entry, (list, tuple)) and len(entry) == 2 and isinstance(entry[0], str) and _TOOL_ACT.fullmatch(entry[0])):
            raise ValueError(f"a toolbar row is (group, controls) with a [a-z][a-z0-9-]* group: {entry!r}")
        group, controls = entry
        if not isinstance(controls, (list, tuple)) or not controls:
            raise ValueError(f"row {group!r} has no controls")
        row = []
        for c in controls:
            if not isinstance(c, dict) or set(c) - {"act", "face", "word", "words", "href", "candidates", "close"}:
                raise ValueError(f"a control is a dict of act, face, word, words, href, candidates, close: {c!r}")
            act = c.get("act")
            if not isinstance(act, str) or not _TOOL_ACT.fullmatch(act) or act in seen:
                raise ValueError(f"act must be [a-z][a-z0-9-]* and unique: {act!r}")
            seen.add(act)
            for key in ("face", "word", "words"):
                if not isinstance(c.get(key), str) or not c[key].strip():
                    raise ValueError(f"{act}: {key} must be a non-empty string")
            cands = c.get("candidates") or []                # [] is none (what toolbar_validate itself returns), so a checked toolbar checks again
            if not isinstance(cands, (list, tuple)):
                raise ValueError(f"{act}: candidates is a list")
            norm = []
            for k in cands:
                if not isinstance(k, dict) or set(k) - {"face", "act", "words", "accept", "capture"} or not isinstance(k.get("face"), str) or not k["face"]:
                    raise ValueError(f"{act}: a candidate is {{face, act?, words?, accept?, capture?}}: {k!r}")
                if any(ch.isspace() for ch in k["face"]):
                    raise ValueError(f"{act}: a candidate's face has no spaces: {k['face']!r}")
                if k.get("act") and not (isinstance(k["act"], str) and _TOOL_ACT.fullmatch(k["act"])):   # "" is none, as returned
                    raise ValueError(f"{act}: a candidate's act must be [a-z][a-z0-9-]*: {k.get('act')!r}")
                if "|" in k.get("words", ""):
                    raise ValueError(f"{act}: a candidate's words have no '|'")
                accept, capture = k.get("accept", ""), k.get("capture", "")
                if accept and not (isinstance(accept, str) and k.get("act") and re.fullmatch(r"[\w.+/*-]+(,[\w.+/*-]+)*", accept)):
                    raise ValueError(f"{act}: a file candidate has an act and accept is types joined by ',': {k!r}")
                if capture not in ("", "user", "environment") or (capture and not accept):
                    raise ValueError(f"{act}: capture is user or environment, on a file candidate: {k!r}")
                norm.append({"face": k["face"], "act": k.get("act", ""), "words": k.get("words", ""), "accept": accept, "capture": capture})
            if c.get("close") and not norm:
                raise ValueError(f"{act}: close needs candidates")
            if c.get("href") is not None and (norm or not isinstance(c["href"], str)):
                raise ValueError(f"{act}: a link (href) has no candidates")
            row.append({"act": act, "face": c["face"], "word": c["word"], "words": c["words"], "href": c.get("href"),
                        "candidates": norm, "close": bool(c.get("close"))})
        out.append((group, row))
    return out


def toolbar_html(groups: Any, *, label: str = "道具", id: str | None = None, candidates_id: str | None = None,
                 inside: dict[str, str] | None = None, after: dict[str, str] | None = None, row_class: str = "") -> str:
    """🧰 A studio toolbar: one row per group (``data-ui-group``, a light line between groups), emoji faces with their short words
    (💻 To textual ↔️ 📱 To iconic, ``bindLabels``), and one hidden candidate row (``candidates_id``) that ``bindToolbar(root, run)``
    opens under the row of the pressed button. A candidate with ``accept`` gets a hidden ``<input type="file" data-ui-file="act">``
    at the end (📥: the page writes no chooser of its own). ``inside`` adds markup at the end of a group's row (a switch), ``after``
    right after it (a list of the page's items). ``groups`` is checked by ``toolbar_validate``."""
    rows_in = toolbar_validate(groups)
    inside, after = inside or {}, after or {}
    unknown = (set(inside) | set(after)) - {g for g, _ in rows_in}
    if unknown:
        raise ValueError(f"inside / after name no group: {sorted(unknown)}")

    def control(c: dict[str, Any]) -> str:
        attrs = (f'data-act="{c["act"]}" data-ui-word="{escape(c["word"], quote=True)}" '
                 f'aria-label="{escape(c["words"], quote=True)}" title="{escape(c["words"], quote=True)}"')
        if c["href"] is not None:
            return f'<a class="ui-button" href="{escape(c["href"], quote=True)}" {attrs}>{escape(c["face"])}</a>'
        if c["candidates"]:
            faces = " ".join(k["face"] for k in c["candidates"])
            attrs = f'data-candidates="{escape(faces, quote=True)}" ' + attrs
            if any(k["act"] for k in c["candidates"]):
                acts = " ".join(k["act"] for k in c["candidates"])
                words = "|".join(k["words"] for k in c["candidates"])
                attrs = f'data-acts="{acts}" data-words="{escape(words, quote=True)}" ' + attrs
            if c["close"]:
                attrs = "data-close " + attrs
        if id is not None:
            attrs += f' id="{escape(id, quote=True)}-{c["act"]}"'
        return f'<button type="button" {attrs}>{escape(c["face"])}</button>'

    klass = "ui-toolbar-row" + (f" {row_class}" if row_class else "")
    cid = f' id="{escape(candidates_id, quote=True)}"' if candidates_id else ""
    parts = []
    for i, (group, row) in enumerate(rows_in):
        parts.append(f'<div class="{klass}" data-ui-group="{group}">' + "".join(map(control, row)) + inside.get(group, "") + "</div>")
        if i == 0:
            parts.append(f'<div class="ui-toolbar-row" data-ui-candidates{cid} role="group" aria-label="候補" hidden></div>')
        parts.append(after.get(group, ""))
    choosers = {k["act"]: k for _g, row in rows_in for c in row for k in c["candidates"] if k["accept"]}   # 📥 one per act
    parts += [f'<input type="file" hidden data-ui-file="{a}" accept="{escape(k["accept"], quote=True)}"'
              + (f' capture="{k["capture"]}"' if k["capture"] else "") + f' aria-label="{escape(k["words"] or k["face"], quote=True)}" />'
              for a, k in choosers.items()]
    ident = f' id="{escape(id, quote=True)}"' if id else ""
    return f'<div class="ui-toolbar"{ident} role="toolbar" aria-label="{escape(label, quote=True)}">' + "".join(parts) + "</div>"




_CSS["toolbar.css"] = (
    "@layer components{.ui-toolbar{display:flex;flex-direction:column;gap:8px}"
    ".ui-toolbar-row{display:flex;flex-wrap:wrap;align-items:center;gap:8px}.ui-toolbar-row[hidden]{display:none}"
    ".ui-toolbar-row>button,.ui-toolbar-row>a{display:inline-flex;align-items:center;justify-content:center;box-sizing:border-box;"
    "min-width:48px;min-height:48px;padding:0 8px;font-size:24px;line-height:1;text-decoration:none;touch-action:manipulation}"
    ".ui-toolbar-row>button:disabled{opacity:.32}}\n"
)
_CSS["current-item.css"] = (
    "@layer components{.ui-current-items > [aria-current=step]{"
    "font-weight:700;text-decoration:underline;text-decoration-color:var(--ui-accent);"
    "text-decoration-thickness:.16em;text-underline-offset:.18em}}\n"
)
_JS["async-task.js"] = """/**
 * Run a browser task with optional deadline. cancel() rejects the pending result,
 * and the operation can observe the AbortSignal to stop its own work.
 */
export function startTask(run, {timeoutMs} = {}) {
  if (timeoutMs !== undefined && (!Number.isFinite(timeoutMs) || timeoutMs < 0 || timeoutMs > 2147483647))
    throw new RangeError("timeoutMs must be a non-negative timer value");
  const controller = new AbortController();
  const {signal} = controller;
  let timer, onAbort, finished = false;
  const stopped = new Promise((_, reject) => {
    onAbort = () => reject(signal.reason);
    signal.addEventListener("abort", onAbort, {once: true});
  });
  if (timeoutMs !== undefined) {
    timer = setTimeout(() => controller.abort(new DOMException("Task timed out", "TimeoutError")), timeoutMs);
  }
  const work = Promise.resolve().then(() => {
    signal.throwIfAborted();
    return run(signal);
  });
  const promise = Promise.race([stopped, work]).finally(() => {
    finished = true;
    clearTimeout(timer);
    signal.removeEventListener("abort", onAbort);
  });
  return {promise, cancel() { if (!finished) controller.abort(); }};
}

/** Match [id, ...payload] requests with [id, error, value] replies. A cancelled or
 * expired request stops the worker, since its synchronous work cannot observe an
 * AbortSignal. onClose(reason) runs once after the worker is stopped. The caller
 * can create a fresh worker and initialise it explicitly. */
export function workerClient(worker, {timeoutMs = 60000, onClose} = {}) {
  const pending = new Map();
  let sequence = 0, stopped = null;
  const finish = (id, error, value) => {
    const wait = pending.get(id);
    if (!wait) return; // late or duplicate reply
    pending.delete(id);
    wait.signal.removeEventListener("abort", wait.abort);
    if (error == null) wait.resolve(value);
    else wait.reject(error instanceof Error ? error : new Error(String(error)));
  };
  const close = (reason = new DOMException("Worker stopped", "AbortError")) => {
    if (stopped) return;
    stopped = reason instanceof Error ? reason : new Error(String(reason));
    worker.removeEventListener("message", message);
    worker.removeEventListener("error", failure);
    worker.removeEventListener("messageerror", failure);
    for (const id of pending.keys()) finish(id, stopped);
    worker.terminate();
    onClose?.(stopped);
  };
  const message = ({data}) => {
    if (Array.isArray(data)) finish(data[0], data[1], data[2]);
  };
  const failure = event => close(new Error(event.message || "Worker communication failed"));
  worker.addEventListener("message", message);
  worker.addEventListener("error", failure);
  worker.addEventListener("messageerror", failure);
  return {
    request(payload, options = {}) {
      if (!Array.isArray(payload)) throw new TypeError("Worker payload must be an array");
      const id = ++sequence;
      return startTask(signal => new Promise((resolve, reject) => {
        if (stopped) { reject(stopped); return; }
        const abort = () => close(signal.reason);
        signal.addEventListener("abort", abort, {once: true});
        pending.set(id, {resolve, reject, signal, abort});
        try { worker.postMessage([id, ...payload]); }
        catch (error) { finish(id, error); }
      }), {timeoutMs: options.timeoutMs ?? timeoutMs});
    },
    close,
    get pending() { return pending.size; },
    get closed() { return stopped !== null; },
  };
}
"""   # 🐍 pythonRoom is appended by js_modules(): MAKIMONO's room (_python_room)

_JS["current-item.js"] = """export function setCurrentItem(list, index) {
  const next = Number.isInteger(index) ? list.children[index] : undefined;
  for (const item of list.children) {
    if (item === next) {
      if (item.getAttribute("aria-current") !== "step") item.setAttribute("aria-current", "step");
    } else if (item.hasAttribute("aria-current")) {
      item.removeAttribute("aria-current");
    }
  }
}
"""


COMPONENTS: dict[str, dict[str, Any]] = {
    "current-item": {"html": "current_items_html", "css": ("current-item.css",), "js": ("current-item.js",)},
    # name: html builder, stylesheets (a css_source name, or a builder in _COMPONENT_CSS), module names (js_source), "mount" when the module
    # does not bind itself on load, "spec" when the builder wants a checked spec, "classic" for a classic script (not an ES module), and "title" for
    # the tab of component_document()'s page (else the component's name).
    # Specs and keyword arguments pass through to the builder.
    "dial": {"html": "dial_html", "css": ("dial.css",), "js": ("dial.js",)},
    "skeleton": {"html": "skeleton_html", "css": ("shared.css", "skeleton.css",), "js": ()},
    "count-badge": {"html": "count_badge_html", "css": ("shared.css", "count-badge.css",), "js": ()},
    "revision": {"html": "revision_html", "css": ("shared.css", "revision.css",), "js": ()},
    "tool-screen": {"html": "tool_screen_html", "css": ("shared.css", "records.css", "tool-screens.css",), "js": ("records.js",)},
    "kanban": {"html": "kanban_html", "css": ("shared.css", "tool-screens.css",), "js": ()},
    "gantt": {"html": "gantt_html", "css": ("shared.css", "tool-screens.css",), "js": ()},
    "calendar": {"html": "calendar_month_html", "css": ("shared.css", "tool-screens.css",), "js": ()},
    "activity-timeline": {"html": "activity_timeline_html", "css": ("shared.css", "tool-screens.css",), "js": ()},
    "master-detail": {"html": "master_detail_html", "css": ("shared.css", "records.css", "tool-screens.css",), "js": ()},
    "inbox": {"html": "inbox_html", "css": ("shared.css", "tool-screens.css",), "js": ()},
    "wizard": {"html": "wizard_html", "css": ("shared.css", "tool-screens.css",), "js": ()},
    "dashboard": {"html": "dashboard_html", "css": ("shared.css", "records.css", "tool-screens.css",), "js": ()},
    "bulk": {"html": "bulk_html", "css": ("shared.css", "records.css", "tool-screens.css",), "js": ()},
    "history": {"html": "history_html", "css": ("shared.css", "revision.css", "tool-screens.css",), "js": ()},
    "gaze-avatar": {"html": "gaze_avatar_html", "css": ("gaze_avatar_css",), "js": ("gaze-avatar.js",)},
    "stage": {"html": "stage_html", "css": ("stage.css",), "js": ()},
    "status": {"html": "status_html", "css": ("status.css",), "js": ()},
    "busy": {"html": "busy_html", "css": ("busy.css",), "js": ("busy.js",)},
    "progress": {"html": "progress_html", "css": ("busy.css",), "js": ("busy.js",)},
    "waffle": {"html": "waffle_html", "css": ("busy.css",), "js": ("busy.js",)},
    "pager": {"html": "pager_html", "css": ("shared.css", "pager.css", "dial.css"), "js": ("dial.js", "pager.js")},
    "carousel": {"html": "carousel_html", "css": ("shared.css", "carousel.css",), "js": ("carousel.js",)},
    "scroll": {"html": "scroll_html", "css": ("scroll.css",), "js": ("scroll.js",)},
    "highlight": {"html": "highlight_html", "css": ("highlight.css",), "js": ()},
    "leader": {"html": "leader_html", "css": ("annotate.css",), "js": ()},
    "brackets": {"html": "brackets_html", "css": ("annotate.css",), "js": ()},
    "arrow": {"html": "arrow_html", "css": ("annotate.css",), "js": ()},
    "seed-dial": {"html": "seed_dial_html", "css": (), "js": ("theme.js",), "mount": "bindSeed();"},
    "capture-overlay": {"html": "capture_overlay_html", "css": ("busy.css", "capture.css"), "js": ("theme.js", "capture.js"), "mount": "bindSeed(); bindCapture();"},
    "theme-switch": {"html": "theme_switch_html", "css": (), "js": ("theme.js",), "mount": "bindTheme();"},
    "labels-switch": {"html": "labels_switch_html", "css": (), "js": ("ui.js",), "mount": "bindLabels();"},
    "switch": {"html": "switch_html", "css": ("shared.css", "switch.css",), "js": ("switch.js",)},
    "input": {"html": "input_field", "css": ("input.css",), "js": ("input.js",)},
    "file-capacity": {"html": "file_capacity_html", "css": ("file-capacity.css",),
                      "js": ("pixel-grid.js", "file-capacity.js"),
                      "imports": {"pixel-grid.js": ("base64Length",)},
                      "mount": "bindFileCapacity(document, base64Length);"},
    "toolbar": {"html": "toolbar_html", "css": ("toolbar.css",), "js": ("ui.js",), "spec": "toolbar_validate"},
    "coordinates": {"html": "coordinates_html", "title": "Coordinates", "css": ("coordinates.css",), "js": ("coordinates.js",)},
    "door": {"html": "door_html", "title": "Door-to-Door", "css": ("shared.css", "door.css",), "js": ("door.js",)},
    "toast": {"html": "toast_html", "css": ("shared.css", "toast.css",), "js": ("toast.js",)},
    "sheet": {"html": "sheet_html", "css": ("shared.css", "sheet.css",), "js": ("sheet.js",)},
    "confirm": {"html": "confirm_html", "css": ("shared.css", "sheet.css", "confirm.css"), "js": ("sheet.js", "confirm.js")},
    "tabs": {"html": "tabs_html", "css": ("tabs_css",), "js": ()},
    "mode-panels": {"html": "mode_panels_html", "css": ("mode_panels_css",), "js": ()},
    "chrome": {"html": "chrome_html", "css": ("chrome.css",), "js": ("chrome.js",), "mount": "bindChrome();"},
    "views": {"html": "views_html", "css": ("views_css",), "js": ("views.js",)},   # views.js binds the page when it loads
    "bubble": {"html": "bubble_html", "css": ("bubble.css",), "js": ()},
    "pylab": {"html": "pylab_html", "title": "🐍 Python の実験台", "css": ("pylab.css",), "js": ("async-task.js", "pylab.js"),
              "imports": {"async-task.js": ("pythonRoom", "startTask")},
              "mount": 'for (const root of document.querySelectorAll("[data-ui-pylab]:not([data-pylab-mounted])")) {'
                       'bindPylab(root, {pythonRoom, startTask}); root.dataset.pylabMounted = "";}'},
    "journal": {"html": "journal_html", "css": ("journal.css",), "js": ("journal.js",)},
    "study": {"html": "study_html", "css": ("busy.css", "pager.css", "study_css"), "js": ("busy.js", "pager.js", "study.js")},
    "quiz": {"html": "quiz_html", "css": ("busy.css", "quiz_css"), "js": ("busy.js", "quiz.js")},
    "rows": {"html": "rows_html", "css": ("shared.css", "rows.css",), "js": ("rows.js",)},
    "conclusion": {"html": "conclusion_html", "css": ("conclusion.css",), "js": ()},
    "imagestudio": {"html": "imagestudio_html", "title": "Image studio", "css": ("shared.css", "imagestudio.css",), "js": ("imagestudio.js",)},
    "notice": {"html": "notice_html", "css": ("notice.css",), "js": ()},
    "source": {"html": "source_panel_html", "css": ("source.css",), "js": ("source.js",)},
    "chat": {"html": "chat_html", "css": ("chat.css", "busy.css"), "js": ("async-task.js", "chat.js"), "imports": {"async-task.js": ("pythonRoom",)}},   # busy.css: its gauge is the shared progress bar
    "showcase": {"html": "showcase_html", "css": ("shared.css", "showcase_css"), "js": ("ui.js", "records.js"), "mount": "bindTheme();bindToggles();bindCopy();", "spec": "showcase_validate"},
    "curl": {"html": "curl_panel_html", "title": "📋 Request draft (curl)", "css": (), "js": ("curl.js",)},
    "repository-diagnostics": {"html": "repository_diagnostics_body", "css": ("repository-diagnostics.css",), "js": ("repository-diagnostics.js",),
                               "mount": 'RepositoryDiagnostics.mount(document, "./repository-diagnostics.json");', "classic": True},
    "front": {"html": "front_html", "css": ("front_css",), "js": ()},
    "table": {"html": "table_html", "css": (), "js": (), "spec": "table_validate"},
    "steps": {"html": "steps_html", "css": (), "js": ("ui.js", "records.js"), "mount": "bindCopy();", "spec": "steps_validate"},
    "seed-roll": {"html": "seed_roll_html", "css": (), "js": ("theme.js",), "mount": "bindSeed();"},
    "coachmark": {"html": "coachmark_html", "css": ("shared.css", "sheet.css", "pager.css", "coachmark.css"), "js": ("coachmark.js",)},
    "tour": {"html": "tour_html", "css": ("shared.css", "sheet.css", "pager.css", "coachmark.css"), "js": ("coachmark.js",)},
    "compare-slider": {"html": "compare_slider_html", "css": ("compare.css",), "js": ("compare.js",)},
}
def _quiz_css(*_: Any, **__: Any) -> str:
    from pswlib.quiz import quiz_css   # ❓ #711 Phase 4: the quiz lives in pswlib/quiz.py

    return quiz_css()


def _gaze_avatar_css(*_: Any, **__: Any) -> str:
    from pswlib.round_face import GAZE_AVATAR_CSS   # 🙂 #711 Phase 3: the gaze avatar lives in pswlib/round_face.py

    return GAZE_AVATAR_CSS


def _showcase_css(*a: Any, **__: Any) -> str:
    from pswlib.showcase import showcase_css, showcase_validate   # 🎨 #711 Phase 4: the showcase lives in pswlib/showcase.py

    return showcase_css(showcase_validate(a[0]))


# Stylesheets that are built rather than stored: the spec (the first argument) decides them.
_COMPONENT_CSS = {"showcase_css": _showcase_css,
                  "front_css": lambda *a: front_css(), "gaze_avatar_css": _gaze_avatar_css, "tabs_css": lambda *a, **k: tabs_css(),
                  "mode_panels_css": lambda *a, **k: mode_panels_css(), "study_css": lambda *a, **k: study_css(),
                  "quiz_css": _quiz_css,
                  "views_css": lambda *a, **k: ".ui-view-index{display:grid;gap:8px;padding:0;list-style:none}"
                                               ".ui-view-frame{display:block;width:100%;height:calc(100dvh - 72px);border:0}"
                                               ".ui-view-tabs{display:flex;gap:8px;align-items:center;overflow-x:auto;max-width:100%;padding:8px}"
                                               ".ui-view-tabs[hidden]{display:none}.ui-view-tabs a{flex:none;white-space:nowrap;min-height:44px}"
                                               ".ui-view-tabs a[aria-current=page]{font-weight:bold;outline:2px solid currentColor;outline-offset:-2px}"
                                               # 🧹 the views' tabs and page blocks: their rules once here, not in each view (_view_once)
                                               + "".join(t for t in (_TABS_CSS, _PAGE_FRAGMENT_CSS, *k.get("shared_css", ()))
                                                         if any(t in (v.get("document") or "") for v in (a[0] if a else ())))}


def component_parts(name: str, /, *args: Any, module_base: str | None = None, **kwargs: Any) -> dict[str, str]:
    """``{"html", "css", "js"}`` of one component of COMPONENTS: the HTML its builder makes from ``args``/``kwargs`` (a spec, a dial's numbers),
    every stylesheet it needs (its own sheets too, though bundled_css() holds them: add_part() puts it on a page without the bundle), and the
    module source that binds it (it mounts itself when the page loads). Another repository calls this from Python and places the three where
    its page wants them. With ``module_base`` (relative to the final document or site-root relative), import the component's declared
    dependencies from ``module_base/js/``. The host serves the matching files. Other component source stays inline."""
    return _component_parts(name, args, kwargs, module_base=module_base, bundled=False)


def _js_join(sources: Sequence[str]) -> str:
    """🔗 Modules as one script (a part's modules, joined): a helper a later one carries (``_js_take``'s lines) that an earlier one already
    declares, the same lines, exported or not, is said once, so the module reads (a module running alone still carries its own); so is a
    one-line ``const`` / ``let`` it carries along (records.js's KANA tables in the chrome)."""
    out = ""
    for code in sources:
        for block in re.findall(r"^(?:async )?function \w+\(.*(?:\n[ \t].*)*(?:\n\})?\n|^(?:const|let) \w+=.*;\n", code, re.M):
            if (re.search(rf"^{re.escape(block)}", out, re.M) if block.startswith(("const ", "let "))   # a top-level line, not a body's
                    else block in out or "export " + block in out):
                code = code.replace(block, "", 1)
        out += code
    return out


def _component_source(part: dict[str, Any], module_base: str | None) -> str:
    """Shared component sources for both component_parts() and a declarative page host."""
    imports = part.get("imports", {})
    return _js_join([_shared_module_import(module_base, name, imports[name])
                     if module_base is not None and name in imports else js_source(name)
                     for name in part["js"]])


def _component_parts(name: str, args: tuple[Any, ...], kwargs: dict[str, Any], *, module_base: str | None, bundled: bool) -> dict[str, str]:
    """component_parts(); with ``bundled`` the page already holds bundled_css(), so only the sheets a builder makes are added."""
    try:
        part = COMPONENTS[name]
    except KeyError:
        raise ValueError(f"unknown component: {name}; one of {', '.join(COMPONENTS)}") from None
    if part.get("spec") and args:
        if part["spec"] == "showcase_validate":                              # 🎨 #711 Phase 4: the showcase lives in pswlib/showcase.py
            from pswlib.showcase import showcase_validate

            args = (showcase_validate(args[0]), *args[1:])
        else:
            args = (globals()[part["spec"]](args[0]), *args[1:])
    if part["html"] == "imagestudio_html":                                  # 🖌️ #717: the image studio's HTML lives in pswlib/studio.py
        from pswlib.studio import imagestudio_html

        html = imagestudio_html(*args, **kwargs)
    elif part["html"] == "gaze_avatar_html":                                # 🙂 #711 Phase 3: the gaze avatar lives in pswlib/round_face.py
        from pswlib.round_face import gaze_avatar_html

        html = gaze_avatar_html(*args, **kwargs)
    elif part["html"] == "journal_html":                                   # 🧾 #711 Phase 4: the journal lives in pswlib/journal.py
        from pswlib.journal import journal_html

        html = journal_html(*args, **kwargs)
    elif part["html"] == "quiz_html":                                      # ❓ #711 Phase 4: the quiz lives in pswlib/quiz.py
        from pswlib.quiz import quiz_html

        html = quiz_html(*args, **kwargs)
    elif part["html"] == "chat_html":                                      # 💬 #711 Phase 4: the chat lives in pswlib/chat.py
        from pswlib.chat import chat_html

        html = chat_html(*args, **kwargs)
    elif part["html"] == "showcase_html":                                  # 🎨 #711 Phase 4: the showcase lives in pswlib/showcase.py
        from pswlib.showcase import showcase_html

        html = showcase_html(*args, **kwargs)
    elif part["html"] == "coordinates_html":                               # 📍 #710: the coordinate tool lives in pswlib/coordinates.py
        from pswlib.coordinates import coordinates_html

        html = coordinates_html(*args, **kwargs)
    elif part["html"] == "door_html":                                      # 🚪 #710: Door-to-Door lives in pswlib/doors.py
        from pswlib.doors import door_html

        html = door_html(*args, **kwargs)
    elif part["html"] == "source_panel_html":                              # 🔎 #710: the source panel lives in pswlib/doors.py
        from pswlib.doors import source_panel_html

        html = source_panel_html(*args, **kwargs)
    elif part["html"] == "pylab_html":                                     # 🐍 #710: the Python lab lives in pswlib/pylab.py
        from pswlib.pylab import pylab_html

        html = pylab_html(*args, **kwargs)
    else:
        html = globals()[part["html"]](*args, **kwargs)
    css = "".join(_COMPONENT_CSS[n](*args, **({"shared_css": kwargs.get("shared_css", ())} if n == "views_css" else {}))
                  if n in _COMPONENT_CSS else "" if bundled else css_source(n) for n in part["css"])
    imports = part.get("imports", {})
    if _python_room() is None and ("pythonRoom" in imports.get("async-task.js", ()) or (name == "chrome" and "data-chat-python" in html)):
        raise ValueError(f"{name} needs pythonRoom: pswlib/makimono_pyodide.py (MAKIMONO's Pyodide room) is not beside pysaiyanweboo.py")
    js = _component_source(part, module_base)
    if name == "views":                                               # 🪟 🔦 the joined views' sheets and coachmarks: sheet.js and coachmark.js once for all (_view_once)
        js = _js_join([*(js_source(n) + "\n" for n, mark in (("sheet.js", r"data-ui-sheet>|\bui-menu-"), ("coachmark.js", "data-ui-coach")) if re.search(mark, html)), js])
    if name == "chrome" and "data-ui-chat" in html:                    # 💬 a chat among the header's emoji: the chat's and the sheet's styles and scripts too
        css = css + ("" if bundled else "".join(css_source(n) for n in (*COMPONENTS["chat"]["css"], *COMPONENTS["sheet"]["css"])))
        room = (_shared_module_import(module_base, "async-task.js", COMPONENTS["chat"]["imports"]["async-task.js"]) if module_base is not None
                else js_source("async-task.js") + "\n") if "data-chat-python" in html else ""   # 🐍 only a chat that Python answers needs the room
        js = _js_join([room, js_source("chat.js") + "\n", js_source("sheet.js") + "\n", js])
    return {"html": html, "css": _css_once(css), "js": js + ("\n" + part["mount"] + "\n" if part.get("mount") else "")}


def components() -> dict[str, dict[str, Any]]:
    """What each component needs, as plain data (for a listing, or for another language): its builder's name, stylesheets, modules, mount line."""
    return {name: {"html": part["html"], "css": list(part["css"]), "js": list(part["js"]), "mount": part.get("mount", ""), "classic": bool(part.get("classic"))}
            for name, part in COMPONENTS.items()}


SPEC_MAX_INPUT = 2_000_000


def _component_main(args: Any) -> str:
    """The --component CLI: the same component_parts()/component_document() calls, for Node (vendor/py_launch.cjs) and the shell."""
    if args.component == "list":
        return json.dumps(components(), ensure_ascii=False, indent=2) + "\n"
    positional: tuple[Any, ...] = ()
    if args.spec:
        if args.spec == Path("-"):
            raw = sys.stdin.buffer.read(SPEC_MAX_INPUT + 1)
            if len(raw) > SPEC_MAX_INPUT:
                raise ValueError(f"spec is larger than {SPEC_MAX_INPUT} bytes")
            text = raw.decode("utf-8")
        else:
            text = args.spec.read_text(encoding="utf-8")
        if args.spec != Path("-") and args.spec.suffix == ".toon":
            positional = (_spec_file(args.spec),)
        else:
            try:
                positional = (json.loads(text),)
            except json.JSONDecodeError:
                import pswlib   # 🏷 a source checkout finds the held ironlib (vendor/ironlib) through pswlib
                from ironlib.json_structure import parse_toon
                positional = (parse_toon(text),)
    kwargs: dict[str, Any] = {}
    for item in args.set:
        key, sep, value = item.partition("=")
        if not sep or not key.isidentifier():
            raise ValueError(f"--set wants KEY=VALUE, got {item!r}")
        try:
            kwargs[key] = json.loads(value)
        except ValueError:
            kwargs[key] = value
    if args.part == "page":
        return component_document(args.component, *positional, theme=args.theme, **kwargs)
    parts = component_parts(args.component, *positional, **kwargs)
    return json.dumps(parts, ensure_ascii=False) + "\n" if args.part == "json" else parts[args.part]


def component_document(name: str, /, *args: Any, document_title: str | None = None, theme: str = "modern", module_base: str | None = None,
                       **kwargs: Any) -> str:
    """📄 The one way to make a page of one component: bundled_css() (plus any sheet its builder makes), its HTML in
    ``<main class="ui-page">``, its module inline by default (``module_base`` as for component_parts(): declared dependencies from local
    assets). ``document_title`` names the page (default: the builder's ``title`` keyword, else the component's ``title``, else its name):
    🏷 the tab's title and the tool's own heading, which is its ``COMPONENTS`` title unless the page is named so (one name, ``name_overlay``).
    ``component_document("shelf")``, ``component_document("door", spec)``, ``component_document("patterns", bridge=…)``."""
    parts = _component_parts(name, args, kwargs, module_base=module_base, bundled=True)
    script = ("<script>" + parts["js"] + "</script>" if COMPONENTS[name].get("classic") else module_script(parts["js"])) if parts["js"] else ""
    own = COMPONENTS[name].get("title")
    html = re.sub(rf"(<h[12][^>]*>){re.escape(escape(own))}(</h[12]>)", lambda m: m[1] + escape(document_title) + m[2], parts["html"], count=1) \
        if document_title and own else parts["html"]
    return render_document(trusted_html='<main class="ui-page">' + html + "</main>" + script,
                           title=document_title or kwargs.get("title") or own or name, theme=theme, css=bundled_css() + parts["css"])


# --- 🎬 A capture overlay (#269): what a recorder shows over the page while it shoots GIF demos and screenshots ---------------------------
CAPTURE_DETECTION = {"waiting": "⏳ 待機中", "found": "🎯 要素を検出", "missing": "⚠️ 未検出"}
_CAPTURE_DATA = re.compile(r"data:image/(?:png|jpeg|gif|webp);base64,[A-Za-z0-9+/]+={0,2}")


def capture_elapsed(ms: int) -> str:
    """⏱ Elapsed milliseconds as the capture overlay writes them: ``m:ss.t`` (tenths cut, not rounded); capture.js's ``captureElapsed`` agrees."""
    if type(ms) is not int or ms < 0:
        raise ValueError("elapsed time is a non-negative integer of milliseconds")
    return f"{ms // 60000}:{ms // 1000 % 60:02d}.{ms // 100 % 10}"


def capture_overlay_html(*, id: str = "capture", step: int = 0, steps: int = 1, elapsed_ms: int = 0, detection: str = "waiting",
                         live: bool = True, seed: bool = True, maximum: int = 99, images: Sequence[Sequence[str]] = (),
                         label: str = "Capture") -> str:
    """🎬 The overlay a recorder shows over the page under capture (#269), made of the library's own parts: 🎲 the seed dial
    (``seed_dial_html``, so a state can be shot again from its seed), a 2x2 grid of up to four supplied ``images`` (``(src, caption)``:
    a relative path, an http(s) address or a base64 ``data:image/…`` screenshot — phone vs PC, one theme vs another), a status line
    "step n/m · elapsed" (``capture_elapsed``), a progress bar n/m (``progress_html``) with a ● LIVE badge while ``live``, and the
    detection state (``CAPTURE_DETECTION``: waiting, found, missing). Nothing moves. 🙈 Hide (a tap or a click), Alt+H (on a PC) and page
    code hide it; Alt+H or page code shows it again (Alt+H is the physical H key, whatever the layout says — on Dvorak the key
    labelled D; it does nothing while the focus is in a field or editable text, or while the key is held down). capture.js (``bindCapture()``) answers a ``ui-capture`` event on the overlay:
    ``detail`` is ``{action: "hide" | "show" | "toggle" | "remove"}`` or any of ``{step, steps, elapsed, detection, live, seed}``."""
    key = _element_id(id)
    if type(steps) is not int or steps < 1 or type(step) is not int or not 0 <= step <= steps:
        raise ValueError("a capture step is an integer from 0 to steps (steps >= 1)")
    if detection not in CAPTURE_DETECTION:
        raise ValueError(f"a detection state is one of {', '.join(CAPTURE_DETECTION)}")
    if type(live) is not bool or type(seed) is not bool:
        raise ValueError("live and seed are True or False")
    if not isinstance(label, str) or not label.strip():
        raise ValueError("a capture overlay label is nonempty text")
    if not isinstance(images, (list, tuple)) or len(images) > 4:
        raise ValueError("a capture grid holds up to four (src, caption) images")
    cells = []
    for item in images:
        if not isinstance(item, (list, tuple)) or len(item) != 2 or not isinstance(item[1], str) or not item[1].strip():
            raise ValueError("a capture image is (src, caption) with a nonempty caption")
        src = item[0] if isinstance(item[0], str) and _CAPTURE_DATA.fullmatch(item[0]) else _door_href(item[0])
        cells.append(f'<figure class="ui-capture-cell"><img src="{escape(src, quote=True)}" alt="{escape(item[1], quote=True)}">'
                     f'<figcaption>{escape(item[1])}</figcaption></figure>')
    grid = f'<div class="ui-capture-grid">{"".join(cells)}</div>' if cells else ""
    clock = capture_elapsed(elapsed_ms)
    return (f'<aside class="ui-capture" id="{key}" aria-label="{escape(label, quote=True)}" data-ui-capture>'
            f'<div class="ui-capture-bar"><span class="ui-capture-live" data-ui-capture-live{"" if live else " hidden"}>● LIVE</span>'
            f'<span class="ui-capture-status" role="status">Step <b data-ui-capture-step>{step}/{steps}</b> · '
            f'<b data-ui-capture-elapsed>{clock}</b></span>'
            f'<span class="ui-capture-detect" data-ui-capture-detect data-state="{detection}">{CAPTURE_DETECTION[detection]}</span>'
            f'<button type="button" class="ui-button ui-capture-hide" data-ui-capture-hide aria-keyshortcuts="Alt+H">🙈 Hide</button></div>'
            + progress_html("Progress", id=f"{key}-progress", value=step, maximum=steps)
            + (seed_dial_html(maximum=maximum) if seed else "") + grid + "</aside>")


def capture_overlay_document(page_html: str = "", *, title: str = "Capture", theme: str = "modern", **overlay: Any) -> str:
    """🎬 A single-file page: ``page_html`` (trusted) in ``<main class="ui-page">`` and the capture overlay (``overlay`` are
    ``capture_overlay_html``'s options) over it, with its styles and module inline — a stage for a recorder to drive and shoot."""
    if not isinstance(page_html, str):
        raise ValueError("the page under the overlay is trusted HTML text")
    parts = component_parts("capture-overlay", **overlay)
    return render_document(trusted_html='<main class="ui-page">' + page_html + "</main>" + parts["html"] + module_script(parts["js"]),
                           title=title, theme=theme, css=bundled_css() + parts["css"])


_CSS["capture.css"] = (
    "@layer components{.ui-capture{position:fixed;z-index:50;inset:auto 0 0 0;max-height:60vh;overflow:auto;background:var(--ui-panel);color:var(--ui-fg);"
    "border-top:2px solid var(--ui-accent);padding:8px 12px;box-shadow:0 -2px 8px #0003}"
    ".ui-capture-bar{display:flex;flex-wrap:wrap;align-items:center;gap:6px 10px}.ui-capture-status{font-variant-numeric:tabular-nums}"
    ".ui-capture-live{padding:.1rem .4rem;border:1px solid #b71c1c;background:#b71c1c;color:#fff;font-weight:700}"
    ".ui-capture-detect{font-weight:600;padding-inline-start:6px;border-inline-start:4px solid var(--ui-border)}"
    ".ui-capture-detect[data-state=found]{border-inline-start-color:var(--ui-accent)}.ui-capture-detect[data-state=missing]{border-inline-start-color:var(--ui-danger)}"
    ".ui-capture-hide{margin-inline-start:auto;min-height:44px;min-width:44px}"
    ".ui-capture .ui-seed{margin:4px 0}.ui-capture-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px;margin-top:6px}"
    ".ui-capture-cell{margin:0;min-width:0}.ui-capture-cell img{display:block;width:100%;height:auto;max-height:20vh;object-fit:contain;"
    "background:var(--ui-bg);border:1px solid var(--ui-border)}.ui-capture-cell figcaption{font-size:.8rem;color:var(--ui-muted);overflow-wrap:anywhere}"
    "@media not all and (max-width:600px){.ui-capture{inset:12px 12px auto auto;width:min(380px,40vw);border:2px solid var(--ui-accent);border-radius:var(--ui-radius)}}}\n")

_JS["capture.js"] = r"""// 🎬 capture.js: the capture overlay (capture_overlay_html). No motion: every change is written at once.
export const CAPTURE_DETECTION = {waiting: "⏳ 待機中", found: "🎯 要素を検出", missing: "⚠️ 未検出"};
export function captureElapsed(ms) {
  if (!Number.isInteger(ms) || ms < 0) throw new Error("elapsed time is a non-negative integer of milliseconds");
  return `${Math.floor(ms / 60000)}:${String(Math.floor(ms / 1000) % 60).padStart(2, "0")}.${Math.floor(ms / 100) % 10}`;
}
// Focus in a field: an input, a textarea, a select or editable text (isContentEditable: contenteditable on it or an ancestor, not a
// contenteditable="false" island). composedPath()[0] is the focused element itself, inside an open shadow root too (or the document, for a script's event).
const typing = event => { const node = event.composedPath()[0]; return node instanceof Element && (node.matches("input, textarea, select") || node.isContentEditable); };
export function bindCapture(root = document) {
  return [...root.querySelectorAll("[data-ui-capture]")].filter(box => !box.hasAttribute("data-ui-capture-bound")).map(box => {
    box.setAttribute("data-ui-capture-bound", "");
    const $ = name => box.querySelector(`[data-ui-capture-${name}]`), bar = box.querySelector(".ui-progress-bar");
    const texts = box.querySelectorAll(".ui-progress-bar, .ui-progress-text"), dial = box.querySelector("[data-ui-seed]");
    let step = Number(bar.value), steps = Number(bar.max);
    const control = {
      hide() { box.hidden = true; },
      show() { box.hidden = false; },
      toggle() { box.hidden = !box.hidden; },
      remove() { document.removeEventListener("keydown", key); box.remove(); },
      set(state) {
        const next = {step, steps, ...state};
        if (!Number.isInteger(next.steps) || next.steps < 1 || !Number.isInteger(next.step) || next.step < 0 || next.step > next.steps)
          throw new Error("a capture step is an integer from 0 to steps (steps >= 1)");
        if (state.detection !== undefined && !(state.detection in CAPTURE_DETECTION)) throw new Error(`unknown detection state: ${state.detection}`);
        if (state.seed !== undefined && !(dial && Number.isInteger(state.seed) && state.seed >= 0 && state.seed <= Number(dial.max)))
          throw new Error("a seed is an integer on this overlay's dial");
        if (state.elapsed !== undefined) captureElapsed(state.elapsed);
        step = next.step; steps = next.steps;
        $("step").textContent = `${step}/${steps}`;
        bar.max = steps; bar.value = step;
        for (const t of texts) t.textContent = `${step} / ${steps}`;
        if (state.elapsed !== undefined) $("elapsed").textContent = captureElapsed(state.elapsed);
        if (state.detection !== undefined) { $("detect").dataset.state = state.detection; $("detect").textContent = CAPTURE_DETECTION[state.detection]; }
        if (state.live !== undefined) $("live").hidden = !state.live;
        if (state.seed !== undefined) { dial.value = String(state.seed); dial.dispatchEvent(new Event("input", {bubbles: true})); }
      },
    };
    const key = event => {      // the physical H key (event.code: Option+H on a Mac types ˙, so event.key is no use); never while typing or held down
      if (event.repeat || !event.altKey || event.code !== "KeyH" || event.ctrlKey || event.metaKey || typing(event)) return;
      event.preventDefault(); control.toggle();
    };
    document.addEventListener("keydown", key);
    $("hide").addEventListener("click", control.hide);
    box.addEventListener("ui-capture", event => {
      const detail = event.detail;
      if (detail.action === undefined) control.set(detail);
      else if (["hide", "show", "toggle", "remove"].includes(detail.action)) control[detail.action]();
      else throw new Error(`unknown capture action: ${detail.action}`);
    });
    return control;
  });
}
"""


# --- 🪟 A bottom sheet (#269 15): a modal <dialog> that opens from the bottom edge on a phone and on a PC; ✖️, Esc and the backdrop close it ---
def sheet_html(trusted_html: str, *, id: str, title: str, open_label: str = "Open", close_label: str = "Close",
               chrome_help: bool = False) -> str:
    """🪟 A button and the sheet it opens: a modal ``<dialog>`` held to the bottom edge (full width on a phone, up to 640px in the middle
    on a PC), with ``title`` as its heading and ``trusted_html`` under it. sheet.js (it binds itself, ``bindSheets()``) opens it with
    ``showModal()`` and keeps Tab and Shift+Tab inside it; ✖️ (a ``<form method="dialog">``, so it closes with no script too), Esc and
    a tap or click on the backdrop close it, and the focus goes back to the button. ``close_label`` is what ✖️ says to screen readers.
    ``chrome_help=True`` offers this manual in the current view's chrome ⋯; without chrome it keeps its ordinary opener."""
    if type(chrome_help) is not bool:
        raise ValueError("chrome_help is True or False")
    if not isinstance(trusted_html, str):
        raise ValueError("a sheet's content is trusted HTML text")
    for name, text in (("title", title), ("open_label", open_label), ("close_label", close_label)):
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"a sheet's {name} is some text")
    key, close = _element_id(id), escape(close_label, quote=True)
    help_attr = ' data-chrome-help="manual"' if chrome_help else ""
    return (f'<button type="button" class="ui-button ui-sheet-open" data-ui-sheet-open="{key}" aria-haspopup="dialog" aria-controls="{key}"{help_attr}>'
            f'{escape(open_label)}</button>' + _sheet_dialog(trusted_html, key, escape(title), f'aria-label="{close}" title="{close}"'))


def _sheet_dialog(trusted_html: str, key: str, title_html: str, close: str) -> str:
    """🪟 The sheet itself, with no button: sheet_html's, and the one a header's 💬 opens (``_chrome_tool``). ``close`` is ✖️'s attributes."""
    return (f'<dialog class="ui-sheet" id="{key}" aria-labelledby="{key}-title" data-ui-sheet>'
            f'<div class="ui-sheet-head"><h2 class="ui-sheet-title" id="{key}-title">{title_html}</h2><form method="dialog">'
            f'<button type="submit" class="ui-sheet-close" value="close" {close}>✖️</button></form></div>'
            f'<div class="ui-sheet-body">{trusted_html}</div></dialog>')


_CSS["sheet.css"] = (
    "@layer components{.ui-sheet{position:fixed;inset:auto 0 0 0;margin:0 auto;box-sizing:border-box;width:100%;max-width:min(100vw,640px);max-height:85vh;max-height:85dvh;"
    "overflow:auto;overscroll-behavior:contain;padding:0 16px max(16px,env(safe-area-inset-bottom));color:var(--ui-fg);background:var(--ui-panel);"
    "border:1px solid var(--ui-border);border-bottom:0;border-radius:16px 16px 0 0}.ui-sheet::backdrop{background:rgba(0,0,0,.5)}"
    ".ui-sheet-head{position:sticky;top:0;display:flex;align-items:center;gap:8px;padding:12px 0 8px;background:var(--ui-panel)}"
    ".ui-sheet-title{flex:1 1 auto;min-width:0;margin:0;font-size:1.1rem;overflow-wrap:anywhere}.ui-sheet-head form{margin:0}.ui-sheet-body{overflow-wrap:anywhere}:where(.ui-sheet-body) img{max-width:100%;height:auto}"
    ".ui-sheet-close{display:inline-flex;align-items:center;justify-content:center;min-width:44px;min-height:44px;padding:0;font:inherit;font-size:20px;"
    "line-height:1;color:var(--ui-fg);background:transparent;border:1px solid var(--ui-border);border-radius:var(--ui-radius);cursor:pointer}"
    "body:has(.ui-sheet:modal){overflow:hidden}}\n")

_JS["sheet.js"] = r"""/* PSWB sheet (#269 15): a button opens its bottom sheet (a modal <dialog>); Tab and Shift+Tab stay inside; ✖️, Esc and the backdrop close it and the focus goes back to the button. sheet_html builds it. */
const FOCUSABLE='a[href],button:not([disabled]),input:not([disabled]):not([type="hidden"]),select:not([disabled]),textarea:not([disabled]),summary,[tabindex]:not([tabindex="-1"])';
export function openSheet(dialog){bindSheet(dialog);if(!dialog.open)dialog.showModal()}
function trap(dialog,event){
  if(event.key!=="Tab"||!dialog.matches(":modal"))return;                       // a sheet shown beside the page (show()) lets Tab leave it
  const items=[...dialog.querySelectorAll(FOCUSABLE)].filter(el=>el.getClientRects().length),first=items[0],last=items[items.length-1];
  const at=document.activeElement,inside=items.includes(at);
  // From the last control to the first and back, and from a click on plain text to the nearest end: never out to the page or the browser.
  if(inside&&at!==(event.shiftKey?first:last))return;
  event.preventDefault();
  (event.shiftKey?last:first).focus();
}
/* One sheet's keys and backdrop, once: at load, and at its first opening for a sheet added later (a view's <template>, #689). */
function bindSheet(dialog){
  if(!once("sheet",dialog))return;
  dialog.addEventListener("keydown",event=>trap(dialog,event));
  dialog.addEventListener("click",event=>{
    // Only a click on the dialog box itself can be the backdrop: Enter or Space on a button or link inside sends a click at 0,0, and
    // that must never close the sheet. The sheet's own padding is the dialog too, so the point must also be outside its box.
    if(event.target instanceof Element&&event.target.closest('a[href^="#"]')){dialog.close();return}   // 🔗 a link to a place on this page: the sheet would cover it
    if(event.target!==dialog)return;
    const r=dialog.getBoundingClientRect();
    if(event.clientX<r.left||event.clientX>r.right||event.clientY<r.top||event.clientY>r.bottom)dialog.close("backdrop");
  });
}
/* Bind every sheet under root (its keys and its backdrop); the openers need nothing (one listener on the document). */
export function bindSheets(root=document){
  for(const dialog of root.querySelectorAll("dialog[data-ui-sheet]"))bindSheet(dialog);
}
if(typeof document!=="undefined"){
  // One listener for every opener, now and added later (openSheet binds a sheet it has not seen and does nothing to one already open),
  // so one copy of this module serves the whole page.
  document.addEventListener("click",event=>{
    const button=event.target instanceof Element&&event.target.closest("[data-ui-sheet-open]");
    if(button)return openSheet(document.getElementById(button.dataset.uiSheetOpen));
    const place=event.target instanceof Element&&event.target.closest('[popover] a[href^="#"]');if(place)place.closest("[popover]").hidePopover();   // 🔗 a menu's link to a place on this page: the popover would cover it
  });
  bindSheets();
}
"""


def confirm_html(*, id: str, title: str, message: str, open_label: str, confirm_label: str = "確定", cancel_label: str = "やめる") -> str:
    """✅ A confirm step (#269 投稿 2-06): a button opens a bottom sheet (``sheet_html``) that asks to confirm. Confirm and cancel are
    buttons in a ``method=dialog`` form (so they close the sheet with no script too); ✖️, Esc and the backdrop cancel. There is no swipe.
    confirm.js (it binds itself, ``bindConfirm()``) sends ``ui-confirm`` with ``detail.confirmed``. Keyboard and a 44px target; no hover-only path."""
    for name, text in (("title", title), ("message", message), ("open_label", open_label),
                       ("confirm_label", confirm_label), ("cancel_label", cancel_label)):
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"a confirm's {name} is some text")
    key = _element_id(id)
    body = (f'<p class="ui-confirm-message">{escape(message)}</p>'
            f'<form method="dialog" class="ui-confirm-actions">'
            f'<button type="submit" class="ui-button" value="confirm" data-ui-confirm-act="ok">{escape(confirm_label)}</button>'
            f'<button type="submit" class="ui-button" value="cancel" data-ui-confirm-act="cancel">{escape(cancel_label)}</button>'
            f'</form>')
    return f'<div class="ui-confirm" data-ui-confirm="{key}">{sheet_html(body, id=key, title=title, open_label=open_label, close_label=cancel_label)}</div>'


_CSS["confirm.css"] = (
    "@layer components{.ui-confirm .ui-sheet-open,.ui-confirm-actions .ui-button{min-width:44px;min-height:44px}"
    ".ui-confirm-message{margin:0;overflow-wrap:anywhere}"
    ".ui-confirm-actions{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0 8px;align-items:center}"
    "}\n")

_JS["confirm.js"] = r"""/* ✅ confirm_html (#269 投稿 2-06): a button opens a bottom sheet (sheet.js); confirm and cancel are method=dialog buttons (no swipe).
   bindConfirm() sends ui-confirm (detail: {confirmed}) when the sheet closes. Nothing stored or sent. */
export function bindConfirm(root=document){
  for(const box of root.querySelectorAll("[data-ui-confirm]")){
    if(!once("confirm",box))continue;
    const dialog=box.querySelector("dialog[data-ui-sheet]");
    dialog.addEventListener("close",()=>{
      box.dispatchEvent(new CustomEvent("ui-confirm",{bubbles:true,detail:{confirmed:dialog.returnValue==="confirm"}}));
    });
  }
}
/* askConfirm(message,{title,confirmLabel,cancelLabel}): the same sheet, asked by a script in the middle of a task (built here, so a page needs
   only the bundle's sheet styles); resolves true for confirm, false for cancel, ✖️, Esc or the backdrop. */
export function askConfirm(message,{title="",confirmLabel="確定",cancelLabel="やめる"}={}){
  const make=(tag,props={},...kids)=>{const node=Object.assign(document.createElement(tag),props);node.append(...kids);return node};
  const words=String(message),dialog=make("dialog",{className:"ui-sheet"});
  const pick=(value,label,act)=>{const b=make("button",{type:"submit",className:"ui-button",value},label);b.dataset.uiConfirmAct=act;return b};
  const shut=make("button",{type:"submit",className:"ui-sheet-close",value:"close",title:cancelLabel},"✖️");shut.setAttribute("aria-label",cancelLabel);
  dialog.dataset.uiSheet="";dialog.setAttribute("aria-label",title||words);
  dialog.append(make("div",{className:"ui-sheet-head"},...(title?[make("h2",{className:"ui-sheet-title"},title)]:[]),make("form",{method:"dialog"},shut)),
   make("div",{className:"ui-sheet-body"},make("p",{className:"ui-confirm-message"},words),
    make("form",{method:"dialog",className:"ui-confirm-actions"},pick("confirm",confirmLabel,"ok"),pick("cancel",cancelLabel,"cancel"))));
  dialog.addEventListener("click",e=>{   // the backdrop: the dialog itself, outside its box (as sheet.js)
   const r=dialog.getBoundingClientRect();
   if(e.target===dialog&&(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom))dialog.close("cancel")});
  return new Promise(resolve=>{dialog.addEventListener("close",()=>{dialog.remove();resolve(dialog.returnValue==="confirm")},{once:true});
   document.body.append(dialog);dialog.showModal()});
}
if(typeof document!=="undefined")bindConfirm();
"""


# --- 🔦 Coachmarks and a tour (はじめての案内): one target lit at a time, the rest dimmed, nothing that moves ---
def coachmark_html(target: str, text: str, *, id: str, title: str, step: int = 1, steps: int = 1, dim: bool = True, open: bool | None = None,
                   ok_label: str = "OK", next_label: str = "次へ", skip_label: str | None = None, close_label: str = "閉じる") -> str:
    """🔦 A coachmark: ``target`` (a CSS selector) is ringed and everything else is dimmed while a card (``_sheet_dialog``, the bottom
    sheet's markup, shown beside the page with ``show()``, so the page is never made inert) says ``title`` and ``text``. The ring and the dim are one
    fixed box with ``pointer-events:none``, so the target (and the rest of the page) still takes a tap or a click; the card stands on the
    side of the screen the target leaves free (the foot, or the top when the target is in the lower half). With ``steps`` above 1 the card
    shows ``n/m`` and a dot per step (pager_html's dots); the primary button is ``next_label`` (value ``next``) before the last step and
    ``ok_label`` (``ok``) on it; ``skip_label`` adds a skip button before the last step. ✖️, Esc, OK, 次へ and skip close it, and
    coachmark.js sends ``ui-coachmark`` (``detail: {action, step, steps}``; ``to`` with a dot's ``goto``). ``dim=False`` is the hotspot: a
    static 44px 💡 beside the target (outside it: right, left, above or below) that opens the card (ringed, not dimmed) only when pressed. ``open`` (default: ``dim``) opens it when the
    page loads. A target the page lacks, one with no box (``display:none``, zero size) or a selector the browser refuses is no target: the card
    stands alone at the foot with no ring and no dim (and no 💡), and the other coachmarks on the page still work. No transition, no animation and no hover-only control; text is escaped."""
    for name, value in (("target", target), ("text", text), ("title", title), ("ok_label", ok_label), ("next_label", next_label),
                        ("close_label", close_label)):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"a coachmark's {name} is some text")
    if skip_label is not None and (not isinstance(skip_label, str) or not skip_label.strip()):
        raise ValueError("a coachmark's skip_label is some text or None")
    if type(steps) is not int or type(step) is not int or not 1 <= step <= steps:
        raise ValueError("a coachmark's step is an integer from 1 to steps")
    if type(dim) is not bool or open not in (None, True, False):
        raise ValueError("a coachmark's dim and open are True or False")
    if open is None:
        open = dim
    if open and not dim:
        raise ValueError("a hotspot (dim=False) waits to be pressed: it does not open on load")
    key, last = _element_id(id), step == steps
    go = (("ok", ok_label) if last else ("next", next_label))
    actions = ("" if last or skip_label is None else f'<button type="submit" class="ui-button" value="skip">{escape(skip_label)}</button>')
    actions += f'<button type="submit" class="ui-button ui-coach-go" value="{go[0]}" autofocus>{escape(go[1])}</button>'
    where = ("" if steps == 1 else pager_html(steps, variant="dots", index=step - 1, label=title, id=f"{key}-steps",
                                                 words={"first": "最初", "prev": "前へ", "next": next_label, "last": "最後", "page": "ステップ"}))
    body = f'<p class="ui-coach-text">{escape(text)}</p>{where}<form method="dialog" class="ui-coach-actions">{actions}</form>'
    close = escape(close_label, quote=True)
    spot = ("" if dim else f'<button type="button" class="ui-coach-spot" data-ui-coach-spot aria-haspopup="dialog" aria-controls="{key}" '
                           f'aria-label="{escape(title, quote=True)}" title="{escape(title, quote=True)}" hidden>💡</button>')
    return (f'<div class="ui-coach" data-ui-coach data-ui-coach-target="{escape(target, quote=True)}" data-ui-coach-step="{step}" '
            f'data-ui-coach-steps="{steps}" data-ui-coach-dim="{"on" if dim else "off"}"{" data-ui-coach-open" if open else ""}>'
            f'{spot}<div class="ui-coach-ring" data-ui-coach-ring hidden></div>'
            + _sheet_dialog(body, key, escape(title), f'aria-label="{close}" title="{close}"') + "</div>")


def tour_html(steps: Sequence[dict[str, str]], *, id: str, open: bool = True, ok_label: str = "OK", next_label: str = "次へ",
              skip_label: str | None = "スキップ", close_label: str = "閉じる",
              open_label: str | None = None, chrome_help: bool = False) -> str:
    """🔦 A tour: ``steps`` (``{"target", "title", "text"}`` each) as coachmarks shown one at a time in order (``n/m``, 次へ, OK on the
    last, skip). 次へ opens the next, a dot opens its step, and OK, skip, ✖️ and Esc end it: coachmark.js sends ``ui-tour``
    (``detail: {action, step, steps}``, action ``done`` for OK, else ``skip``, ``close``, ``escape`` or ``replaced``). ``open`` starts it when the
    page loads; ``startTour(element, step)`` starts it again. ``open_label`` creates a reusable opener; ``chrome_help=True`` with
    ``open=False`` places the opener in the current view's ⋯ menu, or leaves it inline when there is no chrome."""
    if type(chrome_help) is not bool or (chrome_help and open):
        raise ValueError("chrome_help requires a boolean and open=False")
    if chrome_help and open_label is None:
        open_label = "💡 ヒント"
    if open_label is not None and (not isinstance(open_label, str) or not open_label.strip()):
        raise ValueError("open_label is nonempty text or None")
    if not isinstance(steps, (list, tuple)) or not steps:
        raise ValueError("a tour is a list of one or more steps")
    if type(open) is not bool:
        raise ValueError("a tour's open is True or False")
    key, count = _element_id(id), len(steps)
    marks = []
    for n, row in enumerate(steps, 1):
        if not isinstance(row, dict) or set(row) != {"target", "title", "text"}:
            raise ValueError("a tour step is {target, title, text}")
        marks.append(coachmark_html(row["target"], row["text"], id=f"{key}-{n}", title=row["title"], step=n, steps=count, open=False,
                                    ok_label=ok_label, next_label=next_label, skip_label=skip_label, close_label=close_label))
    help_attr = ' data-chrome-help="hint"' if chrome_help else ""
    opener = (f'<button type="button" class="ui-button" data-ui-tour-start="{key}" aria-haspopup="dialog" aria-controls="{key}"{help_attr}>{escape(open_label)}</button>'
              if open_label is not None else "")
    return opener + f'<div class="ui-tour" id="{key}" data-ui-tour{" data-ui-tour-open" if open else ""}>' + "".join(marks) + "</div>"


_CSS["coachmark.css"] = (
    # 🔦 The ring is one fixed box over the target: its border is the ring and its spread shadow the dim; pointer-events:none, so the
    # target and the page still take a tap. The card is the bottom sheet (sheet.css), beside the page (not modal), above the dim.
    "@layer components{.ui-coach-ring{position:fixed;z-index:60;box-sizing:border-box;pointer-events:none;border:3px solid var(--ui-accent);"
    "border-radius:var(--ui-radius)}.ui-coach[data-ui-coach-dim=on]>.ui-coach-ring{box-shadow:0 0 0 200vmax rgb(0 0 0/.55)}"
    ".ui-coach>.ui-sheet{z-index:61}.ui-coach>.ui-sheet[data-ui-coach-side=top]{inset:0 0 auto 0;border-top:0;border-bottom:1px solid var(--ui-border);"
    "border-radius:0 0 16px 16px;padding-top:env(safe-area-inset-top)}"
    ".ui-coach-text{margin:0;overflow-wrap:anywhere}.ui-coach .ui-pager{margin:8px 0 0}"
    ".ui-coach-actions{display:flex;flex-wrap:wrap;justify-content:flex-end;gap:8px;margin:12px 0 8px}"
    ".ui-coach-actions .ui-button{min-width:44px;min-height:44px}"
    ".ui-coach-spot{position:fixed;z-index:55;display:inline-flex;align-items:center;justify-content:center;box-sizing:border-box;width:44px;height:44px;"
    "padding:0;font-size:20px;line-height:1;color:var(--ui-fg);background:var(--ui-panel);border:2px solid var(--ui-accent);border-radius:50%;"
    "cursor:pointer;touch-action:manipulation}.ui-coach-ring[hidden],.ui-coach-spot[hidden]{display:none}"
    "@media(forced-colors:active){.ui-coach-ring,.ui-coach-spot{border-color:Highlight}}}\n")

_JS["coachmark.js"] = r"""/* 🔦 coachmark_html / tour_html: one coachmark open at a time (opening one closes the others with "replaced"); the target is scrolled
   to the middle at once (no smooth scroll) and ringed by a fixed box whose shadow dims the rest, and the card (a non-modal dialog) stands on the
   free side. ✖️, Esc, OK, 次へ, skip and a dot close it and send ui-coachmark {action, step, steps, to?}; a tour opens its next step or sends
   ui-tour. When the last closes, the focus goes back to where it was. Nothing stored or sent. */
let coachFrom=null,coachChain=false;
/* The target, or null when there is none to light: a selector the browser refuses (only this coachmark goes without its target; the others
   still bind), no element, or an element with no box (display:none, zero width or height), which would put the ring at the top left. */
export function coachTarget(box){
  let el;try{el=document.querySelector(box.dataset.uiCoachTarget)}catch{return null}
  const r=el&&el.getBoundingClientRect();
  return r&&r.width>0&&r.height>0?el:null;
}
/* 💡 outside the target, so none of its tap area is covered: at its right, else its left, else above, else below; kept on the screen. */
export function coachSpotAt(r){
  const w=innerWidth,h=innerHeight,mid=r.top+r.height/2-22,center=r.left+r.width/2-22;
  const [x,y]=r.right+48<=w?[r.right+4,mid]:r.left>=48?[r.left-48,mid]:r.top>=48?[center,r.top-48]:[center,r.bottom+4];
  return [Math.min(w-44,Math.max(0,x)),Math.min(h-44,Math.max(0,y))];
}
const coachOpen=()=>document.querySelector("[data-ui-coach]>dialog[open]");
export function placeCoachmark(box){
  const dialog=box.querySelector(":scope>dialog"),ring=box.querySelector(":scope>[data-ui-coach-ring]"),spot=box.querySelector(":scope>[data-ui-coach-spot]");
  const el=coachTarget(box),r=el&&el.getBoundingClientRect();
  if(spot){spot.hidden=!el;if(el){const [x,y]=coachSpotAt(r);spot.style.left=`${x}px`;spot.style.top=`${y}px`}}
  ring.hidden=!(el&&dialog.open);
  if(ring.hidden){dialog.dataset.uiCoachSide="bottom";dialog.style.maxHeight="";return}
  Object.assign(ring.style,{left:`${r.left-4}px`,top:`${r.top-4}px`,width:`${r.width+8}px`,height:`${r.height+8}px`});
  const above=r.top,below=innerHeight-r.bottom,side=below>=above?"bottom":"top";
  dialog.dataset.uiCoachSide=side;dialog.style.maxHeight=`${Math.max(120,Math.floor((side==="bottom"?below:above)-16))}px`;
}
export function openCoachmark(box){
  const dialog=box.querySelector(":scope>dialog");
  if(!coachOpen()&&!coachChain)coachFrom=document.activeElement;
  for(const other of document.querySelectorAll("[data-ui-coach]>dialog[open]"))if(other!==dialog)other.close("replaced");
  if(dialog.open)return;
  const el=coachTarget(box);
  if(el)el.scrollIntoView({block:"center",inline:"nearest",behavior:"instant"});
  dialog.returnValue="";dialog.show();placeCoachmark(box);
}
export function bindCoachmarks(root=document){
  for(const box of root.querySelectorAll("[data-ui-coach]")){
    if(!once("coachmark",box))continue;
    const dialog=box.querySelector(":scope>dialog"),spot=box.querySelector(":scope>[data-ui-coach-spot]");let to=0;
    if(spot)spot.addEventListener("click",()=>openCoachmark(box));
    dialog.addEventListener("click",event=>{   // a dot: this coachmark asks for that step (the pager itself never moves)
      const dot=event.target.closest("[data-ui-pager-to]");if(!dot)return;
      event.stopPropagation();to=Number(dot.dataset.uiPagerTo)+1;dialog.close("goto");
    },true);
    dialog.addEventListener("close",()=>{
      placeCoachmark(box);
      const detail={action:dialog.returnValue,step:Number(box.dataset.uiCoachStep),steps:Number(box.dataset.uiCoachSteps)};
      if(detail.action==="goto")detail.to=to;
      coachChain=true;box.dispatchEvent(new CustomEvent("ui-coachmark",{bubbles:true,detail}));coachChain=false;
      if(!coachOpen())coachFrom.focus();
    });
    placeCoachmark(box);
    if("uiCoachOpen"in box.dataset)openCoachmark(box);
  }
}
export function startTour(tour,step=1){openCoachmark(tour.querySelectorAll(":scope>[data-ui-coach]")[step-1])}
export function bindTours(root=document){
  for(const tour of root.querySelectorAll("[data-ui-tour]")){
    if(!once("tour",tour))continue;
    tour.addEventListener("ui-coachmark",event=>{
      const {action,step,steps,to}=event.detail;
      if(action==="next"||action==="goto")startTour(tour,action==="next"?step+1:to);
      else tour.dispatchEvent(new CustomEvent("ui-tour",{bubbles:true,detail:{action:action==="ok"?"done":action,step,steps}}));
    });
    if("uiTourOpen"in tour.dataset)startTour(tour);
  }
}
if(typeof document!=="undefined"){
  document.addEventListener("keydown",event=>{if(event.key==="Escape")for(const d of document.querySelectorAll("[data-ui-coach]>dialog[open]"))d.close("escape")});
  const all=()=>{for(const box of document.querySelectorAll("[data-ui-coach]"))placeCoachmark(box)};
  addEventListener("resize",all);addEventListener("scroll",all,{capture:true,passive:true});
  document.addEventListener("click",event=>{
    const button=event.target instanceof Element&&event.target.closest("[data-ui-tour-start]");
    if(!button)return;
    const tour=document.getElementById(button.dataset.uiTourStart);
    if(tour?.hasAttribute("data-ui-tour")){bindCoachmarks();bindTours();startTour(tour);}
  });
  document.addEventListener("ui-chrome-view",()=>{bindCoachmarks();bindTours()});   // 🧰 a view's coachmarks (views.js runs this module once a page)
  bindCoachmarks();bindTours();
}
"""


def seed_dial_html(*, maximum: int = 99) -> str:
    """The controls ``bindSeed()`` from theme.js binds: a dial (range), the number it shows, 🎲 for a random seed and ✖️ for the named theme again."""
    if type(maximum) is not int or not 1 <= maximum <= 2**31 - 1:
        raise ValueError("the dial's maximum is an integer from 1 to 2147483647")
    return ('<fieldset class="ui-layout-switch ui-seed"><legend>🎲 seed</legend>'
            f'<input class="ui-seed-dial" type="range" min="0" max="{maximum}" step="1" value="0" data-ui-seed aria-label="seed">'
            '<output class="ui-seed-out" data-ui-seed-out aria-live="polite">–</output>'
            + seed_roll_html("ui-button") +
            '<button class="ui-button" type="button" data-ui-seed-off aria-label="Back to the named theme" title="Back to the named theme">✖️</button></fieldset>')


# --- Pages and examples as Python data: specs in, single-file pages out (no HTML files) ---------------
# MCP/API stubs and mocks are one function call. The mock is declarative: a JSON template whose "$input"
# is replaced by what was typed, evaluated the same way here (stub_response) and in the browser.

_CSS["coordinates.css"] = asset_text("coordinates.css")



def _math_round(value: float) -> int:
    """JavaScript's Math.round: halves go up (also for negatives); shared by image and slide rendering."""
    floor = math.floor(value)
    return floor + 1 if value - floor >= 0.5 else floor


# --- Platform adapters: where each page is checked on a real browser (BrowserTestKit's btk-platform-adapter/1) --------------------------------
# BrowserTestKit's platform_probe.py opens a page in an OS x browser x device environment, checks that its key elements fit the screen without overflow, overlap
# or clipping at several widths, and that a real click (a tap on touch profiles) changes one thing the page promises. The adapter says only what is app-owned:
# the selectors and that one postcondition. Written here from Python (nothing is committed as JSON); ``--btk-adapter ID --url URL`` prints one. Pages that only
# link elsewhere (the front page, the examples index) have no state to observe and no adapter.
# A <select> is not listed as an element: WebKit reports its scrollWidth wider than its clientWidth, which the probe reads as clipping (seen on WebKit 27 on Linux),
# so a select is covered through its label.

BTK_ADAPTER_BASE = "http://127.0.0.1:8000/examples/"
BTK_ADAPTERS: dict[str, dict[str, Any]] = {
    "pswb-showcase": {"page": "showcase.html", "elements": ["#showcase .ui-shell-title", "#showcase [data-ui-theme-switch]", "#showcase [data-ui-toggle]"],
                        "click": {"target": "#showcase [data-ui-toggle]", "observe": "#showcase [data-ui-toggle]", "attribute": "aria-label", "before": "Favorite this page", "after": "Remove from favorites"}},
    "pswb-door": {"page": "door.html", "elements": ["#door h2", "#door label[for=\"door-select\"]", "#door [data-door-draw]"],
                    "click": {"target": "#door [data-door-draw]", "observe": "#door", "attribute": "data-door-draws", "before": "0", "after": "1"}},
    "pswb-current-item": {"page": "current-item.html", "elements": ["#process-steps", "#next-step", "#clear-step"],
                            "click": {"target": "#next-step", "observe": "#process-steps > li:nth-child(2)",
                                      "attribute": "aria-current", "before": None, "after": "step"}},
    "pswb-coordinates": {"page": "coordinates.html", "elements": ["#coord h2", "#coord-lat", "#coord-lon", "#coord-url", "#coord [data-use-url]"],
                           "click": {"target": "#coord [data-use-url]", "observe": "#coord [data-status]", "attribute": "textContent", "before": "Valid.",
                                     "after": "Could not find latitude/longitude in that Maps URL."}},
    "pswb-image-studio": {"page": "image-studio.html", "elements": ["#imagestudio h2", "#imagestudio [data-is=\"board\"]", "#imagestudio [data-is=\"undo\"]", "#imagestudio [data-is=\"blank\"]"],
                            "click": {"target": "#imagestudio [data-is=\"blank\"]", "observe": "#imagestudio", "attribute": "data-layers", "before": "8", "after": "0"}},
    # The tools are lower on the page, so this one opens at their heading (#is-tools-title) to keep everything on the first screen.
    "pswb-image-stamp": {"page": "image-studio.html", "fragment": "is-tools-title", "elements": ["#is-tools-title", "#imagestudio [data-is=\"text\"]", "#imagestudio [data-stamp=\"🌱\"]"],
                           "click": {"target": "#imagestudio [data-stamp=\"🌱\"]", "observe": "#imagestudio", "attribute": "data-tool", "before": "select", "after": "stamp"}},
}


def btk_adapter_url(spec: dict[str, Any], base: str = BTK_ADAPTER_BASE) -> str:
    """The page address for an adapter spec: ``base`` + the page, then ``#fragment`` when the spec opens at an anchor (so everything it checks is on the first screen)."""
    return base + spec["page"] + ("#" + spec["fragment"] if spec.get("fragment") else "")


def btk_adapter(adapter_id: str, url: str | None = None) -> dict[str, Any]:
    """The ``btk-platform-adapter/1`` for one of ``BTK_ADAPTERS``; ``url`` replaces the default local address (``BTK_ADAPTER_BASE`` + the page)."""
    try:
        spec = BTK_ADAPTERS[adapter_id]
    except KeyError:
        raise ValueError(f"unknown adapter: {adapter_id!r}; one of {', '.join(sorted(BTK_ADAPTERS))}") from None
    return {"schema": "btk-platform-adapter/1", "id": adapter_id, "url": url or btk_adapter_url(spec), "elements": list(spec["elements"]), "click": dict(spec["click"])}


# 🎛️ studio.css: the shared row of controls (.ui-studio-row: the GIF maker, the play studio, the portfolio's tools and DRAgoWing's heatmap page).
_CSS["studio.css"] = ("@layer components{.ui-studio-row{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin:8px 0}"
                      ".ui-studio-row .ui-input:not([type=color]){flex:1 1 192px;min-width:0}"   # 🎨 a swatch never stretches into a bar
                      ".ui-studio-row :is(.ui-button,.ui-input,select){min-height:48px;box-sizing:border-box}"   # 📏 one 48px row
                      ".ui-studio-row input[type=color]{flex:none;inline-size:48px;block-size:48px;padding:0}"
                      ".ui-studio{display:grid;gap:8px;min-width:0}.ui-studio-lead{margin:0}"
                      ".ui-studio-output{min-width:0}.ui-studio-output:empty{display:none}"
                      ".ui-studio-details{margin:0}"
                      # 📚 wrapping category buttons keep one row height; ⏩ a parameter label keeps a gap before its input (#674)
                      ".ui-studio-row>label,.ui-studio-row label{display:inline-flex;align-items:center;gap:8px;min-width:0}"
                      ".ui-studio-row label>input[type=file]{min-width:0;box-sizing:border-box}"
                      ".ui-choice-nav{display:flex;flex-wrap:wrap;align-items:stretch;gap:8px}"
                      ".ui-choice-nav>.ui-button{display:inline-flex;align-items:center;justify-content:flex-start;"
                      "min-height:48px;white-space:normal;overflow-wrap:anywhere;text-align:start;box-sizing:border-box}}")



DOOR_SCHEMA = "pswb-door/1"
_DOOR_DROP = "︎️ \t\n\v\f\r\x1c\x1d\x1e\x1f\x85\xa0                　"
_DOOR_DROP_RE = re.compile("[" + _DOOR_DROP + "]")


def emoji_key(emoji: str) -> str:
    """An emoji as the notation compares it: spaces and variation selectors (text or emoji presentation) removed, so ``🗺️`` and ``🗺`` are one page."""
    return _DOOR_DROP_RE.sub("", emoji)


def _door_href(value: Any) -> str:
    """A target the Door may open: a relative path or an http(s) address; never ``//host``, ``javascript:`` and the like."""
    if not isinstance(value, str) or not value or len(value) > 512 or any(ord(c) <= 32 or ord(c) == 127 or c == "\\" for c in value):
        raise ValueError("href must be a path or an http(s) address without spaces or controls")
    parts = urlsplit(value)
    if parts.scheme not in ("", "http", "https") or (not parts.scheme and (parts.netloc or value.startswith("//"))) or (parts.scheme and not parts.netloc):
        raise ValueError(f"href must be a relative path or an http(s) address: {value!r}")
    return value

def _chrome_icon(glyph: str, svg_icons: bool = False) -> str:
    """Presentation of an already escaped common-control glyph; bare-file consumers keep the emoji."""
    if not svg_icons:
        return glyph
    try:
        from pswlib.chrome_icons import icon_html
    except ModuleNotFoundError:
        return glyph
    return icon_html(glyph)


def _chrome_icon_notice(svg_icons: bool = False) -> str:
    """The same provider notice accompanies each independently emitted chrome or door."""
    if not svg_icons:
        return ""
    try:
        from pswlib.chrome_icons import license_html
    except ModuleNotFoundError:
        return ""
    return license_html()




# ── 🧰 The chrome: the header and side of a page that is not a world ───────────────────────────────────────────────────────────────
# 📟 a board (a title, a scrolling line, the clock HH:MM:SS, "in N min"), 🏠 back, ⭐ starred places of every page that shares the
# chrome's id, ⚙️ (⏯️ stop the board, 🌐 every word it brings in eleven languages, 🎨 the colors), 🗒️ this page (itself, its sections, the rows it gives),
# ⋯ this screen (🔝 🔚 ↔️) and the emoji a page adds, key → feature. The classes are those of the portfolio world's shell
# (ui-world-*), so a world and a tool page look alike. Nothing is sent; ⭐ and 🌐 are kept in this browser, under the chrome's id.
CHROME_LANGS = (('ja', '日本語'), ('en', 'English'), ('fr', 'Français'), ('es', 'Español'), ('pt', 'Português'), ('ar', 'العربية'), ('zh', '中文'), ('ru', 'Русский'), ('id', 'Bahasa Indonesia'), ('de', 'Deutsch'), ('sw', 'Kiswahili'))
_CHROME_WORDS = {
    "field-hint": ("入力してください", "Enter a value", "Saisissez une valeur", "Introduce un valor", "Digite um valor", "أدخل قيمة", "请输入内容", "Введите значение", "Masukkan nilai", "Wert eingeben", "Weka thamani"),
    "home": ("ホーム", "Home", "Accueil", "Inicio", "Início", "الرئيسية", "首页", "Главная", "Beranda", "Startseite", "Mwanzo"),
    "favorites": ("お気に入り", "Favorites", "Favoris", "Favoritos", "Favoritos", "المفضلة", "收藏", "Избранное", "Favorit", "Favoriten", "Vipendwa"),
    "text_like": ("テキスト風", "Text-like", "Style texte", "Estilo texto", "Estilo texto", "نمط نصي", "文字风格", "Текстовый вид", "Gaya teks", "Textstil", "Mtindo wa maandishi"),   # 🔤 🔘's words-or-icons switch
    "switches": ("オン・オフ", "On / off", "Activer / désactiver", "Activar / desactivar", "Ligar / desligar", "تشغيل / إيقاف", "开关", "Вкл / выкл", "Hidup / mati", "Ein / aus", "Washa / zima"),
    "settings": ("全体設定", "Settings", "Réglages", "Ajustes", "Configurações", "الإعدادات", "设置", "Настройки", "Pengaturan", "Einstellungen", "Mipangilio"),
    "save": ("このページを保存", "Save this page", "Enregistrer cette page", "Guardar esta página", "Salvar esta página", "حفظ هذه الصفحة", "保存此页", "Сохранить эту страницу", "Simpan halaman ini", "Diese Seite speichern", "Hifadhi ukurasa huu"),
    "open": ("ファイルを開く", "Open a file", "Ouvrir un fichier", "Abrir un archivo", "Abrir um arquivo", "فتح ملف", "打开文件", "Открыть файл", "Buka berkas", "Datei öffnen", "Fungua faili"),
    "save-load": ("保存した JSON から戻す", "Restore from a saved JSON", "Restaurer depuis un JSON enregistré", "Restaurar desde un JSON guardado", "Restaurar de um JSON salvo", "الاستعادة من JSON محفوظ", "从保存的 JSON 恢复", "Восстановить из сохранённого JSON", "Pulihkan dari JSON tersimpan", "Aus gespeichertem JSON wiederherstellen", "Rejesha kutoka JSON iliyohifadhiwa"),
    "fav-empty": ("お気に入りはまだありません", "No favorites yet", "Aucun favori pour le moment", "Aún no hay favoritos", "Ainda não há favoritos", "لا توجد مفضلة بعد", "还没有收藏", "Избранного пока нет", "Belum ada favorit", "Noch keine Favoriten", "Bado hakuna vipendwa"),
    "clip-clear": ("コピー履歴を消す", "Clear the copies", "Effacer les copies", "Borrar las copias", "Apagar as cópias", "مسح النسخ", "清除复制记录", "Очистить копии", "Hapus salinan", "Kopien löschen", "Futa nakala"),
    "places": ("行き先の一覧", "Places", "Lieux", "Lugares", "Lugares", "الأماكن", "地点", "Места", "Tempat", "Orte", "Maeneo"),
    "help": ("使い方", "How to use", "Mode d'emploi", "Cómo se usa", "Como usar", "طريقة الاستخدام", "使用方法", "Как пользоваться", "Cara pakai", "Bedienung", "Jinsi ya kutumia"),
    "hint": ("ヒント", "Hints", "Astuces", "Pistas", "Dicas", "تلميحات", "提示", "Подсказки", "Petunjuk", "Tipps", "Vidokezo"),
    "screen": ("この画面の操作", "This screen", "Cet écran", "Esta pantalla", "Esta tela", "هذه الشاشة", "本屏幕", "Этот экран", "Layar ini", "Dieser Bildschirm", "Skrini hii"),
    "pause": ("動きを止める", "Pause motion", "Arrêter le mouvement", "Pausar el movimiento", "Pausar o movimento", "إيقاف الحركة", "暂停动态", "Остановить движение", "Jeda gerakan", "Bewegung anhalten", "Simamisha mwendo"),
    "language": ("言語", "Language", "Langue", "Idioma", "Idioma", "اللغة", "语言", "Язык", "Bahasa", "Sprache", "Lugha"),
    "star": ("お気に入り", "Favorite", "Favori", "Favorito", "Favorito", "مفضلة", "收藏", "В избранное", "Favorit", "Favorit", "Pendwa"),
    "up": ("上へ", "Up", "Haut", "Arriba", "Cima", "أعلى", "上", "Вверх", "Atas", "Hoch", "Juu"),
    "down": ("下へ", "Down", "Bas", "Abajo", "Baixo", "أسفل", "下", "Вниз", "Bawah", "Runter", "Chini"),
    "scroll-region": ("横スクロール領域へ", "Go to horizontal scroll region", "Aller à la zone de défilement horizontal", "Ir a la zona de desplazamiento horizontal", "Ir à área de rolagem horizontal", "انتقل إلى منطقة التمرير الأفقي", "转到横向滚动区域", "Перейти к области горизонтальной прокрутки", "Ke area gulir horizontal", "Zum horizontalen Scrollbereich", "Nenda kwenye eneo la kusogeza kwa mlalo"),
    "close": ("閉じる", "Close", "Fermer", "Cerrar", "Fechar", "إغلاق", "关闭", "Закрыть", "Tutup", "Schließen", "Funga"),
    "theme": ("配色", "Colors", "Couleurs", "Colores", "Cores", "الألوان", "颜色", "Цвета", "Warna", "Farben", "Rangi"),
    "own": ("このページの色", "This page's own", "Couleurs de la page", "Colores de la página", "Cores da página", "ألوان الصفحة", "页面自带的颜色", "Цвета страницы", "Warna halaman ini", "Farben der Seite", "Rangi za ukurasa"),
    # 🎨 the palettes by name (⚙️'s 🎨 list): a Japanese page reads them in Japanese, 🌐 switches them (#627)
    "theme-modern": ("モダン", "Modern", "Moderne", "Moderno", "Moderno", "عصري", "现代", "Современная", "Modern", "Modern", "Kisasa"),
    "theme-github-like": ("GitHub風", "GitHub-like", "Style GitHub", "Estilo GitHub", "Estilo GitHub", "نمط GitHub", "GitHub 风格", "Как GitHub", "Gaya GitHub", "GitHub-Stil", "Mtindo wa GitHub"),
    "theme-green": ("緑", "Green", "Vert", "Verde", "Verde", "أخضر", "绿色", "Зелёная", "Hijau", "Grün", "Kijani"),
    "theme-red": ("赤", "Red", "Rouge", "Rojo", "Vermelho", "أحمر", "红色", "Красная", "Merah", "Rot", "Nyekundu"),
    "theme-blue": ("青", "Blue", "Bleu", "Azul", "Azul", "أزرق", "蓝色", "Синяя", "Biru", "Blau", "Bluu"),
    "theme-purple": ("紫", "Purple", "Violet", "Morado", "Roxo", "بنفسجي", "紫色", "Фиолетовая", "Ungu", "Lila", "Zambarau"),
    "theme-terminal": ("端末", "Terminal", "Terminal", "Terminal", "Terminal", "طرفية", "终端", "Терминал", "Terminal", "Terminal", "Kituo"),
    "face-style": ("顔のスタイル", "Face style", "Style du visage", "Estilo de cara", "Estilo do rosto", "نمط الوجه", "面部样式", "Стиль лица", "Gaya wajah", "Gesichtsstil", "Mtindo wa uso"),
    "face-style-flat": ("平面", "Flat", "Plat", "Plano", "Plano", "مسطّح", "平面风格", "Плоское", "Datar", "Flach", "Bapa"),
    "face-style-solid": ("立体", "Solid", "En relief", "En relieve", "Em relevo", "مجسّم", "立体风格", "Объёмное", "Timbul", "Räumlich", "Yenye ujazo"),
    "face": ("🫧 の部位", "🫧 parts", "🫧 parties", "🫧 partes", "🫧 partes", "🫧 الأجزاء", "🫧 部分", "🫧 части", "🫧 bagian", "🫧 Teile", "🫧 sehemu"),
    "part": ("部位", "Part", "Partie", "Parte", "Parte", "الجزء", "部分", "Часть", "Bagian", "Teil", "Sehemu"),
    "part-color": ("部位の色", "Part color", "Couleur de la partie", "Color de la parte", "Cor da parte", "لون الجزء", "部分颜色", "Цвет части", "Warna bagian", "Teilfarbe", "Rangi ya sehemu"),
    "part-reset": ("既定に戻す", "Back to default", "Par défaut", "Por defecto", "Voltar ao padrão", "الافتراضي", "恢复默认", "По умолчанию", "Kembali ke bawaan", "Standard", "Rudisha chaguo-msingi"),
    "parts-reset": ("すべて既定に", "All to default", "Tout par défaut", "Todo por defecto", "Tudo ao padrão", "الكل إلى الافتراضي", "全部恢复默认", "Всё по умолчанию", "Semua ke bawaan", "Alles auf Standard", "Zote kwa chaguo-msingi"),
    "head": ("頭", "Head", "Tête", "Cabeza", "Cabeça", "الرأس", "头", "Голова", "Kepala", "Kopf", "Kichwa"),
    "eyes": ("目", "Eyes", "Yeux", "Ojos", "Olhos", "العينان", "眼睛", "Глаза", "Mata", "Augen", "Macho"),
    "cheeks": ("頬", "Cheeks", "Joues", "Mejillas", "Bochechas", "الخدان", "脸颊", "Щёки", "Pipi", "Wangen", "Mashavu"),
    "mouth": ("口", "Mouth", "Bouche", "Boca", "Boca", "الفم", "嘴", "Рот", "Mulut", "Mund", "Mdomo"),
    "blink": ("まばたき", "Blink", "Cligner des yeux", "Parpadear", "Piscar", "رمش", "眨眼", "Моргнуть", "Berkedip", "Blinzeln", "Pepesa"),
    "links": ("関連リンク", "Related links", "Liens associés", "Enlaces relacionados", "Links relacionados", "روابط ذات صلة", "相关链接", "Связанные ссылки", "Tautan terkait", "Verwandte Links", "Viungo vinavyohusiana"),
    "portfolio": ("ポートフォリオ", "Portfolio", "Portfolio", "Portafolio", "Portfólio", "معرض الأعمال", "作品集", "Портфолио", "Portofolio", "Portfolio", "Mkusanyiko wa kazi"),
    "repository": ("GitHub リポジトリ", "GitHub repository", "Dépôt GitHub", "Repositorio de GitHub", "Repositório no GitHub", "مستودع GitHub", "GitHub 仓库", "Репозиторий GitHub", "Repositori GitHub", "GitHub-Repository", "Hazina ya GitHub"),
    "door": ("ドア to ドア", "Door-to-Door", "De porte à porte", "De puerta en puerta", "De porta em porta", "من باب إلى باب", "门到门", "От двери к двери", "Dari pintu ke pintu", "Von Tür zu Tür", "Mlango kwa mlango"),
    "current": ("（いまのページ）", " (current)", " (actuelle)", " (actual)", " (atual)", " (الحالية)", "（当前）", " (текущая)", " (saat ini)", " (aktuell)", " (ya sasa)"),
    "size": ("このページの大きさ（HTML）", "Size of this page (HTML)", "Taille de cette page (HTML)", "Tamaño de esta página (HTML)", "Tamanho desta página (HTML)", "حجم هذه الصفحة (HTML)", "本页大小（HTML）", "Размер этой страницы (HTML)", "Ukuran halaman ini (HTML)", "Größe dieser Seite (HTML)", "Ukubwa wa ukurasa huu (HTML)"),
    "now": ("いま", "now", "maintenant", "ahora", "agora", "الآن", "现在", "сейчас", "sekarang", "jetzt", "sasa"),
    "in": ("あと{0}分", "in {0} min", "dans {0} min", "en {0} min", "em {0} min", "بعد {0} د", "{0} 分钟后", "через {0} мин", "{0} mnt lagi", "in {0} Min.", "baada ya dak. {0}"),
    "about": ("{0}：このページの案内。", "{0}: a guide to this page.", "{0} : le guide de cette page.", "{0}: la guía de esta página.", "{0}: o guia desta página.", "{0}: دليل هذه الصفحة.", "{0}：本页指南。", "{0}: путеводитель по этой странице.", "{0}: panduan halaman ini.", "{0}: Wegweiser dieser Seite.", "{0}: mwongozo wa ukurasa huu."),
    "spell": ("復活の呪文", "Restore spell", "Formule de reprise", "Hechizo de reanudación", "Feitiço de retomada", "تعويذة الاستئناف", "复活咒语", "Заклинание возврата", "Mantra pemulihan", "Wiederherstellungsformel", "Uchawi wa kurejesha"),
    "spell-write": ("いまの状態を呪文に", "Spell out this browser's state", "Écrire l'état de ce navigateur", "Escribir el estado de este navegador", "Escrever o estado deste navegador", "اكتب حالة هذا المتصفح", "把当前状态写成咒语", "Записать состояние браузера", "Tulis keadaan peramban ini", "Zustand dieses Browsers aufschreiben", "Andika hali ya kivinjari hiki"),
    "spell-cast": ("呪文を唱えて戻す", "Cast it to restore", "Lancer pour restaurer", "Lanzarlo para restaurar", "Lançar para restaurar", "ألقِها للاستعادة", "念咒恢复", "Произнести и восстановить", "Rapalkan untuk memulihkan", "Sprechen und wiederherstellen", "Tamka ili kurejesha"),
    "spell-hiragana": ("ひらがな", "Hiragana", "Hiragana", "Hiragana", "Hiragana", "هيراغانا", "平假名", "Хирагана", "Hiragana", "Hiragana", "Hiragana"),
    "spell-kana": ("ひらがな＋カタカナ", "Hiragana + Katakana", "Hiragana + Katakana", "Hiragana + Katakana", "Hiragana + Katakana", "هيراغانا + كاتاكانا", "平假名 + 片假名", "Хирагана + Катакана", "Hiragana + Katakana", "Hiragana + Katakana", "Hiragana + Katakana"),
    "spell-latin": ("ひらがな＋カタカナ＋英字", "Hiragana + Katakana + Latin letters", "Hiragana + Katakana + lettres latines", "Hiragana + Katakana + letras latinas", "Hiragana + Katakana + letras latinas", "هيراغانا + كاتاكانا + حروف لاتينية", "平假名 + 片假名 + 拉丁字母", "Хирагана + Катакана + латиница", "Hiragana + Katakana + huruf Latin", "Hiragana + Katakana + lateinische Buchstaben", "Hiragana + Katakana + herufi za Kilatini"),
    "spell-all": ("all（＋漢字）", "All (+ Kanji)", "Tout (+ Kanji)", "Todo (+ Kanji)", "Tudo (+ Kanji)", "الكل (+ كانجي)", "全部（加汉字）", "Все (+ Кандзи)", "Semua (+ Kanji)", "Alle (+ Kanji)", "Zote (+ Kanji)"),
    "spell-kinds": ("呪文の文字", "Spell characters", "Caractères de la formule", "Caracteres del hechizo", "Caracteres do feitiço", "حروف التعويذة", "咒语的字符", "Символы заклинания", "Huruf mantra", "Zeichen der Formel", "Herufi za uchawi"),
    "spell-wrong": ("じゅもんが ちがいます", "That spell is not right", "Cette formule n'est pas la bonne", "Ese hechizo no es correcto", "Esse feitiço não está certo", "هذه التعويذة غير صحيحة", "咒语不对", "Заклинание неверное", "Mantra itu salah", "Die Formel stimmt nicht", "Uchawi huo si sahihi"),
    "spell-failed": ("復元できませんでした。元のデータは残っています", "Restore failed. Original data was kept", "Restauration impossible. Les données d’origine sont conservées", "No se pudo restaurar. Se conservaron los datos originales", "Não foi possível restaurar. Os dados originais foram mantidos", "تعذرت الاستعادة. تم الاحتفاظ بالبيانات الأصلية", "恢复失败。原有数据已保留", "Не удалось восстановить. Исходные данные сохранены", "Pemulihan gagal. Data asli tetap tersimpan", "Wiederherstellung fehlgeschlagen. Die ursprünglichen Daten blieben erhalten", "Urejeshaji umeshindwa. Data ya awali imehifadhiwa"),
    "spell-partial": ("一部の値を元に戻せませんでした", "Some values could not be rolled back", "Certaines valeurs n’ont pas pu être rétablies", "No se pudieron revertir algunos valores", "Alguns valores não puderam ser revertidos", "تعذّر التراجع عن بعض القيم", "部分值无法回滚", "Не удалось откатить некоторые значения", "Beberapa nilai tidak dapat dikembalikan", "Einige Werte konnten nicht zurückgesetzt werden", "Baadhi ya thamani hazikuweza kurejeshwa"),
    "about2": ("🏠 で戻れます。", "🏠 takes you back home.", "🏠 ramène à l'accueil.", "🏠 vuelve al inicio.", "🏠 volta ao início.", "🏠 للعودة.", "🏠 返回首页。", "🏠 — обратно.", "🏠 kembali ke beranda.", "🏠 zurück.", "🏠 kurudi mwanzo."),
    "doors": ("出典・参考リンク", "Sources and references", "Sources et références", "Fuentes y referencias", "Fontes e referências", "المصادر والمراجع", "出处与参考", "Источники и ссылки", "Sumber dan rujukan", "Quellen und Verweise", "Vyanzo na marejeo"),
    "share": ("共有", "Share", "Partager", "Compartir", "Compartilhar", "مشاركة", "分享", "Поделиться", "Bagikan", "Teilen", "Shiriki"),
    "share-quote": ("引用文をコピー", "Copy quote", "Copier la citation", "Copiar cita", "Copiar citação", "نسخ الاقتباس", "复制引用", "Копировать цитату", "Salin kutipan", "Zitat kopieren", "Nakili nukuu"),
    "clip": ("クリップボード", "Clipboard", "Presse-papiers", "Portapapeles", "Área de transferência", "الحافظة", "剪贴板", "Буфер обмена", "Papan klip", "Zwischenablage", "Ubao wa kunakili"),
    "pin": ("このページをピン留め", "Pin this page", "Épingler cette page", "Fijar esta página", "Fixar esta página", "تثبيت هذه الصفحة", "固定此页", "Закрепить эту страницу", "Sematkan halaman ini", "Diese Seite anheften", "Bandika ukurasa huu"),
    "print": ("印刷", "Print", "Imprimer", "Imprimir", "Imprimir", "طباعة", "打印", "Печать", "Cetak", "Drucken", "Chapisha"),
    "fullscreen": ("全画面", "Full screen", "Plein écran", "Pantalla completa", "Tela cheia", "ملء الشاشة", "全屏", "Во весь экран", "Layar penuh", "Vollbild", "Skrini nzima"),
    "share-native": ("端末の共有メニュー", "Share from this device", "Partager depuis cet appareil", "Compartir desde este dispositivo", "Compartilhar deste dispositivo", "المشاركة من هذا الجهاز", "用本设备分享", "Поделиться с устройства", "Bagikan dari perangkat ini", "Von diesem Gerät teilen", "Shiriki kutoka kifaa hiki"),
    "share-link": ("アドレスをコピー", "Copy the address", "Copier l'adresse", "Copiar la dirección", "Copiar o endereço", "نسخ العنوان", "复制地址", "Копировать адрес", "Salin alamat", "Adresse kopieren", "Nakili anwani"),
    "share-x": ("X で共有", "Share on X", "Partager sur X", "Compartir en X", "Compartilhar no X", "مشاركة على X", "分享到 X", "Поделиться в X", "Bagikan di X", "Auf X teilen", "Shiriki kwenye X"),
}
def board_clock(now: float, offset_minutes: int) -> dict[str, Any]:
    """Project observed Unix seconds and UTC-offset minutes as a digital clock.

    The source (e.g. yourself.clock_facts) owns time acquisition. Preserve
    fractional minutes for the existing board's countdowns and gauges.
    """
    if type(now) not in (int, float) or not 0 <= now <= 253402214400:
        raise ValueError("now (Unix seconds) must be finite and from 0 to 253402214400")
    offset_minutes = _bounded_int(offset_minutes, "offset_minutes", -840, 840)
    seconds = (float(now) + offset_minutes * 60) % 86400
    whole = math.floor(seconds)
    return {"clock": f"{whole // 3600:02d}:{whole // 60 % 60:02d}:{whole % 60:02d}", "minutes": seconds / 60}


def chrome_word(key: str, lang: str = "ja", *args: Any) -> str:
    """🌐 One catalogue word in a language, its {0} {1} filled in (a word missing there is the English one): Python's chromeWord, for
    markup built with the catalogue's words (a world's header says ⭐ and ⚙️ in them, so 🌐 finds them)."""
    row = {**_CHROME_WORDS, **_PAGE_WORDS}[key]
    codes = [code for code, _ in CHROME_LANGS]
    return (row[codes.index(lang)] if lang in codes else row[1]).format(*args)


def _chrome_labels(value: Any, label: str, limit: int, codes: Sequence[str]) -> dict[str, str]:
    """A ``labels`` block: language code → words, for the codes allowed (the others come from ``label``/``text``)."""
    if not isinstance(value, dict) or set(value) - set(codes):
        raise ValueError(f"{label} maps language codes ({', '.join(codes)}) to words")
    return {code: _chrome_text(text, label, limit) for code, text in value.items()}
_CHROME_TAKEN = ('🏠', '⭐', '🎒', '⚙', '🌐', '🗒', '❓', '💡', '⋯', '🚪', '🖼', '📷', '🧹')   # emoji the chrome or a world uses itself; a tool of your own takes another
_CHROME_TOKEN = re.compile(r"[a-z0-9][a-z0-9-]{0,47}")


def _chrome_text(value: Any, label: str, limit: int) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError(f"{label} must be 1..{limit} characters")
    return value


def _chrome_href(value: Any) -> str:
    """Where a tool or a row leads: a path of this site (``./``, ``../``, ``/``; never ``//host``), a fragment or an ``https://`` address."""
    if not isinstance(value, str) or not 1 <= len(value) <= 200 or not re.fullmatch(r"(?:https://|\.{1,2}/|/(?!/)|#)[^\s\"'<>\\]*", value):
        raise ValueError("href is a ./ ../ / path, a # fragment or an https:// address, up to 200 characters")
    return value


def _chrome_texts(key: str, lang: str) -> str:
    """``data-texts`` of one catalogue word and the word itself, in the chrome's own language (🌐 swaps it later)."""
    codes = [code for code, _ in CHROME_LANGS]
    texts = dict(zip(codes, _CHROME_WORDS[key]))
    return f' data-texts="{_attr_json(texts)}">{escape(chrome_word(key, lang))}'


def _chrome_said(key: str, labels: dict[str, str] | None = None) -> str:
    """aria-label and title of one word (ja, the page's own); ``data-t`` names the word 🌐 swaps in, or ``labels`` carries a tool's own
    words. A tool's label with no words of other languages is just said: 🌐 finds it by its words when it is a catalogue word."""
    ja = labels["ja"] if labels else _CHROME_WORDS[key][0]
    said = f'aria-label="{escape(ja, quote=True)}" title="{escape(ja, quote=True)}"'
    if labels and set(labels.values()) == {ja}:
        return said
    return said + (f' data-labels="{_attr_json(labels)}"' if labels else f' data-t="{key}"')


def _chrome_menu(chrome_id: str, kind: str, glyph: str, attrs: str, panel: str, hidden: bool = False, *, svg_icons: bool = False) -> str:
    return (f'<details class="ui-world-menu" name="{chrome_id}-chrome-menus" data-menu="{kind}"{" hidden" if hidden else ""}><summary {attrs}>{_chrome_icon(glyph, svg_icons)}</summary>'
            f'<div class="ui-world-panel">{panel}</div></details>')


def _chrome_rows(rows: Any, name: str, limit: int = 16, least: int = 1) -> list[dict[str, Any]]:
    """The rows of a panel, each ``{label, href}`` (a link), ``{label, key}`` (an action: pressing it sends ``ui-chrome-action`` with
    ``detail.key`` from the chrome, and the page does the rest: save as this format, open that panel) or ``{label, key, options}`` (a
    choice, as 🌐 and 🎨 are: a pull-down of 2..24 ``{label, value}``; picking one sends ``detail.key`` and ``detail.value``, and the
    page shows what is in effect by setting the pull-down's value: ``[data-chrome-choice=key]``) or ``{label, key, on}`` (🔘 a switch,
    listed under the header's own 🔘 button beside ⭐ and ⚙️, which shows while there is one:
    ``on`` is ``True`` or ``False``, where it starts. The header keeps what the visitor set, with 🌐 and ⭐, says it on ``<html>`` as
    ``data-ui-off`` / ``data-ui-on`` (the keys, space-separated, so CSS alone can follow: ``:root[data-ui-off~="si"] .note{display:none}``)
    and sends ``detail.key`` with ``detail.value`` ``"on"`` or ``"off"``. A page whose switch is more than the press (a consent, a load
    that must finish) says what is in effect with ``ui-chrome-switch`` on ``document``, the same ``detail``: it is kept and shown, not
    sent back. What is only on or off belongs here, not in a pull-down. A switch may carry ``icon``: a drawn SVG, 24 px square,
    of ``<path>`` and ``<rect>`` only (what DRAgoWing's ``icon_svg`` writes), put before its track instead of its emoji, for a sign
    whose emoji another meaning keeps. Drawing is DRAgoWing's; here it is only placed)."""
    fields = ({"label", "href"}, {"label", "key"}, {"label", "key", "options"}, {"label", "key", "native"}, {"label", "key", "on"}, {"label", "key", "on", "icon"})
    if name == "home":
        fields += ({"label", "href", "labels"},)
    if (not isinstance(rows, list) or not least <= len(rows) <= limit
            or any(not isinstance(r, dict) or set(r) not in fields for r in rows)):
        raise ValueError(f"{name} lists {least}..{limit} {{label, href}}, {{label, key}}, {{label, key, options}} or {{label, key, on}}")
    built = []
    for r in rows:
        if "key" in r and (not isinstance(r["key"], str) or not _CHROME_TOKEN.fullmatch(r["key"])):
            raise ValueError(f"{name}: a key is a short lowercase token")
        if "native" in r and r["native"] is not True:
            raise ValueError(f"{name}: native must be true for an artifact action")
        if "on" in r and type(r["on"]) is not bool:
            raise ValueError(f"{name}: a switch's on is true or false")
        if "icon" in r and (not isinstance(r["icon"], str) or len(r["icon"]) > 32768 or not _CHROME_ICON.fullmatch(r["icon"])):
            raise ValueError(f"{name}: a switch's icon is a drawn SVG, 24 px square, of path and rect")
        options = r.get("options")
        if options is not None and (not isinstance(options, list) or not 2 <= len(options) <= 24 or any(
                not isinstance(o, dict) or set(o) != {"label", "value"} or not isinstance(o["value"], str) or not _CHROME_TOKEN.fullmatch(o["value"]) for o in options)
                or len({o["value"] for o in options}) != len(options)):
            raise ValueError(f"{name}: options are 2..24 {{label, value}}, each value a different short lowercase token")
        built.append({"label": _chrome_text(r["label"], "label", 40), **({"href": _chrome_href(r["href"])} if "href" in r else {"key": r["key"]}),
                      **({"options": [{"label": _chrome_text(o["label"], "label", 40), "value": o["value"]} for o in options]} if options else {}),
                      **({"native": True} if r.get("native") else {}), **({"on": r["on"]} if "on" in r else {}), **({"icon": r["icon"]} if "icon" in r else {}),
                      **({"labels": _chrome_labels(r["labels"], "home labels", 40, [c for c, _ in CHROME_LANGS[1:]])}
                         if "labels" in r else {})})
    return built


def _chrome_choice_html(r: dict[str, Any]) -> str:
    """A choice row as 🌐 and 🎨 are drawn: its emoji, then the pull-down, which says the words (``"🧾 Notation"``: 🧾, aria-label Notation)."""
    mark, _, words = r["label"].partition(" ")
    if not words or any(c.isalnum() for c in mark):
        mark, words = "", r["label"]
    said = escape(words, quote=True)
    return (f'<label class="ui-world-lang">{escape(mark)} <select data-chrome-choice="{r["key"]}" aria-label="{said}" title="{said}">'
            + "".join(f'<option value="{o["value"]}">{escape(o["label"])}</option>' for o in r["options"]) + '</select></label>')


def _chrome_switch_html(r: dict[str, Any]) -> str:
    """🔘 A switch of the header's 🔘 panel: its emoji (its words when it has none), then a native checkbox with ``role="switch"``
    (chrome.css draws the track, as switch.css does), which says the words. ``data-default`` is where it starts; chrome.js sets
    what the visitor kept."""
    mark, _, words = r["label"].partition(" ")
    if not words or any(c.isalnum() for c in mark):
        mark, words = r["label"], r["label"]
    said, face = escape(words, quote=True), escape(mark)
    if "icon" in r:                                   # 🖼️ its own picture, 24px, in place of an emoji another meaning keeps
        face = r["icon"].replace("<svg ", '<svg class="ui-world-switch-icon" aria-hidden="true" ', 1)
    return (f'<label class="ui-world-lang ui-world-switch">{face} <input type="checkbox" role="switch" data-chrome-switch="{r["key"]}" '
            f'data-default="{"on" if r["on"] else "off"}"{" checked" if r["on"] else ""} aria-label="{said}" title="{said}"></label>')


def _chrome_switches_html(rows: list[dict[str, Any]]) -> str:
    """🔘 The switches among ⚙️'s rows (those with ``on``), as the 🔘 panel lists them."""
    return "".join(_chrome_switch_html(r) for r in rows if "on" in r)


def _chrome_switches_slot(rows: list[dict[str, Any]]) -> str:
    """A view's switches, as its template brings them to 🔘 while it shows: nothing when it has none."""
    drawn = _chrome_switches_html(rows)
    return f'<div data-chrome-slot="switches">{drawn}</div>' if drawn else ""


def _chrome_rows_html(rows: list[dict[str, Any]]) -> str:
    choices = "".join(_chrome_choice_html(r) for r in rows if "options" in r)         # with 🌐 and 🎨, before the rows
    rows = [r for r in rows if "options" not in r and "on" not in r]                  # a switch is 🔘's (_chrome_switches_html)
    return choices + (('<ul class="ui-world-rows">' + "".join(
        f'<li><a href="{escape(r["href"], quote=True)}">{escape(r["label"])}</a></li>' if "href" in r
        else f'<li><button type="button" data-chrome-action="{r["key"]}"{(" data-chrome-native" if r.get("native") else "")}>{escape(r["label"])}</button></li>' for r in rows) + '</ul>') if rows else "")


def _chrome_tools(tools_in: Any) -> dict[str, dict[str, Any]]:
    """Up to 8 emoji of a page's own, key → one feature: ``href`` (the button is a link), ``links`` (a panel of up to 16 rows,
    ``_chrome_rows``: links, or actions the page answers, such as the formats a 💾 saves), ``body`` (a panel of words) or ``chat``
    (💬 a conversation in the shared sheet, ``sheet_html``'s dialog: ``chat_html``'s ``placeholder``, ``chips``, ``status``, ``ready``, ``python``, ``keep`` and optional ``chat_id``;
    one per chrome. A modal sheet on a phone; from 960px it stays open beside the page while you work there. The page answers:
    ``pswbChat.bindChat(document, {respond})``, and its address is its box's id, ``#<chrome id>-chat`` by default: a link to it opens it); ``label``,
    ``label_en``, ``labels`` (other languages) and ``slot`` (head | side)."""
    if not isinstance(tools_in, dict) or len(tools_in) > 8:
        raise ValueError("tools maps up to 8 emoji to a feature")
    tools: dict[str, dict[str, Any]] = {}
    plain = {emoji_key(t) for t in _CHROME_TAKEN}
    for emoji, tool in tools_in.items():
        if not isinstance(emoji, str) or not 1 <= len(emoji) <= 16 or any(c.isascii() for c in emoji):
            raise ValueError("emoji must be 1..16 non-ASCII characters")
        identity = emoji_key(emoji)
        if not identity:
            raise ValueError("emoji identity is empty")
        if identity in plain:
            raise ValueError(f"{emoji} is already used by the page itself; tools take other emoji")
        plain.add(identity)
        kinds = ("href", "links", "body", "chat")
        if not isinstance(tool, dict) or set(tool) - {"label", "label_en", "labels", "slot", *kinds} or sum(k in tool for k in kinds) != 1:
            raise ValueError("a tool has label, label_en, labels, slot and exactly one of href, links, body, chat")
        slot = tool.get("slot", "head")
        if slot not in ("head", "side"):
            raise ValueError("slot is head or side")
        label = _chrome_text(tool.get("label", emoji), "label", 24)
        built = {"label": label, "label_en": _chrome_text(tool.get("label_en", label), "label_en", 24), "slot": slot}
        more = _chrome_labels(tool.get("labels", {}), "labels", 24, [code for code, _ in CHROME_LANGS][2:])   # ja and en: label, label_en
        if more:
            built["labels"] = more
        if "href" in tool:
            built["href"] = _chrome_href(tool["href"])
        elif "links" in tool:
            built["links"] = _chrome_rows(tool["links"], "tool links")
        elif "chat" in tool:
            from pswlib.chat import _chat_python, chat_html   # 💬 #711 Phase 4: the chat lives in pswlib/chat.py

            chat = tool["chat"]
            if not isinstance(chat, dict) or set(chat) - {"placeholder", "chips", "status", "ready", "python", "keep", "chat_id"} or any("chat" in other for other in tools.values()):
                raise ValueError("a chrome has one chat, with placeholder, chips, status, ready, python, keep and chat_id")
            chips = chat.get("chips", [])
            if not isinstance(chips, list) or len(chips) > 8 or not isinstance(chat.get("ready", True), bool):
                raise ValueError("a chat has up to 8 chips, and ready is true or false")
            if type(chat.get("keep", False)) is not bool:
                raise ValueError("a chat's keep is true or false")
            built["chat"] = {"placeholder": _chrome_text(chat.get("placeholder", emoji), "placeholder", 80), "ready": chat.get("ready", True),
                             "chips": [chip if isinstance(chip, str) else tuple(chip) for chip in chips],
                             **({"status": _chrome_text(chat["status"], "status", 120)} if chat.get("status") else {}),
                             **({"python": _chat_python(chat["python"])} if chat.get("python") is not None else {}),
                             **({"keep": True} if chat.get("keep") else {}),
                             **({"chat_id": _element_id(chat["chat_id"])} if "chat_id" in chat else {})}
            chat_html(**built["chat"])                                 # 💬 a chip's own checks
        else:
            built["body"] = _chrome_text(tool["body"], "body", 400)
        tools[emoji] = built
    return tools


def _chrome_tool(emoji: str, tool: dict[str, Any], chrome_id: str = "tools", *, svg_icons: bool = False) -> str:
    attrs = _chrome_said("", {"ja": tool["label"], "en": tool["label_en"], **tool.get("labels", {})})
    if "chat" in tool:                                                 # 💬 in the shared sheet (sheet_html's): bindChrome opens it as one, or beside the page
        from pswlib.chat import chat_html   # 💬 #711 Phase 4: the chat lives in pswlib/chat.py

        words = {"ja": tool["label"], "en": tool["label_en"], **tool.get("labels", {})}
        name = escape(tool["label"]) if set(words.values()) == {tool["label"]} else (
            f'<span data-texts="{_attr_json(words)}">{escape(tool["label"])}</span>')
        chat = {"chat_id": f"{chrome_id}-chat", **tool["chat"]}
        return _chrome_menu(chrome_id, "chat", escape(emoji), attrs, _sheet_dialog(chat_html(**chat), f'{chat["chat_id"]}-sheet',
                                                                        f"{escape(emoji)} {name}", f'data-chat-shut {_chrome_said("close")}'), svg_icons=svg_icons)
    if "href" in tool:
        return f'<a class="ui-world-tool" href="{escape(tool["href"], quote=True)}" {attrs}>{_chrome_icon(escape(emoji), svg_icons)}</a>'
    if "links" in tool:
        panel = _chrome_rows_html(tool["links"])
    else:
        panel = f'<p>{escape(tool["body"])}</p>'
    return _chrome_menu(chrome_id, "tool", escape(emoji), attrs, panel, svg_icons=svg_icons)


_PAGE_FORMATS = ("markdown", "html", "json")


def _chrome_page_formats(value: Any) -> list[str]:
    """Explicit page snapshots, separate from the artifact's native formats."""
    if (not isinstance(value, list) or any(not isinstance(key, str) or key not in _PAGE_FORMATS for key in value)
            or len(set(value)) != len(value)):
        raise ValueError("page_formats lists distinct markdown, html, json formats")
    return list(value)


def _chrome_spell_spec(spell: Any) -> dict[str, Any] | None:
    if spell is not None:
        if (not isinstance(spell, dict) or set(spell) != {"scope", "keys"}
                or not isinstance(spell["scope"], str) or not _CHROME_TOKEN.fullmatch(spell["scope"])
                or not isinstance(spell["keys"], (list, tuple)) or not 1 <= len(spell["keys"]) <= 256
                or any(not isinstance(key, str) or not key or len(key) > 256 for key in spell["keys"])
                or len(set(spell["keys"])) != len(spell["keys"])):
            raise ValueError("spell requires a scope token and 1..256 distinct storage keys")
    return spell


def _chrome_spell_scopes(site: Any, artifacts: Sequence[Any]) -> None:
    """A scope denotes one state owner. Repeating the exact artifact contract is deliberate sharing."""
    owners: dict[str, set[str]] = {}
    claimed: dict[str, str] = {}
    if site:
        owners[site["scope"]] = set(site["keys"])
        claimed.update((key, site["scope"]) for key in site["keys"])
    for artifact in artifacts:
        if artifact is None:
            continue
        scope, keys = artifact["scope"], set(artifact["keys"])
        if (site and scope == site["scope"]) or (scope in owners and owners[scope] != keys):
            raise ValueError("spell scope must have exactly one state owner and key set")
        if any(key in claimed and claimed[key] != scope for key in keys):
            raise ValueError("spell storage keys overlap across scopes")
        owners[scope] = keys
        claimed.update((key, scope) for key in keys)


# 🖼️ A switch's icon as DRAgoWing's icon_svg writes it: numbers, colours and path letters only, so it is placed as it is.
_CHROME_ICON = re.compile(
    r'<svg xmlns="http://www\.w3\.org/2000/svg" width="24" height="24" viewBox="0 0 \d{1,3} \d{1,3}"(?: shape-rendering="crispEdges")?>'
    r'(?:<path d="[MmLlHhVvCcSsQqTtAaZz][0-9MmLlHhVvCcSsQqTtAaZz .,\-]*" fill="#[0-9a-fA-F]{6}"/>'
    r'|<rect x="\d{1,3}" y="\d{1,3}" width="1" height="1" fill="#[0-9a-fA-F]{6}" fill-opacity="[0-9.e\-]{1,24}"/>)+</svg>')


_CHROME_SPEC_KEYS = frozenset({
    "id", "lang", "words", "board", "home", "doors", "places", "tools", "settings",
    "screen", "open", "save", "page_formats", "replaces", "views", "spell", "artifact_spell",
})


def _chrome_validate_board(board: Any, codes: list[str]) -> dict[str, Any] | None:
    if board is None:
        return None
    if not isinstance(board, dict) or set(board) - {"title", "items"} or not isinstance(board.get("items"), list) or not 1 <= len(board["items"]) <= 12:
        raise ValueError("a chrome's board has a title and 1..12 items")
    items = []
    for item in board["items"]:
        if not isinstance(item, dict) or set(item) - {"text", "at", "labels"} or (item.get("at") is not None and not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", str(item["at"]))):
            raise ValueError("a board item has text, an optional at (HH:MM) and labels")
        items.append({"text": _chrome_text(item.get("text"), "text", 120), "at": item.get("at"),
                      **({"labels": _chrome_labels(item["labels"], "labels", 120, codes[1:])} if item.get("labels") else {})})
    return {"title": _chrome_text(board.get("title", "INFO"), "title", 24), "items": items}


def chrome_validate(spec: Any = None) -> dict[str, Any]:
    """``{"id", "lang", "words", "board", "home", "places", "tools", "settings", "screen", "spell"}``, all optional.

    ``id``      names the chrome; ⭐ and 🌐 are kept under it in this browser, so pages sharing an id share them (default ``tools``)
    ``lang``    the language the chrome starts in, one of CHROME_LANGS (default ``ja``; a visitor's 🌐 choice wins)
    ``words``   the site's own names 🌐 also switches, ``{"GIF工房": ["GIF studio", …]}``: a Japanese word, then the ten other languages
                in CHROME_LANGS order (up to 64). Wherever the page shows one (the board, 🗒️, 🚪, a card), alone or with an emoji or an
                arrow around it, it reads in the visitor's language
    ``board``   ``{"title", "items": [{"text", "at"?, "labels"?}]}``: a title (up to 24), 1..12 items (up to 120; ``at`` HH:MM gives
                "in N min"; ``labels``, language code → the item in that language, follows 🌐)
    ``home``    where 🏠 leads (left out: no 🏠): an address, or 1..8 ``{label, href, labels?}`` (the first is the top), which 🏠 then offers
                as a menu of its own: the top, then the other useful places (the portfolio's 🧰 tools, its projects)
    ``doors``   🚪 in the side: up to 32 ``{label, href}``, where the page points outside itself (the papers and OSS it cites);
                ``add_site_chrome`` reads them from the page (``page_doors``), so a link added to the page is a door
    ``places``  rows this page adds to its 🗒️, each ``{"label", "href"}`` with a ☆ (up to 32); the script lists the page itself (📍)
                and its sections ahead of them — on a screen of views, the view that shows (``ui-chrome-view``) and its own sections,
                with the headings (that have an id) of a frame it shows and may read, such as a preview; 🗒️ reads them again as it opens.
                🗒️ is this page's own: moving between pages is the door's (``door_html``)
    ``tools``   emoji of the page's own (``_chrome_tools``)
    ``settings`` rows the page adds to ⚙️ (up to 8, ``_chrome_rows``): another layout of the same page, a mode
    ``screen``  rows the page adds to ⋯ (up to 8): what belongs to this screen but not to its main buttons, such as a temporary shelf
    ``save``    rows the page adds to 💾 (up to 16): formats of its own (``{"label": "🎼 MIDI", "key": "midi"}``), after the chrome's
                📝 Markdown, 🌐 HTML and 🧾 JSON. A key named ``markdown``, ``html`` or ``json`` stands in for the chrome's row.
                Such a row hears what is shown with its key: ``detail.title``, ``detail.markdown`` and ``detail.blocks``
                (``markdown_blocks``), so the page or its host only has to write its format.
                A 💾 among ``tools`` that lists ``links`` is the same thing, said the older way: its rows join here
    A page's own way in and out moves here without a row being declared: a file input it marks ``data-chrome-io="🖼 画像"`` is listed
    in 📂 and any other control so marked (a save link, a download button) in 💾, while that page or view shows, and the page's own
    control is put out of sight. The row works the page's control (the chosen files are given to its input; the save control is
    pressed), so the page's script does not change, and without a header the page keeps its controls
    ``open``    native input actions, such as a camera or clipboard; file inputs can still declare data-chrome-io.
    ``page_formats`` selects generic page snapshots (markdown, html, json); [] means only declared artifact formats.
                A view may override this list. The site's settings spell is independent; page-derived rows in artifact mode
                do not include it. A ``{label, key, native: True}`` row dispatches directly with title/saved, no DOM serialization.
    ``spell``   opt-in site settings recovery in ⚙️; only its registered keys are restored.
    ``artifact_spell``   the same {scope, keys} contract, offered in 💾 and 📂 of this page or view, never mixed into other formats.
                Different scopes must have disjoint keys; the same artifact scope and key set may be shared intentionally.
    ``replaces`` ``"#id,#id"``: the page's own controls these rows stand in for, hidden once the script runs (without it they stay)
    ``views``   ``{name: {"settings", "screen", "replaces", "words"}}`` (up to 32): the rows of each view of a screen (a panel, a framed
                app), in ⚙️ and ⋯ while that view shows; the screen tells the chrome which (``ui-chrome-view``), and a view's keys go
                to it. ``chrome_rows_of(page)`` reads what a page declares; ``chrome_hosting`` joins it in
    """
    spec = {} if spec is None else spec
    if not isinstance(spec, dict) or set(spec) - _CHROME_SPEC_KEYS:
        raise ValueError("a chrome has id, lang, words, board, home, doors, places, tools, settings, screen, open, save, page_formats, replaces, views, spell and artifact_spell")
    codes = [code for code, _ in CHROME_LANGS]
    if spec.get("lang", "ja") not in codes:
        raise ValueError(f"lang is one of {', '.join(codes)}")
    words = _chrome_words(spec.get("words", {}))
    views = spec.get("views", {})
    if not isinstance(views, dict) or len(views) > 32 or any(not isinstance(name, str) or not _CHROME_TOKEN.fullmatch(name) for name in views):
        raise ValueError("views maps up to 32 lowercase names to their rows")
    views = {name: _chrome_view(rows, f"view {name}", tools=False) for name, rows in views.items()}
    board = _chrome_validate_board(spec.get("board"), codes)
    places = spec.get("places", [])
    if not isinstance(places, list) or len(places) > 32 or any(not isinstance(p, dict) or set(p) != {"label", "href"} for p in places):
        raise ValueError("places lists up to 32 {label, href}")
    chrome_id = spec.get("id", "tools")
    if not isinstance(chrome_id, str) or not _CHROME_TOKEN.fullmatch(chrome_id):
        raise ValueError(f"chrome id must be a lowercase token: {chrome_id!r}")
    spell = _chrome_spell_spec(spec.get("spell"))
    artifact_spell = _chrome_spell_spec(spec.get("artifact_spell"))
    _chrome_spell_scopes(spell, [artifact_spell, *(v.get("artifact_spell") for v in views.values())])
    tools = _chrome_tools(spec.get("tools", {}))
    if any(tool.get("chat", {}).get("chat_id") == f"{chrome_id}-chrome" for tool in tools.values()):
        raise ValueError("chat_id duplicates the chrome element id")
    home = spec.get("home")
    home = _chrome_rows(home, "home", 8) if isinstance(home, list) else None if home is None else _chrome_href(home)
    doors = _chrome_rows(spec.get("doors", []), "doors", 32, 0)
    if any("href" not in r for r in [*(home if isinstance(home, list) else []), *doors]):
        raise ValueError("home and doors are places: {label, href}")
    return {"id": chrome_id, "spell": spell, "lang": spec.get("lang", "ja"), "words": words, "board": board, "home": home, "doors": doors,
            "places": [{"label": _chrome_text(p["label"], "label", 40), "href": _chrome_href(p["href"])} for p in places],
            "tools": tools,
            "settings": _chrome_rows(spec.get("settings", []), "settings", 8, 0), "screen": _chrome_rows(spec.get("screen", []), "screen", 8, 0),
            "open": _chrome_rows(spec.get("open", []), "open", 16, 0),
            "save": _chrome_rows(spec.get("save", []), "save", 16, 0),
            "page_formats": _chrome_page_formats(spec.get("page_formats", list(_PAGE_FORMATS))),
            "artifact_spell": artifact_spell,
            "replaces": _chrome_replaces(spec.get("replaces", "")), "views": views}


def _chrome_words(words: Any) -> dict[str, list[str]]:
    codes = [code for code, _ in CHROME_LANGS]
    if (not isinstance(words, dict) or len(words) > 64
            or any(not isinstance(ja, str) or not isinstance(row, list) or len(row) != len(codes) - 1 for ja, row in words.items())):
        raise ValueError(f"words maps up to 64 Japanese words to their {len(codes) - 1} other languages, in CHROME_LANGS order")
    return {_chrome_text(ja, "a word", 120): [_chrome_text(w, "a word", 120) for w in row] for ja, row in words.items()}


def _chrome_replaces(value: Any) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"(#[A-Za-z][\w-]*(,#[A-Za-z][\w-]*)*)?", value):
        raise ValueError("replaces lists ids: #a,#b")
    return value


def _chrome_view(rows: Any, name: str, tools: bool = True) -> dict[str, Any]:
    """What a page asks a host's header to show for it: ``tools`` (a page's own; a view has none), ``settings`` and ``screen`` rows,
    ``save`` rows (formats of its own in 💾), ``replaces`` and ``words``."""
    keys = {"settings", "screen", "open", "save", "page_formats", "artifact_spell", "replaces", "words", *(("tools",) if tools else ())}
    if not isinstance(rows, dict) or set(rows) - keys:
        raise ValueError(f"{name} has {', '.join(sorted(keys))}")
    return {**({"tools": _chrome_tools(rows.get("tools", {}))} if tools else {}),
            "settings": _chrome_rows(rows.get("settings", []), "settings", 8, 0), "screen": _chrome_rows(rows.get("screen", []), "screen", 8, 0),
            "open": _chrome_rows(rows.get("open", []), "open", 16, 0),
            "save": _chrome_rows(rows.get("save", []), "save", 16, 0),
            **({"page_formats": _chrome_page_formats(rows["page_formats"])} if "page_formats" in rows else {}),
            **({"artifact_spell": _chrome_spell_spec(rows["artifact_spell"])} if "artifact_spell" in rows else {}),
            "replaces": _chrome_replaces(rows.get("replaces", "")), "words": _chrome_words(rows.get("words", {}))}


_CHROME_ROWS = re.compile(r'<script type="application/json" id="ui-chrome-rows">(.*?)</script>', re.S)


def chrome_rows_of(page: str) -> dict[str, Any]:
    """🧰 What a page declares for a host's header: its ``<script type="application/json" id="ui-chrome-rows">`` (``chrome_rows_script``),
    ``{tools, settings, screen, save, replaces, words}`` checked (``{}`` when it declares none). A page that has its own way in (Ironmate's
    studios: 📋 the shelf, 💻 ⇄ 📱) says so once, and every host that shows it, a page's chrome or a screen's panel, places the rows.
    A block inside a ``<template>`` (a screen's inert panel) is that panel's, not the page's."""
    block = _CHROME_ROWS.search(re.sub(r"<template\b.*?</template>", "", page, flags=re.S))
    return _chrome_view(json.loads(block[1]), "ui-chrome-rows") if block else {}


def chrome_rows_script(rows: dict[str, Any]) -> str:
    """🧰 A page's declaration for a host's header (``chrome_rows_of`` reads it): the rows as a JSON data block."""
    _chrome_view(rows, "ui-chrome-rows")
    return '<script type="application/json" id="ui-chrome-rows">' + script_json(rows, separators=(",", ":")) + "</script>"


def markdown_blocks(text: str) -> list[dict[str, Any]]:
    """🧱 The Markdown 💾 writes (``pageMarkdown``), read back into blocks of plain words, for a format that is not Markdown:
    ``heading`` (``level``), ``text``, ``quote``, ``item`` (``depth``, ``mark``: ``•`` or ``1.``), ``table`` (``rows`` of cells),
    ``code`` (``lang``, its lines as written) and ``rule``. A link reads ``words (address)``, a picture its words, and the marks of
    bold, emphasis, code and escaping are taken off. It reads what that writer makes, not all of Markdown: anything else is a
    paragraph. A 💾 row hears these blocks (``ui-chrome-action``'s ``detail.blocks``); what file they become is its owner's to say
    (a Word, an Excel or a PowerPoint file is Ironmate's: ``ironlib.page_ooxml``). 🧭 #690: this is the spec of the chrome's
    ``markdownBlocks`` (same blocks in the browser), so it stays here; all of Markdown, with ``runs``, is markdown's ``markdown_to_blocks``."""
    if not isinstance(text, str):
        raise ValueError("markdown is text")

    def words(line: str) -> str:
        line = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"\1", line)
        line = re.sub(r"\[([^\]]*)\]\(([^)]*)\)", r"\1 (\2)", line)
        line = re.sub(r"`([^`]*)`", r"\1", line)
        return re.sub(r"\\([\\`*_\[\]|])", r"\1", re.sub(r"(?<!\\)\*\*?", "", line))
    lines, blocks, i = text.replace("\r\n", "\n").split("\n"), [], 0
    while i < len(lines):
        line = lines[i]
        fence = re.fullmatch(r"(`{3,})([\w+-]*)", line)
        if fence:
            end = next((j for j in range(i + 1, len(lines)) if lines[j] == fence[1]), len(lines))
            blocks.append({"kind": "code", "lang": fence[2], "text": "\n".join(lines[i + 1:end])})
            i = end + 1
            continue
        heading, item = re.fullmatch(r"(#{1,6}) (.*)", line), re.fullmatch(r"( *)(- |\d+\. )(.*)", line)
        if not line.strip():
            i += 1
        elif heading:
            blocks.append({"kind": "heading", "level": len(heading[1]), "text": words(heading[2])})
            i += 1
        elif line == "---":
            blocks.append({"kind": "rule"})
            i += 1
        elif item:
            blocks.append({"kind": "item", "depth": min(len(item[1]) // 2, 8), "mark": "•" if item[2] == "- " else item[2].strip()[:8], "text": words(item[3])})
            i += 1
        elif line.startswith("| ") and line.endswith(" |"):
            rows = []
            while i < len(lines) and lines[i].startswith("| ") and lines[i].endswith(" |"):
                rows.append([words(cell.strip()) for cell in re.split(r"(?<!\\)\|", lines[i][2:-2])])
                i += 1
            blocks.append({"kind": "table", "rows": [row for n, row in enumerate(rows) if n != 1 or any(cell != "---" for cell in row)]})
        else:
            quote, said = line.startswith(">"), []
            while (i < len(lines) and lines[i].strip() and lines[i].startswith(">") == quote
                   and not (said and re.fullmatch(r"(?:`{3,}[\w+-]*|#{1,6} .*|---| *(?:- |\d+\. ).*|\| .* \|)", lines[i]))):
                said.append(re.sub(r"^> ?", "", lines[i]) if quote else lines[i])
                i += 1
            blocks.append({"kind": "quote" if quote else "text", "text": "\n".join(words(re.sub(r"  $", "", part)) for part in said)})
    return blocks


def _chrome_save_links(tools: dict[str, Any]) -> list[dict[str, Any]]:
    """The rows of a page's own 💾 (a tool that lists ``links``): they belong to the chrome's 💾."""
    return list(tools.get("💾", {}).get("links", []))


def _chrome_save_html(rows: list[dict[str, Any]], spell: Any, available: set[str]) -> str:
    """💾 This page as a file, on every page: 📝 Markdown (what is shown), 🌐 HTML (the page itself) and 🧾 JSON (what is shown and
    what the page keeps in this browser, the registered keys of ``spell``), then the page's own formats. A site with a ``spell``
    also gets the spell written into the Markdown and JSON (📂 takes that JSON back: ``_chrome_open_html``). Nothing is sent anywhere.
    📜 TOON bridge: the chrome (and the slide workbench's 📤 TOON / 📥) dispatch a cancelable ``ui-toon`` event on their document, detail
    ``{op: "dump" | "parse" | "probe", input, resolve, reject}``. A host holding Ironmate's TOON reader/writer (``ironlib.json_structure``
    ``dump_toon`` / ``parse_toon``) claims it with ``preventDefault()`` and answers; then 🧾 JSON reads 📜 TOON and saves a ``.toon``
    original. Unclaimed, the page keeps JSON: PySaiyanWeBoo itself carries no TOON grammar. The slide workbench's 📤 PPTX asks the
    same bridge with op ``"pptx"`` (input: Ironmate's ``pptxRequest``; the host answers ``ironlib.page_ooxml.deck_file``)."""
    own = {row.get("key") for row in rows}
    formats = "".join(f'<li><button type="button" data-save="{key}">{label}</button></li>'
                      for key, label in (("markdown", "📝 Markdown"), ("html", "🌐 HTML"), ("json", "🧾 JSON")) if key in available and key not in own)
    return (f'<ul class="ui-world-rows" data-save-rows>{formats}</ul>{_chrome_rows_html(rows)}'
            '<output data-save-said aria-live="polite"></output>')


def _chrome_open_html(spell: Any, own_json: bool, rows: list[dict[str, Any]]) -> str:
    """📂 What this page takes in, the other way from 💾: a saved 🧾 JSON back (a site with a ``spell``, unless the page saves a
    ``json`` of its own), then the page's own file inputs, which the script lists here (``data-chrome-io``). The menu shows only
    while it has a row."""
    load = (f'<ul class="ui-world-rows"><li><label class="ui-chrome-load">🧾 JSON<input type="file" accept=".json,.toon,application/json" data-save-load '
            f'{_chrome_said("save-load")}></label></li></ul>') if spell and not own_json else ""
    return f'{load}{_chrome_rows_html(rows)}<output data-open-said aria-live="polite"></output>'


def _chrome_clip_html() -> str:
    """📋 The side's clipboard, on every page: the page's own copies move here, the way 📂 💾 take its files. A ``<textarea>`` or
    ``<pre>`` marked ``data-chrome-copy="label"`` gives a row that copies its text (the field stays where it is; one also marked ``data-chrome-share`` is listed in
    ⋯ instead, above the page's quote, as a map's point and its addresses are); a link so marked gives
    🔗 (open it, as the page did) with 📋 (copy its address) and leaves the page; a button so marked (the page copies something it
    works out, as a map's point link) leaves the page and its row presses it. ``data-chrome-twin`` puts out of sight a page control that
    a row here already does (a "copy the address" button beside its link). A button with data-chrome-share="label" delegates its own native share action to ⋯. Below the rows, 🕘 every text this page copied (ui.js's
    ``copyText`` says ``pswb-copied``) and every text typed into its fields (a ``change`` of a textarea or a text, search, URL or
    number input; never a password, a one-time code or a card, as any of its ``autocomplete`` tokens says, nor ``data-chrome-private``;
    ``autocomplete="off"`` alone only turns the browser's suggestions off, so such a field is kept),
    newest first, under ``session_clip_save``'s rules: press one to copy it again, 🧹 forgets them.
    Kept in this browser (keeper): a reload or another page of the site keeps it, 🧹 lets it go; nothing is sent."""
    return ('<ol class="ui-world-rows" data-clip-held></ol>'
            f'<button type="button" data-clip-clear hidden {_chrome_said("clip-clear")}>🧹</button><output data-clip-said aria-live="polite"></output>')


def chrome_hosting(spec: Any, page: str = "", views: dict[str, str] | None = None) -> dict[str, Any]:
    """🧰 A chrome spec with what its page declares joined in (``chrome_rows_of(page)``: the page's emoji, ⚙️ and ⋯ rows, its words,
    what they replace) and the ``views`` of a screen, name → the document of that view (each one's declaration, when it has one).
    So a host writes no rows of its own: a page that declares them is placed, here or as a panel."""
    spec = dict(spec or {})
    own = chrome_rows_of(page)
    for key in ("settings", "screen", "open", "save"):
        spec[key] = [*spec.get(key, []), *own.get(key, [])]
    for key in ("page_formats", "artifact_spell"):
        if key in own:
            spec[key] = own[key]
    spec["tools"] = {**spec.get("tools", {}), **own.get("tools", {})}
    spec["words"] = {**spec.get("words", {}), **own.get("words", {})}
    if own.get("replaces"):
        spec["replaces"] = ",".join(filter(None, (spec.get("replaces", ""), own["replaces"])))
    found = {name: rows for name, rows in ((name, chrome_rows_of(document)) for name, document in (views or {}).items()) if rows}
    if found:
        # a view has no emoji of its own, but the formats of its 💾 are rows of the host's 💾 while it shows
        spec["views"] = {**spec.get("views", {}), **{name: {**{k: v for k, v in rows.items() if k != "tools"},
                                                        "save": [*rows.get("save", []), *_chrome_save_links(rows.get("tools", {}))]}
                                                 for name, rows in found.items()}}
    return {k: v for k, v in spec.items() if k == "page_formats" or v not in ({}, [], "")}


# ── 🧰 views: one page, many #views (a site's tools as panels of one screen) ──────────────────────────────────────────────────────
_VIEW_LINK = re.compile(r'(?P<attr>\b(?:href|src)=)(?P<quote>["\'])(?P<url>[^"\']*)(?P=quote)')
_VIEW_SCRIPT = re.compile(r"<script\b[^>]*>.*?</script>", re.S)


def view_name(source: str, at: str = "tools/index.html") -> str:
    """🧰 The #name a document has as a view of the screen ``at``: one built for the screen's own folder names itself (``tools/#gif``),
    another is its path under that folder (``tools/heatmap/index.html`` → ``heatmap``, ``tools/a/b/index.html`` → ``a-b``)."""
    folder = posixpath.dirname(at)
    return source.partition("#")[2] or re.sub(r"(?:/index)?\.html$", "", source.removeprefix(folder + "/" if folder else "")).replace("/", "-")


def _view_rebase(markup: str, source: str, name: str, at: str, root: bool = False) -> str:
    """Every relative ``href`` / ``src`` of ``markup`` (written for ``source``) as seen from the screen ``at`` (``root``: from the site's
    root, ``/tools/…``); a link to the document itself becomes ``#name``. Script bodies stay as they are (a ``<script src>`` moves)."""
    def move(match):
        parts = urlsplit(match["url"])
        if not parts.path or parts.scheme or parts.netloc or parts.path.startswith("/"):
            return match[0]
        where = posixpath.normpath(posixpath.join(posixpath.dirname(source), parts.path))
        if where in (posixpath.dirname(source), source) and not root and not parts.query:
            url = "#" + (parts.fragment or name)                                      # the document itself: its view (or its #section)
        else:
            rel = posixpath.relpath(where, posixpath.dirname(at) or ".")
            path = "/" + where if root else "./" if rel == "." else "./" + rel + ("/" if parts.path.endswith("/") else "")
            url = urlunsplit(("", "", path + ("/" if root and parts.path.endswith("/") else ""), parts.query, parts.fragment))
        return match["attr"] + match["quote"] + url + match["quote"]
    pieces = re.split(r"(<script\b[^>]*>.*?</script>)", markup, flags=re.S)
    return "".join(_VIEW_LINK.sub(move, piece) if i % 2 == 0 else re.sub(r"<script\b[^>]*>", lambda tag: _VIEW_LINK.sub(move, tag[0]), piece, count=1)
                   for i, piece in enumerate(pieces))


def _view_title(page: str, name: str) -> str:
    title = re.search(r"<title>(.*?)</title>", page, re.S)
    return unescape(title[1]).strip() if title else name


def _view_join(page: str, source: str, name: str, at: str, shared_css: Sequence[str] = ()) -> tuple[str, str, str]:
    """(title, markup, body class) of a document as a joined view: its <head>'s own styles and scripts (the shared sheet, the name, the
    icons and the viewport are the screen's), then its <body>, links rebased (``_view_rebase``)."""
    title = _view_title(page, name)
    page = re.sub(r"^\s*<!doctype html>\s*|<html\b[^>]*>|</html>\s*$", "", page, flags=re.I)   # a page may leave <head> / <body> implied
    head = re.search(r"<head>(.*?)</head>", page, re.S)
    body = re.search(r"<body\b([^>]*)>(.*)</body>", page, re.S)
    classes = re.search(r'\bclass="([^"]*)"', body[1]) if body else None
    head, body = (head[1] if head else ""), (body[2] if body else page[head.end():] if head else page)
    # Strip document metadata, never literal markup inside a script (e.g. a nested frame's CSP).
    metadata = re.compile("(" + _VIEW_SCRIPT.pattern + r')|<meta\b[^>]*>|<title>.*?</title>|<link rel="(?:icon|apple-touch-icon|manifest)"[^>]*>', re.S)
    head, body = (metadata.sub(lambda match: match[1] or "", part) for part in (head, body))
    # 🆔 a block without an id is named after what it holds (_block_id), so the same tabs or dialog in two views take their view's name
    markup = re.sub(r"\bui-(?:tabs|dialog|progress|fold|filter|switch|menu)-[0-9a-f]{8}\b", rf"\g<0>-{name}", _view_once(head + body, shared_css))
    return title, _view_rebase(markup, source, name, at), classes[1] if classes else ""


def _view_once(markup: str, shared_css: Sequence[str] = ()) -> str:
    """🧹 A joined view without what the screen already holds (#689): of its styles, the shared sheet's sources (the
    screen links the shared sheet once; ``tabs_css()`` and page_fragment_css's own rules go to the views' own sheet, ``views_css``) and a
    style said twice; of its module scripts, sheet.js (the views' module carries it once, and it binds a sheet when the sheet first opens),
    coachmark.js (the views' module carries it once, and it binds a view's coachmarks when the view shows: ui-chrome-view), its ``ui-chrome-rows`` declaration (read at build time, so nine views do not repeat one id) and a module said twice (``effect_html``'s cards share one). A view keeps every other style and script it needs when it opens, and a
    ``<template>`` inside it stays as it is."""
    # 🧺 shared_css: stylesheets the host says several views repeat (a figure's, a manuscript's): the views' own sheet carries each once
    shared, seen, carried = (bundled_css(), _TABS_CSS, _PAGE_FRAGMENT_CSS), set(), (js_source("sheet.js"), js_source("coachmark.js"))
    def once(match):
        if match[0].startswith("<template"):
            return match[0]
        if match[1]:                                                  # a script: only an inline module (any nonce) goes
            if match[1] == '<script type="application/json" id="ui-chrome-rows">':
                return ""                                             # 🆔 the view's declaration: the screen's header already read it (chrome_hosting), and one id stays one
            if not re.fullmatch(r'<script type="module"(?: nonce="[^"]*")?>', match[1]):
                return match[0]
            said, inner = match[2] in seen, match[2]
        else:
            own = match[3]
            for sheet in shared_css:                                  # 🧺 said once in the views' own sheet (views_css)
                own = own.replace(sheet, "")
            inner = re.sub(r"/\* css/[\w./-]+ \*/|@layer base,components,theme;", "", _css_once(own, shared)).strip()
            said, match = not inner or inner in seen, (f"<style>{inner}</style>",)
        seen.add(inner)
        return "" if said or inner in carried else match[0]
    return re.sub(r"<template\b.*?</template>|(<script\b[^>]*>)(.*?)</script>|<style>(.*?)</style>", once, markup, flags=re.S)


def _view_to_top(page: str, source: str, targets: dict[str, tuple[str, set[str] | None]], at: str, site: str) -> str:
    """Every ``<a href>`` of a framed document that leaves it opens in the screen (``target="_top"``): one to a view becomes
    ``/<folder>/#name`` or the #section it holds (``targets``: source → (name, a framed view's routes, or None: a joined one holds any))."""
    folder, pages = "/" + posixpath.dirname(at), {}
    for path in targets:
        pages.update({"/" + path: path, **({posixpath.dirname("/" + path) + "/": path} if path.endswith("/index.html") else {})})
    site = site.rstrip("/")
    def move(tag):
        href = re.search(r'\bhref=(["\'])([^"\']*)\1', tag[0])
        if not href or re.search(r"\b(?:target|download)\b", tag[0]) or href[2].startswith(("#", "javascript:", "blob:", "data:")):
            return tag[0]
        parts = urlsplit(href[2])
        if parts.scheme or parts.netloc:
            if not site or not href[2].startswith(site + "/"):
                return tag[0].replace("<a", '<a target="_top"', 1)                        # 🌐 another site
            path = parts.path
        else:
            path = posixpath.normpath(posixpath.join("/" + posixpath.dirname(source), parts.path)) + ("/" if parts.path.endswith("/") else "")
        if path in (folder.rstrip("/") + "/", "/" + at) and parts.fragment:              # 🧰 the screen itself, at a #view
            url = f"{folder.rstrip('/')}/#{parts.fragment}"
        elif path in pages:
            name, own = targets[pages[path]]
            url = f"{folder.rstrip('/')}/#" + (parts.fragment if parts.fragment and (own is None or parts.fragment in own) else name)
        else:
            return tag[0].replace("<a", '<a target="_top"', 1)                            # 🏠 the site's other pages and files
        return tag[0].replace(href[0], f"href={href[1]}{url}{href[1]}", 1).replace("<a", '<a target="_top"', 1)
    pieces = re.split(r"(<script\b[^>]*>.*?</script>)", page, flags=re.S)
    return "".join(re.sub(r"<a\b[^>]*>", move, piece) if i % 2 == 0 else piece for i, piece in enumerate(pieces))


def _view_paused(view: dict, why: str) -> str:
    """⏸ What stands in for another repository's tool the screen cannot show (``why``): the tool's one name (its ``title``, else the
    repository's), with the way to its repository."""
    repository = view["repository"]
    return page_document({"schema": "pswb-page/1", "title": f"⏸ {view['title'] or repository.rpartition('/')[2]}", "blocks": [
        {"type": "text", "text": f"⏸ この道具は{why}"}, {"type": "links", "items": [{"label": f"🐙 {repository}", "href": f"https://github.com/{repository}"}]}]})


_OWN_CSP = re.compile(r'<meta\s[^>]*http-equiv=["\']?Content-Security-Policy', re.IGNORECASE)   # 🔒 an app that owns its document


def _view_routes(page: str) -> set[str]:
    """The #sections a document links itself to (an ``href="#x"`` with an ``id="x"``): where the screen can open a framed view."""
    page = _VIEW_SCRIPT.sub("", page)
    return set(re.findall(r'href="#([^"]+)"', page)) & set(re.findall(r'\bid="([^"]+)"', page))


def _view_frame(page: str, source: str, name: str, targets: dict[str, tuple[str, set[str] | None]], at: str, site: str,
                label: str = "") -> tuple[str, str]:
    """(title, markup) of an app that owns its document as a framed view: the page whole in an ``<iframe srcdoc>``, so its ids, styles,
    scripts and CSP stay its own. Its links leave for the screen (``_view_to_top``); its files load from the site's root (a srcdoc
    frame's preload ignores ``<base>``); a ``<base>`` of its folder serves what its scripts resolve themselves, and its #links stay in
    it. Both come first in ``<head>``, before any CSP of its own (which governs what follows it). ``label`` names the frame."""
    title = label or _view_title(page, name)
    page = _view_rebase(_view_to_top(page, source, targets, at, site), source, name, at, root=True)
    keep = ("addEventListener('click',e=>{const a=e.target.closest?.('a[href^=\"#\"]');if(!a||e.defaultPrevented||a.target)return;"
            "e.preventDefault();location.hash=a.getAttribute('href')})")             # 🖼️ a #link stays in its document
    rel = posixpath.relpath(posixpath.dirname(source) or ".", posixpath.dirname(at) or ".")
    first = f'<base href="./{"" if rel == "." else rel + "/"}"><script>{keep}</script>'
    page = (re.sub(r"<head\b[^>]*>", lambda head: head[0] + first, page, count=1) if re.search(r"<head\b", page)
            else re.sub(r"(<html\b[^>]*>|^)", lambda tag: tag[0] + first, page, count=1))
    return title, f'<iframe class="ui-view-frame" title="{escape(title)}" srcdoc="{escape(page)}"></iframe>'


def _view_about(text: Any) -> list[str]:
    """📟 What a view is, as the board's items: a sentence each, three at most, 120 characters each (a list is taken as it is)."""
    parts = text if isinstance(text, list) else re.split(r"(?<=[。！？])|(?<=[.!?])\s+", unescape(str(text or "")))
    return [part if len(part) <= 120 else part[:119] + "…" for part in (str(p).strip() for p in parts) if part][:3]


def views_html(views: Sequence[dict[str, Any]], *, at: str = "tools/index.html", site: str = "", home: dict[str, Any] | None = None,
               reserved: Sequence[str] = (), groups: Sequence[Sequence[str]] = (), deferred: Mapping[str, str] | None = None,
               shared_css: Sequence[str] = ()) -> str:
    """🧰 One page of many views: 🏠 ``#home`` lists them, ``#name`` shows one. ``component_parts("views", views, …)`` gives it with its
    styles and views.js (it binds the page when it loads); the page around it (a chrome, a door) is the host's.

    ``views``, in the order 🏠 lists them: each ``{"source", "document", "name", "title", "about", "framed", "repository"}``. ``source``
    is the path the document was written for, under the site's root (``tools/heatmap/index.html``; one written for the screen's own
    folder is ``tools/#gif``), and names the view (``view_name``) unless ``name`` does; ``title`` names it in 🏠 and the tab (else the
    document's ``<title>``); ``about`` says what it is (📟 the board shows it while it is open). A view stays an inert ``<template>``
    until it is first opened: its styles and scripts load then, its scripts in the page's order. 💤 A view not shown is hidden and inert
    (its styles off, dialogs and popovers closed, audio and video paused); a framed one unloads its frame until it shows again; ♻️ a joined
    one leaves the document once its scripts have run and comes back as it was left, its scripts not run again (switching adds no
    ``<style>``, ``<script>``, canvas, image, id or listener; one holding a nested frame stays, hidden). ``framed`` runs an app that owns its
    document (its CSP, its ids) in an ``<iframe srcdoc>``; else its ``<head>``'s own parts and its ``<body>`` join the page. Without
    ``framed``, a document that carries its own Content-Security-Policy is such an app (a joined one would lose it). Links are
    rebased from ``source`` to ``at`` (the screen's path); a framed app's links to the screen, its views (``site``: this site's
    address, for absolute ones) and their #sections open them on the screen. ``#section`` opens the view that holds it.

    ``groups`` is a sequence of disjoint groups of two or more existing view names. The first name is the group's Home and Door
    destination; only the active group's view_tabs appear above the work area. ``home["entry_titles"]`` optionally names Home
    entries (including group parents) without renaming the individual views or their controls. The same hashes, lazy views and
    ui-chrome-view events switch content and I/O; no extra route, state or HTML page is created.

    🆔 One owner per id (``reserved``: the host's own, ``home`` and the names), the site's own views first: a joined view that shares
    one stops the build, unless it names its ``repository``: that one shows ⏸ in its place (another repository's tool must not break
    the screen). ⏸ also stands for another repository's view with no ``document`` (a build that did not make it).

    🧺 ``shared_css``: stylesheets several views repeat word for word (a provider's figure sheet, a manuscript's). A view's
    ``<style>`` that holds one loses it, and the views' own sheet (``component_parts("views", …, shared_css=…)["css"]``) carries each
    once, so ten views do not ship the same 12 KB ten times. Give only class-scoped sheets: they then apply to every view.

    🪶 ``deferred`` maps a view's name to the address (as the page links it) of a file the host publishes with that view's
    markup (``view_files`` gives those files): the page then carries an empty ``<template data-src>`` for it and views.js fetches
    it when the view is first opened, so a heavy view costs the page nothing until it is asked for. Its ids are listed in
    ``data-routes`` so a link to a ``#section`` inside it still opens it."""
    return _views(views, at, site, home, reserved, groups, deferred or {}, tuple(shared_css))[0]


def view_files(views: Sequence[dict[str, Any]], *, at: str = "tools/index.html", site: str = "", home: dict[str, Any] | None = None,
               reserved: Sequence[str] = (), groups: Sequence[Sequence[str]] = (), deferred: Mapping[str, str] | None = None, shared_css: Sequence[str] = ()) -> dict[str, str]:
    """🪶 The files ``views_html`` (same arguments) leaves out of the page: each ``deferred`` address → that view's markup, to publish
    there as it is."""
    return _views(views, at, site, home, reserved, groups, deferred or {}, tuple(shared_css))[1]


def _validate_views_config(views, groups, deferred, home) -> tuple[list[str], set[str], dict[str, str]]:
    names = [view["name"] for view in views]
    if len(set(names)) != len(names) or "home" in names or any(not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name) for name in names):
        raise ValueError(f"views need distinct lowercase names other than home: {names}")
    if (not isinstance(groups, (list, tuple)) or any(
            not isinstance(group, (list, tuple)) or len(group) < 2
            or any(not isinstance(name, str) or name not in names for name in group)
            for group in groups)):
        raise ValueError("groups must contain at least two existing view names each")
    members = [name for group in groups for name in group]
    if len(set(members)) != len(members):
        raise ValueError("view groups must be disjoint")
    if (not isinstance(deferred, Mapping) or set(deferred) - set(names) or len(set(deferred.values())) != len(deferred)
            or any(not isinstance(address, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]*", address) or ".." in address
                   for address in deferred.values())):
        raise ValueError("deferred maps existing view names to distinct relative addresses")
    children = {name for group in groups for name in group[1:]}
    entry_titles = home.get("entry_titles", {})
    if not isinstance(entry_titles, dict) or any(name not in names or name in children or not isinstance(title, str) or not title.strip()
                                                for name, title in entry_titles.items()):
        raise ValueError("home entry_titles must name top-level view entries with non-empty titles")
    return names, children, entry_titles


def _views(views, at, site, home, reserved, groups, deferred, shared_css=()) -> tuple[str, dict[str, str]]:
    home = {"title": "🧰", "heading": "", "about": "", **(home or {})}
    views = [{"name": view_name(view["source"], at), "title": "", "about": "", "repository": None, **view} for view in views]
    names, children, entry_titles = _validate_views_config(views, groups, deferred, home)
    for view in views:
        if not view.get("document"):                                      # ⏸ another repository's tool this build did not make
            if not view["repository"]:
                raise ValueError(f"the {view['name']} view has no document")
            view["document"], view["framed"] = _view_paused(view, "、このビルドでは作っていない。"), False
        if view.get("framed") is None:                                    # 🔒 an app that owns its document runs framed
            # A script may describe a nested document's policy without owning the host document.
            view["framed"] = bool(_OWN_CSP.search(_VIEW_SCRIPT.sub("", view["document"].partition("</head>")[0])))
    owners = {name: name for name in ("home", *names, *reserved)}
    routes = {view["name"]: _view_routes(view["document"]) - set(owners) for view in views if view["framed"]}
    targets = {view["source"]: (view["name"], routes.get(view["name"])) for view in views}
    made = {}
    for view in sorted(views, key=lambda view: (view["framed"], bool(view["repository"]))):   # 🧩 the joined, the site's own first: they own their ids
        name = view["name"]
        if view["framed"]:
            title, markup = _view_frame(view["document"], view["source"], name, targets, at, site, view["title"])
            made[name] = title, markup, "", routes[name]
            continue
        title, markup, classes = _view_join(view["document"], view["source"], name, at, shared_css)
        ids = set(re.findall(r'\bid="([^"]+)"', _VIEW_SCRIPT.sub("", markup)))
        clash = sorted(i for i in ids if owners.get(i, name) != name)
        if clash and not view["repository"]:
            raise ValueError(f"🆔 the {name} view shares ids with another part of the page: {clash}")
        if clash:                                                                     # ⏸ rather than a broken screen
            title, markup, classes = _view_join(_view_paused(view, f" id がほかとぶつかるので、ここでは開かない（{', '.join(clash)}）。"),
                                                view["source"], name, at, shared_css)
            ids = set()
        owners.update(dict.fromkeys(ids, name))
        made[name] = title, markup, classes, {i for i in ids if re.fullmatch(r"[^\s\"]+", i)} - {name} if name in deferred else set()
    index, sections, titles, files = [], [], {}, {}
    for view in views:
        name, (title, markup, classes, own) = view["name"], made[view["name"]]
        title, about = view["title"] or title, _view_about(view["about"])
        titles[name] = title
        if name not in children:
            index.append(f'<li><a href="#{name}">{escape(entry_titles.get(name, title), quote=False)}</a></li>')
        sections.append(f'<section id="{name}"' + (f' class="{escape(classes)}"' if classes else "") + f' data-ui-view data-title="{escape(title)}"'
                        + (f' data-about="{_attr_json(about, compact=False)}"' if about else "")
                        + (f' data-routes="{escape(" ".join(sorted(own)))}"' if own else "")
                        + (f' hidden><template data-src="{escape(deferred[name])}"></template></section>' if name in deferred
                           else f" hidden><template>{markup}</template></section>"))
        if name in deferred:
            files[deferred[name]] = markup
    heading = f"<h1>{escape(home['heading'], quote=False)}</h1>" if home["heading"] else ""
    tabs = "".join(view_tabs(tuple((name, titles[name]) for name in group), grouped=True) for group in groups)
    return (tabs + f'<section id="home" data-ui-view data-title="{escape(home["title"])}" data-about="{_attr_json(_view_about(home["about"]), compact=False)}">'
            f'<main class="ui-page">{heading}<ul class="ui-view-index">{"".join(index)}</ul></main></section>' + "".join(sections)), files


def _chrome_spell_html(spell: dict[str, Any], mode: str = "both", *, root: bool = False) -> str:
    """📜 One recovery UI: settings have both actions; an artifact has write in 💾, cast in 📂."""
    kinds = "".join(f'<option value="{n}">{_CHROME_WORDS[key][0]}</option>' for n, key in ((64, "spell-hiragana"), ("kana", "spell-kana"), (128, "spell-latin"), (4096, "spell-all")))
    config = _attr_json(spell, ensure_ascii=True)
    attrs = (' data-artifact-spell' if mode != "both" else "") + (' data-artifact-spell-root' if root else "")
    write = (f'<select data-spell-kinds {_chrome_said("spell-kinds")}>{kinds}</select>'
             f'<button type="button" data-spell="write" {_chrome_said("spell-write")}>📜</button>') if mode != "cast" else ""
    cast = f'<button type="button" data-spell="cast" {_chrome_said("spell-cast")}>🔮</button>' if mode != "write" else ""
    return (f'<details class="ui-chrome-spell" data-spell-config="{config}"{attrs}><summary>📜 {_CHROME_WORDS["spell"][0]}</summary>'
            f'<textarea class="ui-input" rows="4" data-spell-text spellcheck="false" autocomplete="off" {_chrome_said("spell")}></textarea>'
            f'<p>{write}{cast}<output data-spell-said aria-live="polite"></output></p></details>')


def _chrome_artifact_spell(spec: dict[str, Any], mode: str, *, root: bool = False) -> str:
    spell = spec.get("artifact_spell")
    return _chrome_spell_html(spell, mode, root=root) if spell else ""


def _chrome_face_parts() -> tuple[dict[str, Any], ...]:
    """🎨 The parts of the round face, each with its default color: 頭, 頬, 目 and 口. 🫧 reads them as ``--ui-gaze-<id>`` (⚙️'s 🫧 row
    paints those, for every 🫧 of the page); a face drawn with ``ids=True`` is painted on the ``targets`` (as the sensory face is).
    ``pswlib.round_face.round_face_parts`` returns these same parts. They stay here so ⚙️ of a lone ``pysaiyanweboo.py`` copy
    (without ``pswlib``) still draws its 🫧 row."""
    return ({"id": "head", "label": _CHROME_WORDS["head"][0], "targets": ("face-head",), "paint": "fill", "default": "#fde68a"},
            {"id": "cheeks", "label": _CHROME_WORDS["cheeks"][0], "targets": ("cheek-left", "cheek-right"), "paint": "fill", "default": "#f87171"},
            {"id": "eyes", "label": _CHROME_WORDS["eyes"][0], "targets": ("eye-left", "eye-right"), "paint": "fill", "default": "#ffffff"},
            {"id": "mouth", "label": _CHROME_WORDS["mouth"][0], "targets": ("face-mouth",), "paint": "stroke", "default": "#1f2937"})


def _chrome_face_parts_html(chrome_id: str, lang: str) -> str:
    """⚙️'s 🫧 row: the round face's parts (``round_face_parts``) on the shared 🎨 picker; ``bindChrome`` paints and keeps them."""
    parts = _chrome_face_parts()   # 🙂 #711 Phase 3: the same parts as pswlib.round_face.round_face_parts, kept here so ⚙️ needs no pswlib
    return (f'<div class="ui-world-lang" data-chrome-face data-parts="{escape(object_part_colors_parts_json(parts), quote=True)}">'
            '<label>🫧 <select data-chrome-face-style ' + _chrome_said("face-style") +
            '>' + "".join(f'<option value="{style}"{_chrome_texts("face-style-" + style, lang)}</option>'
                          for style in ("flat", "solid")) + '</select></label>' +
            object_part_color_controls_html(scope=f"{chrome_id}-face", parts=parts, object_label="🫧", label=_CHROME_WORDS["face"][0], compact=True,
                                            part_select_label=_CHROME_WORDS["part"][0],
                                            reset_part_label="🧽 " + _CHROME_WORDS["part-reset"][0],
                                            reset_all_label="🧽 " + _CHROME_WORDS["parts-reset"][0]) +   # the picker's own defaults, as 🌐 knows them
            '</div>')


def _chrome_replaces_attr(selectors: str) -> str:
    return f' data-replaces="{selectors}"' if selectors else ""


def _chrome_home_html(chrome: dict[str, Any], *, svg_icons: bool = False) -> str:
    homes = chrome["home"] if isinstance(chrome["home"], list) else [{"label": "🏠", "href": chrome["home"]}] if chrome["home"] else []
    if len(homes) > 1:
        home_rows = []
        for index, row in enumerate(homes):
            attrs = " data-home-top" if index == 0 else ""
            if row.get("labels"):
                attrs += f' data-texts="{_attr_json({"ja": row["label"], **row["labels"]})}"'
            home_rows.append(f'<li><a href="{escape(row["href"], quote=True)}"{attrs}>{escape(row["label"])}</a></li>')
        return _chrome_menu(chrome["id"], "home", "🏠", _chrome_said("home"), '<ul class="ui-world-rows">' + "".join(home_rows) + '</ul>', svg_icons=svg_icons)
    if homes:
        return f'<a class="ui-world-home" href="{escape(homes[0]["href"], quote=True)}" {_chrome_said("home")}>{_chrome_icon("🏠", svg_icons)}</a>'
    return ""


def _chrome_board_html(board: dict[str, Any] | None) -> str:
    if not board:
        return ""

    def item(e: dict[str, Any], hidden: bool) -> str:           # the line twice, the second copy hidden: the loop has no seam
        mark = ' aria-hidden="true"' if hidden else ""
        minutes = f' <span class="ui-board-min" data-at="{e["at"]}"></span>' if e["at"] else ""
        text = escape(e["text"])                                    # a catalogue word in it ("🏠 ポートフォリオ"): 🌐 finds it
        if e.get("labels"):
            text = f'<span data-texts="{_attr_json({"ja": e["text"], **e["labels"]})}">{text}</span>'
        return f'<span class="ui-board-item"{mark}>{text}{minutes}</span>'
    run = "".join(item(e, hidden) for hidden in (False, True) for e in board["items"])
    chars = sum(len(e["text"]) + (10 if e["at"] else 0) for e in board["items"])
    return (f'<div class="ui-board" aria-live="off" data-offset="" data-chars="{chars}"><strong>{escape(board["title"])}</strong>'
            f'<span class="ui-board-clock" data-clock>--:--:--</span><div class="ui-board-track"><div class="ui-board-run">{run}</div></div></div>')


def chrome_html(spec: Any = None, *, svg_icons: bool = False) -> str:
    """🧰 The chrome as one ``<div>`` (the page's own ``<header>`` stays the page's): the board, then 🔗 (where the site leads: a link
    emoji of the page, such as 🐙, is a row of it), the page's other header emoji, ⭐, ⚙️ and 🏠 (a menu when ``home`` lists more than
    the top); the side holds 🗒️ (the places, then the view's contents: its h2 to h4), the page's side emoji, 📂, 💾, 📋, 🚪 (``doors``:
    the papers and OSS the page cites), ❓, 💡 and ⋯. 💾 is the page's files; 📋 its copies and 🕘 what was copied or typed; ⋯ what this
    screen does on every page: 🔝 🔚 ↔️, 📌 pin it (⭐), 🖨️ print, 🖥️ full screen, 📲 the device's own share, then its address, a quote to
    copy and a post on X, then the page's own rows. Every page built with the chrome gets the side as this
    module writes it, so a site that rebuilds with PySaiyanWeBoo main follows it. Menus share a native ``<details name>`` group for this chrome ID.
    ``component_parts("chrome", spec)`` gives it with chrome.css and
    chrome.js (``bindChrome()``); ``add_part(page, parts, at="top", scope=".ui-chrome")`` puts it on a built page.

    ``svg_icons=True`` opts into the bundled Omakase System Icons for common controls; the default is the original emoji HTML.

    Without JavaScript the board scrolls (one lap in 24 s; the script sets the lap by its length), 🔗 🏠 and 🚪 lead, and a 🗒️
    that has rows of its own opens (a ``<details>``); ⭐ ⚙️ ⋯, the ☆ and the listed sections wait for the script."""
    chrome = chrome_validate(spec)

    def menu(*args, **kwargs):
        return _chrome_menu(*args, **kwargs, svg_icons=svg_icons)

    board, tools = chrome["board"], chrome["tools"]
    rows = "".join(f'<li><a href="{escape(p["href"], quote=True)}"><span class="ui-world-arrow" aria-hidden="true"></span>{escape(p["label"])}</a>'
                   f'<button type="button" class="ui-world-star" aria-pressed="false" {_chrome_said("star")}>☆</button></li>' for p in chrome["places"])
    move = "".join(f'<button type="button" data-scroll="{to}" {_chrome_said(word)}>{glyph}</button>' for to, word, glyph in (("top", "up", "🔝"), ("bottom", "down", "🔚")))
    move += f'<button type="button" data-scroll-region hidden {_chrome_said("scroll-region")}>↔️</button>'
    move += (f'<button type="button" data-pin-page aria-pressed="false" {_chrome_said("pin")}>📌</button>'
             f'<button type="button" data-print {_chrome_said("print")}>🖨️</button>'
             f'<button type="button" data-fullscreen hidden {_chrome_said("fullscreen")}>🖥️</button>'
             f'<button type="button" data-share-native hidden {_chrome_said("share-native")}>📲</button>')
    marks = {"modern": "⬛", "github-like": "⬜", **{name: "⬛" if _luminance(tokens["--ui-bg"]) < 0.18 else "⬜" for name, tokens in theme_palettes().items()}, "terminal": "🌗"}
    settings = ((f'<button type="button" class="ui-world-pause" aria-pressed="false" data-pause="⏯️" data-resume="▶️" {_chrome_said("pause")}>⏯️</button>' if board else "") +
                f'<label class="ui-world-lang">🌐 <select data-lang {_chrome_said("language")}>' +
                "".join(f'<option value="{code}" lang="{code}"{" selected" if code == chrome["lang"] else ""}>{name}</option>' for code, name in CHROME_LANGS) +
                f'</select></label><label class="ui-world-lang">🎨 <select data-ui-theme-switch {_chrome_said("theme")}>'
                f'<option value="">{_CHROME_WORDS["own"][0]}</option>' +
                "".join(f'<option value="{name}">{marks.get(name, "🎨")} {_CHROME_WORDS["theme-" + name][0]}</option>' for name in (*THEMES, *CANDIDATE_THEMES)) +
                '</select></label>' + _chrome_face_parts_html(chrome["id"], chrome["lang"]) +
                _chrome_rows_html(chrome["settings"]) + (_chrome_spell_html(chrome["spell"]) if chrome["spell"] else ""))
    saves = [*chrome["save"], *_chrome_save_links(tools)]                 # 💾 what goes out; 📂 beside it is what comes in
    available = set(chrome["page_formats"]).union(*(view.get("page_formats", []) for view in chrome["views"].values()))

    def format_attr(formats):
        return f' data-page-formats="{",".join(formats)}"'
    share_panel = ('<ul class="ui-world-rows" data-share-rows>'
                   f'<li><button type="button" data-share-link data-t="share-link">{_CHROME_WORDS["share-link"][0]}</button></li>'
                   f'<li><button type="button" data-share-quote data-t="share-quote">{_CHROME_WORDS["share-quote"][0]}</button></li>'
                   f'<li><a href="https://x.com/intent/tweet" target="_blank" rel="noopener noreferrer" data-share-x data-t="share-x">{_CHROME_WORDS["share-x"][0]}</a></li>'
                   '</ul><p class="ui-world-empty" data-share-said aria-live="polite"></p>')
    # 🔗 ⭐ ⚙️ 🏠 on every page: 🔗 holds where the site leads (🐙 its repository, a 🔗 tool's rows), 🏠 the top and what else is useful
    own = {e: t for e, t in tools.items() if t["slot"] == "head" and not (e == "💾" and "links" in t)}
    linked = own.pop("🔗") if "links" in own.get("🔗", {}) else None
    leads = [*(linked["links"] if linked else []), *({"label": f"{e} {own.pop(e)['label']}", "href": t["href"]} for e, t in list(own.items()) if "href" in t)]
    links_said = _chrome_said("", {"ja": linked["label"], "en": linked["label_en"], **linked.get("labels", {})}) if linked else _chrome_said("links")
    home = _chrome_home_html(chrome, svg_icons=svg_icons)
    head = ((menu(chrome["id"], "links", "🔗", links_said, _chrome_rows_html(leads)) if leads else "") +
            "".join(_chrome_tool(e, t, chrome["id"], svg_icons=svg_icons) for e, t in own.items()) +
            menu(chrome["id"], "favorites", "⭐", _chrome_said("favorites"), '<p class="ui-world-empty" data-fav-empty><span aria-hidden="true">☆</span> <span' + _chrome_texts("fav-empty", chrome["lang"]) + '</span></p><ul class="ui-world-rows ui-world-favs"></ul>', hidden=True) +
            menu(chrome["id"], "switches", "🔘", _chrome_said("switches"), _chrome_switches_html(chrome["settings"]), hidden=True) +   # what is only on or off; it shows while it has a switch
            menu(chrome["id"], "settings", "⚙️", _chrome_said("settings"), settings, hidden=True) + home)
    side = (menu(chrome["id"], "spots", "🗒️", _chrome_said("places"), f'<ul class="ui-world-rows ui-world-spots">{rows}</ul>', hidden=not rows) +
            "".join(_chrome_tool(e, t, chrome["id"], svg_icons=svg_icons) for e, t in tools.items() if t["slot"] == "side" and not (e == "💾" and "links" in t)) +
            menu(chrome["id"], "open", "📂", _chrome_said("open"), _chrome_open_html(chrome["spell"] if "json" in available else None, any(r.get("key") == "json" for r in saves), chrome["open"]) + _chrome_artifact_spell(chrome, "cast", root=True), hidden=True) +
            menu(chrome["id"], "save", "💾", _chrome_said("save"), _chrome_save_html(saves, chrome["spell"], available) + _chrome_artifact_spell(chrome, "write", root=True), hidden=True) +
            menu(chrome["id"], "clip", "📋", _chrome_said("clip"), _chrome_clip_html(), hidden=True) +
            (menu(chrome["id"], "door", "🚪", _chrome_said("doors"), _chrome_rows_html(chrome["doors"])) if chrome["doors"] else "") +
            menu(chrome["id"], "help", "❓", _chrome_said("help"), "", hidden=True) +
            menu(chrome["id"], "hint", "💡", _chrome_said("hint"), "", hidden=True) +
            menu(chrome["id"], "more", "⋯", _chrome_said("screen"), move + share_panel + _chrome_rows_html(chrome["screen"]), hidden=True))
    shown = _chrome_board_html(board)
    every = {**chrome["words"], **{ja: row for view in chrome["views"].values() for ja, row in view["words"].items()}}
    words = f' data-words="{_attr_json(every)}"' if every else ""
    # 🔤 wherever a view holds PySaiyanWeBoo's 💻 ⇄ 📱 switch (labels_switch_html) or a screen design's labels (design_label_attrs),
    # 🔘 has the switch (on: words everywhere; off: icons, or what the screen design says): the view need not declare it
    auto = (f'<template data-chrome-auto="[data-ui-labels-switch],[data-ui-design-iconic]"><div data-chrome-slot="switches">'
            f'<label class="ui-world-lang ui-world-switch">🔤 <input type="checkbox" role="switch" data-chrome-switch="labels" data-default="off" {_chrome_said("text_like")}></label></div></template>')
    views = "".join(f'<template data-chrome-view="{name}"{_chrome_replaces_attr(view["replaces"])}{format_attr(view["page_formats"]) if "page_formats" in view else ""}><div data-chrome-slot="settings">{_chrome_rows_html(view["settings"])}</div>{_chrome_switches_slot(view["settings"])}'
                    f'<div data-chrome-slot="more">{_chrome_rows_html(view["screen"])}</div>'
                    f'<div data-chrome-slot="save">{_chrome_rows_html(view["save"])}{_chrome_artifact_spell(view, "write")}</div>'
                    f'<div data-chrome-slot="open">{_chrome_rows_html(view["open"])}{_chrome_artifact_spell(view, "cast")}</div></template>' for name, view in chrome["views"].items())
    return (f'<div class="ui-chrome ui-world-head" id="{chrome["id"]}-chrome" data-ui-chrome lang="{chrome["lang"]}"{words}{_chrome_replaces_attr(chrome["replaces"])}{format_attr(chrome["page_formats"]) if "page_formats" in (spec or {}) else ""}>{shown}'
            f'<nav class="ui-world-tools">{head}</nav><div class="ui-world-side">{side}</div>{views}{auto}{_chrome_icon_notice(svg_icons)}</div>')


_CSS["chat.css"] = asset_text("chat.css")


_JS["local-model.js"] = r"""
/** The shared browser answer engine. Construction and warmRuntime() never open the model weights; warm() does, when the person said yes. */
import {startTask} from "./async-task.js";

/** 🧠 The smaller available estimate in GiB: deviceMemory (a coarse bucket the browser reports) and the JS heap limit (a per-tab ceiling).
 *  Keep positive heap estimates conservative: never round them away or upward, except the known 4 GiB Chrome ceiling within 256 KiB.
 *  A browser that exposes neither (including Safari) has no estimate; device identity is not evidence of usable memory. */
export function deviceMemoryGb({navigator: nav = globalThis.navigator ?? {}, performance: perf = globalThis.performance} = {}){
 const heapGb=perf?.memory?.jsHeapSizeLimit/2**30,rounded=Math.round(heapGb*8)/8;
 const heap=heapGb>=4-2**-12&&heapGb<4?4:rounded>0&&rounded<=heapGb?rounded:heapGb;
 const known=[nav.deviceMemory,heap].filter(gb=>Number.isFinite(gb)&&gb>0);
 return known.length?Math.min(...known):undefined;
}

// runtime {wllama, model, lite?}: lite is a lighter GGUF for a device with little memory.
// judge {warm(), close()} (nli-judge.js's createNliJudge()): starts when the weights do and is released with them.
export function createLocalModel(runtime, {
 importModule = url => import(url),
 fetchWasm = url => fetch(url),
 connection = () => globalThis.navigator?.connection,
 loadTimeoutMs = 180000,
 nCtx = 2048,
 memory = deviceMemoryGb,
 leanGb = 4,
 refuseGb = 1,
 judge = null,
 page = globalThis,
} = {}){
 if(!Number.isSafeInteger(nCtx)||nCtx<2)throw new RangeError("nCtx must be an integer >= 2");
 let llm=null,llmFit=null,busy=false,warming=null,loading=null,retiring=null,releaseFailed=false,judgeEpoch=0;
 // 🧠 The memory guard: below leanGb, the lighter weights (when the page has them) and half the context (🔧 tools then stay off), the
 // judge only once the answer model is in; below refuseGb, only the lighter weights, or no answer model at all (the judge alone).
 // An absent or invalid estimate is not evidence that the full model fits.
 // Only an explicitly supplied lite model may be attempted in that case.
 const plan=()=>{const observed=memory(),gb=Number.isFinite(observed)&&observed>0?observed:undefined;
  const level=gb===undefined||gb<refuseGb?"none":gb<leanGb?"lean":"full";
  const model=level==="full"?runtime.model:runtime.lite??(level==="lean"?runtime.model:null);
  // Half the context only when the same full weights stay loaded on a lean device. A lighter GGUF already saves memory, so it keeps nCtx
  // (halving 2048 to 1024 would drop /ask's ~1349-token prompt). Tools still need a full plan.
  const n_ctx=level==="full"||model===runtime.lite?nCtx:Math.floor(nCtx/2);
  return {level,gb,n_ctx,model}};
 // A selective close during a pending load must not be undone by its deferred wake.
 const wake=epoch=>{Promise.resolve().then(()=>{if(epoch===judgeEpoch)return judge?.warm?.()}).catch(()=>{})};
 // Only a question, or warm(), loads the model; concurrent generation is already guarded by busy.
 const wasm=runtime.wllama+"wasm/wllama.wasm",lib=()=>importModule(runtime.wllama+"index.js"),
  load=async show=>{
    if(releaseFailed)throw new Error("モデルを終了できませんでした。ページを開き直してください");
    if(retiring)throw new Error("モデルの終了待ちです");
    const fit=plan(),epoch=judgeEpoch;
    if(!fit.model){if(fit.gb===undefined)throw new Error("🧠 メモリ未観測: 軽量モデルが指定されていません");   // ⚠️ is the caller's to add (chat.js prefixes it)
     wake(epoch);throw new Error(`🧠 ${fit.gb} GB: この端末のメモリではモデルを読み込めません`)}
    if(fit.level==="full")wake(epoch);   // ⚖️ the judge starts with the answer model
    const task=startTask(async signal=>{
     show("⏳ 🤖 llama.cpp…",{});
     const {Wllama}=await lib();
     signal.throwIfAborted(); // an aborted dynamic import must not construct an engine
     const engine=new Wllama({default:wasm});
     let cleanup;
     const release=()=>Promise.resolve().then(()=>engine.exit?.()).then(()=>true,()=>false);
     const stop=()=>{
      cleanup=release(); // do not mask the load failure or timeout
      retiring=cleanup;
     };
     signal.addEventListener("abort",stop,{once:true});
     let loadedAfterAbort=false;
     try{
      let initializing=false;
      await engine.loadModelFromUrl(fit.model,{n_ctx:fit.n_ctx,signal,progressCallback:({loaded,total})=>{
       if(signal.aborted||initializing)return;
       initializing=total>0&&loaded>=total;
       if(initializing)show("⏳ 🤖 モデルを初期化中…",{});
       else show(`⏳ 🤖 ${total?Math.round(100*loaded/total):0}% · ${Math.round(loaded/2**20)} / ${Math.round(total/2**20)} MB`,{value:loaded,max:total});
      }});
      loadedAfterAbort=signal.aborted;
      signal.throwIfAborted();
      llmFit=fit;return llm=engine;
     }catch(error){
      if(!cleanup)stop();
      // An early exit can precede the provider's worker creation. If that
      // load nevertheless resolves, exit the now-initialized engine as well.
      if(loadedAfterAbort)cleanup=cleanup.then(release);
      const barrier=retiring=cleanup;
      // Keep the retirement guard until the underlying load and cleanup both settle.
      barrier.then(ok=>{if(retiring===barrier){retiring=null;releaseFailed=!ok}});
      throw error;
     }finally{signal.removeEventListener("abort",stop)}
    },{timeoutMs:loadTimeoutMs});
    loading=task;
    try{const engine=await task.promise;if(fit.level!=="full")wake(epoch);return engine}finally{if(loading===task)loading=null}
  };
 // 🔧 tools {list, call}: first the model may call the advertised tools (call(name, arguments) → {result}); their results join the talk
 const QUIET={temperature:0.3,chat_template_kwargs:{enable_thinking:false}},
  roomy=()=>{const info=llm.getLoadedContextInfo?.()??{};return llmFit?.level==="full"&&Math.min(llmFit.n_ctx,info.n_ctx??0,info.n_ctx_train||info.n_ctx||0)>=2048};   // 🔧 tools need the room
 const generate=async(messages,show,limit=256,tools=null)=>{
  if(warming){show("⏳ 🔥 …",{});await warming.catch(error=>{if(error?.name==="AbortError"||error?.name==="TimeoutError")throw error})}   // 🔥 a question during warm() waits for it, then reads on from it
  if(busy)throw new Error("生成中です");
  busy=true;
  try{
   if(!llm)await load(show);
   let output="",tokens=0;
   const start=performance.now(),quiet={...QUIET};
   if(tools?.list.length&&roomy()){   // 🔧 a small model answers as before
    let message={};
    try{const first=await llm.createChatCompletion({messages,tools:tools.list,tool_choice:"auto",max_tokens:limit,...quiet});
     message=first.choices?.[0]?.message??{};tokens+=first.usage?.completion_tokens??0}catch{}   // ⏸ no tool pass: answer as before
    const calls=message.tool_calls??[];
    if(!calls.length&&message.content){output=message.content;show(output);return {output,tokens,seconds:(performance.now()-start)/1000,llm}}
    if(calls.length){messages=[...messages,{role:"assistant",content:message.content??"",tool_calls:calls}];
     for(const call of calls)messages.push({role:"tool",tool_call_id:call.id,content:(await tools.call(call.function.name,call.function.arguments)).result});
     Object.assign(quiet,{tools:tools.list,tool_choice:"none"})}
   }
   await llm.createChatCompletion({messages,max_tokens:limit,...quiet,stream:true,onData:chunk=>{
     output+=chunk.choices?.[0]?.delta?.content??"";tokens++;show(output);
    }});
   return {output,tokens,seconds:(performance.now()-start)/1000,llm};
  }finally{busy=false}
 };
 // Warming the runtime cannot invoke loadModelFromUrl, even when the browser has cached a model.
 const frugal=()=>{const line=connection();return !!line&&(line.saveData||/(^|-)[23]g$/.test(line.effectiveType||""))};
 let fetched=false;   // the code once: a hand that keeps moving near 💬 fetches nothing more
 generate.warmRuntime=()=>{if(!fetched&&!llm&&!busy&&!frugal()&&plan().model){fetched=true;lib().catch(()=>{});fetchWasm(wasm).catch(()=>{})}};
 generate.frugal=frugal;
 generate.plan=plan;   // 🧠 {level: full | lean | none, gb, model, n_ctx}: what the next load would read
 // Unload either resident model, or both by default. Active LLM inference is not interrupted.
 generate.unload=async(target="all")=>{
  if(!["all","llm","nli"].includes(target))throw new RangeError("unload target: all, llm, nli");
  if(target!=="nli"&&busy&&!loading)throw new Error("生成中です");
  if(target!=="llm"){judgeEpoch++;judge?.close?.()}
  if(target==="nli")return;
  if(loading){loading.cancel();return}
  if(retiring)return retiring;
  const engine=llm;llm=null;llmFit=null;
  if(engine){
   const cleanup=retiring=Promise.resolve().then(()=>engine.exit?.());
   try{await cleanup}catch(error){releaseFailed=true;throw error}
   finally{if(retiring===cleanup)retiring=null}
  }
 };
 // 🔥 warm(messages, show, tools): what the first question would wait for, done ahead — the weights (show as for a question), then one token
 // of these messages, as the first pass of a question sends them: the llama.cpp context keeps the prompt it last read and reuses its common
 // start, so a question whose system prompt (and tools) begin the same reads only the rest. No data-saver check: the caller asked first.
 generate.warm=(messages,show=()=>{},tools=[])=>warming??=(async()=>{if(busy)return;busy=true;
  try{if(!llm)await load(show);await llm.createChatCompletion({messages,max_tokens:1,...QUIET,...(tools.length&&roomy()?{tools,tool_choice:"auto"}:{})})}
  finally{busy=false}})().finally(()=>{warming=null});
 // 🚪 Leaving the page (or its back-forward cache) gives the memory back; the next question loads again.
 page?.addEventListener?.("pagehide",()=>{if(loading||!busy)generate.unload().catch(()=>{})});
 return generate;
}
"""

_JS["nli-judge.js"] = r"""/* Optional local entailment judge. Importing this module does not fetch a model. */
import {workerClient} from "./async-task.js";

const TRANSFORMERS = "https://cdn.jsdelivr.net/npm/@huggingface/transformers@3.8.1/dist/transformers.min.js";
const WASM = "https://cdn.jsdelivr.net/npm/onnxruntime-web@1.22.0-dev.20250409-89f8206ba4/dist/";
// The pinned community export has these ONNX files. Their WASM support/accuracy is
// an experiment, not inferred from file presence. Original fp32 remains the reference.
const COMMUNITY = {model: "onnx-community/multilingual-MiniLMv2-L6-mnli-xnli-ONNX", revision: "ca5daf3d11b6c4b3143b1f4602a2edfb64c3ad7e",
    path: "{model}/resolve/{revision}/", subfolder: "onnx"};
const ORIGINAL = {model: "MoritzLaurer/multilingual-MiniLMv2-L6-mnli-xnli", revision: "0a71e92a985b6e1ad1828cf67ce9c459639c1dca",
    path: "{model}/resolve/{revision}/onnx/", subfolder: ""};
const DTYPES = ["fp32","q8","int8","uint8","fp16","q4","bnb4","q4f16"];

export function createNliJudge({dtype = "q8", source = dtype==="fp32"?"original":"community", timeoutMs = 180000} = {}) {
    if (!DTYPES.includes(dtype)) throw new RangeError(`dtype is one of ${DTYPES.join(", ")}`);
    if (source!=="community" && !(source==="original" && dtype==="fp32")) throw new RangeError("unsupported NLI source/dtype");
    let client;
    const ask = async (payload, classify = false) => {
        if (!client || client.closed) client = workerClient(new Worker(import.meta.url, {type: "module"}), {timeoutMs});
        const current = client;
        try {
            return await current.request([...payload, dtype, source, classify]).promise;
        } catch (error) {
            current.close(error);
            throw error;
        }
    };
    return {
        dtype, source,
        async score(question, hypotheses) {
            if (!Object.keys(hypotheses).length) return {};
            return ask([question, hypotheses]);
        },
        // The same model distinguishes entailment, contradiction and neutral for an explicit premise/hypothesis.
        async classify(premise, hypothesis) {
            if (typeof premise !== "string" || !premise.trim() || typeof hypothesis !== "string" || !hypothesis.trim())
                throw new TypeError("premise and hypothesis must be nonempty strings");
            return (await ask([premise, {hypothesis}], true)).hypothesis;
        },
        // 🔥 The weights alone, so the judge can start when the answer model does (local-model.js's judge option).
        async warm() { await ask(["", {}]); },
        close() { client?.close(); },
    };
}

async function loadJudge(dtype, source) {
    const {AutoTokenizer, AutoModelForSequenceClassification, env} = await import(TRANSFORMERS);
    const {model: MODEL, revision: REVISION, path, subfolder} = source==="original"?ORIGINAL:COMMUNITY;
    env.allowLocalModels = false;
    env.remotePathTemplate = path;
    const wasm = env.backends.onnx.wasm;
    wasm.numThreads = 1;
    wasm.wasmPaths = WASM;
    const [tokenizer, model] = await Promise.all([
        AutoTokenizer.from_pretrained(MODEL, {revision: REVISION}),
        AutoModelForSequenceClassification.from_pretrained(MODEL, {revision: REVISION, subfolder, dtype, device: "wasm"}),
    ]);
    const entailment = Object.entries(model.config.id2label).find(([, label]) => label.toLowerCase() === "entailment");
    if (!entailment) throw new Error("The judge has no entailment label");
    const index = Number(entailment[0]);
    const labels = Object.fromEntries(Object.entries(model.config.id2label).map(([id, label]) => [label.toLowerCase(), Number(id)]));
    return async (question, hypotheses, classify = false) => {
        if (classify && !["entailment", "contradiction", "neutral"].every(label => Number.isInteger(labels[label])))
            throw new Error("The judge has no complete NLI labels");
        const pairs = Object.entries(hypotheses);
        const input = tokenizer(pairs.map(() => question), {
            text_pair: pairs.map(([, hypothesis]) => hypothesis),
            padding: true, truncation: !classify, max_length: 256,
        });
        if (classify && input.input_ids.dims.at(-1) > 256) throw new RangeError("NLI pair exceeds 256 tokens");
        const rows = (await model(input)).logits.tolist();
        return Object.fromEntries(pairs.map(([family], row) => {
            const logits = rows[row];
            const max = Math.max(...logits);
            const weights = logits.map(logit => Math.exp(logit - max));
            const total = weights.reduce((sum, weight) => sum + weight, 0);
            const score = classify ? Object.fromEntries(["entailment", "contradiction", "neutral"].map(label => [label, weights[labels[label]] / total])) : weights[index] / total;
            return [family, score];
        }));
    };
}

if (typeof WorkerGlobalScope !== "undefined" && self instanceof WorkerGlobalScope) {
    let judge;
    self.onmessage = async ({data: [id, question, hypotheses, dtype, source, classify]}) => {
        try {
            const score = await (judge ??= loadJudge(dtype, source));   // one worker, one precision: createNliJudge() fixes it
            self.postMessage([id, null, Object.keys(hypotheses).length ? await score(question, hypotheses, classify) : {}]);
        } catch (error) {
            self.postMessage([id, String(error?.message ?? error)]);
        }
    };
}
"""


_JS["chat.js"] = asset_text("chat.js")


# --- Counter orb readout (kept for myon-bioinformatics.github.io/scripts/world.py) ------------------
COUNTER_ATTACK_ORBS = ("🔥", "💧", "🌳", "💡", "🔮")
COUNTER_HEAL_ORBS = ("❤️", "💚", "✨")
COUNTER_MAX_ORBS = 6
def _counter_int(value: Any, name: str) -> int:
    if type(value) is not int:
        raise ValueError(f"{name} must be an integer")
    return value


def counter_effect(counter: int) -> dict[str, Any]:
    """The Puzzle & Dragons-style readout: positive counts deal damage, negative ones heal by their absolute value; at most six orbs are shown."""
    counter = _counter_int(counter, "counter")
    if counter == 0:
        return {"counter": 0, "amount": 0, "heal": False, "idle": True, "orbs": []}
    heal, amount = counter < 0, abs(counter)
    palette = COUNTER_HEAL_ORBS if heal else COUNTER_ATTACK_ORBS
    return {"counter": counter, "amount": amount, "heal": heal, "idle": False,
            "orbs": [palette[i % len(palette)] for i in range(min(max(amount, 1), COUNTER_MAX_ORBS))]}


def counter_label(counter: int) -> str:
    """The line under the orbs: ``💥 Damage 3``, ``💚 Heal 2`` or ``Orbs ready…`` at zero."""
    effect = counter_effect(counter)
    return "Orbs ready…" if effect["idle"] else (f"💚 Heal {effect['amount']}" if effect["heal"] else f"💥 Damage {effect['amount']}")


def _json_nonfinite(name: str) -> Any:
    """``parse_constant`` of the studio parser: NaN and Infinity are refused with their name."""
    raise ValueError(f"non-finite JSON constant: {name}")


def _json_finite_float(raw: str) -> float:
    """``parse_float`` (and the base of ``parse_int``) of the studio parser: a number beyond the double range is refused."""
    value = float(raw)
    if not math.isfinite(value):
        raise ValueError("JSON number out of range")
    return value


# The command line speaks in icons first (like the pages): a glyph leads each option's help and each human line on stderr.
# Machine output (stdout JSON/HTML, the `listening` line) is untouched, and a stream that cannot show a glyph (an old code page) gets the plain words.
CLI_ICONS = {
    "title": "🏷️", "theme": "🎨", "css": "💅", "catalog": "📚", "world": "🌍", "example": "🧪", "btk_adapter": "🔌", "url": "🔗",
    "site": "🏗️", "theme_wall": "🎭", "css_bundle": "📦", "asset_base": "📁",
    "with_scripts": "📜", "embed_ui": "🧱", "module_mode": "⚙️", "trusted_html": "🔓", "sri": "🔐",
    "overlay": "🧪", "model_output": "🧱", "overlay_model": "🧪", "output_dir": "📂",
    "studio_render": "🖌️", "studio_base64": "🔡", "format": "📐", "scale": "🔍", "data_uri": "📎", "output": "💾", "force": "♻️",
}


def _cli_glyph(glyph: str, stream: Any = None) -> str:
    """``glyph`` and a space, or nothing when the stream's encoding cannot write it."""
    encoding = getattr(stream or sys.stderr, "encoding", None)
    try:
        glyph.encode(encoding if isinstance(encoding, str) else "utf-8")
    except (UnicodeError, LookupError):
        return ""
    return glyph + " "


def _say(glyph: str, text: str) -> None:
    """One human line on stderr: ⛔ a refusal, ⚠️ something skipped, ❌ a failed test."""
    print(_cli_glyph(glyph) + text, file=sys.stderr)


class _IconParser(argparse.ArgumentParser):
    def error(self, message: str) -> Any:                                    # argparse's own line, led by ⛔ (callers that look for "error:" still find it)
        self.print_usage(sys.stderr)
        self.exit(2, f"{_cli_glyph('⛔')}{self.prog}: error: {message}\n")


_CSS["pylab.css"] = asset_text("pylab.css")
_JS["pylab.js"] = asset_text("pylab.js")


_CSS["journal.css"] = asset_text("journal.css")
_JS["journal.js"] = asset_text("journal.js")





_CSS["imagestudio.css"] = ("@layer components{.ui-imagestudio label{display:block;margin:8px 0}.ui-imagestudio textarea{width:100%;box-sizing:border-box;font-family:var(--ui-font-mono,monospace)}"
                           ".ui-imagestudio .ui-input{max-width:100%;box-sizing:border-box}.ui-is-status{margin:8px 0;font-weight:600;overflow-wrap:anywhere}.ui-imagestudio[data-error] .ui-is-status{color:var(--ui-danger)}"
                           ".ui-is-board{position:relative;width:100%;max-width:1280px;overflow:hidden;line-height:0;border:thin solid var(--ui-border);touch-action:pan-y;"
                           "background:conic-gradient(#fff 25%,#d8d8d8 0 50%,#fff 0 75%,#d8d8d8 0) 0 0/16px 16px}.ui-is-board[data-capture]{touch-action:none}"
                           ".ui-is-board svg{display:block;width:100%;height:auto}.ui-is-board:focus-visible{outline:medium solid var(--ui-accent);outline-offset:8px}"
                           ".ui-is-bar{display:flex;flex-wrap:wrap;align-items:center;gap:8px 16px;margin:8px 0;padding:0;border:0}.ui-is-bar legend{padding:0 0 8px}"
                           ".ui-is-bar label,.ui-is-bar .ui-input{display:inline-flex;flex-wrap:wrap;align-items:center;gap:8px;margin:0;min-width:0;max-width:100%}.ui-is-bar .ui-input{width:auto}"
                           ".ui-is-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(104px,1fr));gap:0 16px}.ui-is-grid>*{min-width:0}.ui-is-grid input[type=number]{width:100%}"
                           ".ui-imagestudio input[type=range]{width:100%;min-width:0;box-sizing:border-box}"
                           ".ui-is-layers{display:flex;flex-wrap:wrap;gap:8px;margin:8px 0}.ui-is-layers button[aria-pressed=true]{background:var(--ui-accent);color:var(--ui-bg)}"
                           ".ui-imagestudio input[type=color]{width:48px;height:40px;padding:0}.ui-is-history{margin:8px 0;padding-left:24px}.ui-is-history li{margin:8px 0}"
                           ".ui-is-file{max-width:100%;min-width:0}.ui-imagestudio details{margin:8px 0}.ui-imagestudio details summary{cursor:pointer}}")






# 📽️ Several scenes of the image studio as one deck (Ironmate's one slide editor, first written there): 1 to 20
# scenes of one size and a title, kept as JSON, pages added, copied, deleted and moved. The refusals are the page's text
# (Japanese), as ``StudioError``. 🏭 This is the ability to build a studio: 🐍 the Office XML is written by Ironmate's
# ``page_ooxml.deck_pptx`` (vendored in pswlib/), into a package shell the consumer supplies; in the page, Ironmate's slide studio writes it.
SLIDE_DECK_SCHEMA = "ironmate-slide-deck/1"
_SLIDE_DECK_LIMIT = 32 * 1024 * 1024


def slide_deck_validate(deck: Any) -> dict[str, Any]:
    """The deck if it is well formed, as a copy: ``{"schema": "ironmate-slide-deck/1", "title", "slides": [scene, ...]}`` with 1 to 20
    scenes (``studio_validate``) of one width and height, at most 32 MiB as JSON, a title of at most 200 characters (``Ironmate``
    when left out). A text box that says nothing about wrapping wraps."""
    from pswlib.studio import _stu_need, js_json, studio_validate   # 🖌️ #717: the studio lives in pswlib/studio.py
    _stu_need(isinstance(deck, dict) and deck.get("schema") == SLIDE_DECK_SCHEMA and isinstance(deck.get("slides"), list)
              and 1 <= len(deck["slides"]) <= 20, "スライドは1〜20枚です。")
    size, slides = 0, []
    for scene in deck["slides"]:
        size += len(js_json(scene).encode("utf-8", "surrogatepass"))
        _stu_need(size <= _SLIDE_DECK_LIMIT, "全スライドは32MiB以下にしてください。")
        checked = studio_validate(scene)
        for layer in checked["layers"]:
            if layer["kind"] == "text" and not layer.get("mono") and "wrap" not in layer:
                layer["wrap"] = True
        slides.append(checked)
    _stu_need(all(scene["width"] == slides[0]["width"] and scene["height"] == slides[0]["height"] for scene in slides), "全スライドを同じ幅・高さにしてください。")
    title = deck["title"] if isinstance(deck.get("title"), str) else "Ironmate"
    _stu_need(utf16_length(title) <= 200, "資料名は200文字以下です。")
    return {"schema": SLIDE_DECK_SCHEMA, "title": title, "slides": slides}


def slide_deck_text(deck: Any) -> str:
    """The checked deck as JSON, the file the pages save and open (at most 32 MiB)."""
    from pswlib.studio import _stu_need, js_json   # 🖌️ #717: the studio lives in pswlib/studio.py
    text = js_json(slide_deck_validate(deck))
    _stu_need(len(text.encode("utf-8", "surrogatepass")) <= _SLIDE_DECK_LIMIT, "全スライドは32MiB以下にしてください。")
    return text


def slide_deck_parse(text: Any) -> dict[str, Any]:
    """The deck in a saved file (``slide_deck_text``), checked."""
    from pswlib.studio import _stu_need, studio_parse   # 🖌️ #717: the studio lives in pswlib/studio.py
    _stu_need(isinstance(text, str) and len(text.encode("utf-8", "surrogatepass")) <= _SLIDE_DECK_LIMIT, "全スライドJSONは32MiB以下です。")
    return slide_deck_validate(studio_parse(text))


def slide_template(width: Any = 1280, height: Any = 720, title: str = "スライドのタイトル", body: str = "ここに本文を入力します。") -> dict[str, Any]:
    """A scene with a title and a body, two text boxes that wrap: a deck from pages of text is
    ``{"schema": SLIDE_DECK_SCHEMA, "slides": [slide_template(1280, 720, title, body) for title, body in pages]}``."""
    from pswlib.studio import STUDIO_SCHEMA, studio_validate   # 🖌️ #717: the studio lives in pswlib/studio.py
    def text(layer_id: str, value: str, x: Any, y: Any, w: Any, h: Any, size: Any, bold: bool) -> dict[str, Any]:
        return {"id": layer_id, "kind": "text", "name": layer_id, "x": x, "y": y, "w": w, "h": h, "rotation": 0, "opacity": 1, "text": value,
                "fill": "#000000", "fontSize": max(4, size), "font": "sans", "mono": False, "bold": bold, "wrap": True}
    return studio_validate({"schema": STUDIO_SCHEMA, "width": width, "height": height, "background": "#FFFFFF", "layers": [
        text("title", title, width * 0.075, height * 0.08, width * 0.85, height * 0.16, width * 0.045, True),
        text("body", body, width * 0.075, height * 0.3, width * 0.85, height * 0.55, width * 0.027, False)]})


def slide_deck_edit(deck: Any, action: str, active: int = 0) -> tuple[dict[str, Any], int]:
    """One page operation, ``(deck, page to show next)``: ``"add"`` (a blank page of the deck's size after page ``active``),
    ``"duplicate"``, ``"delete"``, ``"up"`` or ``"down"``. The deck comes back checked; a 21st page is refused, the last page is
    never deleted and the ends do not wrap (the deck and the page stay as they are)."""
    from pswlib.studio import STUDIO_SCHEMA, _stu_need, studio_clone   # 🖌️ #717: the studio lives in pswlib/studio.py
    deck = slide_deck_validate(deck)
    slides = deck["slides"]
    _stu_need(type(active) is int and 0 <= active < len(slides), "スライドの位置が不正です。")
    if action in ("add", "duplicate"):
        _stu_need(len(slides) < 20, "スライドは最大20枚です。")
        slides.insert(active + 1, {"schema": STUDIO_SCHEMA, "width": slides[0]["width"], "height": slides[0]["height"], "background": "#FFFFFF", "layers": []}
                      if action == "add" else studio_clone(slides[active]))
        return deck, active + 1
    if action == "delete":
        if len(slides) > 1:
            del slides[active]
        return deck, min(active, len(slides) - 1)
    _stu_need(action in ("up", "down"), "スライドの操作が不正です。")
    index = active + (-1 if action == "up" else 1)
    if not 0 <= index < len(slides):
        return deck, active
    slides[active], slides[index] = slides[index], slides[active]
    return deck, index


def slide_layer_native(layer: dict[str, Any]) -> bool:
    """Whether the layer is a plain shape or text box, which a slide file can keep editable, and not something only a picture can
    carry: rectangles, ellipses, triangles, text that is not a stamp, arrows with a triangular head (Ironmate's ``deck_layer_native``)."""
    import pswlib   # 🏷 a source checkout finds the held ironlib (vendor/ironlib) through pswlib
    from ironlib.page_ooxml import deck_layer_native   # 🏷 Ironmate's deck writer (fixed-SHA vendor)
    return deck_layer_native(layer)


def zip_stored(files: dict[str, Any]) -> bytes:
    """A ZIP of ``files`` (name to text or bytes) in their order, stored without compression, UTF-8 names, one fixed date
    (2000-01-01), so the same files give the same bytes; at most 32 MiB (Ironmate's ``zip_stored``)."""
    from pswlib.studio import StudioError   # 🖌️ #717: the studio lives in pswlib/studio.py
    import pswlib   # 🏷 a source checkout finds the held ironlib (vendor/ironlib) through pswlib
    from ironlib import page_ooxml   # 🏷 Ironmate's deck writer (fixed-SHA vendor)
    try:
        return page_ooxml.zip_stored(files)
    except ValueError as error:
        raise StudioError(str(error)) from None


def slide_deck_pptx(deck: Any, shell: dict[str, str], image_for_layer: Any = None) -> dict[str, Any]:
    """The deck as a PPTX: ``{"data": bytes, "native", "images", "slides"}``. ``shell`` is the empty package the slides go into, part
    name to text (content types, presentation, master, layout, theme; Ironmate makes its own with PptxGenJS). The deck is checked
    here and its text laid out by ``studio_text_layout`` (a browser that measures real glyphs may break lines elsewhere); 🐍 Ironmate's
    ``deck_pptx`` writes the Office XML. Text boxes, rectangles, ellipses, triangles and arrows stay editable and are counted in
    ``native``; for any other layer ``image_for_layer(layer, scene)`` gives PNG bytes, and equal pictures are stored once."""
    from pswlib.studio import StudioError, studio_arrow_geometry, studio_clone, studio_text_layout   # 🖌️ #717: the studio lives in pswlib/studio.py
    import pswlib   # 🏷 a source checkout finds the held ironlib (vendor/ironlib) through pswlib
    from ironlib import page_ooxml   # 🏷 Ironmate's deck writer (fixed-SHA vendor)
    deck = slide_deck_validate(deck)
    picture = (lambda layer, scene: image_for_layer(studio_clone(layer), scene)) if callable(image_for_layer) else None
    try:
        return page_ooxml.deck_pptx(deck, shell, picture, text_lines=studio_text_layout, arrow_points=lambda l: studio_arrow_geometry(
            l["w"], l["h"], l.get("headSize", 28), l.get("headPlacement", "tip"))["points"])
    except ValueError as error:
        if isinstance(error, StudioError):
            raise
        raise StudioError(str(error)) from None

# 🏭 The pages of Ironmate's studio as Ironmate draws them (image studio, browser tools, the one slide editor), by
# ``<body data-page="studio">`` / ``"tools"`` / ``"slides"``: the three-column workspace, the
# board and its handles, the shelf cards, the inspector, the tool sections, the slide controls and the pinned slide. Every
# selector waits for its ``data-page`` (zero specificity, so the cascade is the page's), so the sheet does nothing anywhere else.
# The colours are the theme's tokens only, so the pages read under every palette, light or dark; the one literal colours left are
# the picture's (the board's, thumbnails' and pixel preview's transparency checker, the white slide and its shadow). Unlayered,
# like the page CSS it was: a consumer loads it after core_css (``write_bundle(extra_css=css_source("studio-pages.css"))``).
_CSS["studio-pages.css"] = asset_text("studio-pages.css")



# --- Kept helpers: whitespace strip (coordinates), UTF-16 length (imagestudio), session_clip_save (chrome) ------------------------
def _shelf_strip(text: str) -> str:
    """Strip one leading BOM, then Unicode whitespace (what ``str.strip`` and JavaScript's ``trim`` share, plus U+0085 and the file separators)."""
    return (text[1:] if text.startswith("\ufeff") else text).strip(" \t\n\r\f\v\x1c\x1d\x1e\x1f\x85\xa0        "
                                                                  "        　")


SESSION_CLIP_MAX_ENTRIES = 30
SESSION_CLIP_MAX_CHARS = 100_000


def utf16_length(text: str) -> int:
    """The length JavaScript and Dart give a string: UTF-16 code units (an emoji counts 2)."""
    return len(text.encode("utf-16-le", "surrogatepass")) // 2


def session_clip_save(entries: list[str], text: str | None) -> tuple[list[str], str]:
    """Save copied text: ``(entries, outcome)`` with outcome ``saved``, ``noText`` (nothing to read) or ``tooLarge`` (over 100,000 units). A repeated text moves to the front
    instead of being listed twice, and at most 30 entries are kept."""
    if not text:
        return list(entries), "noText"
    if utf16_length(text) > SESSION_CLIP_MAX_CHARS:
        return list(entries), "tooLarge"
    return [text, *(e for e in entries if e != text)][:SESSION_CLIP_MAX_ENTRIES], "saved"


_CSS["door.css"] = asset_text("door.css")

# 🧰 chrome_html(): the sheet (plain rules: a page's own label{…} or details{…} must not reshape the chrome) and the module.
# Every rule waits for .ui-chrome (:where adds no specificity): the sheet is in bundled_css(), and a world's own ui-world-* rules
# (the portfolio's worlds, in a layer) must not be outranked by these plain copies.
_CSS["chrome.css"] = asset_text("chrome.css")
def _chrome_catalogue(page: str | None = None) -> str:
    """🌐 chrome.js's CHROME_TEXT: the chrome's words (the stand-in line is built in Python) and the words this module writes into a page's
    body (``_PAGE_WORDS``); given a ``page``, only the body's words it holds (a format by its shape), so a page carries what it says."""
    def held(word: str) -> bool:
        if "{0}" not in word:
            return word in page or escape(word, quote=False) in page
        return re.search(re.sub(r"\\\{\d\\\}", ".+?", re.escape(word)), page) is not None
    words = {**{k: v for k, v in _CHROME_WORDS.items() if k not in ("about", "about2")},
             **{k: v for k, v in _PAGE_WORDS.items() if page is None or held(v[0])}}
    return json.dumps({k: list(v) for k, v in words.items()}, ensure_ascii=False, separators=(",", ":"))


def shell_js(words: dict[str, Sequence[str]] | None = None, page: str | None = None) -> str:
    """🧰🌍 The script a world's shell and the chrome of a tool page share: the catalogue (``CHROME_LANGS``, ``CHROME_TEXT``: the
    chrome's words, the words this module writes into a body — given a ``page``, only those it holds — and ``words``, a world's own,
    ``{key: eleven words}``), ``chromeWord``, 🌐 (``addWords``, ``sayIn``, ``sayAround``), the board (``bindBoard`` and its clocks),
    the menus (``bindMenus``) and the one cache a shell keeps (``stored``). ``chrome.js`` is this, ⚙️'s 🎨 and ``bindChrome``; a
    world's script starts with it, so 🌐 reads the same everywhere and a word is written once."""
    for key, row in (words or {}).items():
        if not isinstance(key, str) or len(row) != len(CHROME_LANGS) or not all(isinstance(w, str) and w.strip() for w in row):
            raise ValueError(f"words maps a key to its {len(CHROME_LANGS)} words, in CHROME_LANGS order")
    catalogue = _chrome_catalogue(page)
    if words:
        catalogue = json.dumps({**json.loads(catalogue), **{k: list(v) for k, v in words.items()}}, ensure_ascii=False, separators=(",", ":"))
    return ("const CHROME_LANGS=" + json.dumps([code for code, _ in CHROME_LANGS], separators=(",", ":")) + ",CHROME_TEXT=" + catalogue + ";\n" + r"""// 🌐 One catalogue word in a language ({0} filled in; a word missing there is the English one).
export const chromeWord=(lang,key,...a)=>{const row=CHROME_TEXT[key];return(row[CHROME_LANGS.indexOf(lang)]??row[1]).replace(/\{(\d)\}/g,(_,i)=>a[i])};
// ── The shell: what a world's header and side share with 🧰 the chrome of a tool page (chrome_html) ──
export function minutesUntil(now,at){return Math.ceil(((at-now)%1440+1440)%1440)}
export function boardClock(now,offset){const seconds=((now+offset*60)%86400+86400)%86400,whole=Math.floor(seconds);return{clock:[Math.floor(whole/3600),Math.floor(whole/60)%60,whole%60].map(v=>String(v).padStart(2,"0")).join(":"),minutes:seconds/60}}
export function boardSeconds(chars,cps=8){return Math.max(8,Math.round(chars/cps*10)/10)}
export function gaugeState(now,start,end,cells){const m=n=>((n%1440)+1440)%1440,span=m(end-start)||1440,el=m(now-start);if(el<span)return[Math.floor(el*cells/span),Math.floor(el*100/span),"active"];return m(start-now)<=m(now-end)?[0,0,"before"]:[cells,100,"after"]}
export function gaugeCells(filled,cells,done,todo){return done.repeat(filled)+todo.repeat(cells-filled)}
export function clockLabel(minutes){const h=Math.floor(minutes/60)%24,m=minutes%60;return String(h).padStart(2,"0")+":"+String(m).padStart(2,"0")}
export function zoneOffset(rows,t){let lo=0,hi=rows.length/2-1;while(lo<hi){const mid=(lo+hi+1)>>1;if(rows[2*mid]<=t)lo=mid;else hi=mid-1}return rows[2*lo+1]}
export function utcOffsetLabel(offset){if(offset===0)return"UTC";const a=Math.abs(offset),h=Math.floor(a/60),m=a%60;return"UTC"+(offset>0?"+":"-")+h+(m?":"+String(m).padStart(2,"0"):"")}
// Browser's standard clock adapter follows the same observation fields as yourself.clock_facts.
// The device is the time source on a static website, not the build or server host.
export function clockObservation(date=new Date(),fixedOffset=null){
  const ms=date.getTime();
  if(!Number.isFinite(ms))throw new RangeError("invalid clock instant");
  const offset_minutes=fixedOffset===null?(-Math.round(date.getTimezoneOffset())||0):fixedOffset;
  if(!Number.isInteger(offset_minutes)||Math.abs(offset_minutes)>840)throw new RangeError("invalid clock offset");
  const sign=offset_minutes<0?"-":"+",a=Math.abs(offset_minutes),p=n=>String(n).padStart(2,"0");
  const timezone=fixedOffset===null?(Intl.DateTimeFormat().resolvedOptions().timeZone||null):null;
  return {unix_seconds:ms/1000,observed_at_utc:date.toISOString(),
    local_time:new Date(ms+offset_minutes*60000).toISOString().slice(0,-1)+sign+p(Math.floor(a/60))+":"+p(a%60),
    timezone,offset_minutes};
}
// The info board: its clock (HH:MM:SS, once a second), "in N min", gauges and zone clocks (HH:MM). Returns {tick, clockNow}.
export function bindBoard(board){const hm=t=>{const[h,m]=t.split(":").map(Number);return h*60+m},clockNow=()=>{const sample=clockObservation(new Date(),board.dataset.offset===""?null:Number(board.dataset.offset));return{...sample,...boardClock(sample.unix_seconds,sample.offset_minutes)}},chips=[...board.querySelectorAll("[data-zone-id]")].map(z=>({id:z.dataset.zoneId,rows:JSON.parse(z.dataset.rows),out:z.querySelector("[data-zone-clock]")})),tick=()=>{const clock=clockNow(),t=clock.unix_seconds,zones=new Map(chips.map(z=>{const c=boardClock(t,zoneOffset(z.rows,t));z.out.textContent=c.clock.slice(0,5);return[z.id,c]})),at=m=>(m.dataset.zone?zones.get(m.dataset.zone):clock).minutes,c=board.querySelector("[data-clock]");c.textContent=clock.clock+(board.dataset.offsetLabel!==undefined?" "+utcOffsetLabel(clock.offset_minutes):"");for(const m of board.querySelectorAll("[data-at]")){const left=minutesUntil(at(m),hm(m.dataset.at));const lang=board.closest('[lang]')?.lang;m.textContent=left===0?chromeWord(lang,"now"):chromeWord(lang,"in",left)}for(const g of board.querySelectorAll(".ui-board-gauge")){const cells=Number(g.dataset.cells),[filled,pct]=gaugeState(Math.floor(at(g)),hm(g.dataset.from),hm(g.dataset.to),cells);g.querySelector(".ui-board-cells").textContent=gaugeCells(filled,cells,g.dataset.done,g.dataset.todo);g.querySelector(".ui-board-pct").textContent=pct+"%"}};
const run=board.querySelector(".ui-board-run");if(run)run.style.animationDuration=boardSeconds(Number(board.dataset.chars))+"s";   // also where a strict CSP drops the style attribute
// 📟 a line put in its place (a view says what it is): its pace from its own length, and it starts again at its first word (#627)
if(run&&typeof MutationObserver!=="undefined")new MutationObserver(()=>{const chars=[...run.children].filter(n=>!n.hasAttribute("aria-hidden")).reduce((n,item)=>n+item.textContent.length,0);
 board.dataset.chars=String(chars);run.style.animationDuration=boardSeconds(chars)+"s";for(const a of run.getAnimations?.()??[])a.currentTime=0}).observe(run,{childList:true});
tick();const timer=setInterval(()=>{if(board.isConnected)tick();else clearInterval(timer)},1000);return{tick,clockNow}}
// 🗒️ ⋯ ⭐ ⚙️ and the emoji of your own: shared <details name> groups provide exclusive opening; show ready menus and keep explicit dismissal.
function bindMenus(el){const menus=[...el.querySelectorAll('.ui-world-menu')];for(const m of menus)m.hidden=false;return keep=>{for(const m of menus)if(m!==keep)m.open=false}}
// A small cache in this browser, one key per world or chrome: [load, save(part)], kept by ui.js's keeper (its lines). Nothing else is written.
""" + _js_take("ui.js", "keeper") + r"""const stored=slot=>{const[read,write]=keeper(slot),load=()=>{try{const v=JSON.parse(read());return v&&typeof v==='object'?v:{}}catch{return{}}};return[load,part=>write(JSON.stringify({...load(),...part}))]};
// 🌐 The words in one of eleven languages: aria-labels and tooltips (data-t names a catalogue word, data-labels carries a part's own
// words) and a text in its own languages (data-texts; dir=auto, so Arabic reads right to left in its place). ``mine`` keeps a node of
// another chrome or a world out. Then every other text and label (over several lines too) that is a catalogue word in any language,
// alone or with an emoji or an arrow around it ("🏠 ポートフォリオ", "地図へ →"), or a format by its shape (its {0} {1} kept),
// turns into this language: the words this module wrote into the page's body (a runbook, 🧩 the full list, the
// tabs every guide shares), whenever they were written. Code, a form's typing and translate=no stay as they are.
const WORD=new Map(),FORMS=[],SAID=['aria-label','title','placeholder','alt','data-ui-copied','data-ui-copy-failed','data-ui-msg-loaded','data-ui-msg-stale','data-ui-msg-bad'];
// More words join the catalogue: {key: [eleven words]}, or a site's names {ja: [the ten others]} (the chrome's data-words) under site:.
export function addWords(rows,site=false){for(const[k,r]of Object.entries(rows||{})){const key=site?'site:'+k:k,row=site?[k,...r]:r;CHROME_TEXT[key]=row;
 for(const w of row){const at=[...w.matchAll(/\{(\d)\}/g)].map(m=>+m[1]);if(at.length)FORMS.push([key,at,new RegExp('^'+w.replace(/[.*+?^$()|[\]\\]/g,'\\$&').replace(/\{\d\}/g,'(.+?)')+'$')]);else if(!WORD.has(w))WORD.set(w,key)}}}
addWords({...CHROME_TEXT});
const sayWord=(lang,text)=>{const t=text.trim();if(!t)return null;if(WORD.has(t))return text.replace(t,()=>chromeWord(lang,WORD.get(t)));
 const[,lead,core,trail]=t.match(/^([^\p{L}\p{N}]*)(.*?)([^\p{L}\p{N}]*)$/su);if(core!==t&&WORD.has(core))return text.replace(t,()=>lead+chromeWord(lang,WORD.get(core))+trail);   // "🎞 GIF工房", "地図へ →"
 for(const[key,at,re]of FORMS){const m=t.match(re);if(m){const a=[];at.forEach((n,i)=>{a[n]=m[i+1]});return text.replace(t,()=>chromeWord(lang,key,...a))}}
 if(t.includes(' › ')){const names=t.split(' › '),said=names.map(n=>sayWord(lang,n));if(said.some(w=>w!==null))return text.replace(t,()=>said.map((w,i)=>w??names[i]).join(' › '))}   // "🌍 村 › 🌲 森": a path of names, name by name
 return null};
export const sayIn=(root,lang,mine=()=>true)=>{const pick=m=>m[lang]||m.en||m.ja;for(const n of root.querySelectorAll('[data-t],[data-labels],[data-texts]')){if(!mine(n))continue;
 if(n.dataset.t||n.dataset.labels){const w=n.dataset.labels?pick(JSON.parse(n.dataset.labels)):chromeWord(lang,n.dataset.t);n.setAttribute('aria-label',w);if(n.hasAttribute('title')||n.matches('button'))n.setAttribute('title',w)}
 if(n.dataset.texts){n.textContent=pick(JSON.parse(n.dataset.texts));n.dir='auto'}}
 const keep=n=>!mine(n)||n.closest('script,style,pre,code,textarea,[contenteditable],[translate=no],[data-texts]');
 if(root.createTreeWalker||root.ownerDocument?.createTreeWalker){const doc=root.createTreeWalker?root:root.ownerDocument,walk=doc.createTreeWalker(root.body??root,4);
  for(let t;(t=walk.nextNode());){const p=t.parentElement;if(!p||keep(p))continue;const w=sayWord(lang,t.nodeValue);if(w!==null&&w!==t.nodeValue)t.nodeValue=w}}
 for(const n of root.querySelectorAll(SAID.map(a=>'['+a+']').join(','))){if(keep(n)||n.dataset.t||n.dataset.labels)continue;for(const a of SAID){const v=n.getAttribute(a);if(v===null)continue;const w=sayWord(lang,v);if(w!==null&&w!==v)n.setAttribute(a,w)}}};
// 🌐 The site's parts around a chrome or a world follow a language: the door's foot says it, a door relabels its pull-down (its
// catalogue words and "(current)" in the language), and a page of its own hears ``ui-lang`` on document ({lang, word(key, …)}).
export function sayAround(lang,mine=()=>true){for(const f of document.querySelectorAll('.ui-door-foot'))if(mine(f))f.lang=lang;
 const words=JSON.stringify(Object.fromEntries(Object.entries(CHROME_TEXT).map(([k,row])=>[row[0],chromeWord(lang,k)])));
 for(const d of document.querySelectorAll('[data-ui-door]'))if(mine(d)){d.dataset.lang=lang;d.dataset.here=chromeWord(lang,'current');d.dataset.words=words;d.dispatchEvent(new CustomEvent('ui-lang'))}
 document.dispatchEvent(new CustomEvent('ui-lang',{detail:{lang,word:(key,...a)=>chromeWord(lang,key,...a)}}))}
""")


# 🎨 Part colors: an object whose edit data already splits named parts (an SVG's ids, 🫧's CSS properties, a pixel grid's palette
# slots) is recolored part by part on one picker, and put back to its defaults; only what differs from a default is kept. The
# consumers' data and the pixel-grid helpers are pswlib.object_part_colors; the picker is here, so the chrome's ⚙️ (🫧) has it.
_OBJECT_PART_PAINT = frozenset({"fill", "stroke"})
_OBJECT_PART_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")   # a palette slot's id is its number
_OBJECT_TARGET_ID = re.compile(r"^[A-Za-z][A-Za-z0-9_.-]{0,127}$")
_OBJECT_PART_SCOPE = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,63}$")


def normalize_object_parts(parts: Sequence[Mapping[str, Any]]) -> tuple[dict[str, Any], ...]:
    """Validate and normalize part definitions. ``targets`` (element ids) and ``paint`` (``fill`` or ``stroke``) go together; a
    part with neither is painted by the consumer (the binder's ``paint``)."""
    if not parts:
        raise ValueError("parts must be a non-empty sequence")
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for raw in parts:
        if not isinstance(raw, Mapping):
            raise TypeError("each part must be a mapping")
        pid = raw.get("id")
        label = raw.get("label")
        targets = raw.get("targets", raw.get("nodes"))
        default = raw.get("default", raw.get("default_color"))
        paint = raw.get("paint", raw.get("attribute"))
        if not isinstance(pid, str) or not _OBJECT_PART_ID.match(pid) or pid in seen:
            raise ValueError(f"invalid or duplicate part id {pid!r}")
        seen.add(pid)
        if not isinstance(label, str) or not label.strip():
            raise ValueError(f"part {pid!r} needs a non-empty label")
        if not targets and paint is None:   # painted by the consumer (binder's paint=): CSS properties, a palette slot
            norm_targets: tuple[str, ...] = ()
        else:
            if not isinstance(targets, (list, tuple)) or not targets:
                raise TypeError(f"part {pid!r} needs a non-empty targets sequence")
            norm_targets = tuple(t for t in targets)
            for t in norm_targets:
                if not isinstance(t, str) or not _OBJECT_TARGET_ID.match(t):
                    raise ValueError(f"invalid target id {t!r} on part {pid!r}")
            if paint not in _OBJECT_PART_PAINT:
                raise ValueError(f"part {pid!r} paint must be fill or stroke, got {paint!r}")
        if not isinstance(default, str) or not _PART_HEX6.match(default):
            raise ValueError(f"part {pid!r} default must be #RRGGBB, got {default!r}")
        out.append({
            "id": pid,
            "label": label.strip(),
            "targets": norm_targets,
            "default": default.lower(),
            "paint": paint,
        })
    return tuple(out)


def _validate_part_scope(scope: str, name: str = "scope") -> str:
    """🪪 The one check for a scope or an element id (a letter, then up to 63 letters, digits, _ or -), shared by the part
    picker, pswlib's element_appearance, object_part_colors, etch_sketch_ui, pyramid_sort_wave and tetris_board (#602)."""
    if not isinstance(scope, str) or not _OBJECT_PART_SCOPE.fullmatch(scope):
        raise ValueError(f"{name} must match {_OBJECT_PART_SCOPE.pattern!r}, got {scope!r}")
    return scope


def object_part_color_controls_html(
    *,
    scope: str,
    parts: Sequence[Mapping[str, Any]],
    object_label: str = "オブジェクト",
    part_select_label: str = "部位",
    reset_part_label: str = "🧽 既定に戻す",
    reset_all_label: str = "🧽 すべて既定に",
    control_class: str = "ctrl-btn",
    initial_color: str | None = None,
    label: str | None = None,
    compact: bool = False,
) -> str:
    """Shared 🎨 picker row (ids ``{scope}-part``, ``-part-color``, ``-reset-part``, ``-reset-parts``): part select, color input,
    put the part back to its default, put every part back. ``bindObjectPartColors`` (``OBJECT_PART_COLORS_JS``) binds it.
    ``label`` names the row (by default "{object_label}の{part_select_label}の色"); a chrome passes a catalogue word, so 🌐 says it.
    ``compact`` shows icons only (🧽 one part, 🧽🧽 every part; the words stay their names and tooltips), for a narrow menu."""
    sc = _validate_part_scope(scope)
    normalized = normalize_object_parts(parts)
    first = initial_color if initial_color is not None else normalized[0]["default"]
    if not isinstance(first, str) or not _PART_HEX6.match(first):
        raise ValueError("initial_color must be #RRGGBB when provided")
    e = lambda text: escape(text, quote=True)
    options = "".join(f'<option value="{e(p["id"])}">{e(p["label"])}</option>' for p in normalized)
    named = label if label is not None else f"{object_label}の{part_select_label}の色"
    def reset(kind, said, icon):
        shown = f'aria-label="{e(said)}" title="{e(said)}">{icon}' if compact else f'>{e(said)}'
        return f'<button type="button" id="{sc}-{kind}" class="{e(control_class)}" {shown}</button>'
    words = "" if compact else e(part_select_label)
    return (f'<div class="object-part-colors" role="group" aria-label="{e(named)}" data-object-part-scope="{sc}">'
            f'<label>{words}<select id="{sc}-part" aria-label="{e(part_select_label)}">{options}</select></label>'
            f'<label>🎨<input type="color" id="{sc}-part-color" value="{first}" aria-label="{e(part_select_label + "の色")}"></label>'
            + reset("reset-part", reset_part_label.removeprefix("🧽 ") if compact else reset_part_label, "🧽")
            + reset("reset-parts", reset_all_label.removeprefix("🧽 ") if compact else reset_all_label, "🧽🧽") + '</div>')


# Browser helper ``bindObjectPartColors(scope, parts, options)``: bind the picker row of ``scope`` to its parts.
#
# ``options`` (all optional): ``root`` (where the row is, default ``document``; a row not yet on the page works too), ``paint``
# (``(part, hex)``, ``hex`` null for the default; by default the part's ``targets`` get its ``paint`` attribute), ``saved``
# (``{id: "#rrggbb"}`` to start from) and ``onChange`` (called with the changed colors, a fresh ``{id: "#rrggbb"}`` holding only
# the parts that differ from their default). Returns ``{sync, changed, set, load}`` (``load(colors)`` starts over from other kept
# colors, as a restored file or spell brings them, without onChange).
OBJECT_PART_COLORS_JS = r"""function bindObjectPartColors(scope, parts, {root = document, paint, saved = {}, onChange} = {}) {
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
"""


def object_part_colors_parts_json(parts: Sequence[Mapping[str, Any]]) -> str:
    """JSON for embed in module scripts (XSS-safe for <)."""
    normalized = normalize_object_parts(parts)
    payload = [
        {**p, "targets": list(p["targets"])} for p in normalized
    ]
    return script_json(payload, ensure_ascii=True)


_JS["chrome.js"] = (shell_js() +
                    "// 🎨 ⚙️'s 🫧 parts: OBJECT_PART_COLORS_JS's bindObjectPartColors\n" + OBJECT_PART_COLORS_JS +
                    "// 🎨 ⚙️'s colors: ui.js's bindTheme, the same lines (one choice, pswb-theme, for every page of this origin)\n" +
                    _js_take("ui.js", "bindTheme") +
                    _js_take("ui.js", "copyText") +
                    _js_take("ui.js", "once") +
                    "// 📜 ⚙️'s spell: records.js's saveText / saveState and what they stand on, the same lines\n" +
                    re.search(r"^const KANA=.*?(?=^function layoutBits)", _JS["records.js"], re.M | re.S)[0].replace("export function ", "function ") + r"""// 🧰 The chrome of a tool page: the board, the menus and 🌐 of a world's shell, with no map.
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
export function bindChrome(root=document){bindFieldHints(root.ownerDocument||root);return[...root.querySelectorAll('[data-ui-chrome]')].map(el=>{if(el.hasAttribute('data-js'))return el;el.dataset.js='';
 const shut=bindMenus(el),[load,save]=stored('ui-chrome:'+el.id),kept=load(),sel=el.querySelector('[data-lang]'),page=p=>p.replace(/index\.html$/,'');let lang=el.lang;
 if(el.dataset.words)addWords(JSON.parse(el.dataset.words),true);   // 🌐 the site's own names
 // 🌐 reaches what this chrome brought along (the door's foot, 🫧, the way back) and tells the rest (sayAround).
 const mine=n=>{const c=n.closest('[data-ui-chrome],[data-ui-world]');return!c||c===el},
  say=r=>sayIn(r,lang,mine),setLang=to=>{if(!CHROME_LANGS.includes(to))return;lang=to;el.lang=to;if(sel)sel.value=to;say(document);
   for(const a of el.querySelectorAll('[data-head]')){const h=document.getElementById(a.dataset.head);if(h)a.lastChild.textContent=h.textContent.trim().slice(0,40)}   // 🗒️ says the sections as they read now
   sayAround(to,mine)};
 bindTheme(el);   // 🎨 its controls are in ⚙️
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
 // 📜 Only a host's explicitly registered keys are portable, even when other sites share its origin.
 let spellBusy=false,spellEpoch=0;
 el.addEventListener('click',async e=>{const b=e.target.closest('[data-spell]'),spell=b?.closest('[data-spell-config]');
  if(!spell||spellBusy||spell.hidden)return;
  const {scope,keys}=JSON.parse(spell.dataset.spellConfig),allowed=new Set(keys),
   box=spell.querySelector('[data-spell-text]'),said=spell.querySelector('[data-spell-said]'),
   kinds=spell.querySelector('[data-spell-kinds]'),tell=t=>{said.textContent=t},epoch=spellEpoch,
   active=()=>spell.isConnected&&!spell.hidden&&(!spell.hasAttribute('data-artifact-spell')||epoch===spellEpoch);
  spellBusy=true;tell('');
  const restore=entries=>{
   const slots=entries.map(([key,value])=>[keeper(key),value]),old=slots.map(([[read]])=>read()),written=[];
   for(const [[,write],value] of slots){if(!write(value))break;written.push(write)}
   if(written.length===slots.length)return true;
   // Free up space first (an over-quota write may have failed), then put back the originals.
   let complete=true;
   for(const write of written)complete=write(null)&&complete;
   written.forEach((write,i)=>{if(old[i]!==null)complete=write(old[i])&&complete});
   tell('🔮 ⚠️ '+chromeWord(lang,complete?'spell-failed':'spell-partial'));return false;
  };
   try{if(b.dataset.spell==='write'){const values=Object.fromEntries(keys.map(k=>[k,keeper(k)[0]()]).filter(([,v])=>v!==null));
     const text=await saveText({'📜':values,scope},kinds.value==="kana"?"kana":Number(kinds.value));if(active()){box.value=text;tell('📜 '+Object.keys(values).length)}return}
    const text=box.value;let got=null;
    for(const n of/[\u4e00-\u9fff]/.test(text)?[4096]:[64,"kana",128,4096]){try{got=await saveState(text,n);break}catch{}}
    if(!got||typeof got!=='object'||!Object.hasOwn(got,'📜'))throw new Error('not a spell of this site');   // 📜 the one way, nothing passed on
    const values=got['📜'];
    if(got.scope!==scope||!values||typeof values!=='object'||Array.isArray(values))throw new Error('spell scope or shape');
    const entries=Object.entries(values);
    if(entries.some(([key,value])=>!allowed.has(key)||typeof value!=='string'))throw new Error('unregistered spell data');
    if(active()&&restore(entries))location.reload();
   }catch{if(active())tell('⚠️ '+chromeWord(lang,'spell-wrong'))}finally{spellBusy=false}})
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
  typed=e=>{const f=e.target;if(!f?.matches?.('textarea,input:is([type=text],[type=search],[type=url],[type=number],:not([type]))')||el.contains(f)||f.readOnly||f.closest('[data-chrome-private]'))return;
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
  adopt();adoptHelp();tint();say(el);showSwitches()},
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
 el.addEventListener('change',e=>{const c=e.target.closest('[data-chrome-switch]');if(!c)return;const value=c.checked?'on':'off';switches[c.dataset.chromeSwitch]=value;save({switches});showSwitches();send(c,{key:c.dataset.chromeSwitch,value})});
 document.addEventListener('ui-chrome-view',e=>host(e.detail?.name,e.detail?.root));
 document.addEventListener('ui-view-loading',e=>host(e.detail?.name,e.detail?.root,true));
 for(const m of el.querySelectorAll('[data-menu="open"],[data-menu="save"],[data-menu="clip"],[data-menu="more"]'))m.addEventListener('toggle',()=>{if(m.open)adopt()});
 for(const m of el.querySelectorAll('[data-menu="help"],[data-menu="hint"]'))m.querySelector('summary').addEventListener('click',e=>{
  const one=m.querySelectorAll('[data-chrome-help-row] button');if(one.length===1&&!m.open){e.preventDefault();one[0].click()}});   // ❓ 💡 one: open it   // as the page is now: a save that has just become possible
 el.querySelector('[data-ui-theme-switch]')?.addEventListener('change',tint);
 // 💾 This page as a file, made here and sent nowhere: 📝 what the view shows as Markdown (pageMarkdown), 🌐 the page itself as HTML,
 // 🧾 both the Markdown and what the site keeps in this browser (only the spell's registered keys) as JSON, which 📂 (the menu beside
 // it: what the page takes in) takes back.
 // With a spell, the Markdown and the JSON carry the spell too. A row the page declared with the same key stands in for the chrome's.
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
 if(saving){const held=JSON.parse(el.querySelector('[data-menu="settings"] [data-spell-config]')?.dataset.spellConfig||'null'),said=saving.querySelector('[data-save-said]'),
   tell=t=>{said.textContent=t},name=()=>(document.title||'page').replace(/[\\/:*?"<>|\u0000-\u001f\s]+/g,' ').trim().slice(0,80)||'page',
   shown=()=>view&&view!==document?(view.body||view):(document.querySelector('main')||document.body),
   out=(ext,text,type)=>{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([text],{type}));a.download=name()+'.'+ext;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);tell('💾 '+a.download)},
   state=()=>held?{scope:held.scope,'📜':Object.fromEntries(held.keys.map(k=>[k,keeper(k)[0]()]).filter(([,v])=>v!==null))}:null,
   page=async(includeState=true)=>{const st=includeState?state():null,spell=st?await saveText({'📜':st['📜'],scope:st.scope},64):null;
    return{schema:'pswb-page-save/1',title:document.title,url:location.href,lang:document.documentElement.lang||lang,saved:new Date().toISOString(),markdown:pageMarkdown(shown()),state:st,spell}},
   told=made=>'> '+made.url+' · '+made.saved+'\n\n'+made.markdown+(made.spell?'\n\n---\n\n📜 '+chromeWord(lang,'spell')+'\n\n```\n'+made.spell+'\n```':'');
  shownNow=async()=>{const made=await page(!artifactMode),markdown=told(made);return{title:made.title,saved:made.saved,markdown,blocks:markdownBlocks(markdown)}};
  saving.addEventListener('click',async e=>{const a=e.target.closest('[data-save]');if(!a)return;e.preventDefault();if(a.parentElement.hidden)return;tell('');
   try{const kind=a.dataset.save;
    if(kind==='html'){saving.open=false;   // as it reads now, with the address its links start from; written as text, so nothing is loaded again
     const base='<base href="'+location.href.replace(/&/g,'&amp;').replace(/"/g,'&quot;')+'">';
     out('html','<!doctype html>\n'+document.documentElement.outerHTML.replace(/<head(\s[^>]*)?>/i,m=>m+base),'text/html');return}
    const made=await page(!artifactMode);
    if(kind==='json'){try{out('toon',await toonAsk('dump',made),'text/plain;charset=utf-8')}catch{out('json',JSON.stringify(made,null,1),'application/json')}return}   // 📜 a TOON host writes the original; else JSON
    out('md','# '+made.title+'\n\n'+told(made)+'\n','text/markdown')
   }catch{tell('💾 ⚠️')}});
  const heard=t=>{const o=el.querySelector('[data-open-said]');if(o)o.textContent=t};   // 📂 says its own in its own menu
  el.querySelector('[data-save-load]')?.addEventListener('change',async e=>{const file=e.target.files[0];e.target.value='';if(!file||e.target.disabled)return;const epoch=spellEpoch;heard('');
   try{const text=await file.text(),got=/^[{[]/.test(text.trimStart())?JSON.parse(text):await toonAsk('parse',text),st=got&&got.schema==='pswb-page-save/1'?got.state:null,values=st&&st['📜'];
    if(artifactMode||epoch!==spellEpoch||!held||!st||st.scope!==held.scope||!values||typeof values!=='object'||Array.isArray(values))throw new Error('not a save of this site');
    const entries=Object.entries(values);
    if(entries.some(([key,value])=>!held.keys.includes(key)||typeof value!=='string'))throw new Error('unregistered saved data');
    const slots=entries.map(([key,value])=>[keeper(key),value]),old=slots.map(([[read]])=>read());let done=0;
    for(const [[,write],value] of slots){if(!write(value))break;done++}
    if(done===slots.length){location.reload();return}
    slots.slice(0,done).forEach(([[,write]],i)=>{write(null);if(old[i]!==null)write(old[i])});   // 📂 all of it or none of it
    heard('📂 ⚠️ '+chromeWord(lang,'spell-failed'))
   }catch{heard('📂 ⚠️ '+chromeWord(lang,'spell-wrong'))}})}
 const sharing=el.querySelector('[data-menu="more"]');   // ⋯ shares on every page: 📲 the device's sheet, the address, a quote, X
 if(sharing){sharing.hidden=false;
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
  row=(href,text,mark='')=>{const li=document.createElement('li'),a=document.createElement('a'),arrow=document.createElement('span'),b=document.createElement('button');a.href=href;arrow.className='ui-world-arrow';arrow.setAttribute('aria-hidden','true');arrow.textContent=mark;a.append(arrow,text);b.type='button';b.className='ui-world-star';b.dataset.t='star';li.append(a,b);return li},
  spots=el.querySelector('.ui-world-spots'),favs=el.querySelector('.ui-world-favs');
 // 🗒️ is what shows: the page, or the view a screen says is open (ui-chrome-view) — its #name under the tab's title, then its contents,
 // the h2 to h4 of its own root, each level set in (a framed view keeps its sections to itself). A heading with no id gets
 // <view>-part-N (the page's: <chrome>-part-N). 🖼️ A frame it shows and may read (a preview; not a framed view's own app) adds its
 // h2 to h4 that have an id, in its place: such a row scrolls to its heading and has no ☆ (what a preview shows comes and goes).
 // 🗒️ reads again each time it opens.
 let shown=[];
 const place=(name,root)=>{shown=[name,root];for(const li of spots.querySelectorAll('[data-here]'))li.remove();
  const scope=!name||!root||root===document?document:root.ownerDocument===document?root:null,whole=scope===document;
  here=page(location.pathname)+(name?'#'+name:'');title=(document.title.trim()||here).slice(0,40);
  const heads=scope?[...scope.querySelectorAll(whole?'main :is(h2,h3,h4)':'h2,h3,h4')].filter(h=>!el.contains(h)&&h.textContent.trim()&&(h.tagName==='H2'||h.id&&h.dataset.part===undefined)&&(whole||h.getClientRects().length)):[];   // a view's: those it shows; h3, h4 by the id the page gave them
  heads.forEach((h,i)=>{if(!h.id||h.dataset.part!==undefined){h.id=(name||el.id)+'-part-'+(i+1);h.dataset.part=''}});   // an id given here follows the view once it is named
  const framed=scope?[...scope.querySelectorAll(whole?'main iframe:not(.ui-view-frame)':'iframe:not(.ui-view-frame)')].flatMap(f=>{let d=null;try{d=f.contentDocument}catch{}
    return d&&f.getClientRects().length?[...d.querySelectorAll('h2[id],h3[id],h4[id]')].filter(h=>h.textContent.trim()&&h.getClientRects().length).map(h=>[f,h]):[]}):[],
   all=heads.map(h=>[h,h]).concat(framed);
  if(framed.length)all.sort(([a],[b])=>a===b?0:a.compareDocumentPosition(b)&4?-1:1);   // stable: a frame's headings stay in their order
  const rows=[row(name?'#'+name:'#',title,'📍'),...all.map(([at,h])=>{const li=row(at===h?'#'+h.id:name?'#'+name:'#',h.textContent.trim().slice(0,40)),a=li.querySelector('a');
    li.dataset.level=h.tagName[1];a.setAttribute('translate','no');   // a section reads as its heading does, not as a catalogue word it happens to spell
    if(at===h)a.dataset.head=h.id;
    else{a.dataset.frameHead=h.id;li.querySelector('.ui-world-star').remove();
     a.addEventListener('click',e=>{e.preventDefault();at.contentDocument?.getElementById(h.id)?.scrollIntoView({block:'start',behavior:'instant'})})}
    return li})];
  for(const li of rows)li.dataset.here='';spots.prepend(...rows);rows[0].querySelector('a').setAttribute('aria-current','page')},
 // 🔖 #<view>-part-N from elsewhere (⭐, a link): the screen knows #<view>, so that opens first; the section is there once its view shows.
  part=name=>{if(pend&&name&&pend.startsWith(name+'-part-')){const at=document.getElementById(pend);if(at){history.replaceState(null,'','#'+pend);at.scrollIntoView()}pend='';return}
   let want='';try{want=decodeURIComponent(location.hash.slice(1))}catch{}
   const m=/^(.+)-part-\d+$/.exec(want),at=m&&document.getElementById(want);
   if(at)at.scrollIntoView();else if(m&&m[1]!==name&&m[1]!==el.id&&document.getElementById(m[1])){pend=want;location.replace('#'+m[1])}};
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
 show();setLang(CHROME_LANGS.includes(kept.lang)?kept.lang:CHROME_LANGS.includes(lang)?lang:'ja');part();
 document.addEventListener('ui-chrome-view',e=>{place(e.detail?.name,e.detail?.root);show();part(e.detail?.name)});
 document.addEventListener('ui-view-loading',e=>{place(e.detail?.name,e.detail?.root);show()});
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
 document.addEventListener('pointerdown',e=>{if(!el.contains(e.target))shut(talk)});
 const board=el.querySelector('.ui-board');if(board)bindBoard(board);return el})}
""")


_JS["coordinates.js"] = asset_text("coordinates.js")

_JS["views.js"] = asset_text("views.js")


_JS["door.js"] = asset_text("door.js")

_JS["curl.js"] = r"""/* PSWB curl: the editor's curl subset, read in the page and never run or sent. Python (MAKIMONO's makimono.parse_curl, vendored as vendor/makimono_curl.py for the tests) is the reference; this must agree with it. */
const P="httpDraft.curl.",MAX_BYTES=65536,MAX_TOKENS=4096;
const fail=n=>{throw new Error(P+"error."+n)};
const OPTIONS=new Map(Object.entries({"-X":"method","--request":"method","--url":"url","-H":"header","--header":"header","-d":"data","--data":"data","--data-raw":"data","--data-binary":"data","--data-urlencode":"urlencode","-u":"user","--user":"user","-A":"agent","--user-agent":"agent","-e":"referer","--referer":"referer"}));
const IGNORED=new Set(["-s","-S","-i","-v","-k","--silent","--show-error","--include","--verbose","--insecure"]),METHODS=new Set(["GET","POST","PUT","PATCH","DELETE","HEAD","OPTIONS"]);
const SECRET_NAMES=new Set(["authorization","proxy-authorization","cookie","set-cookie","x-api-key","api-key","x-auth-token","key","sig","sas"]);
const SECRET_PARTS=["api-key","api_key","token","secret","password","signature","credential","access_key","access-key","sharedaccesssignature"];
const strip=pyStrip,lstrip=s=>s.replace(new RegExp("^["+SPACE+"]+"),"");
export function curlTokenize(raw){
 if(typeof raw!=="string")fail("inputType");
 if(!raw.isWellFormed())fail("encoding");
 if(new TextEncoder().encode(raw).length>MAX_BYTES)fail("inputTooLarge");
 if(raw.includes("\0"))fail("nul");
 let text=strip(ascii(raw));if(!text)fail("empty");
 text=text.replace(/\\\r?\n/g," ");
 const tokens=[];let buf="",quote="",started=false;
 const flush=()=>{if(started){tokens.push(buf);if(tokens.length>MAX_TOKENS)fail("tooManyTokens");buf="";started=false}};
 for(let i=0;i<text.length;i++){const c=text[i];
  if(quote){if(c===quote)quote="";else if(quote==='"'&&c==="\\"&&i+1<text.length){i++;const f=text[i];if(!'$`"\\\n'.includes(f))buf+="\\";buf+=f}else buf+=c}
  else if(c==="'"||c==='"'){quote=c;started=true}
  else if("`$|;<>".includes(c))fail("shellMeta");
  else if(" \t\r\n".includes(c))flush();
  else{started=true;buf+=c}}
 if(quote)fail("unbalancedQuotes");
 flush();return tokens}
const field=(name,value,sensitive=false)=>({name,value,sensitive});
const isSensitive=name=>{name=strip(ascii(name)).toLowerCase();return SECRET_NAMES.has(name)||name.endsWith("_key")||name.endsWith("-key")||SECRET_PARTS.some(p=>name.includes(p))};
const pairs=raw=>{if(/%(?![0-9a-fA-F]{2})/.test(raw))fail("queryEncoding");const out=[];
 for(const part of raw.split("&")){if(!part)continue;const i=part.indexOf("="),n=i<0?part:part.slice(0,i),v=i<0?"":part.slice(i+1);
  try{out.push(field(decodeURIComponent(n.replace(/\+/g," ")),decodeURIComponent(v.replace(/\+/g," "))))}catch(e){fail("queryEncoding")}}
 return out};
const base64=text=>{let b="";for(const x of new TextEncoder().encode(text))b+=String.fromCharCode(x);return btoa(b)};
export function parseCurl(raw){
 const errors=[],warnings=[];
 try{
  const tokens=curlTokenize(raw);if(!tokens.length||tokens[0].toLowerCase()!=="curl")fail("notCurl");
  let method="GET",explicit=false,url=null,useGet=false,index=1;const headers=[],chunks=[],encoded=[];
  while(index<tokens.length){const token=tokens[index++];
   let flag=token,sep=false,inline="";if(token.startsWith("--")){const i=token.indexOf("=");if(i>=0){flag=token.slice(0,i);sep=true;inline=token.slice(i+1)}}
   const kind=OPTIONS.get(flag);
   if(kind){let value;
    if(sep)value=inline;else if(index<tokens.length)value=tokens[index++];else{errors.push(P+"error.missingArg");break}
    if(kind==="method"){const m=strip(value).toUpperCase();if(!METHODS.has(m))errors.push(P+"error.badMethod");else{method=m;explicit=true}}
    else if(kind==="url")url=value;
    else if(kind==="header"){const v=strip(value),i=v.indexOf(":"),name=strip(i<0?v:v.slice(0,i)),content=strip(i<0?"":v.slice(i+1));
     if(i<0||!name||/[\r\n]/.test(name+content))errors.push(P+"error.badHeader");else headers.push(field(name,content,isSensitive(name)||content.includes("***")))}
    else if(kind==="data"||kind==="urlencode"){const at=value.indexOf("@"),eq=value.indexOf("=");
     if(value.startsWith("@")||(kind==="urlencode"&&at>=0&&(eq<0||at<eq)))errors.push(P+"error.fileBody");
     else if(kind==="data")chunks.push(value);
     else{const i=value.indexOf("=");encoded.push(field(i<0?value:value.slice(0,i),i<0?"":value.slice(i+1)))}}
    else if(kind==="user"){headers.push(field("Authorization","Basic "+base64(value),true));warnings.push(P+"warn.basicAuthMapped")}
    else headers.push(field(kind==="agent"?"User-Agent":"Referer",value))}
   else if(flag==="-G"||flag==="--get")useGet=true;
   else if(flag==="-I"||flag==="--head"){method="HEAD";explicit=true}
   else if(flag==="-L"||flag==="--location")warnings.push(P+"warn.ignoredRedirect");
   else if(IGNORED.has(flag))warnings.push(P+"warn.ignoredFlag");
   else if(token.startsWith("-")&&token.length>1)errors.push(P+"error.unsupportedFlag");
   else if(url!==null)errors.push(P+"error.extraPositional");
   else url=token}
  if(errors.length)return{ok:false,draft:null,errors,warnings};
  if(url===null||!strip(url))fail("urlRequired");
  let mode="none",rawBody="",query=[],form=[];
  if(encoded.length){if(useGet)query=encoded;else{mode="formUrlEncoded";form=encoded;if(!explicit)method="POST"}}
  else if(chunks.length){const joined=chunks.join("&");
   if(useGet)query=pairs(joined);
   else{if(!explicit)method="POST";const h=headers.find(h=>h.name.toLowerCase()==="content-type"),type=h?h.value.toLowerCase():"";
    if(type.includes("application/json")){mode="json";rawBody=joined}
    else if(type.includes("application/x-www-form-urlencoded")){mode="formUrlEncoded";form=pairs(joined)}
    else if(/^[{\[]/.test(lstrip(joined))){mode="json";rawBody=joined}
    else if(joined.includes("=")){mode="formUrlEncoded";form=pairs(joined)}
    else{mode="raw";rawBody=joined}}}
  const rows=items=>items.filter(i=>i.name||i.value);
  return{ok:true,draft:{method,url:strip(url),headers:rows(headers),query:rows(query),bodyMode:mode,rawBody,formFields:rows(form)},errors:[],warnings}
 }catch(e){if(e instanceof Error&&e.message.startsWith(P+"error."))return{ok:false,draft:null,errors:[e.message],warnings};throw e}}
export function maskCurl(result){const out=JSON.parse(JSON.stringify(result));for(const g of["headers","query","formFields"])for(const f of(out.draft||{})[g]||[])if(f.sensitive)f.value="***";return out}
export function bindCurl(root=document){return[...root.querySelectorAll("[data-ui-curl]")].map(box=>{
 const input=box.querySelector("[data-curl-input]"),output=box.querySelector("[data-curl-output]"),run=()=>{output.textContent=JSON.stringify(maskCurl(parseCurl(input.value)),null,2)};
 box.querySelector("[data-curl-run]").addEventListener("click",run);input.addEventListener("input",run);run();return box})}
globalThis.pswbCurl={curlTokenize,parseCurl,maskCurl,bindCurl};
if(typeof document!=="undefined")bindCurl();
"""
CURL_SAMPLE = ('curl -X POST https://api.example.com/items -H "Authorization: Bearer abc" -H "Content-Type: application/json" '
               '-d \'{"name":"demo"}\'')


def curl_panel_html(sample: str = CURL_SAMPLE, *, heading_level: int = 2) -> str:
    """The request-draft panel ``curl.js`` binds: a curl command is read in the page (never run or sent) and shown as JSON, credentials as ``***``."""
    if not isinstance(sample, str) or len(sample) > 2000:
        raise ValueError("the sample is a curl command of at most 2000 characters")
    level = heading_level if type(heading_level) is int and 1 <= heading_level <= 6 else 2
    return (f'<section class="ui-panel" id="curl" data-ui-curl><h{level}>{escape(COMPONENTS["curl"]["title"])}</h{level}><p class="ui-muted">Paste a curl command: it is read in this '
            'page and never run or sent. Credentials show as <code>***</code>; the body is shown as written, so do not paste real secrets. '
            'Python reads it the same way (MAKIMONO <code>makimono.parse_curl</code>).</p>'
            f'<textarea class="ui-input" data-curl-input rows="4" aria-label="curl command">{escape(sample)}</textarea> '
            '<button class="ui-button" type="button" data-curl-run>Parse</button><pre class="ui-output" data-curl-output aria-live="polite"></pre></section>')



_CSS["source.css"] = asset_text("source.css")

_JS["source.js"] = asset_text("source.js")




















# A small standalone browser module for heatmap consumers that do not need the editor.
_JS["heatmap-color.js"] = "const heatmapDefaultPalette=__STUDIO_PALETTE__;\n" + r"""export function heatmapColor(v,lo,hi,levels=0,palette=heatmapDefaultPalette){
 if(!Array.isArray(palette)||palette.length<2||palette.length>256||
    [...palette].some(stop=>typeof stop!=="string"||stop.length!==7||!/^#[0-9a-f]{6}$/i.test(stop)))throw new TypeError("配色には2〜256個の #RRGGBB が必要です");
 if(v===null)return"none";
 if(![v,lo,hi].every(Number.isFinite)||lo>hi||!Number.isInteger(levels)||(levels!==0&&(levels<2||levels>256)))throw new TypeError("色の範囲または段階数が不正です");
 let t=hi===lo?0.5:Math.max(0,Math.min(1,(v-lo)/(hi-lo)));if(levels)t=Math.round(t*(levels-1))/(levels-1);
 const p=t*(palette.length-1),i=Math.min(palette.length-2,Math.floor(p)),a=palette[i].match(/\w\w/g).map(x=>parseInt(x,16)),b=palette[i+1].match(/\w\w/g).map(x=>parseInt(x,16));
 return"#"+a.map((x,j)=>Math.round(x+(b[j]-x)*(p-i)).toString(16).padStart(2,"0")).join("").toUpperCase()}
"""


# 🟦 The pixel grid for a page (Ironmate's browser tools): the functions of pixel_grid_* and base64_length, the same values.
_JS["pixel-grid.js"] = "/* PSWB pixel-grid: a dot-art grid checked, resized, drawn as SVG and described for a PNG; Base64 length; PNG chunks. pysaiyanweboo.py (pixel_grid_*, base64_length) is the reference; this must agree. */\n" + "export const PIXEL_GRID_SCHEMA=__PIXEL_GRID_SCHEMA__;\n" + r"""export function pixelGridValidate(value){
 const g=JSON.parse(JSON.stringify(value));
 if(!g||typeof g!=="object"||Array.isArray(g)||g.schema!==PIXEL_GRID_SCHEMA||![g.width,g.height].every(n=>Number.isInteger(n)&&n>=1&&n<=256))throw new Error("グリッドは1〜256セル／辺です。");
 if(!Array.isArray(g.colors)||!g.colors.length||g.colors.length>65536||g.colors.some(c=>typeof c!=="string"||!/^#[0-9a-f]{8}$/i.test(c)))throw new Error("色表は#RRGGBBAAで指定してください。");
 if(!Array.isArray(g.pixels)||g.pixels.length!==g.height||g.pixels.some(r=>!Array.isArray(r)||r.length!==g.width||r.some(i=>!Number.isInteger(i)||i<0||i>=g.colors.length)))throw new Error("色番号または行列の寸法が不正です。");
 return g}
export function pixelGridResize(value,width,height){
 const g=pixelGridValidate(value);
 if(![width,height].every(n=>Number.isInteger(n)&&n>=1&&n<=256))throw new Error("幅・高さは1〜256の整数です。");
 const pixels=Array.from({length:height},(_,y)=>Array.from({length:width},(_,x)=>g.pixels[Math.min(g.height-1,Math.floor(((y+0.5)*g.height)/height))][Math.min(g.width-1,Math.floor(((x+0.5)*g.width)/width))]));
 return{...g,width,height,pixels,resampling:"nearest"}}
export function pixelGridSvg(value,scale=1){
 const g=pixelGridValidate(value);
 if(!Number.isInteger(scale)||scale<1||scale>16)throw new Error("倍率は1〜16です。");
 const cells=[];
 g.pixels.forEach((row,y)=>row.forEach((i,x)=>{const c=g.colors[i],a=parseInt(c.slice(7),16)/255;if(a)cells.push(`<rect x="${x}" y="${y}" width="1" height="1" fill="${c.slice(0,7)}" fill-opacity="${a}"/>`)}));
 return`<svg xmlns="http://www.w3.org/2000/svg" width="${g.width*scale}" height="${g.height*scale}" viewBox="0 0 ${g.width} ${g.height}" shape-rendering="crispEdges">${cells.join("")}</svg>`}
export function pixelGridRGBA(value,scale=1,scanlines=false){
 const g=pixelGridValidate(value);
 if(!Number.isInteger(scale)||scale<1||scale>16)throw new Error("倍率は1〜16です。");
 if(typeof scanlines!=="boolean")throw new Error("scanlines must be boolean");
 const table=g.colors.map(c=>Uint8Array.from([1,3,5,7],i=>parseInt(c.slice(i,i+2),16)));
 const width=g.width*scale,height=g.height*scale,stride=width*4+Number(scanlines);
 const out=new Uint8Array(height*stride);
 let y=0;
 for(const indices of g.pixels){
  const row=new Uint8Array(stride);let at=Number(scanlines);
  for(const i of indices)for(let k=0;k<scale;k++,at+=4)row.set(table[i],at);
  for(let k=0;k<scale;k++,y++)out.set(row,y*stride)
 }
 return out}
export function pixelGridHeader(value){
 const g=pixelGridValidate(value),always=["schema","width","height","colors"];
 return Object.fromEntries([...always,"mask","palette","effect","resampling"].filter(k=>Object.hasOwn(g,k)&&(always.includes(k)||g[k]===null||(typeof g[k]==="string"&&/^[A-Za-z0-9_./-]{1,64}$/.test(g[k])))).map(k=>[k,g[k]]))}
export function base64Length(bytes,dataUri=false){
 if(!Number.isSafeInteger(bytes)||bytes<0||bytes>Number.MAX_SAFE_INTEGER/2)throw new Error("ファイルサイズが大きすぎます。");
 return 4*Math.ceil(bytes/3)+(dataUri?22:0)}
export function crc32(bytes){let c=0xffffffff;for(const b of bytes){c^=b;for(let k=0;k<8;k++)c=(c>>>1)^(c&1?0xedb88320:0)}return(c^0xffffffff)>>>0}
export function pngChunk(type,body){
 const out=new Uint8Array(body.length+12),view=new DataView(out.buffer);
 view.setUint32(0,body.length);out.set(new TextEncoder().encode(type),4);out.set(body,8);view.setUint32(out.length-4,crc32(out.subarray(4,out.length-4)));
 return out}
"""


_JS["pixel-editor.js"] = asset_text("pixel-editor.js")


# 📽️ The slide deck for a page (Ironmate's one slide editor): the functions of slide_deck_*, the same values.
# ✂️ 🌫️ An image layer's crop and blur (pswlib.studio: studio_image_effects, studio_image_svg, studio_crop_rect, studio_crop_layer), once for
# imagestudio.js (joined in below, like heatmap-color.js) and for the workbench's inspector (imageCropped; the slides' core, Ironmate's StudioCore, checks and draws crop and blur itself).
_JS["image-effects.js"] = r"""export function imageEffects(l){
 const c=l.crop,b=l.blur,n=(v,lo,hi)=>typeof v==="number"&&Number.isFinite(v)&&v>=lo&&v<=hi;
 if(c!==undefined&&(c===null||typeof c!=="object"||Array.isArray(c)||!["x","y","w","h"].every(k=>n(c[k],0,1))||!(c.w>0)||!(c.h>0)||c.x+c.w>1+1e-9||c.y+c.h>1+1e-9))throw new TypeError("切り抜きの指定が不正です");
 if(b!==undefined&&!n(b,0,64))throw new TypeError("ぼかしの指定が不正です");
 return{crop:c===undefined||(c.x===0&&c.y===0&&c.w===1&&c.h===1)?null:c,blur:b===undefined?0:b}}
export function imageSVG(l,href,id){
 const{crop,blur}=imageEffects(l),rendering=l.sampling==="smooth"?"auto":"pixelated";
 let body=crop?`<svg width="${l.w}" height="${l.h}" viewBox="${crop.x} ${crop.y} ${crop.w} ${crop.h}" preserveAspectRatio="none"><image href="${href}" width="1" height="1" preserveAspectRatio="none" image-rendering="${rendering}"/></svg>`
  :`<image href="${href}" width="${l.w}" height="${l.h}" preserveAspectRatio="none" image-rendering="${rendering}"/>`;
 if(blur)body=`<defs><clipPath id="box-${id}"><rect width="${l.w}" height="${l.h}"/></clipPath><filter id="blur-${id}" filterUnits="userSpaceOnUse" x="${-3*blur}" y="${-3*blur}" width="${l.w+6*blur}" height="${l.h+6*blur}" color-interpolation-filters="sRGB"><feGaussianBlur stdDeviation="${blur}"/></filter></defs><g clip-path="url(#box-${id})"><g filter="url(#blur-${id})">${body}</g></g>`;
 return body}
export function imageCropRect(l,width,height){
 const{crop}=imageEffects(l);if(!crop)return[0,0,width,height];
 const x=Math.min(width-1,Math.floor(crop.x*width)),y=Math.min(height-1,Math.floor(crop.y*height));
 return[x,y,Math.max(1,Math.min(width,Math.ceil((crop.x+crop.w)*width))-x),Math.max(1,Math.min(height,Math.ceil((crop.y+crop.h)*height))-y)]}
export function imageCropped(l,crop,cos=Math.cos,sin=Math.sin){
 const whole={x:0,y:0,w:1,h:1},old=imageEffects(l).crop||whole,next={...l,crop:crop===null?whole:crop},clamp=(v,lo,hi)=>Math.max(lo,Math.min(hi,v));
 let now=imageEffects(next).crop;if(!now){delete next.crop;now=whole}
 const fw=l.w/old.w,fh=l.h/old.h,w=clamp(fw*now.w,1,8192),h=clamp(fh*now.h,1,8192),a=l.rotation*Math.PI/180,c=cos(a),s=sin(a);
 const dx=(now.x-old.x)*fw+(w-l.w)/2,dy=(now.y-old.y)*fh+(h-l.h)/2;
 return{...next,x:clamp(l.x+l.w/2+c*dx-s*dy-w/2,-8192,8192),y:clamp(l.y+l.h/2+s*dx+c*dy-h/2,-8192,8192),w,h}}
"""
_JS["imagestudio.js"] = ""  # filled independently on demand

# 🔗 Lines several modules share, written once. Each module runs alone on its page, so it carries its own copy right after its first
# comment, in the order its row names them (a part that needs another comes after it): the Python str.strip whitespace and pyStrip,
# and full-width ASCII folding.
_JS_LINES = {"space": r"""const SPACE="\\t\\n\\v\\f\\r\\x1c-\\x1f \\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000";
""",
             "pyStrip": r"""export const pyStrip=s=>s.replace(new RegExp("^["+SPACE+"]+|["+SPACE+"]+$","g"),"");
""",
             "ascii": r"""const ascii=s=>{let o="";for(const c of s){const n=c.codePointAt(0);o+=n>=0xFF01&&n<=0xFF5E?String.fromCodePoint(n-0xFEE0):n===0x3000?" ":n===0x2212?"-":c}return o};
"""}
_IMAGE_STUDIO_PREAMBLE = []  # keep helper assembly order, without building the studio program for ordinary UI
for _module, _parts in {"coordinates.js": ("space", "pyStrip", "ascii"), "curl.js": ("space", "pyStrip", "ascii"),
                        "imagestudio.js": ("space", "pyStrip")}.items():
    _code = "".join(_JS_LINES[_part] for _part in _parts)
    if _module == "imagestudio.js":
        _IMAGE_STUDIO_PREAMBLE.append(_code)
    else:
        _JS[_module] = _js_after_header(_JS[_module], _code)

# 🔗 One way to copy and one way to ask: ui.js's copyText (with its fallback for plain http and old WebViews) in every module that copies,
# and confirm.js's askConfirm (the shared sheet) where a task asks before it replaces your work. Each module still runs alone on its page.
for (_from, _name), _into in {("ui.js", "copyText"): ("chat.js", "coordinates.js", "imagestudio.js"),
                              ("ui.js", "keeper"): ("theme.js", "records.js", "journal.js", "coordinates.js", "chat.js"),
                              ("records.js", "downloadText"): ("chat.js",),
                              ("ui.js", "once"): ("records.js", "journal.js", "carousel.js", "rows.js", "sheet.js", "confirm.js", "coachmark.js", "compare.js", "controls.js", "file-capacity.js",
                                                  "scroll.js", "switch.js"),
                              ("confirm.js", "askConfirm"): ("imagestudio.js",)}.items():
    for _module in _into:
        _code = _js_take(_from, _name)
        if _module == "imagestudio.js":
            _IMAGE_STUDIO_PREAMBLE.append(_code)
        else:
            _JS[_module] = _js_after_header(_JS[_module], _code)
# 📋 the chrome keeps its copies by the temporary clipboard's rules (session_clip_save): the same function, its limits from Python
_JS["chrome.js"] = (shell_js() + f"const SESSION_CLIP_MAX_ENTRIES={SESSION_CLIP_MAX_ENTRIES},SESSION_CLIP_MAX_CHARS={SESSION_CLIP_MAX_CHARS};\n"
                    + r"""function sessionClipSave(entries,text){if(!text)return[[...entries],"noText"];if(text.length>SESSION_CLIP_MAX_CHARS)return[[...entries],"tooLarge"];return[[text,...entries.filter(e=>e!==text)].slice(0,SESSION_CLIP_MAX_ENTRIES),"saved"]}
""" + _JS["chrome.js"].removeprefix(shell_js()))   # after the shell it shares with a world




_JS["play.js"] = "const CARDS=" + json.dumps(IRONY_CARDS, ensure_ascii=False) + ";\n" + asset_text("play.js")

_JS["timeline.js"] = asset_text("timeline.js")

_JS["studio-audio.js"] = asset_text("studio-audio.js")

_JS["sfx.js"] = asset_text("sfx.js")



def _example_cards(base: str = "./") -> str:
    """The example pages as cards, then the component state samples (empty, error, a very long title, 320px); ``base`` is the way to examples/ (``./examples/`` from the front page)."""
    return ('<section class="ui-grid"><article class="ui-card"><h2>Components</h2><p>Tokens, panels, cards, tags, controls and output surfaces.</p>'
            '<span class="ui-tag">modern</span> <span class="ui-tag">static</span></article>'
            '<article class="ui-card"><h2>🌍 World</h2><p>Built in the portfolio on these parts: <a href="https://myon-bioinformatics.github.io/tools/demos/world.html">'
            '🌍 the world</a>, the school, the parallel cities and the camera (the 🤖🔁 stubs are in its <a href="https://myon-bioinformatics.github.io/#tools">🧰 Tools</a>).</p></article>'
            '<article class="ui-card"><h2>Themes</h2><p><a href=\"' + base + 'github-like.html\">GitHub-like theme</a> · <a href=\"' + base + 'parts.html\">Parts × themes × layouts</a>: every block under every theme, the regression baseline.</p></article>'
            '<article class="ui-card"><h2>App shell</h2><p><a href=\"' + base + 'showcase.html\">Showcase</a>: header, rail or bottom bar, sections.</p></article>'
            '<article class="ui-card"><h2>Door-to-Door</h2><p><a href=\"' + base + 'door.html\">Pull-down and emoji transitions</a>: A → B, A ↔ B.</p></article>'
            '<article class="ui-card"><h2>Current item</h2><p><a href=\"' + base + 'current-item.html\">Highlight the current step in a list</a>.</p></article>'
            '<article class="ui-card"><h2>Play studio</h2><p><a href=\"' + base + 'play-studio.html\">Counter garden and Irony quest</a>.</p></article>'
            '<article class="ui-card"><h2>Timeline</h2><p><a href=\"' + base + 'timeline.html\">Dated events in UTC order</a>.</p></article>'
            '<article class="ui-card"><h2>Coordinates</h2><p><a href=\"' + base + 'coordinates.html\">Check a point, read a Maps URL, frame an area</a>.</p></article>'
            '<article class="ui-card"><h2>Image studio</h2><p><a href=\"' + base + 'image-studio.html\">Layer shapes, text, photos and heatmaps; export SVG, PNG or Base64; keep the history</a>.</p></article></section>' + state_samples_html())


def current_item_document() -> str:
    """Show the current item in a review workflow and a preview queue."""
    steps = current_items_html(("Prepare", "Verify", "Publish"), index=0, id="process-steps")
    preview = current_items_html(("Introduction", "Overview", "Introduction"), label="Preview", id="preview-items")
    body = ('<main class="ui-page ui-elements"><h1>Current item</h1>'
            '<section class="ui-panel"><h2>Review workflow</h2>' + steps
            + '<button id="next-step" type="button">Next step</button> '
            '<button id="clear-step" type="button">Clear current step</button></section>'
            '<section class="ui-panel"><h2>Preview queue</h2>' + preview
            + '<button id="next-preview" type="button">Next preview</button></section></main>')
    script = _JS["current-item.js"] + """
for (const [listId, buttonId, initial] of [["process-steps", "next-step", 0], ["preview-items", "next-preview", -1]]) {
  const list = document.getElementById(listId);
  let index = initial;
  document.getElementById(buttonId).onclick = () => {
    index = (index + 1) % list.children.length;
    setCurrentItem(list, index);
  };
  if (listId === "process-steps") document.getElementById("clear-step").onclick = () => {
    index = -1;
    setCurrentItem(list, null);
  };
}
"""
    return render_document(trusted_html=body + module_script(script), title="Current item", css=bundled_css())


def example_pages() -> dict[str, str]:
    """The pages that used to be examples/*.html and contract/v1/example.html, plus the front page, built in memory (path -> HTML)."""
    css = bundled_css()
    page = lambda body, title, theme="modern": render_document(trusted_html=body, title=title, theme=theme, css=css)
    github_like = (
        '<main class="ui-page"><h1 class="ui-title">PSWB · GitHub-like</h1>'
        '<p class="ui-muted">The same semantic component contract with a different theme.</p><section class="ui-grid">'
        '<article class="ui-card"><h2>Repository card</h2><p>Theme files change presentation without changing semantic classes.</p>'
        '<span class="ui-tag">theme</span> <span class="ui-tag">contract-v1</span></article>'
        '<article class="ui-card"><h2>Controls</h2><label for="example-input">Example input</label>'
        '<input class="ui-input" id="example-input" value="shared semantic HTML"> <button class="ui-button" type="button">Example button</button></article>'
        '</section><section class="ui-panel"><h2>Output</h2><pre class="ui-output">ui-page / ui-panel / ui-card / ui-button / ui-input</pre></section></main>')
    contract = (
        '<main class="ui-page"><h1 class="ui-title">HTML contract v1</h1><p class="ui-muted">Canonical semantic fixture.</p>'
        '<section class="ui-panel"><div class="stub-toolbar"><label for="contract-query">Query</label>'
        '<input class="ui-input" id="contract-query" value="example"> <button class="ui-button" type="button">Run</button></div>'
        '<p class="stub-status ui-muted">Ready.</p><div class="stub-meta"><span class="ui-tag">contract-v1</span></div></section>'
        '<section class="ui-grid"><article class="ui-card"><h2>Card</h2><p>Consumer-owned content.</p></article></section>'
        '<pre class="ui-output">text-safe output</pre></main>')
    from pswlib.showcase import showcase_document   # 🎨 #711 Phase 4: the showcase lives in pswlib/showcase.py
    from pswlib.play import play_document, timeline_document   # 🎮 #710: the Play studio and the zoned timeline live in pswlib/play.py
    return {
        "examples/index.html": page('<main class="ui-page"><h1 class="ui-title">PySaiyanWeBoo</h1><p class="ui-muted">Shared static UI contract for '
                                    'myon-bioinformatics projects.</p>' + _example_cards() + "</main>", "PSWB examples"),
        "examples/github-like.html": page(github_like, "PSWB GitHub-like theme", "github-like"),
        "examples/showcase.html": showcase_document(EXAMPLES["showcase"]),
        "examples/coordinates.html": component_document("coordinates"),
        "examples/current-item.html": current_item_document(),
        "examples/play-studio.html": play_document(),
        "examples/timeline.html": timeline_document(),
        "examples/door.html": component_document("door", EXAMPLES["door"]),
        "examples/image-studio.html": component_document("imagestudio"),
        "examples/parts.html": parts_document(),
        "contract/v1/example.html": page(contract, "PSWB HTML contract v1 fixture"),
        "ui.html": _index_page(),         # 🎛️ the front (Try it, the theme wall, rooms); the usage guide is index.html
    }


# --- Example data as Python (no examples/ files): specs the tools and pages use; `--example NAME` prints one as JSON ----------

EXAMPLES: dict[str, Any] = {'flutter-pages': {'schema': 'pswb-flutter-pages/1',
                   'base_url': 'https://myon-bioinformatics.github.io/flutter_navigation_basic/',
                   'source': 'flutter_navigation_basic lib/shared/navigation/page_identities.g.dart',
                   'pages': [{'route': '/',
                              'key': '🏠',
                              'label': 'Home',
                              'adapter': 'flutter-home',
                              'url': 'https://myon-bioinformatics.github.io/flutter_navigation_basic/#/'},
                             {'route': '/hub',
                              'key': '🗺️',
                              'label': 'Navigation Hub',
                              'adapter': 'flutter-hub',
                              'url': 'https://myon-bioinformatics.github.io/flutter_navigation_basic/#/hub'},
                             {'route': '/core/clipboard-shelf',
                              'key': '📋',
                              'label': 'Clipboard Shelf',
                              'adapter': 'flutter-clipboard-shelf',
                              'url': 'https://myon-bioinformatics.github.io/flutter_navigation_basic/#/core/clipboard-shelf'},
                             {'route': '/tools/time/now-timeline',
                              'key': '🕒',
                              'label': 'Now Timeline',
                              'adapter': 'flutter-now-timeline',
                              'url': 'https://myon-bioinformatics.github.io/flutter_navigation_basic/#/tools/time/now-timeline'},
                             {'route': '/tools/media/photo-studio',
                              'key': '🖼️',
                              'label': 'Photo Studio',
                              'adapter': 'flutter-photo-studio',
                              'url': 'https://myon-bioinformatics.github.io/flutter_navigation_basic/#/tools/media/photo-studio'},
                             {'route': '/tools/http/request-draft',
                              'key': '🌐',
                              'label': 'HTTP Request Draft',
                              'adapter': 'flutter-http-request-draft',
                              'url': 'https://myon-bioinformatics.github.io/flutter_navigation_basic/#/tools/http/request-draft'},
                             {'route': '/examples/ui-showcase',
                              'key': '🎨',
                              'label': 'UI Showcase',
                              'adapter': 'flutter-ui-showcase',
                              'url': 'https://myon-bioinformatics.github.io/flutter_navigation_basic/#/examples/ui-showcase'},
                             {'route': '/examples/counter-playground',
                              'key': '👾',
                              'label': 'Counter Playground',
                              'adapter': 'flutter-counter',
                              'url': 'https://myon-bioinformatics.github.io/flutter_navigation_basic/#/examples/counter-playground'},
                             {'route': '/screen1',
                              'key': '🌍',
                              'label': 'Screen 1',
                              'adapter': 'flutter-screen1',
                              'url': 'https://myon-bioinformatics.github.io/flutter_navigation_basic/#/screen1'}]},
 'page': {'schema': 'pswb-page/1',
          'title': 'Run report',
          'description': 'A page built from data: the consumer owns the JSON, pysaiyanweboo the HTML and CSS.',
          'blocks': [{'type': 'badges', 'items': ['chromium', {'text': '12 pass', 'status': 'pass'}, {'text': '1 fail', 'status': 'fail'}]},
                     {'type': 'kv', 'rows': [['commit', 'abc1234'], ['recorded', '2026-11-08']]},
                     {'type': 'table', 'headers': ['environment', 'verdict'], 'caption': 'per environment',
                      'rows': [['Linux-chromium-desktop', 'pass'], ['Linux-chromium-pixel', 'fail']]},
                     {'type': 'section', 'title': 'Detail',
                      'blocks': [{'type': 'text', 'text': 'Two paragraphs,\n\nseparated by a blank line.', 'muted': True},
                                 {'type': 'output', 'text': '$ run\nok'},
                                 {'type': 'links', 'items': [{'label': 'receipt', 'href': './receipt.json'}]}]},
                     {'type': 'tabs', 'tabs': [{'label': '🎞 Demo', 'blocks': [{'type': 'text', 'text': 'A GIF or image goes here.'}]},
                                               {'label': '🧩 Features', 'blocks': [{'type': 'table', 'headers': ['feature', 'how'],
                                                                                    'rows': [['report', 'one page from JSON']]}]}]}]},
 'page-layouts': {'schema': 'pswb-layout-presets/1',
                  'default': 'comfortable',
                  'presets': [{'id': 'comfortable', 'label': 'Comfortable', 'note': 'default: 16px text, 16px spacing, 960px page',
                               'vars': {'--ui-text': '16px', '--ui-space': '16px', '--ui-max': '960px'}},
                              {'id': 'compact', 'label': 'Compact', 'note': '14px text, 8px spacing: dense tables and tools',
                               'vars': {'--ui-text': '14px', '--ui-space': '8px', '--ui-max': '960px'}},
                              {'id': 'wide', 'label': 'Wide', 'note': '1280px page for side-by-side panels',
                               'vars': {'--ui-text': '16px', '--ui-space': '16px', '--ui-max': '1280px'}},
                              {'id': 'device', 'label': 'Device width', 'note': 'full width, 8px spacing: phones and embedded frames',
                               'vars': {'--ui-text': '15px', '--ui-space': '8px', '--ui-max': '100%'}}]},
 'layout-presets': {'schema': 'pswb-layout-presets/1',
                    'default': 'grid8',
                    'presets': [{'id': 'grid8',
                                 'label': '8px grid',
                                 'note': 'default: 160px tiles, 8px spacing',
                                 'vars': {'--ui-matrix-col': '160px',
                                          '--ui-matrix-gap': '8px',
                                          '--ui-matrix-pad': '8px'}},
                                {'id': 'compact',
                                 'label': 'Compact',
                                 'note': 'more tiles per row on small screens',
                                 'vars': {'--ui-matrix-col': '120px',
                                          '--ui-matrix-gap': '4px',
                                          '--ui-matrix-pad': '4px'}},
                                {'id': 'device',
                                 'label': 'Device width',
                                 'note': '195px = half an iPhone (390px)',
                                 'vars': {'--ui-matrix-col': '195px',
                                          '--ui-matrix-gap': '6px',
                                          '--ui-matrix-pad': '6px'}},
                                {'id': 'wide',
                                 'label': 'Wide',
                                 'note': 'larger tiles for detail',
                                 'vars': {'--ui-matrix-col': '240px',
                                          '--ui-matrix-gap': '16px',
                                          '--ui-matrix-pad': '8px'}}]},

 'door': {'schema': 'pswb-door/1',
          'current': './door.html',
          'k': 3,
          'seed': 20261103,
          'pages': [{'emoji': '🏠', 'label': 'Home', 'href': '../index.html'},
                    {'emoji': '🧭', 'label': 'Examples', 'href': './index.html'},
                    {'emoji': '🎨', 'label': 'App shell showcase', 'href': './showcase.html'},
                    {'emoji': '🕸️', 'label': 'MCP stub', 'href': './mcp-stub.html'},
                    {'emoji': '🌐', 'label': 'API stub', 'href': './api-stub.html'},
                    {'emoji': '🐙', 'label': 'GitHub-like theme', 'href': './github-like.html'},
                    {'emoji': '🚪', 'label': 'Door-to-Door', 'href': './door.html'},
                    {'emoji': '🗺️', 'label': 'World', 'href': '../index.html#world', 'group': 'discover'},
                    {'emoji': '🔗', 'label': 'Request draft', 'href': '../index.html#curl', 'group': 'discover'},
                    {'emoji': '🌈', 'label': 'Random themes', 'href': '../index.html#wall', 'group': 'discover'},
                    {'emoji': '🎛️', 'label': 'Try it', 'href': '../index.html#try', 'group': 'discover'},
                    {'emoji': '🧪', 'label': 'MCP on the front page', 'href': '../index.html#mcp', 'group': 'discover'},
                    {'emoji': '📡', 'label': 'API on the front page', 'href': '../index.html#api', 'group': 'discover'}]}, 'showcase': {'schema': 'pswb-showcase/1',
              'id': 'showcase',
              'title': 'UI Showcase',
              'emoji': '🎨',
              'favorite': True,
              'themes': True,
              'sections': [{'id': 'overview',
                            'label': 'Overview',
                            'icon': 'overview',
                            'heading': 'One shell, any content',
                            'lead': 'Python builds this page from one spec. Pick a section on the rail (wide screens) or the bottom bar (narrow ones).',
                            'tags': ['Python builds it', 'No reload', 'No script to switch', 'Any theme'],
                            'cards': [{'icon': 'responsive',
                                       'title': 'Responsive navigation',
                                       'body': 'A rail on wide screens and a bottom bar on narrow ones; both choose the same section.'},
                                      {'icon': 'tune',
                                       'title': 'Data in, page out',
                                       'body': 'Labels, icons and sections come from data, so another repository only supplies its own spec.'},
                                      {'icon': 'layers',
                                       'title': 'Low coupling',
                                       'body': 'Plain ui-* classes and tokens only: every theme, including random ones, applies.'}]},
                           {'id': 'components',
                            'label': 'Components',
                            'icon': 'components',
                            'heading': 'Components',
                            'lead': 'The shared controls, as the current theme draws them.',
                            'controls': True},
                           {'id': 'data',
                            'label': 'Data',
                            'icon': 'data',
                            'heading': 'Data',
                            'table': {'columns': ['Piece', 'Written in', 'Checked by'],
                                      'rows': [['Rules', 'Python', 'unit tests'],
                                               ['Page script', 'JavaScript', 'Chromium, against Python'],
                                               ['Styles', 'CSS, from Python', 'contrast and layout sweeps']]}},
                           {'id': 'media',
                            'label': 'Media',
                            'icon': 'media',
                            'heading': 'Media',
                            'lead': 'Images are plain img elements with alt text; data-ui-lightbox opens them larger.',
                            'tags': ['img', 'alt text', 'lightbox']}]}}


# Synthetic consumer data, not fetched research results or a second source of
# repository metadata. Consumers adapt their existing source of truth to this.
EXAMPLES.update({
    "catalog-report": {
        "schema": "pswb-catalog/1", "title": "Analysis report",
        "description": "Synthetic example: compare observations and inspect their evidence.",
        "items": [
            {"id": "comparison", "title": "Output comparison", "category": "Verification",
             "summary": "The sample outputs match.", "details": "Fixture only; no performance claim.",
             "links": [{"label": "Comparison data", "href": "./evidence/comparison.json"}]},
            {"id": "timing", "title": "Installation time", "category": "Measurement",
             "summary": "Not measured.", "details": "Do not replace unknown values with zero.",
             "links": [{"label": "Method", "href": "./evidence/method.txt"}]},
        ],
    },
    "catalog-states": state_catalog(),      # the component state samples, one item per component and state
    "catalog-projects": {
        "schema": "pswb-catalog/1", "title": "Project directory",
        "description": "Synthetic example: repository-owned metadata, shared presentation.",
        "items": [
            {"id": "viewer", "title": "資料ビューア 📚", "category": "Tools",
             "summary": "Browse local documents.", "details": "Python generates the page; no runtime server is required.",
             "links": [{"label": "Documentation", "href": "./guide.html"}]},
            {"id": "reports", "title": "Research reports", "category": "Research",
             "summary": "Inspect results and limitations.",
             "links": [{"label": "Reports", "href": "./reports/index.html"}]},
        ],
    },
    # Named internal-tool screen patterns (社内ツールの画面の型): same project list, twelve layouts.
    "tool-screens": {
        "schema": "pswb-tool-screens/1",
        "patterns": list(TOOL_SCREEN_PATTERNS),
        "kanban": {"columns": [
            {"id": "todo", "title": "未着手", "items": [{"id": "p1", "title": "B社動画", "meta": "佐藤"}]},
            {"id": "doing", "title": "進行中", "items": [{"id": "p2", "title": "A社LP", "meta": "田中"}, {"id": "p3", "title": "C社バナー", "meta": "鈴木"}]},
            {"id": "pass", "title": "完了", "items": [{"id": "p4", "title": "D社チラシ", "meta": "高橋"}]},
        ]},
        "gantt": {"start": "2026-12-01", "end": "2026-12-31", "ticks": ["12/1", "12/15", "12/31"], "rows": [
            {"id": "g1", "title": "A社LP", "start": "2026-12-01", "end": "2026-12-12", "status": "doing"},
            {"id": "g2", "title": "B社動画", "start": "2026-12-08", "end": "2026-12-20", "status": "todo"},
            {"id": "g3", "title": "C社バナー", "start": "2026-12-14", "end": "2026-12-24", "status": "doing"},
        ]},
        "calendar": {"year": 2026, "month": 12, "events": [
            {"day": 12, "title": "A社LP", "id": "c1"}, {"day": 16, "title": "C社バナー", "id": "c2"},
            {"day": 20, "title": "B社動画", "id": "c3"},
        ]},
        "timeline": {"entries": [
            {"id": "t1", "when": "12/14", "title": "修正依頼を受けた"},
            {"id": "t2", "when": "12/11", "title": "初稿を提出した"},
            {"id": "t3", "when": "12/09", "title": "要件を確定した"},
        ]},
        "master-detail": {"id": "mdDemo", "items": [
            {"id": "m1", "title": "A社LP", "summary": "進行中", "facts": [["担当", "田中"], ["締切", "12/12"], ["予算", "480,000円"]]},
            {"id": "m2", "title": "C社バナー", "summary": "進行中", "facts": [["担当", "鈴木"], ["締切", "12/16"], ["予算", "300,000円"]]},
            {"id": "m3", "title": "B社動画", "summary": "未着手", "facts": [["担当", "佐藤"], ["締切", "12/20"], ["予算", "750,000円"]]},
        ]},
        "inbox": {"items": [
            {"id": "i1", "title": "外注費 80,000円", "meta": "C社バナー", "by": "鈴木"},
            {"id": "i2", "title": "追加撮影 45,000円", "meta": "B社動画", "by": "佐藤"},
        ]},
        "wizard": {"id": "wizDemo", "steps": [
            {"title": "案件", "html": "<p>案件名と締切を入れます。</p>"},
            {"title": "担当", "html": "<p>担当者と予算を入れます。</p>"},
            {"title": "確認", "html": "<p>内容を確認して登録します。</p>"},
        ]},
        "dashboard": {"stats": [["進行中", 2], ["今月売上", "178万円"], ["締切間近", 1]]},
        "bulk": {"id": "bulkDemo", "headers": ["案件", "担当"], "rows": [
            {"id": "b1", "cells": ["A社LP", "田中"]}, {"id": "b2", "cells": ["B社動画", "佐藤"]},
            {"id": "b3", "cells": ["C社バナー", "鈴木"]},
        ]},
        "history": {"entries": [
            {"id": "h1", "when": "12/14 10:02", "who": "田中", "field": "締切", "old": "12/16", "new": "12/19"},
            {"id": "h2", "when": "12/13 16:40", "who": "鈴木", "field": "担当", "old": "佐藤", "new": "田中"},
        ]},
    },
})


def example_data(name: str) -> Any:
    """A deep copy of a named EXAMPLES spec, including the two consumer catalogs."""
    try:
        return json.loads(json.dumps(EXAMPLES[name]))
    except KeyError:
        raise ValueError(f"unknown example: {name} (one of {', '.join(EXAMPLES)})") from None


# Sweep result for the layout switch on the front page (python -m btklib.layout_presets sweep ... --out candidates.json).
_INDEX_LAYOUT_CANDIDATES = {"schema": "pswb-layout-candidates/1", "presets": {
    name: {"passed": [320, 384, 768, 1280], "failed": []} for name in ("grid8", "compact", "device", "wide")}}


# --- The front page as a generic layout: one main view and rooms behind 🚪 --------------------------------------------------------------------
# GitHub Pages is not hand-built: index.html is front_document() over the library's own builders (see _index_page), kept equal by a test. To add something
# to the page, add a room made from a builder; to improve the page, improve the builder. The main view fills one 48px-barred viewport; a room opens over it
# through :target (no script; :has(:target) so a link to an anchor inside a room opens it too). Pixel values are multiples of 8.
FRONT_RESERVED = "rooms"




_FRONT_CSS = (
    ".ui-front{display:flex;flex-direction:column;height:100vh;height:100dvh;overflow:hidden;background:var(--ui-bg);color:var(--ui-fg)}"
    ".ui-front-bar,.ui-room-bar{display:flex;align-items:center;gap:8px;box-sizing:border-box;height:48px;padding:0 8px;border-bottom:1px solid var(--ui-border);"
    "background:var(--ui-panel)}.ui-front-bar{flex:none}.ui-room-bar{position:sticky;top:0;z-index:2;justify-content:flex-end}"
    ".ui-front-bar:has(>.ui-gaze){position:relative}.ui-front-bar>.ui-gaze{position:absolute;left:50%;transform:translateX(-50%)}"
    ".ui-front-bar:has(>.ui-gaze) .ui-front-title{max-width:calc(50% - 72px);margin-right:auto}"
    ".ui-front-bar img{flex:none;width:32px;height:32px;border-radius:var(--ui-radius)}"
    ".ui-front-title{flex:1;min-width:0;margin:0;font-size:1rem;line-height:1.5;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}"
    ".ui-front-bar a,.ui-front-bar button,.ui-room-bar a{display:flex;align-items:center;justify-content:center;flex:none;width:40px;height:40px;box-sizing:border-box;"
    "padding:0;font:inherit;font-size:1.25rem;line-height:1;text-decoration:none;color:var(--ui-fg);border:1px solid var(--ui-border);background:var(--ui-bg);"
    "border-radius:var(--ui-radius);cursor:pointer}"
    ".ui-front>.ui-world{flex:1;min-height:0;display:flex;flex-direction:column;margin:0;border:0;border-radius:0}"
    ".ui-front>.ui-world .ui-world-body{flex:1;min-height:0}.ui-front>.ui-world .ui-world-view{height:auto}"
    ".ui-front>.ui-front-view{flex:1;min-height:0;overflow:auto}"
    ".ui-room{position:fixed;inset:0;z-index:20;overflow:auto;scroll-padding-top:56px;visibility:hidden;background:var(--ui-bg);color:var(--ui-fg)}"
    ".ui-room:is(:target,:has(:target)){visibility:visible}"
    ".ui-seed{align-items:center}.ui-seed-dial{flex:1;min-width:8rem;accent-color:var(--ui-accent)}.ui-seed-out{min-width:3ch;text-align:center}"
    ".ui-wall-cell[data-seed]{cursor:pointer}.ui-wall-cell[data-picked]{outline:2px solid var(--ui-accent);outline-offset:2px}"
)


def front_css() -> str:
    """The rules of front_html(): the viewport-high main view, its bar, the rooms, and the seed dial and wall cells that ``bindSeed()`` drives."""
    return _FRONT_CSS


def front_rooms(rooms: Any) -> list[dict[str, str]]:
    """Checked rooms: ``id`` (a lowercase token, not "rooms", unique), ``emoji``, ``title``, ``text``, optional ``link`` and ``html`` (trusted; it must hold the element with that id)."""
    if not isinstance(rooms, (list, tuple)) or not 1 <= len(rooms) <= 24:
        raise ValueError("a front page has 1..24 rooms")
    seen, out = set(), []
    for room in rooms:
        if not isinstance(room, dict) or set(room) - {"id", "emoji", "title", "text", "link", "html"} or not {"id", "emoji", "title", "html"} <= set(room):
            raise ValueError("a room has id, emoji, title, html and optionally text and link")
        rid = room["id"]
        if not isinstance(rid, str) or not _TOKEN_RE.fullmatch(rid) or rid == FRONT_RESERVED or rid in seen:
            raise ValueError("a room id is a unique lowercase token, and not " + FRONT_RESERVED)
        if not isinstance(room["html"], str) or f'id="{rid}"' not in room["html"]:
            raise ValueError("a room's html holds the element whose id is the room's id")
        seen.add(rid)
        out.append({"id": rid, "emoji": _text_field(room["emoji"], "emoji", 16), "title": _text_field(room["title"], "title", 60),
                    "text": _text_field(room.get("text", ""), "text", 200, required=False),
                    "link": _text_field(room.get("link", "Open"), "link", 40), "html": room["html"]})
    return out


def front_html(main: str, rooms: Any, *, title: str, lead: str = "", tags: Any = (), icon: str | None = None, tools: str = "", back: Any = None) -> str:
    """A page that is one view and a door: ``main`` (trusted HTML) fills the viewport under a bar (``icon``, the ``title``, trusted ``tools`` such as seed_roll_html(),
    and 🚪); 🚪 opens the menu of ``rooms`` and each room opens over the view, ✖️ closes it. The menu's cards and the bars are built here from the rooms' data.
    ``back`` (as back_nav_html) puts the way back first in the menu, so the view keeps the whole screen."""
    checked = front_rooms(rooms)
    if not isinstance(main, str) or not isinstance(tools, str):
        raise ValueError("main and tools are HTML strings")
    if not isinstance(tags, (list, tuple)) or len(tags) > 6:
        raise ValueError("tags list at most 6 entries")
    if icon is not None:
        _require_local_or_https(icon, label="icon", allow_query=False)
    name = _text_field(title, "title", 80)
    door = '<a href="#rooms" aria-label="Rooms" title="Rooms">🚪</a>'
    close = '<a href="#" aria-label="Close" title="Close">✖️</a>'
    room = lambda inner, bar, rid="": ('<section class="ui-room"' + (f' id="{rid}"' if rid else "") + f'><nav class="ui-room-bar" aria-label="Rooms">{bar}</nav>'
                                       f'<div class="ui-page">{inner}</div></section>')
    cards = "".join(f'<article class="ui-card"><h2>{escape(r["emoji"])} {escape(r["title"])}</h2><p>{escape(r["text"])}</p><a href="#{r["id"]}">{escape(r["link"])} →</a></article>'
                    for r in checked)
    menu = room((back_nav_html(back) if back is not None else "") + f'<header class="stub-header"><div><h2 class="ui-title">🚪 {escape(name)}</h2><p class="ui-muted">{escape(lead)}</p></div>'
                f'<div class="stub-meta">{"".join(badge(_text_field(t, "tag", 24)) for t in tags)}</div></header><section class="ui-grid">{cards}</section>', close, FRONT_RESERVED)
    picture = f'<img src="{escape(icon, quote=True)}" width="32" height="32" alt="{escape(name, quote=True)} icon">' if icon else ""
    return (f'<main class="ui-front"><header class="ui-front-bar">{picture}<h1 class="ui-front-title">{escape(name)}</h1>{tools}{door}</header>{main}</main>'
            + menu + "".join(room(r["html"], door + close) for r in checked))


def front_document(main: str, rooms: Any, *, title: str, lead: str = "", tags: Any = (), icon: str | None = None, tools: str = "", css: str = "",
                   scripts: str = "", document_title: str | None = None, favicon: str | None = None, theme: str = "modern",
                   gaze_label: str | None = None, back: Any = None) -> str:
    """front_html() as a single-file page: the bundled CSS, front_css(), your ``css`` (trusted), and ``scripts`` (trusted module script tags, e.g. from module_script()).
    Set gaze_label to the blink action name to include the interactive header avatar."""
    if gaze_label is not None:
        avatar = component_parts("gaze-avatar", label=gaze_label)
        tools = avatar["html"] + tools
        css += avatar["css"]
        scripts += module_script(avatar["js"])
    return render_document(trusted_html=front_html(main, rooms, title=title, lead=lead, tags=tags, icon=icon, tools=tools, back=back) + scripts,
                           title=document_title or title, theme=theme, css=bundled_css() + front_css() + css, favicon=favicon, touch_icon=icon)


def _index_page() -> str:
    """The front page (index.html): front_document() over the library's own builders; nothing in it is written for the page alone.
    🎛️ The switches and 🎲 the seeded wall are the main view (the web UI and its themes); the parts, the request draft and the way to the
    portfolio's demos are rooms behind 🚪."""
    presets = example_data("layout-presets")
    tiles = "".join(f"<li>tile {i}</li>" for i in range(1, 9))
    main = ('<div class="ui-front-view"><div class="ui-page"><section class="ui-panel" id="try"><h2>🎛️ Try it</h2><p class="ui-muted">The switches act at once: '
            'no reload. The theme and the seed are saved in this browser; the layout is plain CSS. The seed is the same palette Python draws '
            f'(<code>pysaiyanweboo.random_theme</code>).</p>{theme_switch_html()}{seed_dial_html()}{layout_switch_html(presets, _INDEX_LAYOUT_CANDIDATES)}'
            f'<ul class="ui-matrix-tiles">{tiles}</ul></section><section class="ui-panel" id="wall"><h2>🎲 Random themes, side by side</h2>'
            f'<p class="ui-muted">Twelve seeded palettes at once; tap one to wear it. Every text pair meets WCAG AA by construction.</p>{theme_wall(range(12))}'
            '</section></div></div>')
    demos = "https://myon-bioinformatics.github.io/tools/demos/"
    rooms = [
        {"id": "parts", "emoji": "🧩", "title": "Parts", "text": "Every example page: components, themes, the app shell, studios, patterns and screens.",
         "link": "Open the parts", "html": f'<section class="ui-panel" id="parts"><h2>🧩 Parts</h2>{_example_cards("./examples/")}</section>'},
        {"id": "curl", "emoji": "📋", "title": "Request draft", "text": "Paste a curl command: it is read in the page and never run.",
         "link": "Open the draft", "html": curl_panel_html()},
        {"id": "demos", "emoji": "🌍", "title": "World", "text": "🌍 The world, 🏫 the school, 🗼 the parallel cities and 🎬 the camera: built on these parts "
         "and themes, in the portfolio.", "link": "Open the world",
         "html": '<section class="ui-panel" id="demos"><h2>🌍 World</h2><p class="ui-muted">Built on these parts and themes, in the portfolio '
                 '(its 🧰 Tools has the 🤖🔁 stubs).</p>'
                 '<p class="ui-links">' + " · ".join(f'<a href="{demos}{href}">{label}</a>' for label, href in (
                     ("🌍 World", "world.html"), ("🏫 School", "world.html#school"), ("🗼 Parallel cities", "world.html#tokyo"), ("🎬 Camera", "world.html#camera"))) + "</p></section>"},
        {"id": "guide", "emoji": "🧩", "title": "機能一覧", "text": "Every CLI option and public name, read from the code.",
         "link": "Open the guide", "html": '<section class="ui-panel" id="guide"><h2>🧩 機能一覧</h2><p class="ui-muted">The usage guide lists '
                                           'every option and every public name of pysaiyanweboo.py, read from the code at build time.</p>'
                                           '<p class="ui-links"><a href="./">🧩 機能一覧</a></p></section>'},
    ]
    css = layout_presets_css(presets) + _WALL_CSS
    scripts = (module_script(EMBEDDED_UI_JS + "bindTheme();\n") + module_script(_JS["theme.js"] + "bindSeed();\n") + module_script(_JS["curl.js"]))
    return front_document(main, rooms, title="PySaiyanWeBoo", lead="Shared static-first UI contract for myon-bioinformatics projects.",
                          tags=("v1", "build-free"), icon="./docs/brand/icon.png", tools=seed_roll_html(), gaze_label="Blink", css=css, scripts=scripts,
                          document_title="PySaiyanWeBoo — static UI contract", favicon="./docs/brand/favicon.png",
                          back="myon-bioinformatics/PySaiyanWeBoo")   # 🏠 first behind the 🚪 door


# Publish the same scoped styles in the existing bundle; static page fragments still use
# media_timeline_css() directly.
_CSS["media-timeline.css"] = "@layer components{" + media_timeline_css() + "}"

# The browser clones the existing renderer's structure; no second HTML renderer or clock.
_MEDIA_TIMELINE_TEMPLATE = media_timeline_html(
    [{"id": "track", "label": "track", "clips": [
        {"id": "clip", "label": "clip", "start_us": 0, "duration_us": 1}]}],
    duration_us=1,
)
_JS["media-timeline.js"] = (
    f"const MAX_US = {MEDIA_MAX_US}, MAX_CLIPS = {MEDIA_MAX_CLIPS};\n"
    + "const TEMPLATE = " + json.dumps(_MEDIA_TIMELINE_TEMPLATE, ensure_ascii=True) + ";\n"
    + r"""
// The DOM template comes from media_timeline_html; this module only binds observed time and changing clip data.
export function secondsToMediaUs(seconds) {
  const us = Math.round(seconds * 1e6);
  if (typeof seconds !== "number" || !Number.isFinite(seconds) || seconds < 0 || !Number.isSafeInteger(us))
    throw new RangeError("invalid media seconds");
  return us;
}
const integer = (value, min, max) => {
  if (!Number.isSafeInteger(value) || value < min || value > max) throw new RangeError("invalid media time");
  return value;
};
const identifier = value => {
  if (typeof value !== "string" || value.length > 80 || !/^[A-Za-z][A-Za-z0-9_-]*(?![\s\S])/.test(value))
    throw new Error("invalid media id");
  return value;
};
const labelText = value => {
  if (typeof value !== "string" || !value.trim() || [...value].length > 120 || /[\x00-\x08\x0b-\x1f]/.test(value) ||
      [...value].some(c => c.length === 1 && c.charCodeAt(0) >= 0xd800 && c.charCodeAt(0) <= 0xdfff))
    throw new Error("invalid media label");
  return value;
};
const fields = (value, keys) => value && typeof value === "object" && Object.keys(value).sort().join(",") === keys;
export function mediaTimelineSpec(tracks, duration_us) {
  integer(duration_us, 1, MAX_US);
  if (!Array.isArray(tracks) || tracks.length < 1 || tracks.length > 16) throw new Error("timeline needs 1..16 tracks");
  const ids = new Set();
  let count = 0;
  return {duration_us, tracks: tracks.map(track => {
    if (!fields(track, "clips,id,label")) throw new Error("track needs id, label, clips");
    const id = identifier(track.id), label = labelText(track.label), clipIds = new Set();
    if (ids.has(id)) throw new Error("duplicate media track");
    ids.add(id);
    if (!Array.isArray(track.clips) || (count += track.clips.length) > MAX_CLIPS) throw new Error("timeline clip limit");
    const clips = track.clips.map(clip => {
      if (!fields(clip, "duration_us,id,label,start_us")) throw new Error("clip needs id, label, start_us, duration_us");
      const id = identifier(clip.id), label = labelText(clip.label), start_us = integer(clip.start_us, 0, duration_us - 1);
      if (clipIds.has(id)) throw new Error("duplicate media clip");
      clipIds.add(id);
      return {id, label, start_us, duration_us: integer(clip.duration_us, 1, duration_us - start_us)};
    }).sort((a, b) => a.start_us - b.start_us);
    let end = 0;
    for (const clip of clips) {
      if (clip.start_us < end) throw new Error("overlapping clips need separate tracks");
      end = clip.start_us + clip.duration_us;
    }
    return {id, label, clips};
  })};
}
export function mediaAudioTrack(plan, {id = "audio", label = "音符"} = {}) {
  if (!Array.isArray(plan) || plan.length > MAX_CLIPS) throw new Error("invalid note plan");
  const clips = plan.map((note, i) => ({id: `note-${i}`,
    label: typeof note.note === "number" && Number.isFinite(note.note) && note.note > 0
      ? `${Number(note.note.toFixed(3))} Hz` : note.note,
    start_us: note.start_us, duration_us: note.duration_us}));
  return mediaTimelineSpec([{id, label, clips}], MAX_US).tracks[0];
}
export function mediaDurationUs(tracks) {
  return tracks.reduce((end, track) => track.clips.reduce((last, clip) => Math.max(last, clip.start_us + clip.duration_us), end), 0);
}
export function mediaSpanTrack(labels, starts, duration_us, {id = "sections", label = "区間"} = {}) {
  integer(duration_us, 1, MAX_US);
  if (!Array.isArray(labels) || !Array.isArray(starts) || labels.length !== starts.length || labels.length > MAX_CLIPS)
    throw new Error("invalid media spans");
  const points = starts.map(value => integer(value, 0, duration_us - 1));
  const clips = labels.map((name, i) => ({id: `span-${i}`, label: name, start_us: points[i],
    duration_us: (points[i + 1] ?? duration_us) - points[i]}));
  return mediaTimelineSpec([{id, label, clips}], duration_us).tracks[0];
}
export function createMediaTimeline(host) {
  const template = host.ownerDocument.createElement("template");
  template.innerHTML = TEMPLATE; // trusted, escaped PSWB-generated HTML; never interpolate caller text here
  const prototype = template.content.firstElementChild;
  let figure = null, duration = 0, lanes = [];
  const pct = (value, total) => `${value * 100 / total}%`;
  const sec = value => String(value / 1e6);
  // One external sample for the cursor and all consumers. null means stopped, not t = 0.
  function position(position_us) {
    if (!figure) return {};
    const value = position_us === null ? 0 : Math.min(integer(position_us, 0, Number.MAX_SAFE_INTEGER), duration);
    figure.dataset.positionUs = String(value);
    figure.style.setProperty("--ui-media-position", pct(value, duration));
    const active = [];
    for (const lane of lanes) {
      const index = position_us === null ? -1 : lane.track.clips.findIndex(
        c => c.start_us <= value && value < c.start_us + c.duration_us);
      const item = lane.items[index];
      if (lane.current !== item) {
        lane.current?.removeAttribute("aria-current");
        item?.setAttribute("aria-current", "time");
        lane.current = item;
      }
      if (item) active.push([lane.track.id, lane.track.clips[index].id]);
    }
    return Object.fromEntries(active);
  }
  return {
    render(tracks, duration_us, {label = "タイムライン"} = {}) {
      const spec = mediaTimelineSpec(tracks, duration_us);
      const next = prototype.cloneNode(true);
      next.querySelector("figcaption").textContent = labelText(label);
      next.dataset.durationUs = String(spec.duration_us);
      next.querySelector(".ui-media-axis span:last-child").textContent = `${sec(spec.duration_us)} s`;
      const trackTemplate = next.querySelector(".ui-media-track");
      const clipTemplate = trackTemplate.querySelector(".ui-media-clip").cloneNode(true);
      clipTemplate.removeAttribute("aria-current");
      trackTemplate.remove();
      const rows = [];
      for (const track of spec.tracks) {
        const row = trackTemplate.cloneNode(true), lane = row.querySelector(".ui-media-lane");
        row.dataset.track = track.id;
        row.querySelector(".ui-media-label").textContent = track.label;
        lane.setAttribute("aria-label", track.label);
        lane.replaceChildren(...track.clips.map(clip => {
          const item = clipTemplate.cloneNode(true);
          const description = `${clip.label}: ${sec(clip.start_us)}–${sec(clip.start_us + clip.duration_us)} s`;
          item.dataset.clip = clip.id;
          item.dataset.startUs = String(clip.start_us);
          item.dataset.durationUs = String(clip.duration_us);
          item.textContent = clip.label;
          item.title = description;
          item.setAttribute("aria-label", description);
          item.style.left = pct(clip.start_us, spec.duration_us);
          item.style.width = pct(clip.duration_us, spec.duration_us);
          return item;
        }));
        rows.push({track, items: Array.from(lane.children)});
        next.append(row);
      }
      host.replaceChildren(next);
      figure = next;
      duration = spec.duration_us;
      lanes = rows;
      position(0);
      host.hidden = false;
    },
    position,
    clear() {
      host.replaceChildren();
      host.hidden = true;
      figure = null;
      duration = 0;
      lanes = [];
    },
  };
}
"""
)


def _python_room() -> str | None:
    """🐍 MAKIMONO's Pyodide room (``pythonRoom``): pswlib/makimono_pyodide.py, its pyodide.py vendored byte-for-byte, loaded on first use.
    None in a lone copied pysaiyanweboo.py, whose components that need the room then refuse."""
    try:
        from pswlib.makimono_pyodide import python_room_source
    except ModuleNotFoundError:
        return None
    return python_room_source()


_JS["element-appearance.js"] = r"""/** 🎨 Element appearance {color, font, size, bold?, italic?} (pswlib/element_appearance.py's twin): one set per track or layer, its own
 fields over the parent's (🌐 the song's or the plan's) over the defaults. Only what someone sets is kept, so a TOON
 original stays as short as what was changed. */
const UI_FONT = UI_FONT_JSON;
const HEX = /^#[0-9a-fA-F]{6}$/;
const FONT = /^[\p{L}\p{N}_ ,.\-]+$/u;

export function defaultAppearance(index, colors, trackId, sizes = {}) {
  const color = (trackId && colors[trackId]) || colors[index % colors.length] || "#2563eb";
  return { color: color.toLowerCase(), font: "Meiryo", size: sizes[trackId] ?? 14 };
}

/** The fields a record sets, the valid ones only ({} for none). */
export function explicitAppearance(raw) {
  const out = {};
  if (!raw || typeof raw !== "object") return out;
  if (typeof raw.color === "string" && HEX.test(raw.color)) out.color = raw.color.toLowerCase();
  if (typeof raw.font === "string" && FONT.test(raw.font.trim())) out.font = raw.font.trim();
  const size = Number(raw.size);
  if (raw.size !== "" && raw.size != null && Number.isInteger(size) && size >= 8 && size <= 96) out.size = size;
  for (const key of ["bold", "italic"]) if (typeof raw[key] === "boolean") out[key] = raw[key];   // 𝐁 𝐼 only when set
  return out;
}

export function resolveAppearance(own, parent, base) {
  return { ...base, ...explicitAppearance(parent), ...explicitAppearance(own) };
}

/** A record for an original: undefined when it sets nothing, so the key is left out. */
export function keptAppearance(raw) {
  const out = explicitAppearance(raw);
  return Object.keys(out).length ? out : undefined;
}

/** CSS / canvas font: 𝐁 bold true → 700, false → 400, unset → the caller's usual weight; 𝐼 italic true → italic. */
export function appearanceFontCss(appearance, { weight = "600" } = {}) {
  const face = appearance.bold === true ? "700" : appearance.bold === false ? "400" : weight;
  return `${appearance.italic === true ? "italic " : ""}${face} ${appearance.size}px ${appearance.font},${UI_FONT}`;
}

export function applyTrackChrome(box, appearance, cssVar = "--studio-track-color") {
  if (!box || !appearance) return;
  box.style.setProperty(cssVar, appearance.color);
}

/** 🔤 Text over a painted #rrggbb: black or white, whichever contrasts more (WCAG; one of them always reaches 4.58:1), so a
 clip stays readable whatever the theme around it. */
export function readableTextColor(background) {
  const [r, g, b] = [1, 3, 5].map(i => { const c = parseInt(background.slice(i, i + 2), 16) / 255; return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; });
  const y = 0.2126 * r + 0.7152 * g + 0.0722 * b;
  return (1.05 / (y + 0.05)) >= ((y + 0.05) / 0.05) ? "#ffffff" : "#000000";
}

export function paintTimelineAppearances(host, rows) {
  if (!host || !rows?.length) return;
  for (const row of rows) {
    const color = row.appearance?.color;
    if (!color) continue;
    const lane = host.querySelector(`.ui-media-track[data-track="${CSS.escape(row.id)}"]`);
    if (!lane) continue;
    const text = HEX.test(color) ? readableTextColor(color) : "";
    lane.querySelectorAll(".ui-media-clip").forEach(clip => { clip.style.background = color; if (text) clip.style.color = text; });
  }
}

/** 🎨 One row: pick 🌐 all (the parent) or a track, then its colour, font, size, <b>B</b> bold and <i>I</i> italic. 🌐 shows the defaults it sets.
 A track shows only the fields it overrides: an inherited font or size stays blank, with the inherited value as its placeholder, and an inherited
 bold or italic stays indeterminate. A field changed is the only one kept; ↺ lets that slot inherit again. readOwn / writeOwn hold a track's own
 record, readParent / writeParent the parent's. */
export function bindStudioTrackAppearance({ words, host, listTracks, readOwn, writeOwn, readParent, writeParent, baseOf, onChange }) {
  const row = document.createElement("div");
  row.className = "ui-studio-track-appearance";
  row.dataset.studioTrackAppearance = "";
  const slot = document.createElement("select");
  slot.className = "ui-input";
  slot.setAttribute("aria-label", words.studio_track_choose);
  const color = document.createElement("input");
  color.type = "color";
  color.setAttribute("aria-label", words.studio_appearance_color);
  const font = document.createElement("input");
  font.type = "text";
  font.className = "ui-input";
  font.setAttribute("aria-label", words.studio_appearance_font);
  font.spellcheck = false;
  const size = document.createElement("input");
  size.type = "number";
  size.className = "ui-input";
  size.min = "8";
  size.max = "96";
  size.step = "1";
  size.setAttribute("aria-label", words.studio_appearance_size);
  const switches = Object.fromEntries(["bold", "italic"].map(key => {
    const box = document.createElement("input");
    box.type = "checkbox";
    box.setAttribute("aria-label", words[`studio_appearance_${key}`]);
    return [key, box];
  }));
  const reset = document.createElement("button");
  reset.type = "button";
  reset.className = "ui-button";
  reset.textContent = words.studio_appearance_reset;
  const labeled = (text, control) => {
    const label = document.createElement("label");
    label.append(text, control);
    return label;
  };
  // B / I in the UI font's own weight and slant (plain <b>, <i>): mathematical letters show as tofu where no font has them
  const mark = (tag, letter) => Object.assign(document.createElement(tag), { textContent: letter + " " });
  row.append(
    labeled(words.studio_track_choose + " ", slot),
    labeled("🎨 ", color),
    labeled(words.studio_appearance_font + " ", font),
    labeled(words.studio_appearance_size + " ", size),
    labeled(mark("b", "B"), switches.bold),
    labeled(mark("i", "I"), switches.italic),
    reset,
  );
  host.append(row);

  const ALL = "";
  const own = id => explicitAppearance(id === ALL ? readParent() : readOwn(id));
  const shown = id => id === ALL ? resolveAppearance(readParent(), null, baseOf(ALL))
    : resolveAppearance(readOwn(id), readParent(), baseOf(id));
  const keep = (id, record) => {
    if (id === ALL) writeParent(record);
    else writeOwn(id, record);
    onChange(id);
  };

  const refreshOptions = () => {
    const chosen = slot.value;
    const tracks = listTracks();
    slot.replaceChildren(new Option(words.studio_appearance_all, ALL), ...tracks.map(track => new Option(track.label, track.id)));
    slot.value = chosen === ALL || tracks.some(track => track.id === chosen) ? chosen : ALL;
    syncFields();
  };

  const syncFields = () => {
    const id = slot.value, appearance = shown(id), kept = own(id), track = id !== ALL;
    const inherited = words.studio_appearance_inherit || "";
    color.value = appearance.color;
    if (track && kept.color == null) color.dataset.inherited = "";
    else delete color.dataset.inherited;
    color.title = track && kept.color == null ? inherited : "";
    if (track && kept.font == null) { font.value = ""; font.placeholder = appearance.font; }
    else { font.value = appearance.font; font.placeholder = ""; }
    if (track && kept.size == null) { size.value = ""; size.placeholder = String(appearance.size); }
    else { size.value = String(appearance.size); size.placeholder = ""; }
    for (const [key, box] of Object.entries(switches)) {
      const follows = track && kept[key] == null;
      box.indeterminate = follows;
      box.checked = appearance[key] === true;
      box.title = follows ? inherited : "";
    }
  };

  // A field typed is kept only when it is valid; an emptied font or size inherits again.
  // Rewrite the row on change, not on every input: "1" is not yet a size, and "Noto " is not yet "Noto Sans".
  const set = (field, value) => {
    const record = { ...own(slot.value), [field]: value };
    keep(slot.value, explicitAppearance(record));
  };

  slot.onchange = syncFields;
  color.oninput = () => { set("color", color.value); syncFields(); };
  font.oninput = () => set("font", font.value);
  font.onchange = syncFields;
  size.oninput = () => set("size", size.value === "" ? "" : Number(size.value));
  size.onchange = syncFields;
  for (const [key, box] of Object.entries(switches)) box.onchange = () => { set(key, box.checked); syncFields(); };
  reset.onclick = () => { keep(slot.value, {}); syncFields(); };

  refreshOptions();
  return { refreshOptions, syncFields };
}
""".replace("UI_FONT_JSON", json.dumps(UI_FONT, ensure_ascii=False))


def js_modules() -> dict[str, str]:
    """Every browser module by file name (ui.js, controls.js, collection.js, navigation.js, repository-diagnostics.js, gif.js, curl.js, theme.js, shelf.js, door.js, source.js, coordinates.js, dial.js, pager.js, scroll.js, gaze-avatar.js)."""
    return {name: js_source(name) for name in dict.fromkeys((*_JS, "async-task.js", "dial.js", "pager.js",
                                                            "gaze-avatar.js", "coordinate-route.js"))}


def js_source(name: str) -> str:
    """Read the requested module only; optional providers are loaded at their own entry points."""
    if name == "async-task.js":
        return _JS[name] + (_python_room() or "")
    if name == "dial.js":
        return DIAL_JS
    if name == "pager.js":
        return PAGER_JS
    if name == "gaze-avatar.js":
        from pswlib.round_face import GAZE_AVATAR_JS
        return GAZE_AVATAR_JS
    if name == "coordinate-route.js":
        from pswlib.coordinate_route import JS
        return JS
    try:
        return _JS[name]
    except KeyError:
        raise ValueError(f"unknown module: {name}") from None


def write_js(directory: str | Path) -> list[str]:
    """Write the browser modules under ``directory/js/`` (for pages that link them, and for the Node tests); returns the paths."""
    written = []
    for name, source in js_modules().items():
        target = Path(directory) / "js" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(source)
        written.append(f"js/{name}")
    return written


def write_examples(directory: str | Path) -> list[str]:
    """Write each example spec as ``directory/examples/NAME.json`` (for tools whose CLI takes a file path); returns the paths."""
    written = []
    for name in EXAMPLES:
        target = Path(directory) / "examples" / f"{name}.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(EXAMPLES[name], ensure_ascii=False, indent=2) + "\n")
        written.append(f"examples/{name}.json")
    return written


def write_site(directory: str | Path) -> list[str]:
    """Write example_pages() and the browser modules under ``directory`` (CI screenshots, local viewing, Node tests); returns the paths."""
    written = []
    for name, html in example_pages().items():
        target = Path(directory) / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(html)
        written.append(name)
    # The generated front page references these local brand images.
    source_root = Path(__file__).resolve().parent
    for name in ("docs/brand/icon.png", "docs/brand/favicon.png"):
        source, target = source_root / name, Path(directory) / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if source.resolve() != target.resolve():
            shutil.copyfile(source, target)
        written.append(name)
    return written + write_js(directory) + write_examples(directory)


def _write_utf8_stdout(text: str) -> None:
    if hasattr(sys.stdout, "buffer"):
        sys.stdout.buffer.write(text.encode("utf-8"))
    else:
        sys.stdout.write(text)


def _register_brand_theme(path: Path) -> str:
    brand = json.loads(path.read_text(encoding="utf-8"))
    name = str(brand["name"])
    theme_css(name, dict(brand["tokens"]))
    return name


def _overlay_model_main(parser: argparse.ArgumentParser, args: argparse.Namespace) -> int:
    if not (args.site and args.overlay and args.output_dir):
        parser.error("--overlay-model requires --site, --overlay and --output-dir")
    allowed = {"overlay_model", "site", "guide_dir", "overlay", "overlay_root", "output_dir"}
    conflicts = [action.option_strings[-1] for action in parser._actions if action.option_strings and action.dest not in allowed
                 and getattr(args, action.dest, action.default) != action.default]
    if conflicts:
        parser.error("--overlay-model cannot be combined with " + ", ".join(conflicts))
    if args.command:
        parser.error("unexpected arguments: " + " ".join(args.command))
    if args.guide_dir and (args.guide_dir.startswith("/") or ".." in Path(args.guide_dir).parts):
        parser.error("--guide-dir is a folder inside --site")
    root = args.overlay_root or args.site
    actual = args.site / args.guide_dir / "index.html"
    if args.overlay_model.resolve().is_relative_to(root.resolve()) or args.output_dir.resolve().is_relative_to(root.resolve()):
        parser.error("the saved model and overlay output must be outside the public site")
    if not actual.resolve().is_relative_to(root.resolve()):
        parser.error("--site must be inside --overlay-root")
    try:
        model = args.overlay_model.read_text(encoding="utf-8")
        if not model.strip():
            parser.error("--overlay-model must not be empty")
        if not actual.is_file():
            parser.error("--site must contain the already built index.html")
        found = guide_overlay(model, actual, site_root=root, output_dir=args.output_dir)
    except (OSError, ValueError, TypeError) as exc:
        parser.error(str(exc))
    for path in [*sorted(args.output_dir.glob("overlay-*.png")), args.output_dir / "overlay.md"]:
        print(path)
    for line in found:
        _say("🧪", line)
    return 1 if found and args.overlay == "strict" else 0


def _page_main(parser: argparse.ArgumentParser, args: argparse.Namespace) -> int:
    if args.site:                                           # 📘 the whole guide under DIR, as the Pages workflow builds it
        try:
            if args.brand:
                _register_brand_theme(args.brand)
            if args.overlay and not args.output_dir:
                parser.error("--overlay needs --output-dir")
            for path in guide_site(args.page, args.site, dir=args.guide_dir, repository=args.repository, features=args.features or None,
                                   features_config=args.features_config, layouts=json.loads(args.layouts.read_text(encoding="utf-8")) if args.layouts else None,
                                   log=sys.stderr, hosted_modules=args.hosted_modules, overlay=args.output_dir if args.overlay else None,
                                   overlay_root=args.overlay_root, model_output=args.model_output):
                print(path)
        except (OSError, ValueError, KeyError, TypeError, SyntaxError) as exc:
            parser.error(str(exc))
        off = [line for line in (args.output_dir / "overlay.md").read_text(encoding="utf-8").splitlines() if line.startswith("- ")] if args.overlay else []
        for line in off:
            _say("🧪", line[2:])
        return 1 if off and args.overlay == "strict" else 0
    try:
        spec = _spec_file(args.page)
        if args.brand:
            _register_brand_theme(args.brand)
        layouts = json.loads(args.layouts.read_text(encoding="utf-8")) if args.layouts else None
        if args.features_config:
            if args.features:
                parser.error("--features-config cannot be combined with --features")
            config = _spec_file(args.features_config)
            spec = _put_features(spec, _feature_config_sections(config), source_key=args.features_config.name)
        for module in args.features:
            spec = add_features(spec, module)
        if args.run_steps:
            spec = run_steps(spec, cwd=Path.cwd(), log=sys.stderr)
        if args.home_screen:
            spec, files = home_screen(spec, args.home_screen)
            if args.page.suffix == ".toon":                         # 📜 the spec is written back in the language it was read in
                import pswlib   # 🏷 a source checkout finds the held ironlib (vendor/ironlib) through pswlib
                from ironlib.json_structure import dump_toon
                written = dump_toon(spec)
            else:
                written = json.dumps(spec, ensure_ascii=False, indent=2) + "\n"
            for name, data in {**files, args.page.name: written.encode("utf-8")}.items():
                (args.home_screen / name).write_bytes(data)
        page = page_document(spec, layouts=layouts)
        sys.stdout.write(add_back_nav(page, args.repository, chrome=True) if args.repository else page)
    except (OSError, ValueError, KeyError, TypeError, SyntaxError) as exc:
        parser.error(str(exc))
    return 0


def _bundle_main(parser: argparse.ArgumentParser, args: argparse.Namespace) -> int:
    try:
        brand = None
        if args.brand:
            spec = json.loads(args.brand.read_text(encoding="utf-8"))
            brand = (str(spec["name"]), dict(spec["tokens"]))
        extra = args.extra_css.read_text(encoding="utf-8") if args.extra_css else ""
        layouts = json.loads(args.layouts.read_text(encoding="utf-8")) if args.layouts else None
        options = {"theme": args.theme, "brand": brand, "extra_css": extra, "layouts": layouts}
        if args.bundle:
            fields = write_bundle(args.bundle, note=args.note, **options)
            sys.stdout.write(f"{args.bundle} commit={fields['commit'][:8]} sha256={fields['sha256'][:8]}\n")
        problems = check_bundle(args.bundle_check, **options) if args.bundle_check else []
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    for problem in problems:
        sys.stderr.write(problem + "\n")
    return 1 if problems else 0


def main(argv: list[str] | None = None) -> int:
    parser = _IconParser(description=__doc__)
    parser.add_argument("--title", default="PySaiyanWeBoo", help="page title (default %(default)s)")
    parser.add_argument("--theme", choices=THEMES + CANDIDATE_THEMES, default="modern", help="theme (default %(default)s)")
    parser.add_argument("--css", type=Path, help="trusted CSS file to embed")
    parser.add_argument("--catalog", type=Path, metavar="FILE",
                        help="print a script-free page for a pswb-catalog/1 JSON spec and exit")
    parser.add_argument("--parts", action="store_true", help="print the parts × themes × layouts page (see parts_document; --brand adds a registered theme) and exit")
    parser.add_argument("--page", type=Path, metavar="FILE",
                        help="print a self-contained page for a pswb-page/1 JSON spec, or 📜 TOON when FILE ends in .toon (see page_document; --brand registers its theme, --layouts adds presets) and exit")
    parser.add_argument("--repository", metavar="OWNER/REPO", help="with --page: put the way back first — 🏠 the owner's portfolio · 🐙 the repository (see back_nav_html)")
    parser.add_argument("--home-screen", type=Path, metavar="DIR", help="with --page: 🏠 read the spec's icon under DIR and write icon-180/192/512.png, the manifest and the spec with home (Base64 cache) there (see home_screen)")
    parser.add_argument("--features", type=Path, action="append", default=[], metavar="FILE", help="with --page: 🧩 add every CLI command and public name of this Python file to the 機能一覧 tab (repeatable; see add_features)")
    parser.add_argument("--features-config", type=Path, metavar="FILE",
                        help="with --page: JSON list (📜 TOON for *.toon) of Python sources and required CLI invocations")
    parser.add_argument("--guide-dir", default="", help="guide subdirectory inside --site")
    parser.add_argument("--hosted-modules", action="store_true", help="with --page and --site: publish and import the guide's runbook modules")
    parser.add_argument("--run-steps", action="store_true", help="with --page: 🤖 run the runbook steps marked run: true here first and show what came out (see run_steps)")
    parser.add_argument("--model-output", type=Path, metavar="FILE", help="with --page and --site: save the effective guide model HTML outside the public site without a browser, for --overlay-model after later builds")
    parser.add_argument("--overlay-model", type=Path, metavar="FILE", help="with --site, --overlay and --output-dir: compare the existing index.html to this saved model without regenerating the guide or its assets")
    parser.add_argument("--overlay", choices=("report", "strict"), help="with --page or --overlay-model, --site and --output-dir: 🧪 lay the guide's 型 over the built guide (see guide_model, page_overlay) and write overlay-<width>.png and overlay.md there; strict exits 1 where they do not lie on each other, report only says so")
    parser.add_argument("--overlay-root", type=Path, metavar="DIR", help="with --overlay or --model-output: public root served by BrowserTestKit (default: --site); --site may be a guide subdirectory inside it, while the saved model stays outside")
    parser.add_argument("--component", metavar="NAME", help="print one component of COMPONENTS (a page by default; --part html, css, js or json)."
                        " A spec comes from --spec FILE (- for stdin), keyword arguments from --set KEY=VALUE (JSON values, else text); --component list names them")
    parser.add_argument("--spec", type=Path, metavar="FILE", help="with --component: the spec, the builder's first argument (- reads stdin)")
    parser.add_argument("--set", action="append", default=[], metavar="KEY=VALUE", help="with --component: one keyword argument for the builder")
    parser.add_argument("--part", choices=("page", "html", "css", "js", "json"), default="page", help="with --component: what to print (default %(default)s)")
    parser.add_argument("--example", metavar="NAME", help="print one example spec as JSON and exit (including catalog-report, catalog-projects)")
    parser.add_argument("--btk-adapter", metavar="ID", help="print one BrowserTestKit platform adapter (btk-platform-adapter/1) as JSON and exit; `list` names them")
    parser.add_argument("--url", metavar="URL", help="with --btk-adapter: the address of the page to check (default: the local example server)")
    parser.add_argument("--site", type=Path, metavar="DIR",
                        help="write the example pages, the front page (ui.html), js/ and examples/*.json under DIR and exit;"
                             " with --page: 📘 the repository's guide under DIR (index.html, guide.page.json, icons), decided as CI does (see guide_site)")
    parser.add_argument("--theme-wall", type=int, metavar="N",
                        help="print a page showing N seeded random themes side by side and exit")
    parser.add_argument("--css-bundle", action="store_true",
                        help="embed every PSWB stylesheet and theme (see bundled_css) in the page")
    bundle = parser.add_argument_group("📦 consumer stylesheet (see write_bundle, check_bundle)")
    bundle.add_argument("--bundle", type=Path, metavar="FILE", help="write core_css(--theme) + --brand + --extra-css to FILE under a provenance header and exit")
    bundle.add_argument("--bundle-check", type=Path, metavar="FILE", help="exit 1 if FILE is not what --bundle would write now")
    bundle.add_argument("--brand", type=Path, metavar="FILE", help="with --bundle, --bundle-check, --page or --parts: a JSON {\"name\": ..., \"tokens\": {\"--ui-bg\": ...}} palette")
    bundle.add_argument("--extra-css", type=Path, metavar="FILE", help="with --bundle or --bundle-check: the consumer's own rules appended after the theme")
    bundle.add_argument("--layouts", type=Path, metavar="FILE", help="with --bundle, --bundle-check or --page: a pswb-layout-presets/1 JSON (python -S pysaiyanweboo.py --example page-layouts) made switchable")
    bundle.add_argument("--note", default="", help="with --bundle: one line kept in the header (who generated it)")
    bundle.add_argument("--check-theme", type=Path, metavar="FILE", help="exit 1 listing why the --brand-shaped JSON palette in FILE would not read (see check_theme)")
    parser.add_argument("--asset-base", help="with --with-scripts: local directory whose js/ holds the shared modules (HTTPS is rejected)")
    parser.add_argument(
        "--with-scripts",
        nargs="*",
        metavar="NAME",
        help="opt-in shared JS module names under js/ (requires local --asset-base; default ui.js)",
    )
    parser.add_argument("--embed-ui", action="store_true", help="embed the built-in ui.js ES module")
    parser.add_argument("--module-mode", choices=("inline", "data"), default="inline", help="how --embed-ui carries the module (default %(default)s)")
    parser.add_argument("--trusted-html", action="store_true", help="interpret stdin as authored HTML, not user text")
    parser.add_argument("--sri", type=Path, metavar="FILE",
                        help="print the sha384 SRI and SHA-256 hex of FILE (for pinning a new asset) and exit")
    parser.add_argument("--output-dir", type=Path, metavar="DIR", help="with --overlay or --overlay-model: where its pictures and overlay.md go")
    studio = parser.add_argument_group("🖌️ image studio (see studio_render, studio_png_payload)")
    studio.add_argument("--studio-render", type=Path, metavar="FILE", help="check an ironmate-image-studio/1 scene and print it as SVG (or --format json); exit 2 on an invalid scene")
    studio.add_argument("--studio-base64", type=Path, metavar="FILE", help="print a PNG file as Base64 for hand-off (--data-uri for a data URI); a non-PNG is exit 2")
    studio.add_argument("--format", choices=("svg", "json"), default="svg", help="with --studio-render: SVG (default) or the checked scene as JSON")
    studio.add_argument("--scale", type=float, default=1, metavar="N", help="with --studio-render: output scale 0.25 to 8 (default 1)")
    studio.add_argument("--data-uri", action="store_true", help="with --studio-base64: print data:image/png;base64,... instead of the bare Base64")
    studio.add_argument("-o", "--output", type=Path, metavar="FILE", help="with the --studio-* options: write here instead of stdout (refuses to overwrite)")
    studio.add_argument("--force", action="store_true", help="with --output: replace an existing file")
    parser.add_argument("command", nargs="*", help=argparse.SUPPRESS)
    for action in parser._actions:                                           # the icon table above leads each option's help
        glyph = CLI_ICONS.get(action.dest)
        if glyph and action.help and action.help is not argparse.SUPPRESS:
            action.help = _cli_glyph(glyph, sys.stdout) + action.help
    args = parser.parse_args(argv)
    if args.model_output is not None and (not (args.page and args.site) or args.overlay_model is not None):
        parser.error("--model-output requires --page and --site, without --overlay-model")
    if args.overlay_model is not None:
        return _overlay_model_main(parser, args)
    if args.overlay and not (args.page and args.site):
        parser.error("--overlay requires --page and --site, or --overlay-model")
    if args.studio_render or args.studio_base64:
        from pswlib.studio import _studio_main   # 🖌️ #717: the studio lives in pswlib/studio.py

        return _studio_main(parser, args)
    if args.command:
        parser.error("unexpected arguments: " + " ".join(args.command))
    if args.parts:
        try:
            themes = list(PARTS_THEMES)
            if args.brand:
                themes.append(_register_brand_theme(args.brand))
            sys.stdout.write(parts_document(themes=themes))
        except (OSError, ValueError, KeyError, TypeError) as exc:
            parser.error(str(exc))
        return 0
    if args.hosted_modules and not (args.page and args.site):
        parser.error("--hosted-modules requires --page and --site")
    if args.overlay_root is not None and not (args.page and args.site and (args.overlay or args.model_output)):
        parser.error("--overlay-root requires --page, --site and --overlay or --model-output")
    if args.page:
        return _page_main(parser, args)
    if args.check_theme:
        try:
            spec = json.loads(args.check_theme.read_text(encoding="utf-8"))
            problems = check_theme(dict(spec["tokens"] if "tokens" in spec else spec))
        except (OSError, ValueError, KeyError, TypeError) as exc:
            parser.error(str(exc))
        for problem in problems:
            sys.stderr.write(problem + "\n")
        return 1 if problems else 0
    if args.bundle or args.bundle_check:
        return _bundle_main(parser, args)
    if args.sri:
        try:
            raw = args.sri.read_bytes()
        except OSError as exc:
            parser.error(str(exc))
        sys.stdout.write(f"{sri(raw)}\nsha256 {hashlib.sha256(raw).hexdigest()}\n")
        return 0
    if args.component:
        try:
            result = _component_main(args)
        except (OSError, ValueError, TypeError) as exc:
            parser.error(str(exc))
        _write_utf8_stdout(result)
        return 0
    if args.example:
        try:
            result = json.dumps(example_data(args.example), ensure_ascii=False, indent=2) + "\n"
            _write_utf8_stdout(result)
        except ValueError as exc:
            parser.error(str(exc))
        return 0
    if args.btk_adapter:
        try:
            sys.stdout.write("\n".join(sorted(BTK_ADAPTERS)) + "\n" if args.btk_adapter == "list"
                             else json.dumps(btk_adapter(args.btk_adapter, args.url), ensure_ascii=False, indent=2) + "\n")
        except ValueError as exc:
            parser.error(str(exc))
        return 0
    if args.site:
        try:
            for name in write_site(args.site):
                print(name)
        except OSError as exc:
            parser.error(str(exc))
        return 0
    if args.catalog:
        try:
            result = catalog_document(json.loads(args.catalog.read_text(encoding="utf-8")), theme=args.theme)
        except (OSError, ValueError) as exc:
            parser.error(str(exc))
        _write_utf8_stdout(result)
        return 0
    if args.theme_wall is not None:
        try:
            sys.stdout.write(theme_wall_document(args.theme_wall))
        except (OSError, ValueError) as exc:
            parser.error(str(exc))
        return 0
    if args.with_scripts is not None and not args.asset_base:
        parser.error("--with-scripts requires --asset-base")
    try:
        content = sys.stdin.read()
        css = (bundled_css() if args.css_bundle else "") + (args.css.read_text(encoding="utf-8") if args.css else "")
        if args.with_scripts is None:
            scripts: tuple[str, ...] = ()
        else:
            names = tuple(args.with_scripts) if args.with_scripts else ("ui.js",)
            scripts = shared_scripts(args.asset_base, names=names)
        result = render_document(
            content,
            title=args.title,
            theme=args.theme,
            css=css,
            scripts=scripts,
            embedded_modules=("ui.js",) if args.embed_ui else (),
            module_mode=args.module_mode,
            trusted_html=content if args.trusted_html else None,
        )
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    sys.stdout.write(result)
    return 0


_JS._ready = True   # 🖌️ #717: from here, reading heatmap-color.js or imagestudio.js writes the studio constants in

if __name__ == "__main__":
    raise SystemExit(main())


