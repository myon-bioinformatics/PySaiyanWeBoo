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


THEMES = ("modern", "github-like")
# Token-only candidates: their values live in the Python tokens.css source; not in contract v1 yet.
CANDIDATE_THEMES = ("green", "red", "blue", "purple", "terminal")
# The browser modules, as data: Python is the only source (there are no js/ files). write_js()/--site writes them under DIR/js/.
class _JSModules(dict):
    """The browser modules by file name. üñåÔ∏è #717: ``heatmap-color.js`` and ``imagestudio.js`` carry the studio's constants as
    placeholders until they are read. Heatmap fills its palette without assembling the editor; ``pswlib.studio`` owns the deferred image-studio program, so this file alone does not need ``pswlib``.
    üü¶ #711 Phase 3: ``pixel-grid.js`` carries ``PIXEL_GRID_SCHEMA`` the same way, written in from ``pswlib.pixel_grid``."""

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
        from pswlib.pixel_grid import PIXEL_GRID_SCHEMA   # üü¶ #711 Phase 3: the pixel grid lives in pswlib/pixel_grid.py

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
 document hears pswb-copied ({text}): a chrome's üìã keeps it. */
export async function copyText(value){const text=String(value);try{await navigator.clipboard.writeText(text)}catch(error){const box=document.createElement("textarea");box.value=text;box.setAttribute("readonly","");box.style.cssText="position:fixed;opacity:0";try{document.body.append(box);box.select();if(typeof document.execCommand!=="function"||!document.execCommand("copy"))throw error}finally{box.remove()}}document.dispatchEvent(new CustomEvent("pswb-copied",{detail:{text}}))}
/** üíæ One value this page keeps in this browser, best effort: storage that is off, full or private keeps nothing and throws nothing.
 keeper(key) is [read, write]: read() is the text kept (null when none), write(text) keeps it (null lets it go) and says whether it held. */
export function keeper(key){
 const box=()=>{try{return globalThis.localStorage??null}catch{return null}};
 return[()=>{try{return box()?.getItem(key)??null}catch{return null}},
  text=>{try{const b=box();if(!b)return false;if(text==null)b.removeItem(key);else b.setItem(key,String(text));return true}catch{return false}}]}
/** üîó Whether a part binds el for the first time on this page: once("sheet", dialog). One registry per page, so every copy of a module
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
/** Switch data-ui-labels on <body> with no reload: "emoji" (the default: icon faces) or "words" (as on a PC: every [data-ui-word] shows its short word instead of its face; CSS in components.css). Buttons with data-ui-labels-switch flip it (aria-pressed is true while words show), and so does a header row whose key is "labels" (the ui-chrome-action event): the header's üîò switch üî§ sends "on" (words) or "off" (icons), a row with no value flips. A change is remembered (keeper) and told to the header (ui-chrome-switch), so its switch says what is in effect. Returns the labels in effect. */
export function bindLabels(root=document,{key="pswb-labels"}={}){const body=document.body,buttons=[...root.querySelectorAll("[data-ui-labels-switch]")];const show=v=>{body.dataset.uiLabels=v==="words"?"words":"emoji";for(const b of buttons)b.setAttribute("aria-pressed",String(body.dataset.uiLabels==="words"));return body.dataset.uiLabels};const[read,write]=keeper(key);show(read()||body.dataset.uiLabels);const tell=()=>document.dispatchEvent(new CustomEvent("ui-chrome-switch",{detail:{key:"labels",value:body.dataset.uiLabels==="words"?"on":"off"}})),set=v=>{write(show(v));tell()},flip=()=>set(body.dataset.uiLabels==="words"?"emoji":"words");for(const b of buttons)b.addEventListener("click",flip);document.addEventListener("ui-chrome-action",e=>{if(!e.detail||e.detail.key!=="labels")return;const v=e.detail.value;if(v==="on"||v==="off")set(v==="on"?"words":"emoji");else flip()});document.addEventListener("ui-chrome-view",tell);setTimeout(tell,0);return body.dataset.uiLabels}
/** A toolbar from toolbar_html(): a click on a [data-act] control calls run(act), a button with candidates too (a mode such as üî∑ on a canvas becomes the tool as its row opens; a page with nothing to do for it ignores the name). A button with data-candidates opens its candidates in the toolbar's one candidate row ([data-ui-candidates]), right under its own row; pressing it again closes them. A candidate calls run(its data-acts entry) or, when it names no action, run(the button's act, the candidate's face), and data-close hides the row after the pick. Each candidate's words (data-words, "|"-separated) are its title, aria-label and, up to "Ôºà", its data-ui-word. Pressing a control keeps the focus where it was, so a text being typed stays open. A candidate whose act has a chooser ([data-ui-file], from a candidate with accept) opens it instead, and the chosen File runs run(act, file). Returns {offer(button), close(), choose(act)}: choose opens an act's chooser from the page (a host's key). */
export function bindToolbar(root,run){const row=root.querySelector("[data-ui-candidates]"),files={};for(const f of root.querySelectorAll("[data-ui-file]")){files[f.dataset.uiFile]=f;f.addEventListener("change",()=>{const x=f.files&&f.files[0];f.value="";if(x)run(f.dataset.uiFile,x)})}const close=()=>{if(!row)return;row.hidden=true;row.dataset.tool="";row.replaceChildren()};const offer=b=>{if(!row)return;if(row.dataset.tool===b.dataset.act&&!row.hidden)return close();const faces=b.dataset.candidates.split(" "),acts=(b.dataset.acts||"").split(" "),words=(b.dataset.words||"").split("|");row.dataset.tool=b.dataset.act;b.closest(".ui-toolbar-row").after(row);row.hidden=false;row.replaceChildren(...faces.map((face,i)=>{const c=document.createElement("button");c.type="button";c.textContent=face;const said=words[i]||face;c.title=said;c.setAttribute("aria-label",said);if(words[i])c.dataset.uiWord=said.split("Ôºà")[0];c.addEventListener("click",()=>{if(files[acts[i]])files[acts[i]].click();else if(acts[i])run(acts[i]);else run(b.dataset.act,face);if("close"in b.dataset)close()});return c}))};root.addEventListener("pointerdown",e=>{if(e.target.closest("button,a"))e.preventDefault()});root.addEventListener("click",e=>{const b=e.target.closest("[data-act]");if(!b||!root.contains(b)||b.disabled)return;if(b.dataset.candidates)offer(b);run(b.dataset.act)});return{offer,close,choose:a=>files[a]&&files[a].click()}}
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
/** üîÅ Each element is bound once, whichever mount() reaches it first: a page may mount the document, then each view as it opens; and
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
 // üî§ Words where the design says so, and everywhere while the header's üîò switch "labels" („ÉÜ„Ç≠„Çπ„ÉàÈ¢®) is on: the chrome says it on <html>.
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
/* üì¶üìú A saved state as text, so a page can go on where it stopped on another device or after its storage is gone (no DOM, no storage: the
   page decides what its state is). saveText / saveState: portable JSON as one base64url line (copy it, keep it in a file) ‚Äî or, with
   kinds, deflated when that is shorter and written as a spell (a Promise then: browsers deflate asynchronously). spellText / spellBytes:
   bytes as a spell („Åµ„Å£„Åã„Å§„ÅÆ„Åò„ÇÖ„ÇÇ„Çì) in lines of 5 7 5, of kinds 64 (hiragana, 6 bits a character: to write down and type back), 128
   (with „Çí „Çì, katakana and A‚ÄìZ: 7 bits) or 4096 (with JIS kanji: 12 bits, half the characters of base64 ‚Äî to paste, not to type). Each
   kind holds the one before. bitsPack / bitsUnpack: whole numbers packed by a layout into a few bytes (JSON is too long to type). Every
   text carries a 16-bit check (CRC-16/CCITT-FALSE; the line and a spell of 64 start with it, a spell of 128 or 4096 ends its bytes with
   it, then a 1): in a spell of 64 or 128, one wrong character or two swapped neighbours never pass; any other change passes once in
   65,536. pysaiyanweboo's save_text, save_state, spell_text, spell_bytes, bits_pack and bits_unpack are their twins and read what these
   write. Numbers must fit in JavaScript‚Äôs safe range. */
const KANA="„ÅÇ„ÅÑ„ÅÜ„Åà„Åä„Åã„Åç„Åè„Åë„Åì„Åï„Åó„Åô„Åõ„Åù„Åü„Å°„Å§„Å¶„Å®„Å™„Å´„Å¨„Å≠„ÅÆ„ÅØ„Å≤„Åµ„Å∏„Åª„Åæ„Åø„ÇÄ„ÇÅ„ÇÇ„ÇÑ„ÇÜ„Çà„Çâ„Çä„Çã„Çå„Çç„Çè„Åå„Åé„Åê„Åí„Åî„Åñ„Åò„Åö„Åú„Åû„Å†„Å¢„Å•„Åß„Å©„Å∞„Å≥„Å∂„Åπ„Åº„Çí„Çì„Ç¢„Ç§„Ç®„Ç™„ÇØ„Ç±„Ç≥„Çµ„Ç∑„Çπ„ÇΩ„Çø„ÉÅ„ÉÑ„ÉÜ„Éà„Éä„Éã„Éå„Éç„Éé„Éè„Éí„Éï„Éõ„Éû„Éü„É†„É°„É¶„É®„É©„É´„É¨„É≠„ÉØABCDEFGHIJKLMNOPQRSTUVWXYZ";
const KANA_ONLY_EXTRA="„Ç¨„ÇÆ„Ç∞„Ç≤„Ç¥„Ç∂„Ç∏„Ç∫„Çº„Çæ„ÉÄ„ÉÇ„ÉÖ„Éá„Éâ„Éê„Éì„Éñ„Éô„Éú„Éë„Éî„Éó„Éö„Éù„É¥";
let KANJI="";
/** Spell alphabets: hiragana (64), hiragana/katakana ("kana"), hiragana/katakana/A‚ÄìZ (128), and the 128 alphabet plus JIS kanji (4096). */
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
/** The bytes spellText (or spell_text) wrote with the same kinds, as a Uint8Array; spaces and line breaks are ignored, and in a spell of 64 katakana reads as hiragana. A spell that is not one throws Error("„Åò„ÇÖ„ÇÇ„Çì„Åå „Å°„Åå„ÅÑ„Åæ„Åô"). */
export function spellBytes(text,kinds=64){const wrong="„Åò„ÇÖ„ÇÇ„Çì„Åå „Å°„Åå„ÅÑ„Åæ„Åô",chars=spellKinds(kinds),width=Math.log2(chars.length),at=new Map([...chars].map((c,i)=>[c,i]));let bits="";
 for(let c of String(text)){if(" \t\r\n„ÄÄ".includes(c))continue;if(kinds===64&&c>="„Ç°"&&c<="„É∂")c=String.fromCharCode(c.charCodeAt(0)-96);if(!at.has(c))throw new Error(wrong);bits+=at.get(c).toString(2).padStart(width,"0")}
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
/** üß∞ A view of views_html joins the page when it first opens (views.js says so with ui-chrome-view): its boards mount then. Load this module before views.js. */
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
    if(typeof value!=='string' || !/^https?:\/\//.test(value) || /[\s\\]/.test(value))throw Error('ÂèñÂæóÂÖÉ„ÅØÁµ∂ÂØæHTTP(S) URL„ÇíÊåáÂÆö„Åó„Å¶„Åè„Å†„Åï„ÅÑ„ÄÇ');
    const u=new URL(value);if(!u.hostname || u.username || u.password)throw Error('ÂèñÂæóÂÖÉURL„Å´Ë™çË®ºÊÉÖÂ†±„ÅØÊåáÂÆö„Åß„Åç„Åæ„Åõ„Çì„ÄÇ');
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
  const emojiIdentity=value=>String(value).replace(/Ô∏è/g,'');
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
    return "Commit " + h.short_sha + " ¬∑ " + h.branch + " ¬∑ " + h.timestamp + " ¬∑ " + h.subject;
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
    "gif.js": r"""/* gif.js ‚Äî animated GIF from canvas frames, for pages and tools built with pysaiyanweboo. No dependencies.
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

  const MIN_DELAY_CS = 2;                          // browsers raise 0‚Äì1 cs to 10 cs
  const KEYS = 1 << 18;                            // 6 bits per channel
  const FONT = "Meiryo, „É°„Ç§„É™„Ç™, sans-serif";       // UI_FONT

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

  /** ‚â§ maxColors colours for a bucket histogram {count, sum, used} and a lookup table key ‚Üí index. */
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
   *  clear when the table reaches 4096 ‚Äî the rules every decoder follows. */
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

    /** {colors ‚â§ 255, maxBytes, comment} ‚Üí {bytes, report}. Over maxBytes: colours halve down to 16, then burst frames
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

  /** Frame indices for a playback order: "forward" 0‚Ä¶n‚àí1, "reverse" n‚àí1‚Ä¶0, "pingpong" 0‚Ä¶n‚àí1 and back n‚àí2‚Ä¶1, so the loop never shows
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
    finger: {asset: () => ({text: "üëÜ", hotspot: [0.4, 0]})},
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

  /** A pointer ready to draw from {preset: "finger"|"arrow"|"callout", label} (or the preset name), {svg: "<svg‚Ä¶>"}, {image: a Blob,
   *  File, ImageBitmap, canvas or <img>} or {text: "üëÜ"}; also hotspot [hx, hy] (0..1 of the asset: the point that touches x, y),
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

    /** A decoded image from PNG bytes or base64 ‚Äî the browser's own decoder. */
    image(png) { return createImageBitmap(new Blob([typeof png === "string" ? fromBase64(png) : png], {type: "image/png"})); }

    /** base with patch drawn at (x, y) in base pixels ‚Äî a burst that captured only part of the page. */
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

    /** ImageData of one frame: rect of img (default all of it) fitted into the area ‚Äî enlarged only up to maxScale ‚Äî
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
          while (chars.length && g.measureText(chars.join("") + "‚Ä¶").width > W - 16) chars.pop();
          chars.push("‚Ä¶");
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

    /** Rectangles from the whole image to target (eased), the last one held ‚Äî a zoom made from one capture. */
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

  /** üéû gif_maker_html's [data-ui-gif-maker]: the images the visitor picks become one looping GIF, made and kept in the page
   *  (nothing is sent or stored); the size, the delay, an optional file-name caption, an optional smear transition within the selected delay,
   *  the playback order (forward, reverse, pingpong) and an optional pointer (a preset or the visitor's own picture, at X%, Y%
   *  of every frame) come from its controls. */
  function bindMaker(scope) {
    const doc = scope || (typeof document === "object" ? document : null);
    if (!doc) return [];
    return [...doc.querySelectorAll("[data-ui-gif-maker]")].map(box => {
      const $ = role => box.querySelector(`[data-ui-gif="${role}"]`), files = $("files"), status = $("status"), say = text => { status.textContent = text; };
      let url = null;
      files.addEventListener("change", () => say(`üñº ${files.files.length}${box.dataset.uiGifUnit || ""}`));
      $("make").addEventListener("click", async () => {
        const picked = [...files.files], unit = box.dataset.uiGifUnit || "";
        if (!picked.length) { say(box.dataset.uiGifEmpty || "üìÇ"); return; }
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
        say(`‚è≥ ${picked.length}${unit}‚Ä¶`);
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
          say(`‚úÖ ${picked.length}${unit} ¬∑ üéû ${frames.length} ¬∑ ${Math.max(1, Math.round(bytes.length / 1024))} KiB`);
        } catch (error) { say("‚õî " + error.message); }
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
    """üîó One function of another module, its own lines (``export`` dropped), for a module that runs alone on its page: the first line,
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
UI_FONT = "Meiryo, „É°„Ç§„É™„Ç™, sans-serif"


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
    "tokens.css": r""":root{--ui-bg:#0d1117;--ui-panel:#101820;--ui-fg:#d1f7c4;--ui-muted:#8b949e;--ui-border:#58a6ff;--ui-accent:#7ee787;--ui-danger:#f85149;--ui-radius:0;--ui-text:16px;--ui-space:1rem;--ui-max:960px;--ui-font:Meiryo,„É°„Ç§„É™„Ç™,sans-serif;--ui-font-mono:ui-monospace,SFMono-Regular,Menlo,Monaco,Consolas,"Liberation Mono","Courier New",monospace}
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
    # üß± the page blocks that began as ui-mock pictures: HTML's own details, popover, checkbox and scroll-snap, no script
    "@layer components{.ui-accordion{margin:16px 0;border:thin solid var(--ui-border);border-radius:8px}.ui-accordion>details+details{border-top:thin solid var(--ui-border)}"
    ".ui-accordion summary{padding:16px!important;list-style-position:inside;min-block-size:24px;cursor:pointer;font-weight:600;overflow-wrap:anywhere}.ui-accordion>details>div{padding:0 16px 8px;overflow-x:auto}.ui-accordion>details>div>:first-child{margin-top:0}"
    # ‚òëÔ∏è counted by CSS after the rows (‚úì ones of all), so a tick updates it with no script
    ".ui-checklist{display:flex;flex-direction:column;margin:16px 0;counter-reset:ui-all ui-done}.ui-checklist>.ui-list{margin:0;order:1}"
    ".ui-checklist-head{margin:0 0 8px;overflow-wrap:anywhere}.ui-checklist::after{content:'‚òë ' counter(ui-done) ' / ' counter(ui-all);content:'‚òë ' counter(ui-done) ' / ' counter(ui-all)/'';align-self:flex-end;order:2;color:var(--ui-muted);padding:8px 0 0}"
    ".ui-checklist li{counter-increment:ui-all}.ui-checklist li:has(:checked){counter-increment:ui-all ui-done}"
    ".ui-checklist label{cursor:pointer}.ui-checklist input{flex:none;inline-size:24px;block-size:24px;margin:0;accent-color:var(--ui-accent)}"
    ".ui-gallery{margin:16px 0;overflow-x:auto;overscroll-behavior-x:contain;scroll-snap-type:x proximity;scrollbar-width:thin}.ui-gallery:focus-visible{outline:2px solid var(--ui-accent);outline-offset:-2px}"
    ".ui-gallery>ul{display:flex;gap:16px;margin:0;padding:8px 8px 16px;list-style:none}.ui-gallery>ul>li{display:flex;flex:0 0 min(208px,80%);min-inline-size:0;scroll-snap-align:center}.ui-gallery[data-ui-look~=wide]>ul>li{flex-basis:min(480px,88%)}"
    ".ui-gallery-card{display:flex;flex:1;flex-direction:column;gap:8px;min-width:0;padding:16px;border:thin solid var(--ui-border);border-radius:8px;background:var(--ui-panel);color:inherit;text-decoration:none;overflow-wrap:anywhere}"
    ".ui-gallery-card>small{color:var(--ui-muted)}.ui-gallery-art{font-size:2.5rem;line-height:1.25}.ui-gallery-card>img{inline-size:100%;aspect-ratio:16/9;object-fit:contain}.ui-gallery[data-ui-look~=wide]>ul>li>.ui-gallery-card>img{aspect-ratio:auto;height:auto;max-block-size:80dvh}"
    # üß© a card's blocks: what is wider than the card scrolls in it; the card breaks any word, its tables and code do not
    ".ui-gallery-card>div{min-inline-size:0;overflow-x:auto;overflow-wrap:break-word}.ui-gallery-card>div>:first-child{margin-top:0}.ui-gallery-card>div>:last-child{margin-bottom:0}.ui-gallery-card img{max-inline-size:100%;height:auto}"
    "a.ui-gallery-card:hover,a.ui-gallery-card:focus-visible{border-color:var(--ui-accent)}a.ui-gallery-card>b::after,.ui-gallery-card>b>a::after{content:' ‚Ä∫';content:' ‚Ä∫'/''}"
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
    # üîò both panels say their state; :has() (else, and in print, both stay) keeps the one that holds and drops the word the switch already shows
    ".ui-toggle{margin:16px 0;border:thin solid var(--ui-border);border-radius:8px}.ui-toggle-row{display:flex;flex-wrap:wrap;align-items:center;column-gap:16px;padding:0 16px}"
    ".ui-toggle-row>.ui-switch{min-height:48px;max-inline-size:100%;overflow-wrap:anywhere}.ui-toggle-row>.ui-switch>span{min-inline-size:0}.ui-toggle-row .ui-switch-state{flex:none}.ui-toggle-row>small{min-width:0;padding:8px 0;overflow-wrap:anywhere;color:var(--ui-muted)}"
    ".ui-toggle-panel{padding:0 16px 8px;border-top:thin solid var(--ui-border);overflow-x:auto}.ui-toggle-state{margin:8px 0 0}"
    "@media screen{.ui-toggle:has(>.ui-toggle-row>.ui-switch>:checked)>[data-ui-state=off],.ui-toggle:not(:has(>.ui-toggle-row>.ui-switch>:checked))>[data-ui-state=on],"
    ".ui-toggle:has(>.ui-toggle-row)>.ui-toggle-panel>.ui-toggle-state{display:none}}"
    # üè∑Ô∏è the chips show only where :has() can act on them. A row left out stays in the page, hidden and flat (WebKit loses a counter when display changes), and is not counted: the count, last in the page, is drawn beside the name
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
    # üß≠ nav: one row that scrolls sideways; the page (or place) you are at is bold with a thick edge. sticky keeps it at the top, and a #link's target clear of it
    ".ui-navbar{margin:16px 0;overflow-x:auto;overscroll-behavior-x:contain;scrollbar-width:thin;border:thin solid var(--ui-border);border-radius:8px;background:var(--ui-panel)}.ui-navbar>ul{display:flex;margin:0;padding:0;list-style:none}.ui-navbar li{flex:none}"
    ".ui-navbar a{box-sizing:border-box;display:flex;align-items:center;justify-content:center;gap:8px;min-inline-size:48px;min-block-size:48px;padding:8px 16px;color:inherit;text-decoration:none;white-space:nowrap}"
    ".ui-navbar a[aria-current]{padding-block-end:4px;border-block-end:4px solid var(--ui-accent);font-weight:700;scroll-initial-target:nearest}.ui-navbar a[href]:hover{text-decoration:underline}.ui-navbar a:focus-visible{outline-offset:-4px}"
    ".ui-navbar[data-ui-look~=sticky]{position:sticky;inset-block-start:0;z-index:2}:root:has(.ui-navbar[data-ui-look~=sticky]){scroll-padding-block-start:72px}"
    # ‚ò∞ menu: a popover beside its button (its implicit anchor); a browser without anchor positioning centers it. Half the screen at most, so it fits above or below
    ".ui-button[popovertarget^=ui-menu-]{min-inline-size:48px;min-block-size:48px;padding:8px 16px}.ui-button[popovertarget^=ui-menu-]::after{content:' ‚ñæ';content:' ‚ñæ'/''}"
    ".ui-menu{box-sizing:border-box;inline-size:min(320px,100vw - 32px);max-block-size:calc(50dvh - 40px);overflow:auto;overscroll-behavior:contain;padding:0;color:var(--ui-fg);background:var(--ui-bg);border:thin solid var(--ui-border);border-radius:8px}.ui-menu>.ui-list{margin:0;border:0}"
    "@supports(position-area:block-end){.ui-menu{position-anchor:auto;inset:auto;margin:8px 0;position-area:block-end span-inline-end;position-try-fallbacks:flip-block,flip-inline,flip-block flip-inline,block-end span-all,block-start span-all}}"
    # üìñ pager: the parts before and after in a series, half each; up is a row of its own
    ".ui-series{display:flex;flex-wrap:wrap;gap:8px;margin:24px 0}.ui-series>a{box-sizing:border-box;flex:0 1 calc(50% - 4px);display:flex;flex-direction:column;justify-content:center;min-width:0;min-block-size:48px;padding:8px 16px;border:thin solid var(--ui-border);border-radius:8px;color:inherit;text-decoration:none;overflow-wrap:anywhere}"
    ".ui-series small{color:var(--ui-muted)}.ui-series>a[rel=next]{margin-inline-start:auto;text-align:end}.ui-series>a:not([rel]){flex-basis:100%;text-align:center}.ui-series>a:is(:hover,:focus-visible){border-color:var(--ui-accent);background:var(--ui-panel)}"
    # üîç search: a GET form to another site; it says where the words go before the button
    ".ui-search{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:8px;margin:16px 0}.ui-search>label{display:grid;gap:8px;min-width:0;font-weight:600;overflow-wrap:anywhere}.ui-search>small{grid-area:2/1/auto/-1;color:var(--ui-muted);overflow-wrap:anywhere}"
    ".ui-search .ui-input{box-sizing:border-box;inline-size:100%;min-width:0;min-block-size:48px;font-size:max(1rem,16px);font-weight:400}.ui-search>.ui-button{grid-area:1/2;align-self:end;min-inline-size:48px;min-block-size:48px;padding:8px 16px}"
    ".ui-links[data-ui-look~=buttons]{display:flex;flex-wrap:wrap;gap:8px}.ui-links[data-ui-look~=buttons]>a{display:inline-flex;align-items:center;box-sizing:border-box;max-inline-size:100%;min-block-size:48px;padding:8px 16px;overflow-wrap:anywhere;border:thin solid var(--ui-accent);border-radius:8px;color:inherit;text-decoration:none;font-weight:600}"
    ".ui-links[data-ui-look~=buttons]>a:hover,.ui-links[data-ui-look~=buttons]>a:focus-visible{background:var(--ui-panel);text-decoration:underline}"
    # tabs_css() is in no layer, so what differs from it is !important too
    ".ui-tabs[data-ui-look~=segments]>.ui-tab-row .ui-tab{margin:0 -1px 8px 0!important;border-radius:0!important}.ui-tabs[data-ui-look~=segments]>.ui-tab-row .ui-tab-input:checked+.ui-tab{font-weight:700}"
    # üé® look wins over the block's own ground and edge and over a theme's (a later layer), so it is !important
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
                       # üë£ stepper: where a person is in a process. Done steps show ‚úì, the current one a thick ring and bold text (never colour alone).
                       ".ui-stepper{display:flex;gap:8px;margin:16px 0;padding:0;list-style:none;counter-reset:ui-step}"
                       ".ui-stepper li{flex:1;min-width:0;display:flex;flex-direction:column;align-items:center;gap:8px;text-align:center;overflow-wrap:anywhere;counter-increment:ui-step}"
                       ".ui-stepper li::before{content:counter(ui-step);display:grid;place-items:center;inline-size:32px;block-size:32px;border:thin solid currentColor;border-radius:50%}"
                       ".ui-stepper li[data-state=done]::before{content:'‚úì'}.ui-stepper li[aria-current]{font-weight:700}.ui-stepper li[aria-current]::before{border-width:.25rem}"
                       ".ui-stepper li>small{font-weight:400;color:var(--ui-muted)}"
                       # üìã list: rows of an icon, a text and a small note; a row with href is one link at least 48px tall.
                       ".ui-list{margin:16px 0;padding:0;list-style:none;border:thin solid var(--ui-border);border-radius:8px}"
                       ".ui-list li+li{border-top:thin solid var(--ui-border)}"
                       ".ui-list-row{display:flex;align-items:center;gap:8px;min-block-size:48px;padding:8px 16px;color:inherit;text-decoration:none}"
                       ".ui-list-row>b{display:grid;place-items:center;flex:none;inline-size:32px;block-size:32px;border:thin solid var(--ui-border);border-radius:50%;font-weight:400}"
                       ".ui-list-row>span{flex:1;min-width:0;overflow-wrap:anywhere}.ui-list-row>small{flex:0 1 auto;min-width:0;max-inline-size:50%;overflow-wrap:anywhere;color:var(--ui-muted)}"
                       ".ui-list-row:has(>small):has(>.ui-list-value){flex-wrap:wrap}.ui-list-row:has(>small):has(>.ui-list-value)>span:not(.ui-list-value){flex-basis:50%}"   # üì± three texts: a narrow row takes a second line
                       "a.ui-list-row::after{content:'‚Ä∫'}a.ui-list-row:hover,a.ui-list-row:focus-visible{background:var(--ui-panel)}"
                       ".ui-list-row>.ui-list-value{flex:none;max-inline-size:50%;text-align:end;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}"
                       # üß≠ breadcrumb: the way down to this page, a nav with an ordered list; ‚Ä∫ between the steps, the page itself bold (aria-current) and never a link.
                       ".ui-breadcrumb ol{display:flex;flex-wrap:wrap;column-gap:8px;margin:8px 0;padding:0;list-style:none}"
                       ".ui-breadcrumb li{display:flex;align-items:center;gap:8px;min-width:0;min-block-size:48px;overflow-wrap:anywhere}.ui-breadcrumb a{min-width:0;padding:16px 0}.ui-breadcrumb li+li::before{content:'‚Ä∫';color:var(--ui-muted)}"
                       ".ui-breadcrumb li[aria-current]{font-weight:700}"
                       # ‚≠ê rating: rows of a label, a standard <meter>, stars (decoration) and the value as text, so it reads without CSS.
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
    caption})``, sends screenshots as base64 PNG with ``add([...])`` ‚Äî the browser decodes, fits, zooms and captions
    them on a canvas ‚Äî and reads the GIF back once with ``encodeBase64({colors, maxBytes, comment})``. Screenshots go
    in once each; pixels never come back. BrowserTestKit's ``evidence_gif.py`` is the reference driver."""
    return render_document(trusted_html="<main></main>" + classic_script(js_source("gif.js")), title=title, css="")


GIF_ORDERS = {"forward": "‚ñ∂ È†ÜÂÜçÁîü", "reverse": "‚óÄ ÈÄÜÂÜçÁîü", "pingpong": "üîÅ ÂæÄÂæ©"}


def gif_frame_order(n: int, order: str = "forward") -> list[int]:
    """üîÅ Frame indices for a playback order (#269 idea B): ``forward`` 0‚Ä¶n‚àí1, ``reverse`` n‚àí1‚Ä¶0, ``pingpong`` 0‚Ä¶n‚àí1 and back n‚àí2‚Ä¶1, so a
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
    """üéû Images ‚Üí one looping GIF in the page (``text_labels`` adds words to the icon-only controls): üìÇ pick images, üìê a canvas size (``WxH``, the default ones multiples of 8),
    ‚è± a delay in ms, üè∑ the file name as a caption, üí® a motion-smear transition inside the original delay between different composed frames,
    üîÅ the playback ``order`` (‚ñ∂ forward, ‚óÄ reverse, üîÅ pingpong ‚Äî #269 idea B),
    üëÜ a pointer over every frame (none, a finger emoji, an arrow or a callout with its üí¨ words ‚Äî presets of one overlay ‚Äî or üñº the
    visitor's own picture) at X %, Y % of the picture, ‚ñ∂ make, ‚¨á save (``filename``). gif.js's ``UiGif.bindMaker`` binds it (on
    load, when the page carries gif.js ‚Äî ``gif_maker_document`` does); nothing leaves the browser. Ids are ``{id}-files``,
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
    return (f'<div class="ui-gif-maker" data-ui-gif-maker data-ui-gif-unit="Êûö" data-ui-gif-empty="üìÇ ÁîªÂÉè„ÇíÈÅ∏„Çì„Åß„Åè„Å†„Åï„ÅÑ"'
            ' data-ui-gif-pointer-empty="üñº Êåá„ÅóÁ§∫„ÅôÁîªÂÉè„ÇíÈÅ∏„Çì„Åß„Åè„Å†„Åï„ÅÑ">'
            '<div class="ui-grid" data-ui-gif-workspace><section aria-label="ÁîªÂÉè„Å®ÁîüÊàêÊù°‰ª∂" data-ui-gif-controls style="min-width:0">'
            f'<div class="ui-studio-row"><label style="min-width:0;max-width:100%">{label("üìÇ", "ÁîªÂÉè")} <input id="{key}-files" data-ui-gif="files" data-chrome-io="üñº ÁîªÂÉè" type="file" accept="image/*" multiple style="max-width:{"100%" if text_labels else "calc(100% - 2em)"}"></label></div>'
            f'<div class="ui-studio-row"><label>{label("üìê", "„Çµ„Ç§„Ç∫")} <select id="{key}-size" data-ui-gif="size">' + "".join(option(s, s.replace("x", "√ó") + " px", s == size) for s in sizes)
            + f'</select></label> <label>{label("‚è±", "ÈñìÈöî")} <select id="{key}-delay" data-ui-gif="delay">' + "".join(option(d, f"{d} ms", d == delay) for d in delays)
            + f'</select></label> <label>üè∑ <input id="{key}-names" data-ui-gif="names" type="checkbox"> „Éï„Ç°„Ç§„É´Âêç</label>'
            f' <label>üí® <input id="{key}-smear" data-ui-gif="smear" type="checkbox"{" checked" if smear else ""}> „Çπ„Éü„Ç¢</label></div>'
            f'<div class="ui-studio-row"><label>{label("üîÅ", "ÂÜçÁîüÈ†Ü")} <select id="{key}-order" data-ui-gif="order">' + "".join(option(o, GIF_ORDERS[o], o == order) for o in GIF_ORDERS)
            + f'</select></label> <label>{label("üëÜ", "„Éù„Ç§„É≥„Çø")} <select id="{key}-pointer" data-ui-gif="pointer">'
            + "".join(option(k, v, k == "none") for k, v in (("none", "„Å™„Åó"), ("finger", "üëÜ Êåá"), ("arrow", "‚Üñ Áü¢Âç∞"), ("callout", "üí¨ Âêπ„ÅçÂá∫„Åó"), ("custom", "üñº ÁîªÂÉè")))
            + f'</select></label> <label>{label("X", "Ê®™‰ΩçÁΩÆ")} <input id="{key}-pointer-x" data-ui-gif="pointer-x" type="number" min="0" max="100" value="50" style="width:5em"> %</label>'
            f' <label>{label("Y", "Á∏¶‰ΩçÁΩÆ")} <input id="{key}-pointer-y" data-ui-gif="pointer-y" type="number" min="0" max="100" value="50" style="width:5em"> %</label>'
            f' <label>{label("üí¨", "Âêπ„ÅçÂá∫„Åó")} <input id="{key}-pointer-label" data-ui-gif="pointer-label" type="text" maxlength="40" value="„Åì„Åì" style="width:8em"></label>'
            f' <label style="min-width:0;max-width:100%">{label("üñº", "„Éù„Ç§„É≥„ÇøÁîªÂÉè")} <input id="{key}-pointer-file" data-ui-gif="pointer-file" data-chrome-io="üëÜ „Éù„Ç§„É≥„ÇøÁîªÂÉè" type="file" accept="image/*" style="max-width:{"100%" if text_labels else "calc(100% - 2em)"}"></label></div></section>'
            '<section aria-label="ÁîüÊàêÁµêÊûú" data-ui-gif-result style="min-width:0">'
            f'<div class="ui-studio-row"><button id="{key}-make" data-ui-gif="make" type="button" class="ui-button">‚ñ∂ „Å§„Åè„Çã</button> '
            f'<a id="{key}-save" data-ui-gif="save" data-chrome-io="üéû GIF" class="ui-button" download="{escape(filename, quote=True)}" hidden>‚¨á ‰øùÂ≠ò</a> '
            f'<span id="{key}-status" data-ui-gif="status" role="status"></span></div>'
            f'<img id="{key}-preview" data-ui-gif="preview" alt="üéû „Åß„Åç„Åü GIF" hidden style="max-width:100%;height:auto"></section></div></div>')


def gif_maker_document(*, title: str = "üéû GIFÂ∑•Êàø", intro: str = "üñº ÁîªÂÉè„ÇíÈÅ∏„Å∂ ‚Üí ‚ñ∂ „Å§„Åè„Çã ‚Üí ‚¨á ‰øùÂ≠ò„ÄÇÁ´ØÊú´„ÅÆ‰∏≠„Å†„Åë„Åß‰Ωú„Çä„ÄÅÁîªÂÉè„ÅØ„Å©„Åì„Å´„ÇÇÈÄÅ„Çâ„Åö„ÄÅÊÆã„Åó„ÇÇ„Åó„Å™„ÅÑ„ÄÇ",
                       css: str | None = None, **maker: Any) -> str:
    """üéû A page of one ``gif_maker_html`` (``maker`` are its options) with gif.js; ``css`` defaults to ``bundled_css()``."""
    body = (f'<main class="ui-page"><h1 class="ui-title">{escape(title)}</h1>'
            + (f'<p class="ui-muted">{escape(intro)}</p>' if intro else "")
            + gif_maker_html(**maker) + "</main>" + classic_script(js_source("gif.js")))
    return render_document(trusted_html=body, title=title, css=bundled_css() if css is None else css)


def home_label(page: str, label: str, *, icon: str | None = None, touch_icon: str | None = None) -> str:
    """üì± Name a page's home-screen shortcut ``label`` (iOS reads apple-mobile-web-app-title, Chrome application-name): a long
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
    """üõë Caller-authored CSS goes into a style element as is, so an HTML raw-text terminator is refused, not escaped (#602: the one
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
    üè∑ ``description`` (what the page says of itself) is its ``<meta name="description">`` and, with the title, its Open Graph card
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
    css = _css_once(_refuse_style_end(css))                                    # üßπ a sheet the caller joined twice (tabs_css() and a fragment's) once (#689)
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
    """üè∑Ô∏è The flat Pages build metadata assembled from gh_identity observations: ``version``, ``sha``, ``shortSha``,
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
    """üè∑Ô∏è ``build_meta()`` as one ``<p id="build-meta" class="ui-muted">`` line: Version ¬∑ Commit (linked when
    ``commitUrl`` is set, full SHA as its title) ¬∑ ref ¬∑ committedAt ¬∑ subject ¬∑ ``(dirty)`` / ``(dirty unknown)``."""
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
    return f'<p id="build-meta" class="ui-muted">{" ¬∑ ".join(parts)}</p>'


def _element_id(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", value):
        raise ValueError("element id must be an ASCII identifier")
    return value


def highlight_html(text: str, phrases: Sequence[str] = (), *, tone: str = "accent", shape: str = "marker") -> str:
    """üñçÔ∏è Text with its key phrases under a marker pen (#269 ÊäïÁ®ø3-12): each occurrence of each phrase (case as written, the longest
    first, never overlapping) becomes ``<mark class="ui-highlight">``; with no phrases the whole text is marked. The text is escaped.
    highlight.css mixes the theme's accent (``tone="warn"``: ``--ui-danger``) into the background, so the words keep the theme's
    text colour and contrast, a marker broken over two lines is drawn on both, and forced-colors mode uses Mark/MarkText. ``shape="circle"``
    (‚úçÔ∏è an annotation) draws a still oval line around each phrase instead of the marker, in the same colour, on each line it breaks over. No script, no motion."""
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
    # ‚úçÔ∏è the circle: an oval line, no fill (the text keeps the page's background), on every line a phrase breaks over
    ".ui-highlight[data-ui-shape=circle]{background:transparent;padding:0 .35em;border:2px solid var(--ui-accent);border-radius:50%}"
    ".ui-highlight[data-ui-shape=circle][data-ui-tone=warn]{border-color:var(--ui-danger)}"
    "@media(forced-colors:active){.ui-highlight{background:Mark;color:MarkText}.ui-highlight[data-ui-shape=circle]{background:Canvas;color:CanvasText;"
    "border-color:Highlight}}}\n")


# --- ‚úçÔ∏è Still annotations (#269 Ê≥®Èáà): a leader line to a short note, corner brackets around a part, a still arrow; the circle is highlight_html(shape="circle") ---
# All in the flow of the page (nothing laid over other content, so nothing takes a tap meant for it); the drawn parts are aria-hidden and
# pointer-events:none, and the words (the note, an arrow's label) are ordinary text a screen reader reads. No script and no motion.
ANNOTATION_SIDES = ("right", "left", "above", "below")
ARROW_DIRECTIONS = {"right": 0, "down": 90, "left": 180, "up": 270}


def leader_html(trusted_html: str, note: str, *, side: str = "right", id: str | None = None) -> str:
    """‚úçÔ∏è A leader line from a part of the page (``trusted_html``, the caller's markup) to a short ``note`` on ``side`` (right, left, above or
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
    """‚úçÔ∏è Corner brackets („Åã„ÅéÊã¨Âºß) at the four corners of a part (``trusted_html``): drawn as the box's own background, so there is no element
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
    """‚úçÔ∏è A still arrow pointing ``direction`` (right, down, left or up): an aria-hidden SVG in the accent colour, with ``label`` (escaped) as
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


def count_badge_html(icon: str, count: int, *, label: str, id: str | None = None, name: str = "{label}„ÄÅ{count}‰ª∂") -> str:
    """üîî An icon with a count on it (#269 ÊäïÁ®ø 2-13): the count is written as given (never rounded or capped). The accessible
    name comes from ``name`` (default ``{label}„ÄÅ{count}‰ª∂``), so a screen reader hears how many; the icon is aria-hidden. CSS only."""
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

def revision_html(old: str, new: str, *, old_label: str = "Êóß", new_label: str = "Êñ∞", id: str | None = None) -> str:
    """‚úèÔ∏è The old value struck through and the new value beside it (#269 ÊäïÁ®ø 3-17): a ``<del>`` and an ``<ins>``. A visually hidden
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


# --- Tool-screen patterns (Á§æÂÜÖ„ÉÑ„Éº„É´„ÅÆÁîªÈù¢„ÅÆÂûã): named layouts from existing parts -----------------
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


def kanban_html(columns: Sequence[Any], *, id: str | None = None, label: str = "„Ç´„É≥„Éê„É≥") -> str:
    """üóÇ Columns of status cards (pattern 1). Each column is ``{id, title, items:[{id, title, meta?}]}``.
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


def gantt_html(rows: Sequence[Any], *, start: str, end: str, id: str | None = None, label: str = "„Ç¨„É≥„Éà„ÉÅ„É£„Éº„Éà",
               ticks: Sequence[str] = ()) -> str:
    """üìä Schedule bars across a date range (pattern 2). Each row is ``{id, title, start, end, status?}`` with ISO dates.

    The chart and each bar use **inclusive calendar days** (``start``/``end`` both count): a same-day bar is one day
    wide, and a bar on the chart's last day ends at the final grid line. Native CSS Grid ‚Äî not a plotting engine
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
                    f'<div class="ui-gantt-track" role="img" aria-label="{escape(a)} ‚Äì {escape(b)}">'
                    f'<span class="ui-gantt-bar" style="grid-column:{first_line}/{last_line}"></span></div></div>')
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    return (f'<div class="ui-gantt" data-ui-tool-screen="gantt"{identity} style="--ui-gantt-days:{days}" aria-label="{escape(_tool_text(label, "gantt label"), quote=True)}">'
            f'<div class="ui-gantt-axis" aria-hidden="true"><span class="ui-gantt-label"></span><div class="ui-gantt-ticks">{head}</div></div>'
            + "".join(body) + "</div>")


def calendar_month_html(year: int, month: int, events: Sequence[Any] = (), *, id: str | None = None,
                        label: str | None = None, weekdays: Sequence[str] = ("Êúà", "ÁÅ´", "Ê∞¥", "Êú®", "Èáë", "Âúü", "Êó•")) -> str:
    """üìÖ A month grid with day events (pattern 3). Each event is ``{day, title, id?}`` (day 1..31). Adding schedules is the consumer's."""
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
    title = label if label is not None else f"{year}Âπ¥{month}Êúà"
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


def activity_timeline_html(entries: Sequence[Any], *, id: str | None = None, label: str = "„Çø„Ç§„É†„É©„Ç§„É≥") -> str:
    """üìú Newest-first project events (pattern 4). Each entry is ``{id, when, title, detail?}``. Distinct from the zoned ``timeline_document``."""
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


def master_detail_html(items: Sequence[Any], *, id: str, selected: str | None = None, list_label: str = "‰∏ÄË¶ß",
                       empty: str = "Ê°à‰ª∂„ÇíÈÅ∏„Å∂„Å®Ë©≥Á¥∞„Åå„Åì„Åì„Å´Âá∫„Åæ„Åô") -> str:
    """‚ó´ List left, details right (pattern 5). Each item is ``{id, title, facts: [[label, value], ...]``, summary?}``.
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
    """üñä A table whose cells may be draft fields (pattern 6). A cell is text, or ``{draft, label, value?, type?, options?}``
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


def inbox_html(items: Sequence[Any], *, id: str | None = None, label: str = "ÊâøË™çÂæÖ„Å°",
               approve_label: str = "ÊâøË™ç", reject_label: str = "Â∑ÆÊàª") -> str:
    """üì• Approval queue with on-the-spot actions (pattern 7). Each item is ``{id, title, meta?, by?}``.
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
        meta = f'<p class="ui-muted">{" ¬∑ ".join(bits)}</p>' if bits else ""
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


def wizard_html(steps: Sequence[Any], *, id: str, current: int = 0, next_label: str = "Ê¨°„Å∏") -> str:
    """üßô Multi-step registration (pattern 8). Each step is ``{title, html}`` (trusted host HTML for the step body).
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
            f'<div class="ui-wizard-marks" aria-label="ÊâãÈ†Ü">{"".join(markers)}</div>'
            + "".join(panels) + "</div>")


def dashboard_html(stats: Sequence[Any], *, id: str | None = None, label: str = "„ÉÄ„ÉÉ„Ç∑„É•„Éú„Éº„Éâ",
                   trusted_html: str = "") -> str:
    """üìà Opening overview (pattern 9): ``stat_tiles`` plus optional trusted host HTML (a table, a figure from DRAgoWing)."""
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
    """üè∑Ô∏è Checkbox facets with counts (pattern 10 companion). Each option is ``value``, ``(value, label)`` or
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


def bulk_html(headers: Sequence[str], rows: Sequence[Any], *, id: str, action_label: str = "ÊãÖÂΩì„ÇíÂ§âÊõ¥",
              selected_label: str = "‰ª∂ÈÅ∏Êäû", caption: str | None = None) -> str:
    """‚òëÔ∏è Multi-select rows with a bulk action bar (pattern 11). Each row is ``{id, cells: [...]}``.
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
                 f'data-ui-row="{escape(rid, quote=True)}" aria-label="ÈÅ∏Êäû">')
        body.append([check, *[escape("" if c is None else str(c)) for c in cells]])
    table_html_body = table(("ÈÅ∏Êäû", *[str(h) for h in headers]), body, caption=caption, id=f"{key}-table",
                            trusted_html=True, row_ids=tuple(order))
    return (f'<div class="ui-bulk" data-ui-tool-screen="bulk" id="{key}">{table_html_body}'
            f'<div class="ui-bulk-bar" role="status">'
            f'<span class="ui-bulk-count"><span class="ui-bulk-n" aria-hidden="true"></span>'
            f'{escape(_tool_text(selected_label, "selected label", limit=40))}</span>'
            f'<button class="ui-button" type="button" data-ui-bulk-act="{escape(_tool_text(action_label, "action label", limit=40), quote=True)}">'
            f'{escape(_tool_text(action_label, "action label", limit=40))}</button></div></div>')


def history_html(entries: Sequence[Any], *, id: str | None = None, label: str = "Â§âÊõ¥Â±•Ê≠¥") -> str:
    """üïë Who changed what, with before ‚Üí after (pattern 12). Each entry is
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
    "kanban": lambda spec: kanban_html(spec["columns"], id=spec.get("id"), label=spec.get("label", "„Ç´„É≥„Éê„É≥")),
    "gantt": lambda spec: gantt_html(spec["rows"], start=spec["start"], end=spec["end"], id=spec.get("id"),
                                     label=spec.get("label", "„Ç¨„É≥„Éà„ÉÅ„É£„Éº„Éà"), ticks=spec.get("ticks", ())),
    "calendar": lambda spec: calendar_month_html(spec["year"], spec["month"], spec.get("events", ()), id=spec.get("id"),
                                                 label=spec.get("label"), weekdays=spec.get("weekdays", ("Êúà", "ÁÅ´", "Ê∞¥", "Êú®", "Èáë", "Âúü", "Êó•"))),
    "timeline": lambda spec: activity_timeline_html(spec["entries"], id=spec.get("id"), label=spec.get("label", "„Çø„Ç§„É†„É©„Ç§„É≥")),
    "master-detail": lambda spec: master_detail_html(spec["items"], id=spec["id"], selected=spec.get("selected"),
                                                     list_label=spec.get("list_label", "‰∏ÄË¶ß"), empty=spec.get("empty", "Ê°à‰ª∂„ÇíÈÅ∏„Å∂„Å®Ë©≥Á¥∞„Åå„Åì„Åì„Å´Âá∫„Åæ„Åô")),
    "inline-table": lambda spec: inline_table_html(spec["headers"], spec["rows"], id=spec["id"], caption=spec.get("caption")),
    "inbox": lambda spec: inbox_html(spec["items"], id=spec.get("id"), label=spec.get("label", "ÊâøË™çÂæÖ„Å°"),
                                     approve_label=spec.get("approve_label", "ÊâøË™ç"), reject_label=spec.get("reject_label", "Â∑ÆÊàª")),
    "wizard": lambda spec: wizard_html(spec["steps"], id=spec["id"], current=spec.get("current", 0),
                                       next_label=spec.get("next_label", "Ê¨°„Å∏")),
    "dashboard": lambda spec: dashboard_html(spec["stats"], id=spec.get("id"), label=spec.get("label", "„ÉÄ„ÉÉ„Ç∑„É•„Éú„Éº„Éâ"),
                                             trusted_html=spec.get("html", "")),
    "facets": lambda spec: (facet_checks(spec["target"], spec["key"], spec["options"], id=spec["id"], label=spec["label"])
                            + (spec["list_html"] if isinstance(spec.get("list_html"), str) else "")),
    "bulk": lambda spec: bulk_html(spec["headers"], spec["rows"], id=spec["id"], action_label=spec.get("action_label", "ÊãÖÂΩì„ÇíÂ§âÊõ¥"),
                                   selected_label=spec.get("selected_label", "‰ª∂ÈÅ∏Êäû"), caption=spec.get("caption")),
    "history": lambda spec: history_html(spec["entries"], id=spec.get("id"), label=spec.get("label", "Â§âÊõ¥Â±•Ê≠¥")),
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
    return {"id": key, "title": _spec_text(spec.get("title", "ÊºîÁøí"), "study title", limit=200, required=True),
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
        example = ('<div class="ui-study-example"><strong>ÂÖ∑‰Ωì‰æã</strong>'
                   + _study_paragraphs(q["example"]) + '</div>') if "example" in q else ""
        formula = f'<p class="ui-study-formula">{escape(q["formula"])}</p>' if "formula" in q else ""
        hint = ('<details><summary>„Éí„É≥„Éà</summary>' + _study_paragraphs(q["hint"]) + '</details>') if "hint" in q else ""
        choices = "".join(f'<label class="ui-study-choice"><input type="radio" name="{ident}" value="{j}">'
                          f'<span>{chr(65+j)}. {escape(c)}</span></label>' for j, c in enumerate(q["choices"]))
        bound = ('<div class="ui-study-bound"><strong>Â§ßÂ∞è„Éª‰∏ä‰∏ãÈôê</strong>'
                 + _study_paragraphs(q["bound"]) + '</div>') if "bound" in q else ""
        cards.append(f'<article class="ui-card ui-study-card" data-study-answer="{q["answer"]}">'
                     f'{example}{formula}<fieldset><legend>{i}. {escape(q["question"])}</legend>'
                     f'{hint}{choices}</fieldset><p data-study-result role="status" hidden></p>'
                     f'<details data-study-solution><summary>Ê≠£Ëß£„ÉªËß£Ë™¨</summary>'
                     f'<p><strong>Ê≠£Ëß£: {chr(65+q["answer"])}. {escape(q["choices"][q["answer"]])}</strong></p>'
                     f'{_study_paragraphs(q["explain"])}{bound}</details></article>')
    gauge = progress_html("ÂõûÁ≠îÊ∏à„Åø", id=key + "-progress", value=0, maximum=len(cards))
    pages = -(-len(cards) // data["page_size"])
    navigation = ""
    if pages > 1:
        pager = pager_html(pages, variant="slider", label="ÂïèÈ°å„ÅÆÁßªÂãï",
                           words={"page": "Ë°®Á§∫ÁØÑÂõ≤"}, id=key + "-pager")
        navigation = '<div data-study-nav hidden>' + pager + '</div>'
    return (f'<section class="ui-study ui-panel" id="{key}" data-ui-study data-study-page-size="{data["page_size"]}" aria-labelledby="{key}-title">'
            f'<h2 id="{key}-title">{escape(data["title"])}</h2>'
            f'<div data-study-controls hidden>{gauge}<button type="button" data-study-grade>Êé°ÁÇπ</button>'
            '<label><input type="checkbox" data-study-wrong disabled> Ë™§Á≠î„ÅÆ„Åø</label>'
            '<p data-study-score role="status"></p></div>' + "".join(cards)
            + '<p data-study-empty hidden role="status">Ë°®Á§∫„Åô„ÇãÂïèÈ°å„ÅØ„ÅÇ„Çä„Åæ„Åõ„Çì„ÄÇ</p>'
            + navigation + '<p class="ui-muted">„Åì„ÅÆÊºîÁøí„Åß„ÅÆÊ≠£Ëß£„ÅØÁøíÂæóÁ¢∫ÂÆö„ÇíÊÑèÂë≥„Åó„Åæ„Åõ„Çì„ÄÇ</p></section>')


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
        out.textContent=state==="correct"?"Ê≠£Ëß£":state==="wrong"?"‰∏çÊ≠£Ëß£":"Êú™ÂõûÁ≠î";out.hidden=false;
        if(value)card.querySelector("[data-study-solution]").open=true;
      }
      score.textContent=correct+" / "+cards.length+" Ê≠£Ëß£„ÉªË™§Á≠î "+missed+"„ÉªÊú™ÂõûÁ≠î "+unanswered;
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
_MODE_PANEL_LABELS = {"simulation": "„Ç∑„Éü„É•„É¨„Éº„Ç∑„Éß„É≥", "explanation": "Ëß£Ë™¨", "quiz": "„ÇØ„Ç§„Ç∫"}


def mode_panels_html(panels: Any, *, id: str, labels: Mapping[str, str] | None = None) -> str:
    """üóÇÔ∏è One region that mounts simulation, explanation and quiz as radio tabs (no script).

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


_JS["quiz.js"] = r"""// Quiz sessions: one item at a time, immediate grading, staged hints, score and retry.
export function bindQuiz(root=document){
  const sets=[...(root.matches?.("[data-ui-quiz]")?[root]:[]),...root.querySelectorAll("[data-ui-quiz]")];
  for(const set of sets){
    if(set.hasAttribute("data-quiz-mounted"))continue;
    set.setAttribute("data-quiz-mounted","");
    const cards=[...set.querySelectorAll(".ui-quiz-card")],controls=set.querySelector("[data-quiz-controls]");
    const summary=set.querySelector("[data-quiz-summary]"),score=set.querySelector("[data-quiz-score]");
    const place=set.querySelector("[data-quiz-place]"),retry=set.querySelector("[data-quiz-retry]");
    const retryWrong=set.querySelector("[data-quiz-retry-wrong]");
    let order=cards.map((_,i)=>i),at=0,correct=0,answered=0;
    const card=()=>cards[order[at]];
    // The host owns interactive content in the separate explanation slot.
    const answerFields=item=>item.querySelector(":scope > fieldset");
    const show=()=>{
      for(const item of cards)item.hidden=true;
      summary.hidden=true;
      const current=card();current.hidden=false;
      place.textContent=(at+1)+" / "+order.length;
      setProgress(set.querySelector("[data-ui-progress]"),answered,order.length);
    };
    const resetCard=item=>{
      delete item.dataset.quizState;delete item.dataset.quizHint;
      item.querySelector("[data-quiz-feedback]").hidden=true;
      item.querySelector("[data-quiz-explain]").hidden=true;
      item.querySelector("[data-quiz-static]").hidden=true;
      answerFields(item).querySelectorAll("input").forEach(input=>{input.disabled=false;if(input.type==="radio"||input.type==="checkbox")input.checked=false;else input.value=""});
      item.querySelectorAll("[data-quiz-hint-text]").forEach(node=>node.hidden=true);
      item.querySelectorAll("[data-quiz-hint-static]").forEach(node=>node.hidden=true);
      const hint=item.querySelector("[data-quiz-hint]");if(hint){hint.hidden=false;hint.disabled=false}
      const submit=item.querySelector("[data-quiz-submit]");submit.hidden=false;submit.disabled=false;submit.textContent=at===order.length-1&&item===card()?"ÁµêÊûú":"ÂõûÁ≠î";
    };
    const grade=item=>{
      if(item.dataset.quizState)return;
      const kind=item.dataset.quizKind,fields=answerFields(item);let ok=false,given=null,shown=item.dataset.quizAnswer;
      if(kind==="choice"){
        const picked=fields.querySelector("input[type=radio]:checked");if(!picked)return;
        given=Number(picked.value);ok=picked.value===item.dataset.quizAnswer;
        shown=fields.querySelectorAll(".ui-quiz-choice span")[Number(item.dataset.quizAnswer)].textContent;
      }else if(kind==="multi"){
        given=[...fields.querySelectorAll("input[type=checkbox]:checked")].map(input=>Number(input.value)).sort((a,b)=>a-b);
        if(!given.length)return;
        const expected=JSON.parse(item.dataset.quizAnswer);
        ok=given.length===expected.length&&given.every((value,i)=>value===expected[i]);
        shown=expected.map(i=>fields.querySelectorAll(".ui-quiz-choice span")[i].textContent).join(" / ");
      }else if(kind==="text"){
        given=fields.querySelector("[data-quiz-text]").value;if(given==="")return;
        const expected=JSON.parse(item.dataset.quizAnswer);
        ok=expected.includes(given);shown=expected.join(" / ");
      }else{
        const field=fields.querySelector("[data-quiz-number]"),value=field.value.trim();
        if(value===""||!Number.isFinite(Number(value)))return;
        given=Number(value);ok=Math.abs(given-Number(item.dataset.quizAnswer))<=Number(item.dataset.quizTolerance||0);
      }
      item.dataset.quizState=ok?"correct":"wrong";
      answered++;if(ok)correct++;
      const out=item.querySelector("[data-quiz-feedback]");
      out.textContent=ok?"Ê≠£Ëß£":"‰∏çÊ≠£Ëß£„ÄÇÊ≠£Ëß£: "+shown;
      out.hidden=false;item.querySelector("[data-quiz-explain]").hidden=false;
      fields.querySelectorAll("input").forEach(input=>input.disabled=true);
      const submit=item.querySelector("[data-quiz-submit]");
      submit.textContent=at===order.length-1?"ÁµêÊûú":"Ê¨°„Å∏";
      setProgress(set.querySelector("[data-ui-progress]"),answered,order.length);
      item.dispatchEvent(new CustomEvent("ui-quiz-answered",{bubbles:true,detail:{
        id:set.id.slice("ui-quiz-".length),index:cards.indexOf(item),kind,given,correct:ok,model:item.dataset.quizModel||null}}));
    };
    const finish=()=>{
      for(const item of cards)item.hidden=true;
      summary.hidden=false;
      score.textContent=correct+" / "+order.length+" Ê≠£Ëß£";
      retryWrong.hidden=!cards.some(item=>item.dataset.quizState==="wrong");
      set.dispatchEvent(new CustomEvent("ui-quiz-complete",{bubbles:true,detail:{
        id:set.id.slice("ui-quiz-".length),correct,total:order.length,
        answers:cards.map((item,index)=>({index,state:item.dataset.quizState||"unanswered"}))}}));
    };
    const start=(indexes)=>{
      order=indexes;at=0;correct=0;answered=0;
      for(const item of cards)resetCard(item);
      show();
    };
    set.addEventListener("click",event=>{
      const item=event.target.closest(".ui-quiz-card");
      if(event.target.matches("[data-quiz-hint]")&&item){
        const next=Number(item.dataset.quizHint||0)+1,text=item.querySelector('[data-quiz-hint-text="'+next+'"]');
        if(!text)return;text.hidden=false;item.dataset.quizHint=String(next);
        if(!item.querySelector('[data-quiz-hint-text="'+(next+1)+'"]'))event.target.disabled=true;
        return;
      }
      if(event.target.matches("[data-quiz-submit]")&&item){
        if(!item.dataset.quizState){grade(item);return}
        if(at===order.length-1){finish();return}
        at++;show();resetCard(card());
        return;
      }
      if(event.target===retry)start(cards.map((_,i)=>i));
      if(event.target===retryWrong)start(cards.map((item,i)=>item.dataset.quizState==="wrong"?i:null).filter(i=>i!==null));
    });
    controls.hidden=false;
    for(const item of cards){item.querySelector("[data-quiz-static]").hidden=true;item.querySelector("[data-quiz-submit]").hidden=false;
      const hint=item.querySelector("[data-quiz-hint]");if(hint)hint.hidden=false;
      item.querySelectorAll("[data-quiz-hint-static]").forEach(node=>node.hidden=true)}
    start(cards.map((_,i)=>i));
  }
  return sets;
}
if(typeof document!=="undefined"){bindQuiz();document.addEventListener("ui-view",()=>bindQuiz())}
"""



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
    """Active track ID ‚Üí clip ID at one supplied time. Gaps and the exclusive end are empty."""
    return _media_active(media_timeline_spec(tracks, duration_us=duration_us), position_us)


def media_audio_track(notes: Any, *, id: str = "audio", label: str = "Èü≥Á¨¶") -> dict:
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
                      id: str = "video", label: str = "Êò†ÂÉè") -> dict:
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
                        label: str = "„Çø„Ç§„É†„É©„Ç§„É≥") -> str:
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
            description = f"{text}: {sec(start)}‚Äì{sec(start + length)} s"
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
# üóÇÔ∏è tabs: CSS-only radio tabs (no script), up to this many per block; page_document adds the rules below.
_TABS_MAX = 8
_TABS_CSS = (".ui-tabs{margin:var(--ui-space) 0}"
             # ‚ÜîÔ∏è the heads: one row that scrolls sideways; contain: its width never widens the page round it. A picked label is the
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
             # üîΩ look: select. Its panels carry their names, read where they are all shown: on paper, or without :has()
             ".ui-tab-row>select{box-sizing:border-box;min-inline-size:0;max-inline-size:100%;min-block-size:48px;padding:8px 16px;font:inherit;color:var(--ui-fg);"
             "background:var(--ui-panel);border:1px solid var(--ui-accent);border-radius:var(--ui-radius);cursor:pointer}.ui-tab-row>select:focus-visible{outline:2px solid var(--ui-accent);outline-offset:-2px}"
             ".ui-tabs>label.ui-tab-row{display:none}.ui-tab-panel[data-ui-tab]::before{content:attr(data-ui-tab);display:block;margin-block:16px 8px;font-weight:700}"
             "@supports selector(:has(*)){.ui-tab-panel{display:none}"
             "@media not print{.ui-tabs>label.ui-tab-row{display:flex;align-items:center;gap:8px;margin-block-end:8px}.ui-tab-panel[data-ui-tab]::before{content:none}}}"
             + "".join(f".ui-tabs:has(>.ui-tab-row>span:nth-child({k})>.ui-tab-input:checked,>.ui-tab-row>select>option:nth-child({k}):checked)>.ui-tab-panel:nth-child({k + 1}){{display:block}}" for k in range(1, _TABS_MAX + 1))
             + "@media print{.ui-tab-row{overflow:visible;white-space:normal}.ui-tab-panel[data-ui-tab]{display:block}}")


def tabs_css() -> str:
    """üóÇÔ∏è The rules ``tabs_html`` needs (radio tabs, up to 8 per group): for a page that does not load them with ``page_document``."""
    return _TABS_CSS


def tabs_html(tabs: Any, *, id: str) -> str:
    """üóÇÔ∏è Tabs with no script: ``tabs`` lists 2..8 ``(label, trusted_html)``, the first shown; ``id`` (1..40 of a-z, 0-9, -) names the group.
    The labels stay on one row, which scrolls sideways when they are wider than the page; the picked or focused one comes into view.
    Radio inputs and labels, so the keyboard and a page without JavaScript both work; the rules are ``tabs_css()`` (or ``component_parts("tabs", ‚Ä¶)``).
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
        heads = (f'<label class="ui-tab-row"><span aria-hidden="true">üóÇÔ∏è</span><select id="{name}" aria-label="{escape(select, quote=True)}" autocomplete="off">'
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
    from pswlib.round_face import round_face_html   # üôÇ #711 Phase 3: the round face lives in pswlib/round_face.py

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
    label = _spec_text(block.get("label", "ÊâãÈ†Ü"), "stepper label", limit=100, required=True)
    return (f'<ol class="ui-stepper" aria-label="{escape(label, quote=True)}">' + "".join(
        "<li" + (' data-state="done"' if n < current else ' aria-current="step"' if n == current else "") + ">"
        + escape(step)
        + ('<span class="ui-visually-hidden">ÔºàÊ∏àÔºâ</span>' if n < current else "")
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


_BLOCK_LOOKS = {"clear", "strong", "shadow"}   # ü™ü a see-through ground, a thick accent edge, a shadow: any box-like block, in any mix


def _block_look(block: Mapping[str, Any], *own: str) -> str:
    """üé® ``look`` (words with spaces between) as the attribute parts.css reads; ``own`` are a kind's further words."""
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


# üñçÔ∏è How a block's sentences are written: the host's inline Markdown (``page_fence_html(source, inline=‚Ä¶)``), else plain text.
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
    """üè∑Ô∏è Chips that narrow the rows below by tag, by CSS alone: nothing chosen shows all, several show any of them, and ``one: true``
    makes them radios after „Åô„Åπ„Å¶. CSS counts the rows still shown (out of all) and shows ü≥à when the chosen tags have no row; when
    every tag has a row that can't happen, so there is no ü≥à then. For the tags of one short list written in a page or a fence. Rows
    filtered by typed words, by a status, by several keys at once or built by a script are ``data-ui-filter``'s (``facet_filter``, ``tool-screen``)."""
    label = _spec_text(block.get("label", "Áµû„ÇäËæº„Åø"), "filter label", limit=100, required=True)
    tags, rows = _filter_rows(block)
    one, used = _row_flag(block, "one"), {tag for _, own in rows for tag in own}
    kind = f'type="radio" name="ui-filter-{_block_id(block)}"' if one else 'type="checkbox"'
    chips = "".join(f'<label><input {kind} value="{n}"{" checked" if n == 0 else "" if tag in used else " data-ui-none"}>{escape(tag)}</label>'
                    for n, tag in enumerate(["„Åô„Åπ„Å¶", *tags] if one else tags, 0 if one else 1))
    items = "".join(_list_row(row, f' data-ui-tags="{" ".join(str(tags.index(tag) + 1) for tag in own)}"') for row, own in rows)
    name = escape(label, quote=True)
    return (f'<div class="ui-filter"><p class="ui-filter-head"><b>{escape(label)}</b></p>'
            f'<div class="ui-filter-chips" role="{"radiogroup" if one else "group"}" aria-label="{name}">{chips}</div>'
            f'<ul class="ui-list" aria-label="{name}"{_block_look(block)}>{items}</ul>'
            + ("" if used.issuperset(tags) else '<p class="ui-filter-none"><span aria-hidden="true">üà≥</span> Ë©≤ÂΩì„Å™„Åó</p>')
            + f'<p class="ui-filter-count"> / {len(rows)}</p></div>')


def _page_checklist_block(block: Mapping[str, Any]) -> str:
    """‚òëÔ∏è Native checkboxes a reader can tick. CSS counts them (``Ê∏à 1 / 3``); nothing is stored or sent."""
    title = _spec_text(block.get("title", "„ÉÅ„Çß„ÉÉ„ÇØ„É™„Çπ„Éà"), "checklist title", limit=100, required=True)
    rows = "".join(f'<li><label class="ui-list-row"><input type="checkbox"{" checked" if _row_flag(row, "checked") else ""}>'
                   f'{_row_text(row, "text", "span")}{_row_text(row, "note", "small")}</label></li>'
                   for row in _block_rows(block, ("text", "checked", "note")))
    return (f'<div class="ui-checklist"><p class="ui-checklist-head"><b>{escape(title)}</b></p>'
            f'<ul class="ui-list" aria-label="{escape(title, quote=True)}"{_block_look(block)}>{rows}</ul></div>')


def _page_gallery_block(block: Mapping[str, Any], inside: Any) -> str:
    """üñº Cards in one row that scrolls sideways (scroll-snap, no script); a card with ``href`` is one link. A card may hold
    ``blocks``, so real parts sit in it: then its ``href`` is on the title alone. ``look: wide`` makes cards for reading, and
    shows a picture at its own aspect."""
    label = _spec_text(block.get("label", "‰∏ÄË¶ß"), "gallery label", limit=100, required=True)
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
    """üí¨ A conversation in reading order; ``side: right`` is the reader's own side (üôã when it names no ``who``, so the side is not told by place alone)."""
    rows = []
    for row in _block_rows(block, ("text", "who", "side", "reaction")):
        if row.get("side", "left") not in ("left", "right"):
            raise ValueError("a bubbles side is left or right")
        mine = row.get("side") == "right"
        who = _row_text(row, "who", "small", limit=100) or ('<small role="img" aria-label="Ëá™ÂàÜ">üôã</small>' if mine else "")
        rows.append(f'<li{" data-ui-mine" if mine else ""}>{who}'
                    f'{_row_text(row, "text", "p", limit=1000)}{_row_text(row, "reaction", "span", limit=8)}</li>')
    return f'<ol class="ui-bubbles">{"".join(rows)}</ol>'


def _page_divider_block(block: Mapping[str, Any]) -> str:
    text = _spec_text(block.get("text", ""), "divider text", limit=100)
    return f'<p class="ui-rule"><span>{escape(text)}</span></p>' if text.strip() else '<hr class="ui-rule">'


SCREEN_CHROMES = ("window", "phone", "browser")


def _page_box_block(block: Mapping[str, Any], *, depth: int, static_only: bool) -> str:
    """ü™ü The blocks that hold blocks: ``gallery`` (its cards), ``accordion`` (native ``<details>``; ``one: true`` keeps one open through its
    shared ``name``), ``dialog`` (a button and the ``popover`` it opens: Esc, outside and ‚úï close it), ``screen`` (a frame)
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
        panels = [(word, state, inside({"blocks": block.get(key, [])})) for word, state, key in (("„Ç™„É≥", "on", "blocks"), ("„Ç™„Éï", "off", "off"))]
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
                f'popovertargetaction="hide" aria-label="Èñâ„Åò„Çã">‚úï</button></div>{inside(block)}</div>')
    chrome = block.get("chrome", "window")
    if chrome not in SCREEN_CHROMES:
        raise ValueError(f"screen chrome is one of {', '.join(SCREEN_CHROMES)}")
    return (f'<section class="ui-screen" data-ui-frame="{chrome}" aria-label="{title}"{_block_look(block)}>'
            f'<p class="ui-screen-bar"><span aria-hidden="true">{"" if chrome == "phone" else "‚óè‚óè‚óè"}</span><b>{title}</b></p>'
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
    """üß≠ Links in one row that scrolls sideways; ``here: true`` marks the one you are at (it may have no ``href``)."""
    label, rows = _spec_text(block.get("label", "„Éä„Éì„Ç≤„Éº„Ç∑„Éß„É≥"), "nav label", limit=100, required=True), _block_rows(block, ("label", "icon", "href", "here"))
    here = [_row_flag(row, "here") for row in rows]
    if sum(here) > 1 or any("href" not in row and not at for row, at in zip(rows, here)):
        raise ValueError("a nav item has an href, or is the one that is here")
    return (f'<nav class="ui-navbar" aria-label="{escape(label, quote=True)}"{_block_look(block, "sticky")}><ul>' + "".join(
        "<li><a" + (f' href="{escape(_spec_href(row["href"]), quote=True)}"' if "href" in row else "") + (' aria-current="page"' if at else "") + ">"
        + _row_text(row, "icon", "span", limit=8, attrs=' aria-hidden="true"') + _row_text(row, "label", "span", limit=100) + "</a></li>"
        for row, at in zip(rows, here)) + "</ul></nav>")


def _page_menu_block(block: Mapping[str, Any]) -> str:
    """‚ò∞ A button and the list of links it opens beside itself (HTML's ``popover``: Esc, outside or the button closes it)."""
    label, rows = _spec_text(block.get("label", "„É°„Éã„É•„Éº"), "menu label", limit=100, required=True), _block_rows(block, ("text", "icon", "note", "href"))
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


_PAGER_WAYS = {"prev": ("‚Üê Ââç„Å∏", ' rel="prev"'), "next": ("Ê¨°„Å∏ ‚Üí", ' rel="next"'), "up": ("‚Üë ‰∏ä„Å∏", "")}


def _page_pager_block(block: Mapping[str, Any]) -> str:
    """üìñ Ââç„Å∏ / Ê¨°„Å∏ of a series of pages, and the page above them. (``pager_html`` turns the pages of one screen, with a script.)"""
    return '<nav class="ui-series" aria-label="ÂâçÂæå„ÅÆ„Éö„Éº„Ç∏">' + "".join(
        f'<a{_PAGER_WAYS[way][1]} href="{escape(href, quote=True)}"><small>{_PAGER_WAYS[way][0]}</small><b>{escape(title)}</b></a>'
        for way, title, href in _pager_links(block)) + "</nav>"


def _search_form(block: Mapping[str, Any]) -> dict[str, Any]:
    """A search block's fields, checked; ``hidden`` as (name, value) pairs. A GET form drops the action's own query, so one there is refused."""
    row = _filled(block)
    action = _spec_href(row.get("action"))
    if not action.startswith("https://") or "?" in action or "#" in action:
        raise ValueError("search action is an https address with no query (put it in hidden)")
    hidden = [] if row.get("hidden", []) == [] else _block_rows({"type": "search hidden", "items": row["hidden"]}, ("name", "value"), limit=20)
    return {"action": action, "label": _spec_text(row.get("label", "Ê§úÁ¥¢"), "search label", limit=100, required=True),
            "name": _spec_text(row.get("name", "q"), "search name", limit=100, required=True), "button": _spec_text(row.get("button", ""), "search button", limit=40),
            **{key: _spec_text(row.get(key, ""), f"search {key}", limit=300) for key in ("placeholder", "value")},
            "hidden": [(pair["name"], _spec_text(pair.get("value", ""), "search hidden value", limit=1000)) for pair in hidden]}


def _page_search_block(block: Mapping[str, Any]) -> str:
    """üîç A native GET form to another site's search, in a new tab; it names the site the words go to. No script, nothing kept here."""
    raw = _search_form(block)
    form = {key: escape(value, quote=True) for key, value in raw.items() if key != "hidden"}
    extra = "".join(f' {key}="{form[key]}"' for key in ("value", "placeholder") if form[key])
    return (f'<form class="ui-search" role="search" method="get" action="{form["action"]}" target="_blank" rel="noopener noreferrer">'
            f'<label><span>{form["label"]}</span><input class="ui-input" type="search" name="{form["name"]}"{extra} required></label>'
            f'<small>‚Üó ÂÖ•Âäõ„Åó„ÅüË®ÄËëâ„Çí {escape(urlsplit(raw["action"]).netloc)} „Å∏ÈÄÅ„Çä„ÄÅÊñ∞„Åó„ÅÑ„Çø„Éñ„ÅßÈñã„Åç„Åæ„Åô</small>'
            + (f'<button class="ui-button">{form["button"]}</button>' if form["button"] else '<button class="ui-button" aria-label="Ê§úÁ¥¢">üîç</button>')
            + "".join(f'<input type="hidden" name="{escape(name, quote=True)}" value="{escape(value, quote=True)}">' for name, value in raw["hidden"]) + "</form>")


def _page_breadcrumb_block(block: Mapping[str, Any]) -> str:
    items = _breadcrumb_items(block.get("items"))
    label = _spec_text(block.get("label", "„Éë„É≥„Åè„Åö„É™„Çπ„Éà"), "breadcrumb label", limit=100, required=True)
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
        f'<b aria-hidden="true">{"‚òÖ" * int(value)}{"‚òÜ" * (maximum - int(value))}</b>'
        f'<data value="{value}">{value} / {maximum}</data>' + (f"<small>{escape(note)}</small>" if note else "") + "</li>"
        for label, value, note in rows) + "</ul>")


def _page_tabs_block(block: Mapping[str, Any], *, depth: int, static_only: bool) -> str:
    """üóÇÔ∏è 2..8 panels, one shown: a row of labels (``look: segments`` joins them) or, with ``look: select``, a native pull-down."""
    tabs = block.get("tabs")
    if not isinstance(tabs, list) or not 2 <= len(tabs) <= _TABS_MAX:
        raise ValueError(f"tabs has 2..{_TABS_MAX} tabs")
    key = _block_id(block)
    if any(not isinstance(tab, dict) or tab.keys() - {"label", "blocks"} for tab in tabs):
        raise ValueError("a tab has label and blocks")
    look = _block_look(block, "segments", "select")
    return _tabs_markup([(_spec_text(tab.get("label"), "tab label", limit=100, required=True),
                          "".join(_page_block(b, depth=depth + 1, static_only=static_only) for b in _blocks(tab.get("blocks", []), depth))) for tab in tabs],
                        id=key, container_attrs=look, select="Ë°®Á§∫„ÅÆÂàá„ÇäÊõø„Åà" if "select" in block.get("look", "").split() else "")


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
    # ‚ÜîÔ∏è in its own sideways scroll box, as a Markdown table is, so a wide table never widens a phone's page
    shown = table(headers, rows, caption=caption) if _INLINE.get() is None else table(
        [_words(h) for h in headers], [[_words(c) for c in r] for r in rows], caption=caption, trusted_html=True, trusted_headers=True)
    return scroll_html(shown, label=caption or "Ë°®", kind="table")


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
    return f'<p class="ui-links"{look}>{(" " if "buttons" in look else " ¬∑ ").join(parts)}</p>'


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
                             old_label=_spec_text(block.get("old_label", "Êóß"), "revision old label", limit=100, required=True),
                             new_label=_spec_text(block.get("new_label", "Êñ∞"), "revision new label", limit=100, required=True),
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
                             indeterminate=_spec_text(block.get("indeterminate", "‰∏çÂÆö"),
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
                                   label=block.get("label", "„Çø„Ç§„É†„É©„Ç§„É≥"))
    if kind == "file-capacity":
        return file_capacity_html(id=block.get("id"), label=block.get("label", "„Éï„Ç°„Ç§„É´„ÇíÈÅ∏Êäû"))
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
        from pswlib.journal import journal_html   # üßæ #711 Phase 4: the journal lives in pswlib/journal.py

        return journal_html(block)
    if kind == "study":
        return study_html({k: v for k, v in block.items() if k != "type"})
    if kind == "quiz":
        from pswlib.quiz import quiz_html   # ‚ùì #711 Phase 4: the quiz lives in pswlib/quiz.py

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
    """Apply the page fence's text budget before Ironmate decodes the JSON or TOON üìú body."""
    import pswlib   # üè∑ a source checkout finds the held ironlib (vendor/ironlib) through pswlib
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

    ``inline(text, links=True)`` is the host's inline Markdown ‚Üí HTML (markdown's ``markdown_inline_to_html``): the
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
    from pswlib.ascii_artist import _cell_width   # üè∑ terminal cells are ascii_artist's (fixed-SHA vendor), emoji-aware
    top = f"‚îå‚îÄ {title} " if title else "‚îå"
    lines = [top + "‚îÄ" * max(1, room - _cell_width(top) - 1) + "‚îê"]
    lines += [f"‚îÇ {line}" for line in inner]
    return lines + ["‚îî" + "‚îÄ" * (room - 2) + "‚îò"]


def _terminal_table_block(block: dict[str, Any]) -> list[str]:
    from pswlib.ascii_artist import render_table   # üè∑ text tables are ascii_artist's (fixed-SHA vendor), emoji-aware cells

    def cells(row):
        return [" ".join(_terminal_show(c).splitlines()) for c in row]   # render_table takes single-line cells
    text = render_table([cells(r) for r in block["rows"]], headers=cells(block["headers"]) or None, style="single")
    return ([block["caption"]] if "caption" in block else []) + (text.split("\n") if text else [])


def _terminal_face_block(block: dict[str, Any]) -> list[str]:
    from pswlib.round_face import (   # üôÇ #711 Phase 3: the round face lives in pswlib/round_face.py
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
    lines = [block.get("label", "„Çø„Ç§„É†„É©„Ç§„É≥"), f'{at} / {spec["duration_us"]} ¬µs', '* ÁèæÂú®  [ÈñãÂßã,ÁµÇ‰∫Ü)']
    for row in spec["tracks"]:
        lines.append(f'{row["label"]} ({row["id"]})' + ("" if row["clips"] else " ‚Äî"))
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
    """One item on one line: its text, then ‚Äî note, its value and <href> when it has them."""
    return lead + row[text] + (f" ‚Äî {row['note']}" if row.get("note") else "") + (f"  {_list_value(row['value'])}" if "value" in row else "") + (f" <{row['href']}>" if row.get("href") else "")


def _terminal_bubbles_block(block: dict[str, Any]) -> list[str]:
    return [("        " if row.get("side") == "right" else "") + (row["who"] + "Ôºö" if "who" in row else "üôãÔºö" if row.get("side") == "right" else "") + "„Äå" + row["text"] + "„Äç" + row.get("reaction", "")
            for row in block["items"]]


def _terminal_search_block(block: dict[str, Any]) -> list[str]:
    form = _search_form(block)   # the address the form opens: type the words at its end
    return [f"üîç {form['label']} <{form['action']}?{urlencode([*form['hidden'], (form['name'], form['value'])])}>"]


# üñ•Ô∏è a part's items as lines: an empty cell is a field left out, as on the page
_TERMINAL_PARTS = {
    "list": lambda b: [_terminal_row(r, "text", (r.get("icon") or "‚Ä¢") + " ") for r in b["items"]],
    "checklist": lambda b: [f"{b.get('title', '„ÉÅ„Çß„ÉÉ„ÇØ„É™„Çπ„Éà')} {sum(r.get('checked') is True for r in b['items'])} / {len(b['items'])}"]
    + [_terminal_row(r, "text", "‚òë " if r.get("checked") else "‚òê ") for r in b["items"]],
    "filter": lambda b: [f"üè∑Ô∏è {b.get('label', 'Áµû„ÇäËæº„Åø')}  " + " ".join(f"[{tag}]" for tag in b["tags"])]
    + [_terminal_row(r, "text", (r.get("icon") or "‚Ä¢") + " ") + "".join(f"  [{tag}]" for tag in own) for r, own in _filter_rows(b)[1]],
    "bubbles": _terminal_bubbles_block,
    "nav": lambda b: [b.get("label", "„Éä„Éì„Ç≤„Éº„Ç∑„Éß„É≥")] + [_terminal_row(r, "label", ("‚ñ∂ " if r.get("here") else "  ") + (r["icon"] + " " if "icon" in r else "")) for r in b["items"]],
    "menu": lambda b: ["‚ñæ " + b.get("label", "„É°„Éã„É•„Éº")] + [_terminal_row(r, "text", "  " + (r.get("icon") or "‚Ä¢") + " ") for r in b["items"]],
    "pager": lambda b: [f"{_PAGER_WAYS[way][0]} {title} <{href}>" for way, title, href in _pager_links(b)],
    "search": _terminal_search_block,
    "divider": lambda b: [f"‚îÄ‚îÄ {b['text']} ‚îÄ‚îÄ" if b.get("text", "").strip() else "‚îÄ" * 24],
}


def _terminal_box_block(block: dict[str, Any], room: int) -> list[str]:
    def inside(holder: Mapping[str, Any]) -> list[str]:
        return (holder["note"].split("\n") if holder.get("note", "").strip() else []) + _terminal_nested(holder.get("blocks") or [], room - 2)
    if block["type"] == "gallery":
        return [block.get("label", "‰∏ÄË¶ß")] + [line for row in map(_filled, block["items"]) for line in [
            *_terminal_row(row, "title", (row.get("art") or "‚Ä¢") + " ").split("\n"), *("  " + inner for inner in _terminal_nested(row.get("blocks") or [], room - 2))]]
    if block["type"] == "accordion":
        return [line for row in map(_filled, block["items"]) for line in [*("‚ñæ " + row["text"]).split("\n"), *("  " + inner for inner in inside(row))]]
    if block["type"] == "switch":   # both states, as tabs are, the one it starts in named after the label
        return [_terminal_row({**_filled(block), "label": block["label"] + ("Ôºö„Ç™„É≥" if block.get("on") else "Ôºö„Ç™„Éï")}, "label", "üîò ")] + [
            line for word, key in (("„Ç™„É≥", "blocks"), ("„Ç™„Éï", "off")) if block.get(key)
            for line in ("‚ñ∏ " + word, *("  " + inner for inner in _terminal_nested(block[key], room - 2)))]
    return _terminal_box(("ü™ü " if block["type"] == "dialog" else "") + " ".join(block["title"].split()), inside(block), room)


def _terminal_draw_block(block: dict[str, Any], room: int) -> list[str]:
    from pswlib.ascii_artist import _cell_width, _pad_align
    kind = block["type"]
    if kind == "heading":
        text = block["text"]
        level = block.get("level", 2)
        if level <= 2:
            return [text, ("‚ïê" if level == 1 else "‚îÄ") * min(room, _cell_width(text))]
        return ["‚ñ∏ " + text]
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
        return ["‚ñæ " + block["summary"]] + ["  " + line for line in _terminal_nested(block.get("blocks", []), room - 2)]
    if kind == "tabs":
        out = []
        for tab in block["tabs"]:
            out += ["‚ñ∏ " + tab["label"]] + ["  " + line for line in _terminal_nested(tab.get("blocks", []), room - 2)]
        return out
    if kind == "links":
        return [f"üîó {item.get('label', item['href'])} <{item['href']}>" for item in block["items"]]
    if kind == "image":
        return [f"üñºÔ∏è {block.get('alt') or block['src']} <{block['src']}>"]
    if kind == "kv":
        key_w = max(_cell_width(k) for k, _ in block["rows"])
        return [f"{_pad_align(k, key_w, 'left', _cell_width)}  {_terminal_show(v)}" for k, v in block["rows"]]
    if kind == "badges":
        parts = []
        for item in block["items"]:
            status = item.get("status") if isinstance(item, dict) else None
            text = item["text"] if isinstance(item, dict) else item
            parts.append({"pass": "‚úÖ ", "fail": "‚ùå "}.get(status, "") + f"[{text}]")
        return [" ".join(parts)]
    if kind == "stats":
        label_w = max(_cell_width(item[0]) for item in block["items"])
        return [f"{_pad_align(item[0], label_w, 'left', _cell_width)}  {_terminal_show(item[1])}" + (f"  ({item[2]})" if len(item) > 2 else "")
                for item in block["items"]]
    if kind == "progress":
        value, maximum = block.get("value"), block.get("maximum", 1)
        if value is None:
            return [f"{block['label']} ‚ñï{'‚ï±' * 10}‚ñè {block.get('indeterminate', '‰∏çÂÆö')}"]
        filled = round(value / maximum * 20) if maximum else 0
        return [f"{block['label']} ‚ñï{'‚ñà' * filled}{'‚ñë' * (20 - filled)}‚ñè {_terminal_show(value)} / {_terminal_show(maximum)}"]
    if kind == "revision":
        return [f"‚úèÔ∏è {block.get('old_label', 'Êóß')}: {block['old']} ‚Üí {block.get('new_label', 'Êñ∞')}: {block['new']}"]
    if kind == "tool-screen":
        return [f"üñ• tool-screen:{block.get('pattern', '?')}"]
    if kind == "notice":
        mark = {"warn": "‚ö†Ô∏è", "block": "‚õî"}.get(block.get("tone"), "‚ÑπÔ∏è")
        return [f"{mark} " + (block["title"] + "Ôºö" if "title" in block else "") + block["text"]]
    if kind == "face":
        return _terminal_face_block(block)
    if kind == "stepper":
        current = block.get("current", 1)
        return [("‚úì" if n < current else "‚ñ∂" if n == current else " ") + f" {n} {step}" + (f" ‚Äî {note}" if note else "")
                for n, (step, note) in enumerate(_stepper_steps(block["steps"]), 1)]
    if kind == "breadcrumb":
        items = _breadcrumb_items(block["items"])   # the page itself (last) shows no address, as it is no link on the page
        return [" ‚Ä∫ ".join(text + (f" <{href}>" if href and n < len(items) - 1 else "") for n, (text, href) in enumerate(items))]
    if kind == "rating":
        maximum, rows = _rating_rows(block)   # ‚òÖ per whole point; a half shows in the number only (3.5/5)
        shown = [f"{value}/{maximum}" for _, value, _ in rows]
        return [f"{'‚òÖ' * int(value)}{'‚òÜ' * (maximum - int(value))} {_pad_align(text, max(map(len, shown)), 'left', _cell_width)}  {label}"
                + (f" ‚Äî {note}" if note else "") for text, (label, value, note) in zip(shown, rows)]
    if kind in _TERMINAL_PARTS:
        items = [_filled(row) if isinstance(row, dict) else row for row in block.get("items", ())]
        return "\n".join(_TERMINAL_PARTS[kind]({**block, "items": items})).split("\n")
    if kind in ("accordion", "dialog", "gallery", "screen", "switch"):
        return _terminal_box_block(block, room)
    if kind == "media-timeline":
        return _terminal_media_timeline_block(block, room)
    # params
    counts = [(name, len(block.get(key) or ())) for name, key in (
        ("„Çπ„É©„Ç§„ÉÄ„Éº", "controls"), ("ÈÅ∏Êäû", "choices"), ("„Éú„Çø„É≥", "buttons"), ("ÊåáÊ®ô", "metrics"))]
    summary = ", ".join(f"{name} {n}" for name, n in counts if n)
    return ([f"üéõÔ∏è {block.get('title') or '„Éë„É©„É°„Éº„Çø'}" + (f": {summary}" if summary else "")]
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
    """üñ•Ô∏è The same ``pswb-blocks`` fence as terminal text (no script; color only what ``inline`` paints).

    Both targets pass the decoded blocks to page_fragment, so the same fields and
    limits are accepted. Headings are underlined, cards and sections are boxes,
    tables are ruled, links show their address, progress is a ‚ñï‚ñà‚ñà‚ñë‚ñë‚ñè bar and
    disclosure, tabs and revisions are all shown open. ``inline(text)`` draws the sentences
    page_fence_html(inline=‚Ä¶) draws, in plain words or with ANSI colors. Not a second page engine.
    """
    if type(width) is not int or width < 24:
        raise ValueError("page text width must be an integer >= 24")
    blocks = _page_fence_blocks(source)
    page_fragment(blocks)
    if inline is None:
        return "\n".join(_terminal_nested(blocks, width)) + "\n"
    # üé® While the boxes are measured, each color code is one zero-width character: the last variation selectors, which no kanji has.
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
    """``OWNER/REPO`` as its two links (üè† the owner's portfolio, üêô the repository); a list of links as it is."""
    if isinstance(back, str):
        parts = back.split("/")
        if len(parts) != 2 or not all(p and p not in {".", ".."} and all(c.isalnum() or c in "._-" for c in p) for p in parts):
            raise ValueError("the way back is OWNER/REPO or a list of links")
        back = [{"label": "üè† „Éù„Éº„Éà„Éï„Ç©„É™„Ç™", "href": f"https://{parts[0].lower()}.github.io/"},
                {"label": "üêô GitHub „É™„Éù„Ç∏„Éà„É™", "href": f"https://github.com/{parts[0]}/{parts[1]}"}]
    return back


def back_nav_html(back: Any, *, test_id: str | None = None) -> str:
    """üè† The way back, before a page's content: ``OWNER/REPO`` gives üè† the owner's portfolio (``https://OWNER.github.io/``)
    ¬∑ üêô the repository on GitHub; or pass a ``links`` block's items (``[{"label", "href"}]``) for another way back. It is
    marked ``data-ui-back``; ``test_id`` adds ``data-testid`` for a consumer's browser tests."""
    back = _back_links(back)
    test = f' data-testid="{escape(_spec_text(test_id, "test id", limit=80, required=True), quote=True)}"' if test_id is not None else ""
    return f'<nav class="ui-back" aria-label="Èñ¢ÈÄ£„É™„É≥„ÇØ" data-ui-back{test}>{_page_block({"type": "links", "items": back}, depth=0)}</nav>'


_PORTFOLIO_HOME_LINKS = (
    ("#tools", "üß∞", ("„ÉÑ„Éº„É´", "Toolbox", "Bo√Æte √† outils", "Caja de herramientas", "Caixa de ferramentas", "ÿµŸÜÿØŸàŸÇ ÿßŸÑÿ£ÿØŸàÿßÿ™", "Â∑•ÂÖ∑ÁÆ±", "–ù–∞–±–æ—Ä –∏–Ω—Å—Ç—Ä—É–º–µ–Ω—Ç–æ–≤", "Kotak alat", "Werkzeugkasten", "Sanduku la zana")),
    ("#projects", "üóÇÔ∏è", ("„Éó„É≠„Ç∏„Çß„ÇØ„Éà", "Projects", "Projets", "Proyectos", "Projetos", "ÿßŸÑŸÖÿ¥ÿßÿ±Ÿäÿπ", "È°πÁõÆ", "–ü—Ä–æ–µ–∫—Ç—ã", "Proyek", "Projekte", "Miradi")),
)


def add_back_nav(page: str, back: Any, *, test_id: str | None = None, chrome: bool = False, doors: Any = None) -> str:
    """üè† Put ``back_nav_html(back)`` right after the opening ``<main>`` (else ``<body>``) of a built page (a page that
    already has a way back keeps it). With ``chrome=True``, put the links in the new common header instead of adding a second
    navigation block, and ``doors`` (üìú ``repository_oss``'s rows) after the page's own in the side's üö™. From the shell:
    ``--page spec.json --repository OWNER/REPO``."""
    if "data-ui-back" in page:
        return page
    if chrome and '<footer class="ui-door-foot">' not in page:
        links = _back_links(back)
        top = links[0]["href"] if links and links[0]["label"] == "üè† „Éù„Éº„Éà„Éï„Ç©„É™„Ç™" else None   # üè† the portfolio's top, then its üß∞ Tools and projects
        site = None
        if top:
            home = [{"label": "üè† „Éù„Éº„Éà„Éï„Ç©„É™„Ç™", "href": top}]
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
    """üìü A description as a board's lines (``chrome_validate``'s items): a sentence each (after „ÄÇÔºÅÔºü, or . ! ? and a space), ``limit`` at
    most, 120 characters each (a longer one ends in ‚Ä¶). What a page says of itself (its ``<meta name="description">``) reads this way."""
    parts = (p.strip() for p in re.split(r"(?<=[„ÄÇÔºÅÔºü])|(?<=[.!?])\s+", unescape(text)))
    return [{"text": part if len(part) <= 120 else part[:119] + "‚Ä¶"} for part in parts if part][:limit]


def _site_chrome_doors(site: dict[str, Any], page: str, home: Any, places: list[tuple[str, str, str]]) -> list[dict[str, Any]]:
    tops = [home] if isinstance(home, str) else [r["href"] for r in home] if isinstance(home, list) else []
    own = {urlsplit(h).netloc for h in tops if h.startswith(("http://", "https://"))}
    known = {*tops, *(href for _, _, href in places)}
    declared = {}
    for d in site.get("doors", []):                                        # üìú reserve room for the site's OSS rows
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
                    _back_nav: bool = False, _test_id: str | None = None) -> str:
    """üß∞ The header, side and foot every page of a site carries, on a built page (one that has them keeps them). ``links`` are the
    places it leads to (``[{"label": "üè† „Éù„Éº„Éà„Éï„Ç©„É™„Ç™", "href": ‚Ä¶}, ‚Ä¶]``, 1 to 8, each label an emoji and words): the first is üè†.

    Header: the chrome (``chrome_html``) ‚Äî üìü a board named ``title`` that says what the page is (its ``<meta name="description">``,
    else the muted line under its heading, else a line any page can carry: its title and where üö™ üè† lead) and where the links lead,
    ü´ß the round face that follows the pointer, üè†, the other links by their emoji, ‚≠ê ‚öôÔ∏è. Side: üóíÔ∏è the page's own sections, ‚ãØ.
    Foot: the door (``door_html(foot=True)``) ‚Äî üö™ the links and üìå this page as a pull-down, ``site['foot']``'s icons (a link, or üê¶ a card
    that opens over the page), üì¶ the page's size. ‚≠ê and üåê are kept
    under the chrome's default id, so every page of one origin shares them, as üé® (‚öôÔ∏è's colors, bindTheme's choice) is. A page whose
    CSP lists its scripts or styles gets the parts' hashes listed (``add_part``).

    üåê Every word these parts put on the page follows ‚öôÔ∏è's language: the chrome's own, ü´ß's, the foot's, a link named by a catalogue
    word (the way back's „Éù„Éº„Éà„Éï„Ç©„É™„Ç™ and GitHub „É™„Éù„Ç∏„Éà„É™, found by its words) and the stand-in line of a page that says nothing of
    itself; the page's own words stay as they are. The page's ``<html lang>`` says the language of its own words (``page_language``),
    and the chrome starts in it. Colors a page does not carry yet (the token-only themes, github-like) come with the chrome.

    What the page declares for the header (``chrome_rows_script``) is placed (``chrome_hosting``), and ``views``, a screen's panels
    (name ‚Üí document), bring theirs while they show. ``site`` is what a site of its own says instead (all optional, data only):
    ``home`` (üè†'s href, or false: none; default the first link), ``tools`` (the header's emoji, ``_chrome_tools``), ``items`` (the
    board's lines after the page's own; default the links), ``words`` (its names in üåê's languages), ``door`` (üö™'s pages, each
    ``{emoji, label, href}``; without it the foot has no üö™, since the links are already the header's), ``here`` (with ``door``: the href, among them, of the page itself,
    which üö™ then shows as the current one ‚Äî a site of several pages says it on each) and ``foot`` (links after the pull-down, as
    ``door_html``'s), ``doors`` (more rows for the side's üö™ after the page's own outside links, each ``{label, href}``: üìú the OSS
    its modules are built from, as MAKIMONO's ``oss()`` lists them), ``spell`` (the site‚Äôs explicit recovery scope and storage keys, see ``chrome_validate``) and ``settings`` (‚öôÔ∏è rows every page of
    the site has, before the page's own; a row with ``on`` is listed under üîò: a switch such as ``{"label": "üß≠ SI base units", "key": "si", "on": True}``)."""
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
    lines = board_sentences(said[1] if said else "")                       # üìü what the page says of itself
    if not lines:                                                          # the stand-in: this module's words, in every language
        lines = [{"text": row[0].format((name or title)[:60]), "labels": dict(zip(codes[1:], (w.format((name or title)[:60]) for w in row[1:])))}
                 for codes in [[code for code, _ in CHROME_LANGS]] for row in (_CHROME_WORDS["about"], _CHROME_WORDS["about2"])]
    lang = page_language(f"<body>{escape(name)} {said[1]}</body>" if said else page)   # üåê what the page says of itself, not its tables
    home = site.get("home", places[0][2] if places else None)
    items = site.get("items", [{"text": f"{mark} {words}"[:120]} for mark, words, _ in places])
    # üö™ the side's doors: where the page itself points outside the site (the papers and OSS it cites), so a link added is a door
    doors = _site_chrome_doors(site, page, home, places)
    spec = {"lang": lang, **({"home": home} if home else {}), **({"doors": doors} if doors else {}),
            "tools": {**{mark: {"label": words, "href": href} for mark, words, href in places[1:]}, **site.get("tools", {})},
            "words": site.get("words", {}), "spell": site.get("spell"), **{k: site[k] for k in ("settings", "page_formats", "artifact_spell") if k in site}, "board": {"title": title, "items": (lines + list(items))[:12]}}
    face, head = component_parts("gaze-avatar", label=_CHROME_WORDS["blink"][0]), component_parts("chrome", chrome_hosting(spec, page, views))
    face["html"] = face["html"].replace(' aria-label="', ' data-t="blink" aria-label="', 1)
    tools_nav = '<nav class="ui-world-tools">'
    guide_nav = tools_nav
    if _back_nav:
        test = f' data-testid="{escape(_spec_text(_test_id, "test id", limit=80, required=True), quote=True)}"' if _test_id is not None else ""
        guide_nav = f'<nav class="ui-world-tools" aria-label="{_CHROME_WORDS["links"][0]}" data-t="links" data-ui-back{test}>'
    head["html"] = head["html"].replace(tools_nav, face["html"] + guide_nav, 1)                   # ü´ß after the board
    linked = re.search(r'<link rel="stylesheet" href="[^"]*bundle\.css"', page)   # üé® a page on PySaiyanWeBoo's bundle (write_bundle_css) has them
    themes = "" if linked else ("" if 'body[data-ui-theme="green"]' in page else _token_theme_css()) + ("" if 'body[data-ui-theme="github-like"]' in page else
              _unlayer(_CSS["themes/github-like.css"]))
    page = add_part(page, {"css": face["css"] + ".ui-world-head .ui-gaze{flex:none;margin:0 4px}" + themes, "js": face["js"]})
    page = add_part(page, head, at="top")
    if lang == "ja":                                                       # render_document says en; a page in Japanese says so
        page = re.sub(r'<html lang="en"', '<html lang="ja"', page, count=1)
    # üö™ only for a site that names its pages: by default it would list the header's own üè† üêô again, so the foot keeps üì¶ alone
    door = component_parts("door", {"schema": DOOR_SCHEMA, "k": 0, "pages": site["door"], **({"current": site["here"]} if "here" in site else {})}
                           if site.get("door") else None, foot=True, size=True, lang=lang, **({"links": site["foot"]} if site.get("foot") else {}))
    if not site.get("door"):
        door["js"] = ""                                                    # no pull-down: door.js has nothing to bind
    return stamp_page_size(add_part(page, door))


def _unlayer(css: str) -> str:
    """The rules of ``css`` without their ``@layer NAME{‚Ä¶}`` wrappers (a plain sheet: a page's own plain rules no longer outrank them)."""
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
    bring sheet.js (a manual's ‚ùì and the header's üí¨) then bind the page once; a ``<template>``'s copy is its own (#689)."""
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
    """üß© A built page with one more component (``component_parts(...)``, or any ``{"html", "css", "js"}``): its HTML right after
    ``<body>`` (``at="top"``) or at the end of ``<body>`` (``at="bottom"``), its CSS in ``<head>``, its module last in ``<body>``.
    A page that already holds the part (its HTML's first tag) keeps it, so running it twice adds the part once.

    üé® A page that does not carry this module's tokens (no tokens.css, no ``:root{--ui-bg‚Ä¶}``: another repository's own sheet) gets
    them under ``scope`` (the part's root, such as ``.ui-door-foot``), and the part's rules out of ``@layer``, so the page's own
    plain rules neither recolour nor outrank it.
    üßπ Its module goes without what a module script of the page already runs (``_js_once``: sheet.js once on a page). The chrome's
    module on a page whose üî¨ runbook module (``_runbook_module``: a guide's) is not in a ``<template>`` joins it (``_js_join``), last in ``<body>``:
    its copies of ui.js's and records.js's helpers are then said once on the page (#689).
    üîí A page whose Content-Security-Policy lists its scripts or styles without ``'unsafe-inline'`` gets the hashes of the part's
    module and sheet added to that list, and nothing wider.
    üåê The chrome's module (``component_parts("chrome")``) keeps, of the words this module writes into a page's body, only those the
    page holds (``_chrome_catalogue(page)``)."""
    if at not in ("top", "bottom"):
        raise ValueError("at is top or bottom")
    html, css, js = part.get("html", ""), part.get("css", ""), part.get("js", "")
    if "CHROME_TEXT=" in js:                                           # üåê the chrome's module: only the body's words this page holds
        js = js.replace(_chrome_catalogue(), _chrome_catalogue(page), 1)
    opening = re.match(r"<[^>]+>", html)
    if opening and opening[0] in page:                      # the part's first tag: still found after its text changed (üì¶)
        return page
    body = re.search(r"<body[^>]*>", page)
    if not body or page.count("</head>") != 1 or "</body>" not in page:
        raise ValueError("page has no single <head> and <body> to put the part in")
    head = page[:page.index("</head>")]
    js = _js_once(js, page) if js else js                              # üßπ a module the page already runs: once (#689)
    if "CHROME_TEXT=" in js:                                           # üßπ the chrome joins the page's runbook module: its helpers once (#689)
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
    """üî¨ A page's embedded runbook as one module: ui.js (with ``bindCopy()``) and records.js, their shared helpers (keeper, once) said
    once (``_js_join``). The chrome joins it on a guide (``add_part``), so a guide runs each helper once (#689)."""
    return _js_join([EMBEDDED_UI_JS + "\nbindCopy();\n", js_source("records.js")])


_RUNBOOK_PAGE_CSS = (
    ".ui-ran summary,.ui-runbook summary,.ui-reproduce>summary{cursor:pointer}"
    ".ui-ran pre{max-height:24rem;overflow:auto}.ui-results .ui-ran pre{max-height:12rem}"
    ".ui-tab-panel:has(.ui-runbook),.ui-results,.ui-runbook{overflow-wrap:anywhere}.ui-results .ui-ran{margin:8px 0 16px}"
    ".ui-results .ui-tag{max-width:100%;white-space:normal}.ui-results summary b{margin-right:8px}"
    ".ui-runbook .ui-records-io{flex-wrap:wrap}.ui-runbook .ui-step{min-width:0}"
    # üß≠ layout side (olnm's guide): the pulldowns in a sticky column beside the steps; one column on a phone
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
    ``section`` (title, text, nested blocks), ``links``, ``image``, ``kv`` (key‚Äìvalue rows), ``badges``
    (``{text, status: pass|fail}``), ``revision`` (old, new, optional old_label, new_label and id),
    ``stats`` (items [label, value, optional hint]), ``notice`` (text, optional title and tone info|warn|block: a callout), ``face`` (the round face: optional wear from
    ``round_face_wear``, colors by part or worn item, an expression from ``round_face_expressions`` or eyes and mouth from
    ``round_face_looks`` (eyes, mouth, and cheeks ``round`` or ``none``), size 32..256 and label; or an emoji, drawn when ``round_face_emoji`` has it and shown as text otherwise),
    ``stepper`` (2..8 steps, each text or ``{label, note?}``, and the current step number from 1; earlier steps show ‚úì, one past the last
    means all done), ``list`` (1..100 rows of text with an optional icon, note, trailing value and href; a row with href is one link),
    ``breadcrumb`` (2..8 items, each text or ``{label, href?}``, and an optional label: a ``nav``; the last item is the page itself),
    ``rating`` (1..10 items ``{label, value, note?}`` and an optional maximum 3..10, default 5; values in steps of 0.5 on a ``<meter>``),
    ``checklist`` (rows of text, checked and note a reader can tick; counted, not stored), ``accordion`` (items of text, note, open and blocks; ``one: true``
    keeps one open), ``dialog`` (a button ``label`` that opens title, note and blocks: HTML's popover), ``gallery`` (cards of title, note, art or src, and href in one row
    that scrolls sideways), ``switch`` (label, on, note; ``blocks`` show while on, ``off`` while off), ``filter`` (chips from ``tags`` that narrow items of a ``list`` row and
    its ``tags`` "a|b"; ``one: true`` picks one), ``bubbles`` (a conversation: text, who, side, reaction), ``divider`` (a rule, with a word), ``nav`` (a row of links with icon, label, href, and here for the one you are at;
    ``look: sticky`` keeps it at the top), ``menu`` (a button that opens a list of links beside it), ``pager`` (prev, next and up of a series, each with its ``_href``), ``search`` (a GET form to an
    https site's search: label, action, name, placeholder, value, button and hidden name‚Äìvalue pairs; it opens in a new tab), ``screen`` (window, phone or browser around a note and blocks). ``look`` (clear, strong, shadow) dresses a box-like block;
    ``tabs`` also take ``segments`` and ``links`` ``buttons``. In ``items``, an empty cell is a field left out,
    ``progress`` (id, label, value, maximum, shape), ``media-timeline`` (relative tracks and clips in microseconds), ``details`` (summary, open, nested blocks), ``tabs`` (2..8 ``{label, blocks}`` switched by radios without a script ‚Äî e.g.
    üéû GIF demo / üß© features; optional ``id`` when two tabs blocks on a page are identical) and ``runbook`` (üî¨ a verification
    guide, see ``runbook_html``), ``journal``, ``study`` (interactive question cards), ``quiz`` (choice or number items with
    immediate grading), ``mode-panels`` (simulation / explanation / quiz in one tabbed region), and ``file-capacity``
    (id, label; selected file metadata and standard padded Base64 length, without reading or uploading the file).
    Text is never HTML; links and images are relative paths or HTTPS. The theme is one
    of ours, ``auto`` or a brand registered with ``theme_css`` (its CSS is appended when registered in this process);
    ``layouts`` adds switchable presets. The same from the shell or Node: ``python -S pysaiyanweboo.py --page spec.json``.
    üè† ``home`` (written by ``home_screen``) links the square icons and the manifest next to the page, so "Add to Home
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
    if "data-ui-choices" in body_html:   # üî¨ a runbook: its CSS, the copy buttons and records.js (drafts, states, filters, the pulldown)
        css += _RUNBOOK_PAGE_CSS
        if module_base is None:
            script = module_script(_runbook_module())
        else:
            # A joined view can mount after records.js has already run, or after its first view event.
            imports = "".join(_shared_module_import(module_base, name, bindings)
                              for name, bindings in _RUNBOOK_IMPORTS.items())
            script = module_script(imports + "bindCopy();\nmount();\n")
        scripts.append(script)
    if "data-ui-journal=" in body_html:   # üßæ a journal: its CSS and journal.js
        css += css_source("journal.css")
        scripts.append(module_script(js_source("journal.js")))
    if "data-ui-study" in body_html:
        css += css_source("pager.css") + study_css()
        scripts.append(module_script(js_source("busy.js") + "\n" + js_source("pager.js") + "\n" + js_source("study.js")))
    if "data-ui-quiz" in body_html:
        from pswlib.quiz import quiz_css   # ‚ùì #711 Phase 4: the quiz lives in pswlib/quiz.py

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


# üè† Home screen: what "Add to Home Screen" (iOS: apple-touch-icon 180) and Android / desktop shortcuts (manifest 192 ¬∑ 512)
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
    top-left colour (white if that is see-through ‚Äî iOS would paint it black), scaled by nearest neighbour."""
    from pswlib.studio import studio_png_decode   # üñåÔ∏è #717: the studio lives in pswlib/studio.py
    from pswlib.cacherecycle import resize_pixels

    return resize_pixels(*studio_png_decode(png), size, opaque=True, nearest=True)


def home_screen(spec: Any, root: Path | str) -> tuple[dict[str, Any], dict[str, bytes]]:
    """üè† For a ``pswb-page/1`` spec whose ``icon`` is a local PNG under ``root``: the spec with ``home`` filled in
    (short name, the source's SHA-256 and each size as Base64 ‚Äî a cache Python can read back without decoding again;
    kept when the source is unchanged) and the files to write next to the page: ``icon-180/192/512.png`` and the manifest.
    An ``icon-<size>.png`` already under ``root`` (e.g. made by CaChereCyCle's ``sync``, which averages when shrinking)
    is used as it is; only missing sizes are made here. The short name is ``home.short_name`` when given, else the
    title without " Âà©Áî®„Ç¨„Ç§„Éâ"."""
    if not isinstance(spec, dict) or not isinstance(spec.get("icon"), str):
        raise ValueError("home_screen needs a page spec with an icon")
    source = (Path(root) / _spec_href(spec["icon"])).read_bytes()
    digest = hashlib.sha256(source).hexdigest()
    title = _spec_text(spec.get("title"), "title", limit=200, required=True)
    given = spec.get("home") if isinstance(spec.get("home"), dict) else {}
    short = given.get("short_name") or title.replace(" Âà©Áî®„Ç¨„Ç§„Éâ", "").strip()[:32]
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
        if a.option_strings:   # üè∑ the longest flag, with its choices: --format {text,json}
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
            kind = "üß±" if isinstance(node, ast.ClassDef) else "üîß"
            defs[node.name] = (kind, (ast.get_docstring(node) or "").strip().split("\n", 1)[0])
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            for target in node.targets if isinstance(node, ast.Assign) else [node.target]:
                if isinstance(target, ast.Name):
                    defs.setdefault(target.id, ("üì¶", ""))
    names: list[str] | None = None
    for node in tree.body:
        value = node.value if isinstance(node, (ast.Assign, ast.AugAssign, ast.AnnAssign)) else None
        target = (node.targets[0] if isinstance(node, ast.Assign) else getattr(node, "target", None)) if value is not None else None
        if isinstance(target, ast.Name) and target.id == "__all__" and isinstance(value, (ast.List, ast.Tuple)):
            listed = [e.value for e in value.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
            names = (names or []) + listed if isinstance(node, ast.AugAssign) else listed
    if names is None:
        label = "feat-public"
        names = [n for n, (kind, _) in defs.items() if not n.startswith("_") and kind != "üì¶"]
    else:
        label = "feat-all"
    rows = []
    for name in dict.fromkeys(names):
        kind, doc = defs.get(name, ("‚Ü™Ô∏è", ""))
        rows.append([f"{kind} {name}" + ("()" if kind == "üîß" else ""), doc])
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
                    rows.append([f"üì¶ {target.id}", ""])
                for keyword in node.value.keywords:
                    if keyword.arg and not keyword.arg.startswith("_"):
                        value = keyword.value
                        kind, doc = defs.get(value.id, ("‚Ü™Ô∏è", "")) if isinstance(value, ast.Name) else ("üì¶", "")
                        name = f"{target.id}.{keyword.arg}" + ("()" if kind == "üîß" else "")
                        rows.append([f"{kind} {name}", doc])
    return label, rows


def feature_modules(name: str, root: Any = ".") -> list[Path]:
    """üîç The Python file a repository's Ê©üËÉΩÂÖ®‰∏ÄË¶ß reads when none is named: ``<name>.py`` (lower case, - as _), else the initials
    (search_seq_including_spaces ‚Üí ssis.py, CaChereCyCle ‚Üí cccc.py), the first that is there under ``root``; none: ``[]``."""
    words = re.findall(r"[A-Z]?[a-z0-9]+|[A-Z]+(?![a-z])", name)
    for guess in (name.lower().replace("-", "_") + ".py", "".join(w[0] for w in words).lower() + ".py"):
        if (Path(root) / guess).is_file():
            return [Path(root) / guess]
    return []


_GUIDE_INPUT = re.compile(r"^\s+(guide_page|guide_assets|guide_brand|guide_features|guide_features_config|guide_dir|guide_hosted_modules):[ \t]*(.*?)[ \t]*(?:#.*)?$", re.M)


def guide_inputs(root: Any = ".") -> dict[str, Any]:
    """üìò What a repository tells the Pages workflow about its guide: the ``guide_*`` inputs of the job in ``.github/workflows/``
    that calls ``reusable-pages-static.yml`` ‚Äî ``page``, ``assets`` (``SRC=DEST`` pairs), ``features`` (a list; ``["-"]``: none),
    ``features_config``, ``dir``, ``hosted_modules`` and ``brand`` (a CaChereCyCle id) ‚Äî so a laptop builds the guide from the same words CI does (``guide_site(**guide_inputs())``).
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
    """üìú A page or features-config file: ``*.toon`` through Ironmate's pinned TOON reader, any other name as JSON (unchanged)."""
    text = Path(path).read_text(encoding="utf-8")
    if Path(path).suffix != ".toon":
        return json.loads(text)
    import pswlib   # üè∑ a source checkout finds the held ironlib (vendor/ironlib) through pswlib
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
            {"label": "CI „ÅÆÊ§úË®ºÁµêÊûú", "href": f"https://github.com/{repository}/actions/workflows/ci.yml"}]}]})
    # üéû every guide has the tab: the GIF when there is one, else PSWB's words that wait for it (a spec that still carries
    # those words gets the GIF in their place; a tab of the repository's own words stays as written)
    demo = next((tab for tab in tabs if tab["label"] == "üéû GIF „Éá„É¢"), None)
    wait = [{"type": "text", "text": "üéû „Åæ„Å† GIF „ÅØ„ÅÇ„Çä„Åæ„Åõ„Çì„ÄÇ„Éñ„É©„Ç¶„Ç∂„ÉÜ„Çπ„Éà„ÇÑÂÆüË°å„ÅÆÊßòÂ≠ê„Çí GIF „Å´„Åó„Åü„Çâ„ÄÅ„Åì„Åì„Å´‰∏¶„Å≥„Åæ„Åô„ÄÇ", "muted": True}]
    shown = [{"type": "image", "src": "./demos/browser.gif", "alt": "„Éñ„É©„Ç¶„Ç∂„ÅÆÊìç‰Ωú‰æã"}] if (site / "demos/browser.gif").is_file() else wait
    if demo is None and len(tabs) < _TABS_MAX:
        tabs.append({"label": "üéû GIF „Éá„É¢", "blocks": shown})
    elif demo is not None and [{**b, "muted": True} for b in demo["blocks"]] == wait:      # muted or not, as the specs wrote them
        demo["blocks"] = shown
    tabs.sort(key=_guide_rank)
    if _guide_rank(tabs[0]) == 0:                                   # üß© opens with üì• ÂèñÂæó ¬∑ ‚ñ∂Ô∏è ÂÆüË°å, the repository's own after
        tabs[0]["blocks"].sort(key=_guide_rank)


def guide_site(page: Any, site: Any, *, repository: str | None = None, features: Any = None, features_config: Any = None,
               root: Any = ".", layouts: Any = None, log: Any = None, assets: Any = None, dir: str = "", brand: str | None = None,
               cacherecycle: Any = None, hosted_modules: bool = False, overlay: Path | str | None = None,
               overlay_root: Path | str | None = None, model_output: Path | str | None = None) -> list[Path]:
    """üìò A repository's guide, the one the Pages workflow publishes, in one call (CLI: ``--page page.json --site DIR``): the page
    (``index.html``) and its effective spec (``guide.page.json``) under ``site``, everything decided as CI decides it, so it builds
    the same on a laptop. The published spec includes generated features, tabs and runbook results even without an icon;
    ``guide_model`` can read it for a later overlay without rebuilding or rerunning commands. The source spec is left unchanged.

    üß© the Ê©üËÉΩÂÖ®‰∏ÄË¶ß reads ``features`` (Python files; ``["-"]``: none), the sources and invocations of ``features_config``, or, when
    neither is given, the repository's own module (``feature_modules``); ü§ñ runbook steps marked ``run: true`` run in ``root`` first;
    üì≤ a spec with an ``icon`` gets icon-180/192/512.png, the manifest and its Base64 cache (``home_screen``); ``repository`` puts
    the way back first (üè† the owner's portfolio ¬∑ üêô the repository). ``assets`` (``SRC=DEST`` pairs, SRC under ``root``) are copied
    in first, a folder whole, as the workflow's ``guide_assets``; the guide's tabs come in one order (``_guide_rank``) with üî¨ a link to
    CI when it has ``ci.yml`` and üéû always ‚Äî ``demos/browser.gif`` when it is there, else words that wait for it; ``dir`` puts the guide
    one folder down (``guide_dir``);
    ‚ôªÔ∏è ``brand`` (``guide_brand``) writes icon.png, favicon.png and icon-180/192/512.png from CaChereCyCle's store as the workflow
    does, with ``cacherecycle`` (its ``cacherecycle.py``), else the one in ``root``, ``root/.cacherecycle`` or a ``CaChereCyCle``
    checkout beside ``root``, else a shallow clone of it. With ``hosted_modules``, publish the runbook and used component modules under
    ``vendor/pswb/js/`` next to the guide and import them from there. üß™ ``overlay`` (a folder, not the site's) lays the guide's Âûã
    (``guide_model``) over the page just built (``page_overlay``) and writes ``overlay-<width>.png`` and ``overlay.md`` (a line
    ``- ‚Ä¶`` each place they do not lie on each other, or ‚ö†Ô∏è why they could not be laid) there. BrowserTestKit serves the public tree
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
                             source_key=Path(features_config).name)     # üß© the hand-written sections stay beside the full lists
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
    _size_images(spec["blocks"], site)                                  # üìê each local GIF/PNG keeps its box while it loads (#687)
    files = {}
    icon = spec.get("icon")
    if isinstance(icon, str) and not (site / _spec_href(icon)).is_file():   # üì≤ a laptop without the brand's icon builds the rest
        if log:
            print(f"üì≤ {icon} is not under {site}: no home-screen icons", file=log)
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
    """üìê Each ``image`` block of a spec (in tabs, cards, sections, details, accordions and galleries too) whose GIF or PNG is a file under ``site`` and that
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
    """üìú The OSS a repository's checkout says it uses, as the side's üö™ rows (``{label, href}``: ``üìú name`` and where the OSS is
    developed): each repository ``vendor.lock.json`` (``vendor-lock/1``) pins (``repository`` itself left out), then the direct npm
    packages ``package-lock.json`` locks, at the source their ``package.json`` names (``node_modules``' copy, else the npm registry's
    for the locked version): its ``repository`` on GitHub, GitLab, Bitbucket or any git host, else its ``homepage``. A package that
    names neither is left out rather than guessed. One row per source, 32 at most; none without those files. The guide's üö™
    (``guide_site``) lists them, so a lock that changes changes the guide on its next build."""
    root, rows = Path(root), {}
    hosts = {"github": "github.com", "gitlab": "gitlab.com", "bitbucket": "bitbucket.org"}

    def read(name):
        try:
            return json.loads((root / name).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def source(name, version):                                          # üêô (label, page) where the package says it is developed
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
        rows.setdefault(href, {"label": f"üìú {name}"[:40], "href": href})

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
    """üß™ Compare an already built guide with a saved model, without regenerating HTML, assets or runbook results.
    ``page_overlay`` serves the public tree through BrowserTestKit once; its findings (including unavailable browser tooling)
    go to ``overlay.md`` beside ``overlay-<width>.png`` in ``output_dir``. Returns the findings for strict/report callers."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    try:
        found = page_overlay(model, actual, site_root=site_root, pictures=output_dir)
    except Exception as exc:                                            # no Playwright, no Chromium: not laid is a finding too
        found = [f"‚ö†Ô∏è Èáç„Å≠„Çâ„Çå„Å™„ÅÑ: {type(exc).__name__}: {str(exc).splitlines()[0] if str(exc) else ''}"]
    if title is None:
        heading = re.search(r"<title\b[^>]*>(.*?)</title>", model, re.S | re.I)
        title = unescape(re.sub(r"<[^>]+>", "", heading[1])) if heading else actual.name
    (output_dir / "overlay.md").write_text(
        f"## üß™ Âûã √ó ÂÆüÁâ©: {title}\n\n" + ("".join(f"- {line}\n" for line in found) or "‚úÖ Èáç„Å™„Çã\n"), encoding="utf-8")
    return found


def _guide_rank(part: dict) -> int:
    """üóÇ Where a guide's tab, or a block of its üß© tab, stands: the tabs üß© Ê©üËÉΩ‰∏ÄË¶ß (or üìö Ê©üËÉΩÂÖ®‰∏ÄË¶ß) ¬∑ üî¨ Ê§úË®º„Ç¨„Ç§„Éâ ¬∑ üéû GIF „Éá„É¢, the
    sections üì• ÂèñÂæó ¬∑ ‚ñ∂Ô∏è ÂÆüË°å (every üß© opens with them), each in ``_PAGE_WORDS``'s words; then the repository's own, in their order."""
    keys = ("guide-features", "guide-verify", "guide-gif") if "label" in part else ("guide-get", "guide-run")
    name = part.get("label", part.get("title") if part.get("type") == "section" else None)
    if "label" in part and name == _PAGE_WORDS["guide-results"][0]:
        return 1
    words = [_PAGE_WORDS[key][0] for key in keys]
    return 0 if name == "üìö Ê©üËÉΩÂÖ®‰∏ÄË¶ß" else words.index(name) if name in words else len(words)


def guide_model(spec: Any, repository: str | None = None, *, module_base: str | None = None) -> str:
    """üß± The Âûã of a guide: what PSWB places for ``spec`` the same way for every repository ‚Äî the icon, title, description and badges
    (what the guide says of itself), the tabs in the guide's order (``_guide_rank``: üß© first, there even when the spec has none)
    with the üß© tab's sections ‚Äî üì• ÂèñÂæó ¬∑ ‚ñ∂Ô∏è ÂÆüË°å (there even when the spec lacks them), then the spec's own (titles only: a section's
    content, and the other tabs', is the repository's) ‚Äî then what stands below the tabs (the links; a page without the guide's tabs keeps its blocks, the badges first), with the way
    back for ``repository``. ``page_overlay`` lays it over the guide
    ``guide_site`` built from the same spec (its ``guide.page.json``)."""
    if not isinstance(spec, dict) or spec.get("schema") != PAGE_SCHEMA or not isinstance(spec.get("blocks"), list):
        raise ValueError(f"expected schema {PAGE_SCHEMA} with blocks")
    blocks = spec["blocks"]
    tabs = next((b for b in blocks if isinstance(b, dict) and b.get("type") == "tabs" and b.get("id") == "guide"), None)
    placed = [b for b in blocks if isinstance(b, dict) and b.get("type") == "badges"][:1]
    if tabs:
        ordered, dots = sorted(tabs["tabs"], key=_guide_rank), [{"type": "text", "text": "‚Ä¶"}]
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
    """üè∑ Where a page's names do not lie on ``name``, the one definition (a ``COMPONENTS`` title, a guide's title, a üß∞ card): its
    ``<title>`` holds it and its own heading (the first h1, else the h2 a tool's panel opens with) is it, each read without emoji, marks
    and spaces. [] when they agree."""
    bare = lambda text: re.sub(r"[\W_]+", "", unescape(re.sub(r"<[^>]+>", "", text)))
    title = re.search(r"<title>(.*?)</title>", page, re.S)
    heading = re.search(r"<h1\b[^>]*>(.*?)</h1>", page, re.S) or re.search(r'class="ui-panel\b[^"]*"[^>]*>\s*<h2\b[^>]*>(.*?)</h2>', page, re.S)
    said = lambda m: " ".join(unescape(re.sub(r"<[^>]+>", "", m[1])).split()) if m else ""
    found = []
    if not title or bare(name) not in bare(title[1]):
        found.append(f"üè∑ <title>„Äå{said(title)}„Äç‚â†„Äå{name}„Äç")
    if heading and bare(heading[1]) != bare(name):
        found.append(f"üè∑ Ë¶ãÂá∫„Åó„Äå{said(heading)}„Äç‚â†„Äå{name}„Äç")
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
    last.on("response", lambda response: errors.append(f"‚ö†Ô∏è Ë≥áÁî£ HTTP {response.status} {asset_url(response.url)}")
            if response.status >= 400 else None)
    last.on("requestfailed", lambda request: errors.append(f"‚ö†Ô∏è Ë≥áÁî£ requestfailed {asset_url(request.url)}: {request.failure}"))
    last.on("pageerror", lambda error: errors.append(f"‚ö†Ô∏è JavaScript {error}"))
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
        errors.append(f"‚ö†Ô∏è Ë™≠„ÅøËæº„ÅøÊú™ÂÆå‰∫Ü: {str(exc).splitlines()[0]}")
    broken = last.evaluate("""() => [...document.images].filter(img => (img.currentSrc || img.getAttribute('src') || img.srcset)
      && (!img.complete || img.naturalWidth === 0)).map(img => img.currentSrc || img.src || img.srcset)""")
    errors += [f"‚ö†Ô∏è Ë≥áÁî£ ÁîªÂÉè„ÇíË™≠„ÅøËæº„ÇÅ„Å™„ÅÑ {asset_url(src)}" for src in broken]
    errors += [f"‚ö†Ô∏è Ë≥áÁî£ resource load {asset_url(src)}" for src in last.evaluate("window.__pswbLoadErrors")]
    return last, overlay_frame(last), errors


def page_overlay(model: str, actual: str | Path, *, site_root: Path | str | None = None,
                 widths: Sequence[int] = (360, 1280), pictures: Path | str | None = None) -> list[str]:
    """üß™ Lay the Âûã ``model`` (the page PSWB places for the definition, e.g. ``guide_model``) over the ÂÆüÁâ© ``actual`` (the page as built)
    in Chromium (``launch_chromium``) at each width, each page in its own browser context (nothing kept between them), and say where they do not lie on each other: üåê the
    language, üß± the order of the parts (the header, the icon, the heading, the description, the badges, each tab, the open tab's sections,
    what stands below, the foot), üè∑ each part's words as shown (a tab, a section's heading, the door's current page), üìê each part's box beyond 8 px (above the open tab and
    the fixed parts whole, the rest by their left and right edges) and üè∑ a ``<title>`` that does not hold the heading (``name_overlay``),
    and üí• where the ÂÆüÁâ© lays two parts on each other (``overlay_collisions``: the children of one parent in the flow). [] when they
    coincide. A ``Path`` actual is served with its assets by BrowserTestKit's ``btk.serve_static`` from ``site_root`` (default:
    its parent). The model replaces only that URL's document in its own context: relative URLs, existing <base> and location.pathname
    keep their published meaning. HTML strings still work as standalone pages. HTTP errors, failed requests, JavaScript exceptions,
    broken images and incomplete loading are findings even when both pages fail alike. ``pictures``: a folder for
    ``overlay-<width>.png``, the ÂÆüÁâ© with the Âûã's boxes on it (üü© dashed lies on it, üü• off) and the ÂÆüÁâ©'s own extra parts (üü•).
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
                    for name in ("Âûã", "ÂÆüÁâ©"):
                        context = browser.new_context(viewport={"width": width, "height": 800})
                        try:
                            last, frame, errors = _overlay_inspect_page(
                                context, url, model, is_model=(name == "Âûã"),
                                origin=origin, timeout_error=PlaywrightTimeoutError,
                            )
                            frames.append(frame)
                            found += [f"{width}px {name} {line}" for line in dict.fromkeys(errors)]
                            if name == "Âûã":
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
    """üìê What ``page_overlay`` reads from a page open in Playwright (``page``, as it stands: a page that needs its Python answered or a
    case chosen first is read after that): ``lang``, ``title``, the top of the open tab (``panel``), the ``slots`` it lays the Âûã by
    (``[{key, name, box}]``, box ``[x, y, w, h, fixed]`` in page pixels) and the ``groups`` of boxes that sit beside each other
    (``[[name, box], ‚Ä¶]``: one parent's children in the flow) that ``overlay_collisions`` looks at."""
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
        add(key, e, ["heading", "description", "badges"].includes(key) ? said(e) : said(e.queryÎ≠xÔ¶ÚµÎ(ö+my÷FF◊Ví÷∆&V«2◊7vóF6Ö“≈∂FF◊Ví÷FW6ñv‚÷ñ6ˆÊñ5“#„∆FóbFF÷6á&ˆ÷R◊6∆˜C“'7vóF6ÜW2#‚p¢bs∆∆&V¬6∆73“'Ví◊v˜&∆B÷∆ÊrVí◊v˜&∆B◊7vóF6Ç#Ô	˘JB∆ñÁWBGóS“&6ÜV6∂&˜Ç"&ˆ∆S“'7vóF6Ç"FF÷6á&ˆ÷R◊7vóF6É“&∆&V«2"FF÷FVfV«C“&ˆfb"µˆ6á&ˆ÷U˜6ñBÇ'FWáEˆ∆ñ∂R"ó”„¬ˆ∆&V√„¬ˆFóc„¬˜FV◊∆FS‚rê¢fñWw2“""Ê¶ˆñ‚Übs«FV◊∆FRFF÷6á&ˆ÷R◊fñWs“'∂Ê÷W“'µˆ6á&ˆ÷U˜&W∆6W5ˆGG"áfñWu≤'&W∆6W2%“ó◊∂f˜&÷EˆGG"áfñWu≤'vUˆf˜&÷G2%“íñb'vUˆf˜&÷G2"ñ‚fñWrV«6R"'”„∆FóbFF÷6á&ˆ÷R◊6∆˜C“'6WGFñÊw2#Áµˆ6á&ˆ÷U˜&˜w5ˆáF÷¬áfñWu≤'6WGFñÊw2%“ó”¬ˆFócÁµˆ6á&ˆ÷U˜7vóF6ÜW5˜6∆˜BáfñWu≤'6WGFñÊw2%“ó“p¢bs∆FóbFF÷6á&ˆ÷R◊6∆˜C“&÷˜&R#Áµˆ6á&ˆ÷U˜&˜w5ˆáF÷¬áfñWu≤'67&VV‚%“ó”¬ˆFóc‚p¢bs∆FóbFF÷6á&ˆ÷R◊6∆˜C“'6fR#Áµˆ6á&ˆ÷U˜&˜w5ˆáF÷¬áfñWu≤'6fR%“ó◊µˆ6á&ˆ÷Uˆ'Fñf7E˜7V∆¬áfñWr¬'w&óFR"ó”¬ˆFóc‚p¢bs∆FóbFF÷6á&ˆ÷R◊6∆˜C“&˜V‚#Áµˆ6á&ˆ÷U˜&˜w5ˆáF÷¬áfñWu≤&˜V‚%“ó◊µˆ6á&ˆ÷Uˆ'Fñf7E˜7V∆¬áfñWr¬&67B"ó”¬ˆFóc„¬˜FV◊∆FS‚rf˜"Ê÷R¬fñWrñ‚6á&ˆ÷U≤'fñWw2%“ÊóFV◊2Çíê¢&WGW&‚Übs∆Fób6∆73“'Ví÷6á&ˆ÷RVí◊v˜&∆B÷ÜVB"ñC“'∂6á&ˆ÷U≤&ñB%◊“÷6á&ˆ÷R"FF◊Ví÷6á&ˆ÷R∆Ês“'∂6á&ˆ÷U≤&∆Êr%◊“'∑v˜&G7◊µˆ6á&ˆ÷U˜&W∆6W5ˆGG"Ü6á&ˆ÷U≤'&W∆6W2%“ó◊∂f˜&÷EˆGG"Ü6á&ˆ÷U≤'vUˆf˜&÷G2%“íñb'vUˆf˜&÷G2"ñ‚á7V2˜"∑“íV«6R"'”Á∑6Ü˜vÁ“p¢bs∆Êb6∆73“'Ví◊v˜&∆B◊Fˆˆ«2#Á∂ÜVG”¬ˆÊc„∆Fób6∆73“'Ví◊v˜&∆B◊6ñFR#Á∑6ñFW”¬ˆFócÁ∑fñWw7◊∂WF˜◊µˆ6á&ˆ÷Uˆñ6ˆÂˆÊ˜Fñ6RÇó”¬ˆFóc‚rê††•Ù555≤&6ÜBÊ772%““Ç$∆ñW"6ˆ◊ˆÊVÁG7≤ÁVí÷6ÜG∂Fó7∆ì¶f∆WÉ∂f∆WÇ÷Fó&V7Fñˆ„¶6ˆ«V÷„∂v£áá“ ¢"ÁVí÷6ÜB÷∆ˆw∂Fó7∆ì¶f∆WÉ∂f∆WÇ÷Fó&V7Fñˆ„¶6ˆ«V÷„∂v£áÉ∂ÜVñváC£CáfÉ∂÷ñ‚÷ÜVñváC£#CÉ∂˜fW&f∆˜s¶WFÛ∑FFñÊs£áÉ≤ ¢&&˜&FW#£Ç6ˆ∆ñBf"Ç“◊Ví÷&˜&FW"ì∂&˜&FW"◊&FóW3ßf"Ç“◊Ví◊&FóW2ó“ ¢"ÁVí÷6ÜB÷◊6w∂÷Ç◊vñGFÉ¶÷ñ‚ÉR√s#Çì∑FFñÊs£áÇgÉ∂&˜&FW"◊&FóW3ßf"Ç“◊Ví◊&FóW2ì∂˜fW&f∆˜r◊w&¶ÁóvÜW&W“ ¢"ÁVí÷6ÜB÷◊6r&W∂˜fW&f∆˜s¶WFÛ∂÷Ç◊vñGFÉ£S∑FFñÊs£áÉ∂&˜&FW"◊&FóW3ßf"Ç“◊Ví◊&FóW2ì∂&6∂w&˜VÊCßf"Ç“◊Ví◊ÊV¬ó“ ¢"ÁVí÷6ÜB÷◊6rF&∆W∂Fó7∆ì¶&∆ˆ6≥∂˜fW&f∆˜s¶WFÛ∂÷Ç◊vñGFÉ£W“ÁVí÷6ÜB÷◊6r¶ó2áFB«FÇó∂˜fW&f∆˜r◊w&¶ÁóvÜW&S∑fW'Fñ6¬÷∆ñv„ßF˜“"2	˘96V∆«2w&¢Ê'&˜r'V&&∆RÊVVG2ÊÚ6ñFWvó267&ˆ∆¬Ç3scê¢"ÁVí÷6ÜB◊ñ˜W∂∆ñv‚◊6V∆c¶f∆WÇ÷VÊC∂&6∂w&˜VÊCßf"Ç“◊Ví◊ÊV¬ó“ÁVí÷6ÜB◊ñ˜RÁVí÷6ÜB÷&ˆGó∑vÜóFR◊76Sß&R◊w&“ ¢"ÁVí÷6ÜB÷&˜G∂∆ñv‚◊6V∆c¶f∆WÇ◊7F'C∂&˜&FW#£Ç6ˆ∆ñBf"Ç“◊Ví÷&˜&FW"ó“ ¢"ÁVí÷6ÜB◊&V7FñˆÁ7∂Fó7∆ì¶f∆WÉ∂f∆WÇ◊w&ßw&∂v£áÉ∂∆ñv‚÷óFV◊3¶6VÁFW#∂÷&vñ‚◊F˜£áá“ ¢"ÁVí÷6ÜB◊&V7FñˆÁ2'WGFˆÁ∂fˆÁC¶ñÊÜW&óC∂÷ñ‚÷ÜVñváC£3'É∑FFñÊs£áÉ∂&˜&FW#£Ç6ˆ∆ñBf"Ç“◊Ví÷&˜&FW"ì∂&˜&FW"◊&FóW3£gÉ≤ ¢&&6∂w&˜VÊCßG&Á7&VÁC∂6ˆ∆˜#¶ñÊÜW&óC∂7W'6˜#ßˆñÁFW'“ ¢"ÁVí÷6ÜB◊&V7FñˆÂ∂&ñ◊&W76VC◊G'VU◊∂&˜&FW"÷6ˆ∆˜#ßf"Ç“◊Ví÷66VÁBì∂&6∂w&˜VÊCßf"Ç“◊Ví◊ÊV¬ó“ ¢"ÁVí÷6ÜB◊&V7B¬ÁVí÷6ÜB÷∆ñÊ∑∂˜6óGì¢„cG“ÁVí÷6ÜB÷◊6s¶Ü˜fW"¶ó2ÇÁVí÷6ÜB◊&V7B¬ÁVí÷6ÜB÷∆ñÊ≤í¬ÁVí÷6ÜB◊&V7C¶fˆ7W2◊fó6ñ&∆R¬ ¢"ÁVí÷6ÜB÷∆ñÊ≥¶fˆ7W2◊fó6ñ&∆R¬ÁVí÷6ÜB◊&V7FñˆÁ3¶Ü2Éß˜˜fW"÷˜V‚íÁVí÷6ÜB◊&V7G∂˜6óGì£“ ¢"ÁVí÷6ÜB◊ñ6∂W'∂÷&vñ„£GÇ∂ñÁ6WC¶WFÛ∑˜6óFñˆ‚÷&V¶&∆ˆ6≤÷VÊB7‚÷ñÊ∆ñÊR÷VÊC∑˜6óFñˆ‚◊G'í÷f∆∆&6∑3¶f∆ó÷&∆ˆ6≤∆f∆ó÷ñÊ∆ñÊS≤ ¢'FFñÊs£áÉ∂&˜&FW#£Ç6ˆ∆ñBf"Ç“◊Ví÷&˜&FW"ì∂&˜&FW"◊&FóW3£gÉ∂&6∂w&˜VÊCßf"Ç“◊Ví◊ÊV¬ì∂6ˆ∆˜#¶ñÊÜW&óG“ ¢"ÁVí÷6ÜB◊ñ6∂W#ß˜˜fW"÷˜VÁ∂Fó7∆ì¶f∆WÉ∂f∆WÇ◊w&ßw&∂v£áá“ ¢"ÁVí÷6ÜB÷f˜&◊∂Fó7∆ì¶f∆WÉ∂v£áÉ∂∆ñv‚÷óFV◊3¶f∆WÇ÷VÊC∑˜6óFñˆ„ß7Fñ6∑ì∂&˜GFˆ”£∑FFñÊs£áÇ∂&6∂w&˜VÊCßf"Ç“◊Ví÷&ró“ ¢"ÁVí÷6ÜB÷f˜&“FWáF&V∂f∆WÉ£∂÷ñ‚◊vñGFÉ£∂÷ñ‚÷ÜVñváC£CáÉ∂fˆÁC¶ñÊÜW&óG“ ¢"ÁVí÷6ÜB÷6Üó7∂Fó7∆ì¶f∆WÉ∂f∆WÇ◊w&ßw&∂v£áÉ∂÷&vñ„£“ÁVí÷6ÜB÷6Üó3¶V◊Gó∂Fó7∆ì¶ÊˆÊW◊“"ê††•Ù•5≤&∆ˆ6¬÷÷ˆFV¬Êß2%““""" ¢Ú¢¢FÜR6Ü&VB'&˜w6W"Á7vW"VÊvñÊR‚6ˆÁ7G'V7Fñˆ‚ÊBv&’'VÁFñ÷RÇíÊWfW"˜V‚FÜR÷ˆFV¬vVñváG3≤v&“ÇíFˆW2¬vÜV‚FÜRW'6ˆ‚6ñBñW2‚¢¶ñ◊˜'B∑7F'EF6∑“g&ˆ“"‚ˆ7ñÊ2◊F6≤Êß2#∞†¢Ú¢¢	˙zFÜR6÷∆∆W"fñ∆&∆RW7Fñ÷FRñ‚vî#¢FWfñ6T÷V÷˜'íÜ6ˆ'6R'V6∂WBFÜR'&˜w6W"&W˜'G2íÊBFÜR•2ÜV∆ñ÷óBÜW"◊F"6Vñ∆ñÊrí‡¢¢∂VW˜6óFófRÜVW7Fñ÷FW26ˆÁ6W'fFófS¢ÊWfW"&˜VÊBFÜV“ví˜"Wv&B¬WÜ6WBFÜR∂Ê˜v‚Bvî"6á&ˆ÷R6Vñ∆ñÊrvóFÜñ‚#Sb∂î"‡¢¢'&˜w6W"FÜBWá˜6W2ÊVóFÜW"ÜñÊ6«VFñÊr6f&ííÜ2ÊÚW7Fñ÷FS≤FWfñ6RñFVÁFóGíó2Ê˜BWfñFVÊ6RˆbW6&∆R÷V÷˜'í‚¢¶Wá˜'BgVÊ7Fñˆ‚FWfñ6T÷V÷˜'îv"á∂ÊfñvF˜#¢Êb“v∆ˆ&≈FÜó2ÊÊfñvF˜"ÛÚ∑“¬W&f˜&÷Ê6S¢W&b“v∆ˆ&≈FÜó2ÁW&f˜&÷Ê6W““∑“ó∞¢6ˆÁ7BÜVv#◊W&cÚÊ÷V÷˜'ìÚÊß4ÜV6ó¶T∆ñ÷óBÛ"¢£3«&˜VÊFVC‘÷FÇÁ&˜VÊBÜÜVv"£ÇíÛÉ∞¢6ˆÁ7BÜV÷ÜVv#„”B”"¢¢”"bfÜVv#√CÛCß&˜VÊFVC„bg&˜VÊFVC√÷ÜVv#˜&˜VÊFVC¶ÜVv#∞¢6ˆÁ7B∂Ê˜v„’∂ÊbÊFWfñ6T÷V÷˜'í∆ÜV“Êfñ«FW"Üv#”‰ÁV÷&W"Êó4fñÊóFRÜv"íbfv#„ì∞¢&WGW&‚∂Ê˜v‚Ê∆VÊwFÉÙ÷FÇÊ÷ñ‚Ç‚‚Ê∂Ê˜v‚ìßVÊFVfñÊVC∞ß–†¢ÚÚ'VÁFñ÷R∑v∆∆÷¬÷ˆFV¬¬∆óFS˜”¢∆óFRó2∆ñváFW"tuTbf˜"FWfñ6RvóFÇ∆óGF∆R÷V÷˜'í‡¢ÚÚßVFvR∑v&“Çí¬6∆˜6RÇó“ÜÊ∆í÷ßVFvRÊß2w27&VFTÊ∆îßVFvRÇíì¢7F'G2vÜV‚FÜRvVñváG2FÚÊBó2&V∆V6VBvóFÇFÜV“‡¶Wá˜'BgVÊ7Fñˆ‚7&VFT∆ˆ6ƒ÷ˆFV¬á'VÁFñ÷R¬∞¢ñ◊˜'D÷ˆGV∆R“W&¬”‚ñ◊˜'BáW&¬í¿¢fWF6Öv6““W&¬”‚fWF6ÇáW&¬í¿¢6ˆÊÊV7Fñˆ‚“Çí”‚v∆ˆ&≈FÜó2ÊÊfñvF˜#ÚÊ6ˆÊÊV7Fñˆ‚¿¢∆ˆEFñ÷V˜WD◊2“É¿¢‰7GÇ“#CÇ¿¢÷V÷˜'í“FWfñ6T÷V÷˜'îv"¿¢∆V‰v"“B¿¢&VgW6Tv"“¿¢ßVFvR“ÁV∆¬¿¢vR“v∆ˆ&≈FÜó2¿ß““∑“ó∞¢ñbÇÁV÷&W"Êó56fTñÁFVvW"Ü‰7GÇó«∆‰7GÉ√"óFá&˜rÊWr&ÊvTW'&˜"Ç&‰7GÇ◊W7B&R‚ñÁFVvW"„“""ì∞¢∆WB∆∆”÷ÁV∆¬∆∆∆‘fóC÷ÁV∆¬∆'W7ì÷f«6R«v&÷ñÊs÷ÁV∆¬∆∆ˆFñÊs÷ÁV∆¬«&WFó&ñÊs÷ÁV∆¬«&V∆V6Tfñ∆VC÷f«6R∆ßVFvTWˆ6É”∞¢ÚÚ	˙zFÜR÷V÷˜'íwV&C¢&V∆˜r∆V‰v"¬FÜR∆ñváFW"vVñváG2ávÜV‚FÜRvRÜ2FÜV“íÊBÜ∆bFÜR6ˆÁFWáBè	˘JrFˆˆ«2FÜV‚7Fíˆfbí¬FÜP¢ÚÚßVFvRˆÊ«íˆÊ6RFÜRÁ7vW"÷ˆFV¬ó2ñ„≤&V∆˜r&VgW6Tv"¬ˆÊ«íFÜR∆ñváFW"vVñváG2¬˜"ÊÚÁ7vW"÷ˆFV¬B∆¬áFÜRßVFvR∆ˆÊRí‡¢ÚÚ‚'6VÁB˜"ñÁf∆ñBW7Fñ÷FRó2Ê˜BWfñFVÊ6RFÜBFÜRgV∆¬÷ˆFV¬fóG2‡¢ÚÚˆÊ«í‚Wá∆ñ6óF«í7W∆ñVB∆óFR÷ˆFV¬÷í&RGFV◊FVBñ‚FÜB66R‡¢6ˆÁ7B∆„“Çì”Á∂6ˆÁ7Bˆ'6W'fVC÷÷V÷˜'íÇí∆v#‘ÁV÷&W"Êó4fñÊóFRÜˆ'6W'fVBíbfˆ'6W'fVC„ˆˆ'6W'fVCßVÊFVfñÊVC∞¢6ˆÁ7B∆WfV√÷v#””◊VÊFVfñÊVG«∆v#«&VgW6Tv#Ú&ÊˆÊR#¶v#∆∆V‰v#Ú&∆V‚#¢&gV∆¬#∞¢6ˆÁ7B÷ˆFV√÷∆WfV√””“&gV∆¬#˜'VÁFñ÷RÊ÷ˆFV√ß'VÁFñ÷RÊ∆óFSÛÚÜ∆WfV√””“&∆V‚#˜'VÁFñ÷RÊ÷ˆFV√¶ÁV∆¬ì∞¢ÚÚÜ∆bFÜR6ˆÁFWáBˆÊ«ívÜV‚FÜR6÷RgV∆¬vVñváG27Fí∆ˆFVBˆ‚∆V‚FWfñ6R‚∆ñváFW"tuTb«&VGí6fW2÷V÷˜'í¬6ÚóB∂VW2‰7GÄ¢ÚÚÜÜ«fñÊr#CÇFÚ#Bv˜V∆BG&˜ˆ6≤w2„3Cí◊Fˆ∂V‚&ˆ◊Bí‚Fˆˆ«27Fñ∆¬ÊVVBgV∆¬∆‚‡¢6ˆÁ7BÂˆ7GÉ÷∆WfV√””“&gV∆¬'«∆÷ˆFV√””◊'VÁFñ÷RÊ∆óFSˆ‰7GÉ§÷FÇÊf∆ˆ˜"Ü‰7GÇÛ"ì∞¢&WGW&‚∂∆WfV¬∆v"∆Âˆ7GÇ∆÷ˆFV«◊”∞¢ÚÚ6V∆V7FófR6∆˜6RGW&ñÊrVÊFñÊr∆ˆB◊W7BÊ˜B&RVÊFˆÊR'íóG2FVfW'&VBv∂R‡¢6ˆÁ7Bv∂S÷Wˆ6É”Áµ&ˆ÷ó6RÁ&W6ˆ«fRÇíÁFÜV‚ÇÇì”Á∂ñbÜWˆ6É””÷ßVFvTWˆ6Çó&WGW&‚ßVFvSÚÁv&”Ú‚Çó“íÊ6F6ÇÇÇì”Á∑“ó”∞¢ÚÚˆÊ«íVW7Fñˆ‚¬˜"v&“Çí¬∆ˆG2FÜR÷ˆFV√≤6ˆÊ7W'&VÁBvVÊW&Fñˆ‚ó2«&VGíwV&FVB'í'W7í‡¢6ˆÁ7Bv6”◊'VÁFñ÷RÁv∆∆÷≤'v6“˜v∆∆÷Áv6“"∆∆ñ#“Çì”Êñ◊˜'D÷ˆGV∆Rá'VÁFñ÷RÁv∆∆÷≤&ñÊFWÇÊß2"í¿¢∆ˆC÷7ñÊ26Ü˜s”Á∞¢ñbá&V∆V6Tfñ∆VBóFá&˜rÊWrW'&˜"Ç.8:.88~8:æ8).{X.K®n8~8ﬁ8Ó8æ8)>8~8~8˛8.89Æ8;Œ8+é8).ôhæ8ﬁyªN8~8n8˛88^8B"ì∞¢ñbá&WFó&ñÊróFá&˜rÊWrW'&˜"Ç.8:.88~8:æ8Ó{X.K®n[Ë^88~8í"ì∞¢6ˆÁ7BfóC◊∆‚Çí∆Wˆ6É÷ßVFvTWˆ6É∞¢ñbÇfóBÊ÷ˆFV¬ó∂ñbÜfóBÊv#””◊VÊFVfñÊVBóFá&˜rÊWrW'&˜"Ç/	˙z8:8:.8:Æi Æäk>kä√¢ãªﬁòx˛8:.88~8:æ8Œh»~ZÈÆ8^8(Œ8n8N8Ó8æ8)2"ì≤ÚÚ)™˚àÚó2FÜR6∆∆W"w2FÚFBÜ6ÜBÊß2&VfóÜW2óBê¢v∂RÜWˆ6Çì∑Fá&˜rÊWrW'&˜"Ü	˙zG∂fóBÊv'“t#¢8>8Óz∫˛i æ8Ó8:8:.8:Æ8~8˛8:.88~8:æ8).ä™ﬁ8˛ãÎŒ8(8Ó8æ8)6ó–¢ñbÜfóBÊ∆WfV√””“&gV∆¬"óv∂RÜWˆ6Çì≤ÚÚ)©n˚àÚFÜRßVFvR7F'G2vóFÇFÜRÁ7vW"÷ˆFV¿¢6ˆÁ7BF6≥◊7F'EF6≤Ü7ñÊ26ñvÊ√”Á∞¢6Ü˜rÇ.(˚2	˙Ib∆∆÷Ê7(
b"«∑“ì∞¢6ˆÁ7Bµv∆∆÷”÷vóB∆ñ"Çì∞¢6ñvÊ¬ÁFá&˜tñd&˜'FVBÇì≤ÚÚ‚&˜'FVBGñÊ÷ñ2ñ◊˜'B◊W7BÊ˜B6ˆÁ7G'V7B‚VÊvñÊP¢6ˆÁ7BVÊvñÊS÷ÊWrv∆∆÷á∂FVfV«Cßv6◊“ì∞¢∆WB6∆VÁW∞¢6ˆÁ7B&V∆V6S“Çì”Â&ˆ÷ó6RÁ&W6ˆ«fRÇíÁFÜV‚ÇÇì”ÊVÊvñÊRÊWÜóCÚ‚ÇííÁFÜV‚ÇÇì”ÁG'VR¬Çì”Êf«6Rì∞¢6ˆÁ7B7F˜“Çì”Á∞¢6∆VÁW◊&V∆V6RÇì≤ÚÚFÚÊ˜B÷6≤FÜR∆ˆBfñ«W&R˜"Fñ÷V˜W@¢&WFó&ñÊs÷6∆VÁW∞¢”∞¢6ñvÊ¬ÊFDWfVÁD∆ó7FVÊW"Ç&&˜'B"«7F˜«∂ˆÊ6SßG'VW“ì∞¢∆WB∆ˆFVDgFW$&˜'C÷f«6S∞¢G'ó∞¢∆WBñÊóFñ∆ó¶ñÊs÷f«6S∞¢vóBVÊvñÊRÊ∆ˆD÷ˆFVƒg&ˆ’W&¬ÜfóBÊ÷ˆFV¬«∂Âˆ7GÉ¶fóBÊÂˆ7GÇ«6ñvÊ¬«&ˆw&W746∆∆&6≥¢á∂∆ˆFVB«F˜F«“ì”Á∞¢ñbá6ñvÊ¬Ê&˜'FVG«∆ñÊóFñ∆ó¶ñÊró&WGW&„∞¢ñÊóFñ∆ó¶ñÊs◊F˜F√„bf∆ˆFVC„◊F˜F√∞¢ñbÜñÊóFñ∆ó¶ñÊró6Ü˜rÇ.(˚2	˙Ib8:.88~8:æ8).Xâﬁi…˛X…nKäﬁ(
b"«∑“ì∞¢V«6R6Ü˜rÜ(˚2	˙IbG∑F˜F√Ù÷FÇÁ&˜VÊBÉ¶∆ˆFVB˜F˜F¬ì£“R+rG¥÷FÇÁ&˜VÊBÜ∆ˆFVBÛ"¢£#ó“ÚG¥÷FÇÁ&˜VÊBáF˜F¬Û"¢£#ó“‘&«∑f«VS¶∆ˆFVB∆÷ÉßF˜F«“ì∞¢◊“ì∞¢∆ˆFVDgFW$&˜'C◊6ñvÊ¬Ê&˜'FVC∞¢6ñvÊ¬ÁFá&˜tñd&˜'FVBÇì∞¢∆∆‘fóC÷fóC∑&WGW&‚∆∆”÷VÊvñÊS∞¢÷6F6ÇÜW'&˜"ó∞¢ñbÇ6∆VÁWó7F˜Çì∞¢ÚÚ‚V&«íWÜóB6‚&V6VFRFÜR&˜fñFW"w2v˜&∂W"7&VFñˆ‚‚ñbFÜ@¢ÚÚ∆ˆBÊWfW'FÜV∆W72&W6ˆ«fW2¬WÜóBFÜRÊ˜r÷ñÊóFñ∆ó¶VBVÊvñÊR2vV∆¬‡¢ñbÜ∆ˆFVDgFW$&˜'Bñ6∆VÁW÷6∆VÁWÁFÜV‚á&V∆V6Rì∞¢6ˆÁ7B&'&ñW#◊&WFó&ñÊs÷6∆VÁW∞¢ÚÚ∂VWFÜR&WFó&V÷VÁBwV&BVÁFñ¬FÜRVÊFW&«ññÊr∆ˆBÊB6∆VÁW&˜FÇ6WGF∆R‡¢&'&ñW"ÁFÜV‚Üˆ≥”Á∂ñbá&WFó&ñÊs””÷&'&ñW"ó∑&WFó&ñÊs÷ÁV∆√∑&V∆V6Tfñ∆VC“ˆ∑◊“ì∞¢Fá&˜rW'&˜#∞¢÷fñÊ∆«ó∑6ñvÊ¬Á&V÷˜fTWfVÁD∆ó7FVÊW"Ç&&˜'B"«7F˜ó–¢“«∑Fñ÷V˜WD◊3¶∆ˆEFñ÷V˜WD◊7“ì∞¢∆ˆFñÊs◊F6≥∞¢G'ó∂6ˆÁ7BVÊvñÊS÷vóBF6≤Á&ˆ÷ó6S∂ñbÜfóBÊ∆WfV¬”“&gV∆¬"óv∂RÜWˆ6Çì∑&WGW&‚VÊvñÊW÷fñÊ∆«ó∂ñbÜ∆ˆFñÊs””◊F6≤ñ∆ˆFñÊs÷ÁV∆«–¢”∞¢ÚÚ	˘JrFˆˆ«2∂∆ó7B¬6∆«”¢fó'7BFÜR÷ˆFV¬÷í6∆¬FÜRGfW'Fó6VBFˆˆ«2Ü6∆¬ÜÊ÷R¬&wV÷VÁG2í(i"∑&W7V«G“ì≤FÜVó"&W7V«G2¶ˆñ‚FÜRF∆∞¢6ˆÁ7BTîUC◊∑FV◊W&GW&S£„2∆6ÜE˜FV◊∆FUˆ∑v&w3ß∂VÊ&∆U˜FÜñÊ∂ñÊs¶f«6W◊“¿¢&ˆˆ◊ì“Çì”Á∂6ˆÁ7BñÊfÛ÷∆∆“ÊvWD∆ˆFVD6ˆÁFWáDñÊfÛÚ‚ÇìÛ˜∑”∑&WGW&‚∆∆‘fóCÚÊ∆WfV√””“&gV∆¬"bd÷FÇÊ÷ñ‚Ü∆∆‘fóBÊÂˆ7GÇ∆ñÊfÚÊÂˆ7GÉÛÛ∆ñÊfÚÊÂˆ7GÖ˜G&ñÁ«∆ñÊfÚÊÂˆ7Gá«√ì„”#Cá”≤ÚÚ	˘JrFˆˆ«2ÊVVBFÜR&ˆˆ–¢6ˆÁ7BvVÊW&FS÷7ñÊ2Ü÷W76vW2«6Ü˜r∆∆ñ÷óC”#Sb«Fˆˆ«3÷ÁV∆¬ì”Á∞¢ñbáv&÷ñÊró∑6Ü˜rÇ.(˚2	˘JR(
b"«∑“ì∂vóBv&÷ñÊrÊ6F6ÇÜW'&˜#”Á∂ñbÜW'&˜#ÚÊÊ÷S””“$&˜'DW'&˜"'«∆W'&˜#ÚÊÊ÷S””“%Fñ÷V˜WDW'&˜""óFá&˜rW'&˜'“ó“ÚÚ	˘JRVW7Fñˆ‚GW&ñÊrv&“ÇívóG2f˜"óB¬FÜV‚&VG2ˆ‚g&ˆ“ó@¢ñbÜ'W7íóFá&˜rÊWrW'&˜"Ç.yI˛hâKäﬁ8~8í"ì∞¢'W7ì◊G'VS∞¢G'ó∞¢ñbÇ∆∆“ñvóB∆ˆBá6Ü˜rì∞¢∆WB˜WGWC“""«Fˆ∂VÁ3”∞¢6ˆÁ7B7F'C◊W&f˜&÷Ê6RÊÊ˜rÇí«VñWC◊≤‚‚ÂTîUG”∞¢ñbáFˆˆ«3ÚÊ∆ó7BÊ∆VÊwFÇbg&ˆˆ◊íÇíó≤ÚÚ	˘Jr6÷∆¬÷ˆFV¬Á7vW'22&Vf˜&P¢∆WB÷W76vS◊∑”∞¢G'ó∂6ˆÁ7Bfó'7C÷vóB∆∆“Ê7&VFT6ÜD6ˆ◊∆WFñˆ‚á∂÷W76vW2«Fˆˆ«3ßFˆˆ«2Ê∆ó7B«Fˆˆ≈ˆ6Üˆñ6S¢&WFÚ"∆÷Ö˜Fˆ∂VÁ3¶∆ñ÷óB¬‚‚ÁVñWG“ì∞¢÷W76vS÷fó'7BÊ6Üˆñ6W3ÚÂ≥”ÚÊ÷W76vSÛ˜∑”∑Fˆ∂VÁ2≥÷fó'7BÁW6vSÚÊ6ˆ◊∆WFñˆÂ˜Fˆ∂VÁ3ÛÛ÷6F6á∑“ÚÚ(˚ÇÊÚFˆˆ¬73¢Á7vW"2&Vf˜&P¢6ˆÁ7B6∆«3÷÷W76vRÁFˆˆ≈ˆ6∆«3Ûıµ”∞¢ñbÇ6∆«2Ê∆VÊwFÇbf÷W76vRÊ6ˆÁFVÁBó∂˜WGWC÷÷W76vRÊ6ˆÁFVÁC∑6Ü˜rÜ˜WGWBì∑&WGW&‚∂˜WGWB«Fˆ∂VÁ2«6V6ˆÊG3¢áW&f˜&÷Ê6RÊÊ˜rÇí◊7F'BíÛ∆∆∆◊◊–¢ñbÜ6∆«2Ê∆VÊwFÇó∂÷W76vW3’≤‚‚Ê÷W76vW2«∑&ˆ∆S¢&76ó7FÁB"∆6ˆÁFVÁC¶÷W76vRÊ6ˆÁFVÁCÛÚ""«Fˆˆ≈ˆ6∆«3¶6∆«7’”∞¢f˜"Ü6ˆÁ7B6∆¬ˆb6∆«2ñ÷W76vW2ÁW6Çá∑&ˆ∆S¢'Fˆˆ¬"«Fˆˆ≈ˆ6∆≈ˆñC¶6∆¬ÊñB∆6ˆÁFVÁC¢ÜvóBFˆˆ«2Ê6∆¬Ü6∆¬ÊgVÊ7Fñˆ‚ÊÊ÷R∆6∆¬ÊgVÊ7Fñˆ‚Ê&wV÷VÁG2ííÁ&W7V«G“ì∞¢ˆ&¶V7BÊ76ñv‚áVñWB«∑Fˆˆ«3ßFˆˆ«2Ê∆ó7B«Fˆˆ≈ˆ6Üˆñ6S¢&ÊˆÊR'“ó–¢–¢vóB∆∆“Ê7&VFT6ÜD6ˆ◊∆WFñˆ‚á∂÷W76vW2∆÷Ö˜Fˆ∂VÁ3¶∆ñ÷óB¬‚‚ÁVñWB«7G&V”ßG'VR∆ˆ‰FF¶6áVÊ≥”Á∞¢˜WGWB≥÷6áVÊ≤Ê6Üˆñ6W3ÚÂ≥”ÚÊFV«FÚÊ6ˆÁFVÁCÛÚ"#∑Fˆ∂VÁ2≤≥∑6Ü˜rÜ˜WGWBì∞¢◊“ì∞¢&WGW&‚∂˜WGWB«Fˆ∂VÁ2«6V6ˆÊG3¢áW&f˜&÷Ê6RÊÊ˜rÇí◊7F'BíÛ∆∆∆◊”∞¢÷fñÊ∆«ó∂'W7ì÷f«6W–¢”∞¢ÚÚv&÷ñÊrFÜR'VÁFñ÷R6ÊÊ˜BñÁfˆ∂R∆ˆD÷ˆFVƒg&ˆ’W&¬¬WfV‚vÜV‚FÜR'&˜w6W"Ü266ÜVB÷ˆFV¬‡¢6ˆÁ7Bg'Vv√“Çì”Á∂6ˆÁ7B∆ñÊS÷6ˆÊÊV7Fñˆ‚Çì∑&WGW&‚∆ñÊRbbÜ∆ñÊRÁ6fTFF«¬ÚÖÁ¬“ï≥#5÷rBÚÁFW7BÜ∆ñÊRÊVffV7FófUGóW«¬""íó”∞¢∆WBfWF6ÜVC÷f«6S≤ÚÚFÜR6ˆFRˆÊ6S¢ÜÊBFÜB∂VW2÷˜fñÊrÊV"	˘*¬fWF6ÜW2Ê˜FÜñÊr÷˜&P¢vVÊW&FRÁv&’'VÁFñ÷S“Çì”Á∂ñbÇfWF6ÜVBbb∆∆“bb'W7íbbg'Vv¬Çíbg∆‚ÇíÊ÷ˆFV¬ó∂fWF6ÜVC◊G'VS∂∆ñ"ÇíÊ6F6ÇÇÇì”Á∑“ì∂fWF6Öv6“áv6“íÊ6F6ÇÇÇì”Á∑“ó◊”∞¢vVÊW&FRÊg'Vv√÷g'Vv√∞¢vVÊW&FRÁ∆„◊∆„≤ÚÚ	˙z∂∆WfV√¢gV∆¬¬∆V‚¬ÊˆÊR¬v"¬÷ˆFV¬¬Âˆ7Gá”¢vÜBFÜRÊWáB∆ˆBv˜V∆B&V@¢ÚÚVÊ∆ˆBVóFÜW"&W6ñFVÁB÷ˆFV¬¬˜"&˜FÇ'íFVfV«B‚7FófRƒƒ“ñÊfW&VÊ6Ró2Ê˜BñÁFW''WFVB‡¢vVÊW&FRÁVÊ∆ˆC÷7ñÊ2áF&vWC“&∆¬"ì”Á∞¢ñbÇ≤&∆¬"¬&∆∆“"¬&Ê∆í%“ÊñÊ6«VFW2áF&vWBíóFá&˜rÊWr&ÊvTW'&˜"Ç'VÊ∆ˆBF&vWC¢∆¬¬∆∆“¬Ê∆í"ì∞¢ñbáF&vWB”“&Ê∆í"bf'W7íbb∆ˆFñÊróFá&˜rÊWrW'&˜"Ç.yI˛hâKäﬁ8~8í"ì∞¢ñbáF&vWB”“&∆∆“"ó∂ßVFvTWˆ6Ç≤≥∂ßVFvSÚÊ6∆˜6SÚ‚Çó–¢ñbáF&vWC””“&Ê∆í"ó&WGW&„∞¢ñbÜ∆ˆFñÊró∂∆ˆFñÊrÊ6Ê6V¬Çì∑&WGW&Á–¢ñbá&WFó&ñÊró&WGW&‚&WFó&ñÊs∞¢6ˆÁ7BVÊvñÊS÷∆∆”∂∆∆”÷ÁV∆√∂∆∆‘fóC÷ÁV∆√∞¢ñbÜVÊvñÊRó∞¢6ˆÁ7B6∆VÁW◊&WFó&ñÊs’&ˆ÷ó6RÁ&W6ˆ«fRÇíÁFÜV‚ÇÇì”ÊVÊvñÊRÊWÜóCÚ‚Çíì∞¢G'ó∂vóB6∆VÁW÷6F6ÇÜW'&˜"ó∑&V∆V6Tfñ∆VC◊G'VS∑Fá&˜rW'&˜'–¢fñÊ∆«ó∂ñbá&WFó&ñÊs””÷6∆VÁWó&WFó&ñÊs÷ÁV∆«–¢–¢”∞¢ÚÚ	˘JRv&“Ü÷W76vW2¬6Ü˜r¬Fˆˆ«2ì¢vÜBFÜRfó'7BVW7Fñˆ‚v˜V∆BvóBf˜"¬FˆÊRÜVB(	BFÜRvVñváG2á6Ü˜r2f˜"VW7Fñˆ‚í¬FÜV‚ˆÊRFˆ∂V‡¢ÚÚˆbFÜW6R÷W76vW2¬2FÜRfó'7B72ˆbVW7Fñˆ‚6VÊG2FÜV”¢FÜR∆∆÷Ê76ˆÁFWáB∂VW2FÜR&ˆ◊BóB∆7B&VBÊB&WW6W2óG26ˆ÷÷ˆ‡¢ÚÚ7F'B¬6ÚVW7Fñˆ‚vÜ˜6R7ó7FV“&ˆ◊BÜÊBFˆˆ«2í&Vvñ‚FÜR6÷R&VG2ˆÊ«íFÜR&W7B‚ÊÚFF◊6fW"6ÜV6≥¢FÜR6∆∆W"6∂VBfó'7B‡¢vVÊW&FRÁv&”“Ü÷W76vW2«6Ü˜s“Çì”Á∑“«Fˆˆ«3’µ“ì”Áv&÷ñÊsÛÛ“Ü7ñÊ2Çì”Á∂ñbÜ'W7íó&WGW&„∂'W7ì◊G'VS∞¢G'ó∂ñbÇ∆∆“ñvóB∆ˆBá6Ü˜rì∂vóB∆∆“Ê7&VFT6ÜD6ˆ◊∆WFñˆ‚á∂÷W76vW2∆÷Ö˜Fˆ∂VÁ3£¬‚‚ÂTîUB¬‚‚‚áFˆˆ«2Ê∆VÊwFÇbg&ˆˆ◊íÇì˜∑Fˆˆ«2«Fˆˆ≈ˆ6Üˆñ6S¢&WFÚ'”ß∑“ó“ó–¢fñÊ∆«ó∂'W7ì÷f«6W◊“íÇíÊfñÊ∆«íÇÇì”Á∑v&÷ñÊs÷ÁV∆«“ì∞¢ÚÚ	˘™¢∆VfñÊrFÜRvRÜ˜"óG2&6≤÷f˜'v&B66ÜRívófW2FÜR÷V÷˜'í&6≥≤FÜRÊWáBVW7Fñˆ‚∆ˆG2vñ‚‡¢vSÚÊFDWfVÁD∆ó7FVÊW#Ú‚Ç'vVÜñFR"¬Çì”Á∂ñbÜ∆ˆFñÊw«¬'W7íñvVÊW&FRÁVÊ∆ˆBÇíÊ6F6ÇÇÇì”Á∑“ó“ì∞¢&WGW&‚vVÊW&FS∞ß–¢"" †•Ù•5≤&Ê∆í÷ßVFvRÊß2%““""""Ú¢˜FñˆÊ¬∆ˆ6¬VÁFñ∆÷VÁBßVFvR‚ñ◊˜'FñÊrFÜó2÷ˆGV∆RFˆW2Ê˜BfWF6Ç÷ˆFV¬‚¢¶ñ◊˜'B∑v˜&∂W$6∆ñVÁG“g&ˆ“"‚ˆ7ñÊ2◊F6≤Êß2#∞†¶6ˆÁ7BE$Â4dı$‘U%2“&áGG3¢Úˆ6F‚Êß6FV∆óg"ÊÊWBˆÁ“ÙáVvvñÊvf6R˜G&Á6f˜&÷W'42„Ç„ˆFó7B˜G&Á6f˜&÷W'2Ê÷ñ‚Êß2#∞¶6ˆÁ7Bt4““&áGG3¢Úˆ6F‚Êß6FV∆óg"ÊÊWBˆÁ“ˆˆÊÁá'VÁFñ÷R◊vV$„#"„÷FWb„##SCí”ÉñcÉ#f&BˆFó7BÚ#∞¢ÚÚFÜRñÊÊVB6ˆ÷◊VÊóGíWá˜'BÜ2FÜW6RÙ‰ÂÇfñ∆W2‚FÜVó"t4“7W˜'Bˆ67W&7íó0¢ÚÚ‚WáW&ñ÷VÁB¬Ê˜BñÊfW'&VBg&ˆ“fñ∆R&W6VÊ6R‚˜&ñvñÊ¬g3"&V÷ñÁ2FÜR&VfW&VÊ6R‡¶6ˆÁ7B4Ù‘’T‰ïEí“∂÷ˆFV√¢&ˆÊÁÇ÷6ˆ÷◊VÊóGíˆ◊V«Fñ∆ñÊwV¬‘÷ñÊîƒ◊c"‘√b÷÷Ê∆í◊ÜÊ∆í‘Ù‰ÂÇ"¬&Wfó6ñˆ„¢&6VFc6C#f3F#3C6#cCc&&VFf#cF36CvR"¿¢FÉ¢'∂÷ˆFV«“˜&W6ˆ«fR˜∑&Wfó6ñˆÁ“Ú"¬7V&fˆ∆FW#¢&ˆÊÁÇ'”∞¶6ˆÁ7Bı$îtî‰¬“∂÷ˆFV√¢$÷˜&óG§∆W&W"ˆ◊V«Fñ∆ñÊwV¬‘÷ñÊîƒ◊c"‘√b÷÷Ê∆í◊ÜÊ∆í"¬&Wfó6ñˆ„¢#sSì&ìÉV#fSCÉ#Ü6ccv6Sñ3CSìc3ñ3F6"¿¢FÉ¢'∂÷ˆFV«“˜&W6ˆ«fR˜∑&Wfó6ñˆÁ“ˆˆÊÁÇÚ"¬7V&fˆ∆FW#¢"'”∞¶6ˆÁ7BEEïU2“≤&g3""¬'Ç"¬&ñÁCÇ"¬'VñÁCÇ"¬&gb"¬'B"¬&&Ê#B"¬'Fcb%”∞†¶Wá˜'BgVÊ7Fñˆ‚7&VFTÊ∆îßVFvRá∂GGóR“'Ç"¬6˜W&6R“GGóS””“&g3"#Ú&˜&ñvñÊ¬#¢&6ˆ÷◊VÊóGí"¬Fñ÷V˜WD◊2“É““∑“í∞¢ñbÇEEïU2ÊñÊ6«VFW2ÜGGóRííFá&˜rÊWr&ÊvTW'&˜"ÜGGóRó2ˆÊRˆbG¥EEïU2Ê¶ˆñ‚Ç"¬"ó÷ì∞¢ñbá6˜W&6R”“&6ˆ÷◊VÊóGí"bbá6˜W&6S””“&˜&ñvñÊ¬"bbGGóS””“&g3""ííFá&˜rÊWr&ÊvTW'&˜"Ç'VÁ7W˜'FVB‰ƒí6˜W&6RˆGGóR"ì∞¢∆WB6∆ñVÁC∞¢6ˆÁ7B6≤“7ñÊ2áñ∆ˆB¬6∆76ñgí“f«6Rí”‚∞¢ñbÇ6∆ñVÁB«¬6∆ñVÁBÊ6∆˜6VBí6∆ñVÁB“v˜&∂W$6∆ñVÁBÜÊWrv˜&∂W"Üñ◊˜'BÊ÷WFÁW&¬¬∑GóS¢&÷ˆGV∆R'“í¬∑Fñ÷V˜WD◊7“ì∞¢6ˆÁ7B7W'&VÁB“6∆ñVÁC∞¢G'í∞¢&WGW&‚vóB7W'&VÁBÁ&WVW7BÖ≤‚‚Áñ∆ˆB¬GGóR¬6˜W&6R¬6∆76ñgï“íÁ&ˆ÷ó6S∞¢“6F6ÇÜW'&˜"í∞¢7W'&VÁBÊ6∆˜6RÜW'&˜"ì∞¢Fá&˜rW'&˜#∞¢–¢”∞¢&WGW&‚∞¢GGóR¬6˜W&6R¿¢7ñÊ266˜&RáVW7Fñˆ‚¬áó˜FÜW6W2í∞¢ñbÇˆ&¶V7BÊ∂Wó2Üáó˜FÜW6W2íÊ∆VÊwFÇí&WGW&‚∑”∞¢&WGW&‚6≤Ö∑VW7Fñˆ‚¬áó˜FÜW6W5“ì∞¢“¿¢ÚÚFÜR6÷R÷ˆFV¬Fó7FñÊwVó6ÜW2VÁFñ∆÷VÁB¬6ˆÁG&Fñ7Fñˆ‚ÊBÊWWG&¬f˜"‚Wá∆ñ6óB&V÷ó6Rˆáó˜FÜW6ó2‡¢7ñÊ26∆76ñgíá&V÷ó6R¬áó˜FÜW6ó2í∞¢ñbáGóVˆb&V÷ó6R”“'7G&ñÊr"«¬&V÷ó6RÁG&ñ“Çí«¬GóVˆbáó˜FÜW6ó2”“'7G&ñÊr"«¬áó˜FÜW6ó2ÁG&ñ“Çíê¢Fá&˜rÊWrGóTW'&˜"Ç'&V÷ó6RÊBáó˜FÜW6ó2◊W7B&RÊˆÊV◊Gí7G&ñÊw2"ì∞¢&WGW&‚ÜvóB6≤Ö∑&V÷ó6R¬∂áó˜FÜW6ó7’“¬G'VRííÊáó˜FÜW6ó3∞¢“¿¢ÚÚ	˘JRFÜRvVñváG2∆ˆÊR¬6ÚFÜRßVFvR6‚7F'BvÜV‚FÜRÁ7vW"÷ˆFV¬FˆW2Ü∆ˆ6¬÷÷ˆFV¬Êß2w2ßVFvR˜Fñˆ‚í‡¢7ñÊ2v&“Çí≤vóB6≤Ö≤""¬∑’“ì≤“¿¢6∆˜6RÇí≤6∆ñVÁCÚÊ6∆˜6RÇì≤“¿¢”∞ß–†¶7ñÊ2gVÊ7Fñˆ‚∆ˆDßVFvRÜGGóR¬6˜W&6Rí∞¢6ˆÁ7B¥WFıFˆ∂VÊó¶W"¬WFÙ÷ˆFVƒf˜%6WVVÊ6T6∆76ñfñ6Fñˆ‚¬VÁg““vóBñ◊˜'BÖE$Â4dı$‘U%2ì∞¢6ˆÁ7B∂÷ˆFV√¢‘ÙDT¬¬&Wfó6ñˆ„¢$Udï4îÙ‚¬FÇ¬7V&fˆ∆FW'““6˜W&6S””“&˜&ñvñÊ¬#Ùı$îtî‰√§4Ù‘’T‰ïEì∞¢VÁbÊ∆∆˜t∆ˆ6ƒ÷ˆFV«2“f«6S∞¢VÁbÁ&V÷˜FUFÖFV◊∆FR“FÉ∞¢6ˆÁ7Bv6““VÁbÊ&6∂VÊG2ÊˆÊÁÇÁv6”∞¢v6“ÊÁV’Fá&VG2“∞¢v6“Áv6’Fá2“t4”∞¢6ˆÁ7B∑Fˆ∂VÊó¶W"¬÷ˆFV≈““vóB&ˆ÷ó6RÊ∆¬Ö∞¢WFıFˆ∂VÊó¶W"Êg&ˆ’˜&WG&ñÊVBÑ‘ÙDT¬¬∑&Wfó6ñˆ„¢$Udï4îÙÁ“í¿¢WFÙ÷ˆFVƒf˜%6WVVÊ6T6∆76ñfñ6Fñˆ‚Êg&ˆ’˜&WG&ñÊVBÑ‘ÙDT¬¬∑&Wfó6ñˆ„¢$Udï4îÙ‚¬7V&fˆ∆FW"¬GGóR¬FWfñ6S¢'v6“'“í¿¢“ì∞¢6ˆÁ7BVÁFñ∆÷VÁB“ˆ&¶V7BÊVÁG&ñW2Ü÷ˆFV¬Ê6ˆÊfñrÊñC&∆&V¬íÊfñÊBÇÖ≤¬∆&V≈“í”‚∆&V¬ÁFÙ∆˜vW$66RÇí””“&VÁFñ∆÷VÁB"ì∞¢ñbÇVÁFñ∆÷VÁBíFá&˜rÊWrW'&˜"Ç%FÜRßVFvRÜ2ÊÚVÁFñ∆÷VÁB∆&V¬"ì∞¢6ˆÁ7BñÊFWÇ“ÁV÷&W"ÜVÁFñ∆÷VÁE≥“ì∞¢6ˆÁ7B∆&V«2“ˆ&¶V7BÊg&ˆ‘VÁG&ñW2Ñˆ&¶V7BÊVÁG&ñW2Ü÷ˆFV¬Ê6ˆÊfñrÊñC&∆&V¬íÊ÷ÇÖ∂ñB¬∆&V≈“í”‚∂∆&V¬ÁFÙ∆˜vW$66RÇí¬ÁV÷&W"ÜñBï“íì∞¢&WGW&‚7ñÊ2áVW7Fñˆ‚¬áó˜FÜW6W2¬6∆76ñgí“f«6Rí”‚∞¢ñbÜ6∆76ñgíbb≤&VÁFñ∆÷VÁB"¬&6ˆÁG&Fñ7Fñˆ‚"¬&ÊWWG&¬%“ÊWfW'íÜ∆&V¬”‚ÁV÷&W"Êó4ñÁFVvW"Ü∆&V«5∂∆&V≈“ííê¢Fá&˜rÊWrW'&˜"Ç%FÜRßVFvRÜ2ÊÚ6ˆ◊∆WFR‰ƒí∆&V«2"ì∞¢6ˆÁ7Bó'2“ˆ&¶V7BÊVÁG&ñW2Üáó˜FÜW6W2ì∞¢6ˆÁ7BñÁWB“Fˆ∂VÊó¶W"áó'2Ê÷ÇÇí”‚VW7Fñˆ‚í¬∞¢FWáE˜ó#¢ó'2Ê÷ÇÖ≤¬áó˜FÜW6ó5“í”‚áó˜FÜW6ó2í¿¢FFñÊs¢G'VR¬G'VÊ6Fñˆ„¢6∆76ñgí¬÷Öˆ∆VÊwFÉ¢#Sb¿¢“ì∞¢ñbÜ6∆76ñgíbbñÁWBÊñÁWEˆñG2ÊFñ◊2ÊBÇ”í‚#SbíFá&˜rÊWr&ÊvTW'&˜"Ç$‰ƒíó"WÜ6VVG2#SbFˆ∂VÁ2"ì∞¢6ˆÁ7B&˜w2“ÜvóB÷ˆFV¬ÜñÁWBííÊ∆ˆvóG2ÁFˆ∆ó7BÇì∞¢&WGW&‚ˆ&¶V7BÊg&ˆ‘VÁG&ñW2áó'2Ê÷ÇÖ∂f÷ñ«ï“¬&˜rí”‚∞¢6ˆÁ7B∆ˆvóG2“&˜w5∑&˜u”∞¢6ˆÁ7B÷Ç“÷FÇÊ÷ÇÇ‚‚Ê∆ˆvóG2ì∞¢6ˆÁ7BvVñváG2“∆ˆvóG2Ê÷Ü∆ˆvóB”‚÷FÇÊWáÜ∆ˆvóB“÷Çíì∞¢6ˆÁ7BF˜F¬“vVñváG2Á&VGV6RÇá7V“¬vVñváBí”‚7V“≤vVñváB¬ì∞¢6ˆÁ7B66˜&R“6∆76ñgíÚˆ&¶V7BÊg&ˆ‘VÁG&ñW2Ö≤&VÁFñ∆÷VÁB"¬&6ˆÁG&Fñ7Fñˆ‚"¬&ÊWWG&¬%“Ê÷Ü∆&V¬”‚∂∆&V¬¬vVñváG5∂∆&V«5∂∆&V≈’“ÚF˜F≈“íí¢vVñváG5∂ñÊFWÖ“ÚF˜F√∞¢&WGW&‚∂f÷ñ«í¬66˜&U”∞¢“íì∞¢”∞ß–†¶ñbáGóVˆbv˜&∂W$v∆ˆ&≈66˜R”“'VÊFVfñÊVB"bb6V∆bñÁ7FÊ6Vˆbv˜&∂W$v∆ˆ&≈66˜Rí∞¢∆WBßVFvS∞¢6V∆bÊˆÊ÷W76vR“7ñÊ2á∂FF¢∂ñB¬VW7Fñˆ‚¬áó˜FÜW6W2¬GGóR¬6˜W&6R¬6∆76ñgï◊“í”‚∞¢G'í∞¢6ˆÁ7B66˜&R“vóBÜßVFvRÛÛ“∆ˆDßVFvRÜGGóR¬6˜W&6Ríì≤ÚÚˆÊRv˜&∂W"¬ˆÊR&V6ó6ñˆ„¢7&VFTÊ∆îßVFvRÇífóÜW2ó@¢6V∆bÁ˜7D÷W76vRÖ∂ñB¬ÁV∆¬¬ˆ&¶V7BÊ∂Wó2Üáó˜FÜW6W2íÊ∆VÊwFÇÚvóB66˜&RáVW7Fñˆ‚¬áó˜FÜW6W2¬6∆76ñgíí¢∑’“ì∞¢“6F6ÇÜW'&˜"í∞¢6V∆bÁ˜7D÷W76vRÖ∂ñB¬7G&ñÊrÜW'&˜#ÚÊ÷W76vRÛÚW'&˜"ï“ì∞¢–¢”∞ß–¢"" ††•Ù•5≤&6ÜBÊß2%““""""Ú¢	˘*¬5t"6ÜC¢'V&&∆W2ñ‚∆ˆr¬&˜ÇFÜB6VÊG2ˆ‚VÁFW"Ö6ÜñgB¥VÁFW#¢ÊWr∆ñÊS≤ÊWfW"vÜñ∆R‚î‘R6ˆ◊˜6W2í¬6Üó2FÜB6VÊ@¢FÜVó"FWáB¬V÷ˆ¶í&V7FñˆÁ2ˆ‚WfW'í'V&&∆RÜ÷V÷˜'íˆÊ«ì≤V6Ç6ÜÊvRó2Ví÷6ÜB◊&V7BWfVÁBí‚FÜRÁ7vW"ó2FÜRvRw3†¢&ñÊD6ÜBá&ˆ˜B¬∑&W7ˆÊG“ívÜW&R&W7ˆÊBáFWáB¬&W«íí&WGW&Á2G'W7FVBÖD‘¬Ü˜"&ˆ÷ó6RˆbóBí¬˜"w&óFW2Fá&˜VvÇ&W«íÁFWáBÚ&W«íÊáF÷¬‡¢vóFÇFF÷6ÜB◊6Ü&S¢	˘Irˆ‚ñ˜W"'V&&∆W26˜ñW2∆ñÊ≤FÚFÜR÷W76vRÜVí÷6ÜB÷∆ñÊ≤WfVÁBí¬ÊB6÷W76vR6VÊG2óBˆÊ6RFÜR&˜Bó2ñ‚‡¢vóFÇFF÷6ÜB◊óFÜˆ„¢óFÜˆ‚÷ˆGV∆RÁ7vW'2¬ñ‚FÜR6Ü&VB&ˆˆ“áóFÜˆ‰Á7vW'2¬&V∆˜rí‡¢	˘JR6ÜBÁv&“á∂6≤¬'V‚¬ñW2¬Ê˜“ì¢6ˆ÷WFÜñÊrÜVgíFˆÊR&Vf˜&RFÜRfó'7BVW7Fñˆ‚¬gFW"	˘JRˆ‚FÜR'V&&∆RFÜBˆffW'2óBÜV6Çv˜&BFWáB˜"∂¶¬V‚¬(
g“í‡¢vóFÇFF÷6ÜB÷∂VW¢	˘+‚FÜR6ˆÁfW'6Fñˆ‚ó2∂WBñ‚FÜó2'&˜w6W"Ü∂VWW#¢Ví÷6ÜC§îB¬2FÜR¶˜W&Ê¬∂VW2óG2VÁG&ñW2íÊB6ˆ÷W2&6∞¢ˆ‚&V∆ˆC≤(i2•4Ù‚Ú(i2÷&∂F˜v‚F˜vÊ∆ˆBóBá&V6˜&G2Êß2w2F˜vÊ∆ˆEFWáBí¬	˘y˚àÚGvñ6Rf˜&vWG2óB‡¢6ÜE&V7B¬6ÜD∆ñÊ≤¬6ÜD÷W76vRÊB6ÜD÷&∂F˜v‚&Ró6óñÁvV&ˆÚÊ6ÜE˜&V7Bw2¬6ÜEˆ∆ñÊ≤w2¬6ÜEˆ÷W76vRw2ÊB6ÜEˆ÷&∂F˜v‚w2GvñÁ2‚¢¢Ú¢¢	˘+‚ˆÊR∂WB÷W76vR∑vÜÚ¬FWáB¬G“ávÜÛ¢ñ˜R˜"&˜C≤C¢FÙï4ı7G&ñÊrw2WÜ7BFñ÷R¬ñV"ì˜"∆FW"í¬˜"‚W'&˜"‚¢¶Wá˜'BgVÊ7Fñˆ‚6ÜD÷W76vRá&ró∂ñbÇ&w««GóVˆb&r”“&ˆ&¶V7B'«ƒ'&íÊó4'&íá&ríóFá&˜rÊWrW'&˜"Ç&6ÜB÷W76vRó2‚ˆ&¶V7B"ì∞¢6ˆÁ7G∑vÜÚ«FWáB∆G”◊&s∂ñbávÜÚ”“'ñ˜R"bgvÜÚ”“&&˜B"óFá&˜rÊWrW'&˜"Ç&6ÜB÷W76vRw2vÜÚó2ñ˜R˜"&˜B"ì∞¢ñbáGóVˆbFWáB”“'7G&ñÊr"óFá&˜rÊWrW'&˜"Ç&6ÜB÷W76vRw2FWáBó27G&ñÊr"ì∞¢6ˆÁ7BC◊GóVˆbC””“'7G&ñÊr"bbıÂ∆G≥G“’∆E∆B’∆E∆EE∆E∆C•∆E∆C•∆E∆E¬Â∆G≥7’¢BÚÁFW7BÜBìˆÊWrFFRÜBì¶ÁV∆√∞¢ñbÇG«ƒÁV÷&W"Êó4Ê‚áBÊvWEFñ÷RÇíó««BÁFÙï4ı7G&ñÊrÇí”÷G««BÊvWEUD4gV∆≈ñV"Çì√ìóFá&˜rÊWrW'&˜"Ç&6ÜB÷W76vRw2Bó2‚ï4ÚFñ÷R2FÙï4ı7G&ñÊrw&óFW2óBÖïïïí‘‘“‘DEDÑÉ§‘”•52Á775¢í"ì∞¢&WGW&Á∑vÜÚ«FWáB∆G◊–¢Ú¢¢	˘+‚6ˆÁfW'6Fñˆ‚2÷&∂F˜v„¢2	˘*¬FóF∆R¬FÜV‚222vÜÚ+rBÊBFÜRFWáBˆbV6Ç÷W76vRñÁ6ñFR&6∑Fñ6≤fVÊ6R∆ˆÊvW"FÜ‚Áí'V‚ˆb&6∑Fñ6∑2ñ‚óBÜB∆V7BFá&VRí‚¢¶Wá˜'BgVÊ7Fñˆ‚6ÜD÷&∂F˜v‚Ü÷W76vW2«FóF∆S“&6ÜB"ó∂6ˆÁ7BfVÊ6S◊C”‚&"Á&WVBÑ÷FÇÊ÷ÇÉ2¬‚‚‚áBÊ÷F6ÇÇˆ≤ˆró«≈µ“íÊ÷á#”Á"Ê∆VÊwFÇ≥ííì∞¢&WGW&Â≤"2	˘*¬"∑FóF∆R¬‚‚Ê÷W76vW2Ê÷Ü6ÜD÷W76vRíÊ÷Ü””‚"222"∂“ÁvÜÚ≤"+r"∂“ÊB≤%∆Â∆‚"∂fVÊ6RÜ“ÁFWáBí≤%∆‚"∂“ÁFWáB≤%∆‚"∂fVÊ6RÜ“ÁFWáBíï“Ê¶ˆñ‚Ç%∆Â∆‚"í≤%∆‚'–¶Wá˜'BgVÊ7Fñˆ‚6ÜD∆ñÊ≤Üá&Vb«FWáBó∑FWáC’7G&ñÊráFWáCÛÚ""ì∂ñbÇFWáBÁG&ñ“Çó«≈≤‚‚ÁFWáE“Ê∆VÊwFÉ„#óFá&˜rÊWrW'&˜"Ç&6Ü&VB÷W76vRó2FÚ#6Ü&7FW'2"ì∞¢&WGW&‚7G&ñÊrÜá&VbíÁ7∆óBÇ"2"ï≥“≤"2"∂VÊ6ˆFUU$î6ˆ◊ˆÊVÁBáFWáBó–¶Wá˜'BgVÊ7Fñˆ‚6ÜE&V7Bá7FFR∆V÷ˆ¶í«vÜÛ“&÷R"∆ˆ„÷ÁV∆¬ó∞¢ñbáGóVˆbV÷ˆ¶í”“'7G&ñÊr'«¬V÷ˆ¶íÁG&ñ“Çó«≈≤‚‚ÊV÷ˆ¶ï“Ê∆VÊwFÉ„bóFá&˜rÊWrW'&˜"Ç&&V7Fñˆ‚ó2ˆÊRV÷ˆ¶íÉFÚb6Ü&7FW'2í"ì∞¢ñbáGóVˆbvÜÚ”“'7G&ñÊr'«¬vÜ˜«≈≤‚‚ÁvÜı“Ê∆VÊwFÉ„cBóFá&˜rÊWrW'&˜"Ç'vÜÚó2FÚcB6Ü&7FW'2"ì∞¢6ˆÁ7BÊWáC◊∑“∆VÁG&ñW3‘ˆ&¶V7BÊVÁG&ñW2á7FFW««∑“ì∂ñbÇVÁG&ñW2Á6ˆ÷RÇÖ∂µ“ì”Ê≥””÷V÷ˆ¶ííñVÁG&ñW2ÁW6ÇÖ∂V÷ˆ¶í≈µ’“ì∞¢f˜"Ü∆WB∂∂Wí«V˜∆U“ˆbVÁG&ñW2ó∑V˜∆S’≤‚‚ÊÊWr6WBáV˜∆Rï”∞¢ñbÜ∂Wì””÷V÷ˆ¶íó∂6ˆÁ7BÜ3◊V˜∆RÊñÊ6«VFW2ávÜÚí«vÁC÷ˆ„””÷ÁV∆√ÚÜ3¢ˆ„∂ñbÜÜ2”◊vÁBóV˜∆S◊vÁCı≤‚‚ÁV˜∆R«vÜı”ßV˜∆RÊfñ«FW"á”Á”◊vÜÚó–¢ñbáV˜∆RÊ∆VÊwFÇñÊWáE∂∂Wï”◊V˜∆W–¢&WGW&‚ÊWáG–¶6ˆÁ7B÷∂S“áFr«&˜3◊∑“∆FF◊∑“ì”Á∂6ˆÁ7BÊˆFS‘ˆ&¶V7BÊ76ñv‚ÜFˆ7V÷VÁBÊ7&VFTV∆V÷VÁBáFrí«&˜2ì¥ˆ&¶V7BÊ76ñv‚ÜÊˆFRÊFF6WB∆FFì∑&WGW&‚ÊˆFW”∞¶gVÊ7Fñˆ‚ñÁBÜ6ÜB∆ÊˆFRó∂6ˆÁ7B&#÷ÊˆFRÁVW'ï6V∆V7F˜"Ç%∂FF÷6ÜB◊&V7FñˆÁ5“"í«ñ6∂W#÷&"ÁVW'ï6V∆V7F˜"Ç%∂FF÷6ÜB◊ñ6∂W%“"í««W3÷&"ÁVW'ï6V∆V7F˜"Ç%∂FF÷6ÜB◊&V7E“"ì∞¢&"ÁVW'ï6V∆V7F˜$∆¬Ç%∂FF÷6ÜB◊&V7FñˆÂ“"íÊf˜$V6ÇÜ#”Ê"Á&V÷˜fRÇíì∞¢f˜"Ü6ˆÁ7B∂V÷ˆ¶í«V˜∆U“ˆbˆ&¶V7BÊVÁG&ñW2ÜÊˆFRÊ6ÜE&V7FñˆÁ7««∑“íó∞¢6ˆÁ7B#÷÷∂RÇ&'WGFˆ‚"«∑GóS¢&'WGFˆ‚"∆6∆74Ê÷S¢'Ví÷6ÜB◊&V7Fñˆ‚"«FWáD6ˆÁFVÁC¶V÷ˆ¶í≤""∑V˜∆RÊ∆VÊwFÇ«FóF∆SßV˜∆RÊ¶ˆñ‚Ç"¬"ó“«∂6ÜE&V7Fñˆ„¶V÷ˆ¶ó“ì∞¢"Á6WDGG&ñ'WFRÇ&&ñ◊&W76VB"≈7G&ñÊráV˜∆RÊñÊ6«VFW2Ç&÷R"ííì∂&"ÊñÁ6W'D&Vf˜&RÜ"««W2ó–¢ñ6∂W"Á&W∆6T6Üñ∆G&V‚Ç‚‚Ê6ÜBÁ&V7FñˆÁ2Ê÷ÜS”Ê÷∂RÇ&'WGFˆ‚"«∑GóS¢&'WGFˆ‚"«FWáD6ˆÁFVÁC¶W“«∂6ÜEñ6≥¶W“ííó–¶gVÊ7Fñˆ‚&V7BÜ6ÜB∆ÊˆFR∆V÷ˆ¶í«vÜÛ“&÷R"∆ˆ„÷ÁV∆¬ó∂6ˆÁ7B&Vf˜&S÷ÊˆFRÊ6ÜE&V7FñˆÁ7««∑“∆gFW#÷6ÜE&V7BÜ&Vf˜&R∆V÷ˆ¶í«vÜÚ∆ˆ‚ì∂ÊˆFRÊ6ÜE&V7FñˆÁ3÷gFW#∑ñÁBÜ6ÜB∆ÊˆFRì∞¢6ˆÁ7BˆÂÛ“ÜgFW%∂V÷ˆ¶ï◊«≈µ“íÊñÊ6«VFW2ávÜÚì∂ñbÜˆÂÚ”“Ü&Vf˜&U∂V÷ˆ¶ï◊«≈µ“íÊñÊ6«VFW2ávÜÚíê¢6ÜBÊ&˜ÇÊFó7F6ÑWfVÁBÜÊWr7W7Fˆ‘WfVÁBÇ'Ví÷6ÜB◊&V7B"«∂'V&&∆W3ßG'VR∆FWFñ√ß∂ñC¶ÊˆFRÊFF6WBÊ6ÜDñB∆V÷ˆ¶í«vÜÚ∆ˆ„¶ˆÂÚ«7FFS¶gFW"«FWáC¶ÊˆFRÁVW'ï6V∆V7F˜"Ç"ÁVí÷6ÜB÷&ˆGí"íÁFWáD6ˆÁFVÁG◊“íì∞¢&WGW&‚gFW'–¶gVÊ7Fñˆ‚÷∂T6ÜBÜ&˜Çó∂6ˆÁ7BC◊3”Ê&˜ÇÁVW'ï6V∆V7F˜"á2í∆∆ˆs“BÇ%∂FF÷6ÜB÷∆ˆu“"í∆f˜&”“BÇ%∂FF÷6ÜB÷f˜&’“"í∆ñÁWC“BÇ%∂FF÷6ÜB÷ñÁWE“"í«6VÊC“BÇ%∂FF÷6ÜB◊6VÊE“"í∆∆ñÊS“BÇ%∂FF÷6ÜB◊7FGW5“"ì∞¢ÚÚ	˘z2FÜRÊ÷W267&VV‚&VFW"6ó2¬ñ‚FÜRvRw2∆ÊwVvRáFÜR÷&∑Ww2VÊv∆ó6ÇˆÊW27FívÜW&RÊÚ67&óB'VÁ2ê¢6ˆÁ7BÊ÷VC“ÜV¬∆¶∆V‚ì”Á∂V√ÚÁ6WDGG&ñ'WFRÇ&&ñ÷∆&V¬"∆&˜ÇÊ6∆˜6W7BÇ%∂∆Êu“"ìÚÊ∆Ês””“&¶#ˆ¶¶V‚ì∑&WGW&‚V«”∞¢Ê÷VBÜñÁWB¬/	˘*¬8:88>8+æ8;Œ8+Ç"¬/	˘*¬÷W76vR"ì∂Ê÷VBá6VÊB¬.òK˙"¬'6VÊB"ì∞¢6ˆÁ7B6ÜC◊∂&˜Ç«&W7ˆÊC¶ÁV∆¬«&V7FñˆÁ3§•4Ù‚Á'6RÜ&˜ÇÊFF6WBÊ6ÜE&V7FñˆÁ7«¬%µ“"í∆6˜VÁC£∆'W7ì¶f«6R«6Ü&VC¶f«6W“«6Ü&S“&6ÜE6Ü&R"ñ‚&˜ÇÊFF6WC∞¢6ˆÁ7B67&ˆ∆√“Çì”Á∂∆ˆrÁ67&ˆ∆≈F˜÷∆ˆrÁ67&ˆ∆ƒÜVñváG”∞¢6ÜBÊ'V&&∆S“ávÜÚ«∂áF÷¬«FWáG”◊∑“ì”Á∂6ˆÁ7BÊˆFS÷÷∂RÇ&Fób"«∂6∆74Ê÷S¢'Ví÷6ÜB÷◊6rVí÷6ÜB“"∑vÜ˜“«∂6ÜEvÜÛßvÜÚ∆6ÜDñC•7G&ñÊrÇ≤∂6ÜBÊ6˜VÁBó“í∆&ˆGì÷÷∂RÇ&Fób"«∂6∆74Ê÷S¢'Ví÷6ÜB÷&ˆGí'“ì∞¢ñbáFWáB”◊VÊFVfñÊVBñ&ˆGíÁFWáD6ˆÁFVÁC◊FWáC∂V«6R&ˆGíÊñÊÊW$ÖD‘√÷áF÷√ÛÚ"#∞¢6ˆÁ7B&#÷÷∂RÇ&Fób"«∂6∆74Ê÷S¢'Ví÷6ÜB◊&V7FñˆÁ2'“«∂6ÜE&V7FñˆÁ3¢"'“í««W3÷÷∂RÇ&'WGFˆ‚"«∑GóS¢&'WGFˆ‚"∆6∆74Ê÷S¢'Ví÷6ÜB◊&V7B"«FWáD6ˆÁFVÁC¢/	˘à˚»≤'“«∂6ÜE&V7C¢"'“ì∞¢Ê÷VBá«W2¬.8:Æ8*.8*˛8+~8:~8;2"¬'&V7B"ì∞¢6ˆÁ7Bñ6∂W#÷÷∂RÇ'7‚"«∂6∆74Ê÷S¢'Ví÷6ÜB◊ñ6∂W""«˜˜fW#¢&WFÚ'“«∂6ÜEñ6∂W#¢"'“ì∑«W2Á˜˜fW%F&vWDV∆V÷VÁC◊ñ6∂W#∂&"ÊVÊBá«W2«ñ6∂W"ì∂ÊˆFRÊVÊBÜ&ˆGí∆&"ì∂ÊˆFRÊ6ÜE&V7FñˆÁ3◊∑”∞¢ñbá6Ü&RbgvÜÛ””“'ñ˜R"ó∂6ˆÁ7B∆ñÊ≥÷÷∂RÇ&'WGFˆ‚"«∑GóS¢&'WGFˆ‚"∆6∆74Ê÷S¢'Ví÷6ÜB÷∆ñÊ≤"«FWáD6ˆÁFVÁC¢/	˘Ir'“«∂6ÜD∆ñÊ≥¢"'“ì∂Ê÷VBÜ∆ñÊ≤¬.8:Æ8;>8*˛8).8+>89N8;¬"¬&6˜í∆ñÊ≤"ì∂&"Á&WVÊBÜ∆ñÊ≤ó–¢ñÁBÜ6ÜB∆ÊˆFRì∂∆ˆrÊVÊBÜÊˆFRì∑67&ˆ∆¬Çì∑&WGW&‚ÊˆFW”∞¢6ÜBÁ&V7C“ÜÊˆFR∆V÷ˆ¶í«vÜÛ“&÷R"∆ˆ„÷ÁV∆¬ì”Á&V7BÜ6ÜB∆ÊˆFR∆V÷ˆ¶í«vÜÚ∆ˆ‚ì∞¢ÚÚ(˚27FGW2áFWáB¬'Bì¢FÜR∆ñÊR6ó2óB‚vóFÇ'FvVvR6Ü˜w2VÊFW"óC¢∑f«VR¬÷á“Ü˜rf"¬∑“ˆÊ«íFÜBóBó2Bv˜&≤‡¢ÚÚFÜRvVvRó2FÜR6Ü&VB&ˆw&W72&"á&ˆw&W75ˆáF÷¬w2¬'W7íÊ772ì¢FÜR∆ñÊR&˜fRóBó2óG2∆&V¬‡¢6ÜBÁ7FGW3“áFWáB«'Bì”Á∂∆ñÊRÁFWáD6ˆÁFVÁC◊FWáC∂∆WB&#÷∆ñÊRÊÊWáDV∆V÷VÁE6ñ&∆ñÊs∂ñbÇ&#ÚÊ÷F6ÜW2Ç%∂FF÷6ÜB◊&ˆw&W75“"íñ&#÷ÁV∆√∞¢ñbá'Bbb&"ó∂&#‘ˆ&¶V7BÊ76ñv‚ÜFˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇ'&ˆw&W72"í«∂6∆74Ê÷S¢'Ví◊&ˆw&W72÷&"'“ì∂&"ÊFF6WBÊ6ÜE&ˆw&W73“"#∂∆ñÊRÊgFW"Ü&"ó–¢ñbÇ&"ó&WGW&„∂&"ÊÜñFFV„“'C∂&"Á6WDGG&ñ'WFRÇ&&ñ÷∆&V¬"«FWáBì∞¢ñbá'CÚÊ÷É„ó∂&"Ê÷É◊'BÊ÷É∂&"Áf«VS‘÷FÇÊ÷ñ‚Ñ÷FÇÊ÷Çá'BÁf«VW«√√í«'BÊ÷Çó÷V«6R&"Á&V÷˜fTGG&ñ'WFRÇ'f«VR"ó”∞¢ÚÚ	˘+‚FF÷6ÜB÷∂VW¢WfW'í÷W76vR6ñBáñ˜W'2¬ÊBV6ÇÁ7vW"ˆÊ6RóBó2FˆÊRí2∑vÜÚ¬FWáB¬G“¬∂WB∆ñ∂RFÜR¶˜W&Ê¬w2VÁG&ñW0¢6ˆÁ7B∂VW“&6ÜD∂VW"ñ‚&˜ÇÊFF6WB≈∑&VB«w&óFU”÷∂VWW"Ç'Ví÷6ÜC¢"∂&˜ÇÊñBí∆ñÛ“BÇ%∂FF÷6ÜB÷ñı“"ì∂6ÜBÊ÷W76vW3’µ”∂6ÜBÊf˜&v˜C”≤ÚÚf˜&v˜B6˜VÁG2FÜR	˘y˚à˜3¢‚Á7vW"7Fñ∆¬ˆ‚óG2vívÜV‚ˆÊRÜVÁ2ó2Ê˜B∂W@¢6ˆÁ7BW'6ó7C“Çì”‚∂VW««w&óFRÑ•4Ù‚Á7G&ñÊvñgíá∑fW'6ñˆ„£∆÷W76vW3¶6ÜBÊ÷W76vW7“íó«¬Ü6ÜBÁ7FGW2Ç.)™˚àÚ89n8:û8*n8+n8æK˘ﬁZŸé8~8ﬁ8Æ8N˚»é(i2•4Ù‚8~jËæ8û˚»í"í∆f«6Rì∞¢6ˆÁ7BÊ˜FS“ávÜÚ«FWáBì”Á∂6ˆÁ7BC÷ÊWrFFRÇíÁFÙï4ı7G&ñÊrÇì∂6ÜBÊ÷W76vW2ÁW6Çá∑vÜÚ«FWáB∆G“ì∑W'6ó7BÇì∑&WGW&‚G”∞¢ñbÜ∂VWó∂ñÚÊÜñFFV„÷f«6S∞¢G'ó∂6ˆÁ7B&s◊&VBÇì∂ñbá&r”÷ÁV∆¬ó∂6ˆÁ7BC‘•4Ù‚Á'6Rá&rì∂ñbÇG«∆BÁfW'6ñˆ‚””«¬'&íÊó4'&íÜBÊ÷W76vW2íóFá&˜rÊWrW'&˜"Çì∞¢6ˆÁ7B∂WC÷BÊ÷W76vW2Ê÷Ü6ÜD÷W76vRì∂f˜"Ü6ˆÁ7B“ˆb∂WBñ6ÜBÊ'V&&∆RÜ“ÁvÜÚ«∑FWáC¶“ÁFWáG“íÊFF6WBÊ6ÜDC÷“ÊC∂6ÜBÊ÷W76vW3÷∂WG◊–¢6F6á∂6ÜBÁ7FGW2Ç.)™˚àÚK˘ﬁZŸé8~8˛K…Æäõ8).ä™ﬁ8(8Æ8N˚»éj 8æäõ8û8éKàÆiªé8ﬁ˚»í"ó–¢ñÚÊFDWfVÁD∆ó7FVÊW"Ç&6∆ñ6≤"∆S”Á∂6ˆÁ7B˜WC÷RÁF&vWBÊ6∆˜6W7BÇ%∂FF÷6ÜB÷Wá˜'E“"í∆f˜&vWC÷RÁF&vWBÊ6∆˜6W7BÇ%∂FF÷6ÜB÷f˜&vWE“"ì∞¢ñbÜ˜WBó∂6ˆÁ7B÷C÷˜WBÊFF6WBÊ6ÜDWá˜'C””“&÷B#∞¢F˜vÊ∆ˆEFWáBÜ&˜ÇÊñB≤Ü÷CÚ"Ê÷B#¢"Êß6ˆ‚"í∆÷Cˆ6ÜD÷&∂F˜v‚Ü6ÜBÊ÷W76vW2∆&˜ÇÊñBì§•4Ù‚Á7G&ñÊvñgíá∂∂ñÊC¢'Ví÷6ÜB"∆ñC¶&˜ÇÊñB«fW'6ñˆ„£∆Wá˜'FVEˆC¶ÊWrFFRÇíÁFÙï4ı7G&ñÊrÇí∆÷W76vW3¶6ÜBÊ÷W76vW7“∆ÁV∆¬√"í¿¢÷CÚ'FWáBˆ÷&∂F˜v‚#¢&∆ñ6Fñˆ‚ˆß6ˆ‚"ì∂6ÜBÁ7FGW2Ç.(i2"∂6ÜBÊ÷W76vW2Ê∆VÊwFÇó–¢ñbÜf˜&vWBó∂ñbÜf˜&vWBÊFF6WBÊ&÷VC””◊VÊFVfñÊVBó∂f˜&vWBÊFF6WBÊ&÷VC“"#∂f˜&vWBÁFWáD6ˆÁFVÁC“/	˘y˚àÛÚ#∑&WGW&Á–¢FV∆WFRf˜&vWBÊFF6WBÊ&÷VC∂f˜&vWBÁFWáD6ˆÁFVÁC“/	˘y˚àÚ#∂6ÜBÊ÷W76vW3’µ”∂6ÜBÊf˜&v˜B≤≥∂∆ˆrÁ&W∆6T6Üñ∆G&V‚Çì∑w&óFRÜÁV∆¬ì∂6ÜBÁ7FGW2Ç/	˘y˚àÚXòÆôöB"ó◊“ó–¢6ÜBÁ&VGì“Üˆ„◊G'VRì”Á∑6VÊBÊFó6&∆VC“ˆ„∑6VÊBÁFWáD6ˆÁFVÁC÷ˆ„Ú/	˘:B#¢.(˚2#∂&˜ÇÊFF6WBÊ6ÜE&VGì’7G&ñÊrÇˆ‚ì∂6ÜBÊg&ˆ‘∆ñÊ≤Çó”∞¢6ÜBÊg&ˆ‘∆ñÊ≥“Çì”Á∂ñbÇ6Ü&W«∆6ÜBÁ6Ü&VG«¬6ÜBÁ&W7ˆÊG««6VÊBÊFó6&∆VBó&WGW&„∂6ÜBÁ6Ü&VC◊G'VS≤ÚÚ6÷W76vS¢6VÁBˆÊ6R¬vÜV‚FÜR&˜Bó2ñ‡¢∆WBFWáC“"#∑G'ó∑FWáC÷FV6ˆFUU$î6ˆ◊ˆÊVÁBÜ∆ˆ6Fñˆ‚ÊÜ6ÇÁ6∆ñ6RÉíó÷6F6á∑&WGW&Á÷ñbáFWáBÁG&ñ“Çíbe≤‚‚ÁFWáE“Ê∆VÊwFÉ√”#ñ6ÜBÁ6íáFWáBó”∞¢ÚÚ	˘JR6ÜBÁv&“á∂6≤¬'VÁ“ì¢6ˆ÷WFÜñÊrÜVgíFÜRÁ7vW'2ÊVVBÜ÷ˆFV¬w2vVñváG2íFÜB6‚7F'B&Vf˜&RFÜRfó'7BVW7Fñˆ‚¬ˆÊ«íˆ‚ñW3†¢ÚÚFÜRfó'7BFñ÷RFÜR6ÜB˜VÁ2Ü˜WG6ñFRFÜRÜVFW"w2	˘*√¢FÜRfó'7BFñ÷RóG2&˜Çó2F˜V6ÜVBí&˜B'V&&∆R6∑26∂vóFÇ	˘JRÊB8.8é8r‡¢ÚÚ	˘JR'VÁ2'V‚Çì≤8.8é8rF∂W2FÜR'V&&∆Rvíf˜"FÜó2vRáFÜRfó'7BVW7Fñˆ‚FÜV‚vóG2¬2&Vf˜&Rí‚FÜR&˜ÇF∂W2FWáB÷VÁvÜñ∆R‡¢ÚÚ	¯…6≤¬ñW2ÊBÊÚ&RFWáB¬˜"ˆÊRW"∆ÊwVvRá∂¶¬V‚¬(
g“ì¢FÜR∆ÊwVvR&˜VÊBFÜR6ÜBÜóG26á&ˆ÷Rw2¬V«6RFÜRvRw2íñ6∑2¿¢ÚÚÊBFF◊FWáG2∂VW2FÜV“ñ‚7FWvÜV‚	¯…6ÜÊvW2‚	˘JR8.8é8r6óB&W6ñFR	˘à˚»≤¬ˆ‚óG2&˜rÇ3scí‡¢6ÜBÁv&”“á∂6≤«'V‚«ñW3◊∂¶¢/	˘JRkäû8(8(≤"∆V„¢/	˘JRv&“W'“∆ÊÛ◊∂¶¢.8.8é8r"∆V„¢$∆FW"'◊“ì”Á∂∆WB6∂VC÷f«6S∂6ˆÁ7B÷VÁS÷&˜ÇÊ6∆˜6W7BÇ%∂FF÷÷VÁS÷6ÜE“"í¿¢6ì“ÜV¬«FWáBì”Á∂ñbáGóVˆbFWáC””“'7G&ñÊr"ó∂V¬ÁFWáD6ˆÁFVÁC◊FWáC∑&WGW&Á÷6ˆÁ7B∆Ês÷&˜ÇÊ6∆˜6W7BÇ%∂∆Êu“"ìÚÊ∆Ês∂V¬ÊFF6WBÁFWáG3‘•4Ù‚Á7G&ñÊvñgíáFWáBì∂V¬ÁFWáD6ˆÁFVÁC◊FWáE∂∆Êu◊««FWáBÊVÁ««FWáBÊ¶∂V¬ÊFó#“&WFÚ'“¿¢ˆffW#“Çì”Á∂ñbÜ6∂VBó&WGW&„∂6∂VC◊G'VS∞¢6ˆÁ7BÊˆFS÷6ÜBÊ'V&&∆RÇ&&˜B"«∑FWáC¢"'“í∆&ˆGì÷ÊˆFRÁVW'ï6V∆V7F˜"Ç"ÁVí÷6ÜB÷&ˆGí"í«&˜s÷÷∂RÇ'"«∂6∆74Ê÷S¢'Ví÷6ÜB÷6Üó2'“«∂6ÜEv&”¢"'“í¿¢ñ6≥“Ü∆&V¬∆vÚì”Á∂6ˆÁ7B#÷÷∂RÇ&'WGFˆ‚"«∑GóS¢&'WGFˆ‚"∆6∆74Ê÷S¢'Ví÷'WGFˆ‚'“ì∑6íÜ"∆∆&V¬ì∂"ÊFDWfVÁD∆ó7FVÊW"Ç&6∆ñ6≤"¬Çì”Á∑&˜rÁ&V÷˜fRÇì∂vÚÜ"ÁFWáD6ˆÁFVÁBó“ì∑&WGW&‚'”∞¢6íÜ&ˆGí∆6≤ì∞¢&˜rÊVÊBáñ6≤áñW2«6ñC”Á∂FV∆WFR&ˆGíÊFF6WBÁFWáG3∂&ˆGíÊVÊBÇ"(i""∑6ñBìµ&ˆ÷ó6RÁ&W6ˆ«fRÇíÁFÜV‚á'V‚íÊ6F6ÇÇÇì”Á∑“ó“í«ñ6≤ÜÊÚ¬Çì”ÊÊˆFRÁ&V÷˜fRÇííì∞¢ÊˆFRÁVW'ï6V∆V7F˜"Ç%∂FF÷6ÜB◊&V7FñˆÁ5“"íÁ&WVÊBá&˜rì∑67&ˆ∆¬Çó”∞¢ñbÇ÷VÁRó∂&˜ÇÊFDWfVÁD∆ó7FVÊW"Ç&fˆ7W6ñ‚"∆ˆffW"«∂ˆÊ6SßG'VW“ì∑&WGW&Á–¢Fˆ7V÷VÁBÊFDWfVÁD∆ó7FVÊW"Ç'Ví÷6á&ˆ÷R÷6ÜB"∆S”Á∂ñbÜRÊFWFñ√ÚÊ&˜É””÷&˜ÇbfRÊFWFñ¬Ê˜V‚ñˆffW"Çó“ì∂ñbÜ÷VÁRÊ˜V‚ñˆffW"Çó”∞¢6ÜBÁ6ì÷7ñÊ2áFWáB«∂6∆V$ñÁWC÷f«6W”◊∑“ì”Á∑FWáC’7G&ñÊráFWáCÛÚ""ì∂ñbÇFWáBÁG&ñ“Çó««6VÊBÊFó6&∆VG«∆6ÜBÊ'W7íó&WGW&‚ÁV∆√∞¢ñbÜ6∆V$ñÁWBññÁWBÁf«VS“"#∂6ÜBÊ'V&&∆RÇ'ñ˜R"«∑FWáG“íÊFF6WBÊ6ÜDC÷Ê˜FRÇ'ñ˜R"«FWáBì∞¢&˜ÇÊFó7F6ÑWfVÁBÜÊWr7W7Fˆ‘WfVÁBÇ'Ví÷6ÜB◊6í"«∂'V&&∆W3ßG'VR∆FWFñ√ß∑FWáG◊“íì∂ñbÇ6ÜBÁ&W7ˆÊBó&WGW&‚ÁV∆√∞¢6ˆÁ7BW&÷6ÜBÊf˜&v˜C∂6ÜBÊ'W7ì◊G'VS∑6VÊBÊFó6&∆VC◊G'VS∂6ˆÁ7BÊˆFS÷6ÜBÊ'V&&∆RÇ&&˜B"«∑FWáC¢.(˚2'“í∆&ˆGì÷ÊˆFRÁVW'ï6V∆V7F˜"Ç"ÁVí÷6ÜB÷&ˆGí"ì∞¢6ˆÁ7B&W«ì◊∂ÊˆFR«FWáCßC”Á∂&ˆGíÁFWáD6ˆÁFVÁC◊C∑67&ˆ∆¬Çó“∆áF÷√¶É”Á∂&ˆGíÊñÊÊW$ÖD‘√÷É∑67&ˆ∆¬Çó◊”∞¢vóBÊWr&ˆ÷ó6RÜFˆÊS”Á6WEFñ÷V˜WBÜFˆÊR√íì≤ÚÚñÁBFÜRVW7Fñˆ‚&Vf˜&R6∆˜rÁ7vW"&∆ˆ6∑0¢G'ó∂6ˆÁ7B˜WC÷vóB6ÜBÁ&W7ˆÊBáFWáB«&W«íì∂ñbÜ˜WB”◊VÊFVfñÊVBbf˜WB”÷ÁV∆¬ó&W«íÊáF÷¬Ö7G&ñÊrÜ˜WBíó÷6F6ÇÜW'&˜"ó∑&W«íÁFWáBÇ.)™˚àÚ"≤ÜW'&˜#ÚÊ÷W76vSÛˆW'&˜"íó–¢ñbÜW&””÷6ÜBÊf˜&v˜BñÊˆFRÊFF6WBÊ6ÜDC÷Ê˜FRÇ&&˜B"∆&ˆGíÁFWáD6ˆÁFVÁBì∂6ÜBÊ'W7ì÷f«6S∑6VÊBÊFó6&∆VC÷f«6S∂ñÁWBÊfˆ7W2Çì∑&WGW&‚ÊˆFW”∞¢f˜&“ÊFDWfVÁD∆ó7FVÊW"Ç'7V&÷óB"∆S”Á∂RÁ&WfVÁDFVfV«BÇì∂6ÜBÁ6íÜñÁWBÁf«VR«∂6∆V$ñÁWCßG'VW“ó“ì∞¢ñÁWBÊFDWfVÁD∆ó7FVÊW"Ç&∂WñF˜v‚"∆S”Á∂ñbÜRÊ∂Wì””“$VÁFW""bbRÁ6ÜñgD∂WíbbRÊó46ˆ◊˜6ñÊrbfRÊ∂Wî6ˆFR””##íó∂RÁ&WfVÁDFVfV«BÇì∂f˜&“Á&WVW7E7V&÷óBÇó◊“ì∞¢&˜ÇÊFDWfVÁD∆ó7FVÊW"Ç&6∆ñ6≤"∆S”Á∂6ˆÁ7B6Üó÷RÁF&vWBÊ6∆˜6W7BÇ%∂FF÷6ÜB◊6ï“"ì∂ñbÜ6Üóbf&˜ÇÊ6ˆÁFñÁ2Ü6Üóíó∂6ÜBÁ6íÜ6ÜóÊFF6WBÊ6ÜE6íì∑&WGW&Á–¢6ˆÁ7BÊˆFS÷RÁF&vWBÊ6∆˜6W7BÇ"ÁVí÷6ÜB÷◊6r"ì∂ñbÇÊˆFRó&WGW&„∂6ˆÁ7B«W3÷RÁF&vWBÊ6∆˜6W7BÇ%∂FF÷6ÜB◊&V7E“"í«ñ6≥÷RÁF&vWBÊ6∆˜6W7BÇ%∂FF÷6ÜB◊ñ6µ“"í∆Ü3÷RÁF&vWBÊ6∆˜6W7BÇ%∂FF÷6ÜB◊&V7FñˆÂ“"ì∞¢ñbá«W2ó&WGW&„≤ÚÚ	˘à˚»≤˜VÁ2óG2ñ6∂W"2˜˜fW"á˜˜fW'F&vWBì¢FÜR'&˜w6W"Fˆvv∆W2óB¬6∆˜6W2óBˆ‚W62˜"˜WG6ñFP¢ñbáñ6≤ó∑&V7BÜ6ÜB∆ÊˆFR«ñ6≤ÊFF6WBÊ6ÜEñ6≤ì∂ÊˆFRÁVW'ï6V∆V7F˜"Ç%∂FF÷6ÜB◊ñ6∂W%“"íÊÜñFU˜˜fW"Çì∑&WGW&Á–¢6ˆÁ7B∆ñÊ≥÷RÁF&vWBÊ6∆˜6W7BÇ%∂FF÷6ÜB÷∆ñÊµ“"ì∞¢ñbÜ∆ñÊ≤ó∂6ˆÁ7BFWáC÷ÊˆFRÁVW'ï6V∆V7F˜"Ç"ÁVí÷6ÜB÷&ˆGí"íÁFWáD6ˆÁFVÁB«W&√÷6ÜD∆ñÊ≤Ü∆ˆ6Fñˆ‚Êá&Vb«FWáBì∞¢G'ó∂Üó7F˜'íÁ&W∆6U7FFRÜÁV∆¬¬""«W&¬ó÷6F6á∑“ÚÚFÜRFG&W72&"Üˆ∆G2FÜR∆ñÊ≤WfV‚vÜW&R6˜ññÊró2&VgW6V@¢6ˆÁ7BFˆÊS÷÷&≥”Á∂∆ñÊ≤ÁFWáD6ˆÁFVÁC÷÷&≥∑6WEFñ÷V˜WBÇÇì”Á∂∆ñÊ≤ÁFWáD6ˆÁFVÁC“/	˘Ir'“√#ó”∞¢6˜ïFWáBáW&¬íÁFÜV‚ÇÇì”ÊFˆÊRÇ.)»R"í¬Çì”ÊFˆÊRÇ/	˘8≤"íì∞¢&˜ÇÊFó7F6ÑWfVÁBÜÊWr7W7Fˆ‘WfVÁBÇ'Ví÷6ÜB÷∆ñÊ≤"«∂'V&&∆W3ßG'VR∆FWFñ√ß∑FWáB«W&«◊“íì∑&WGW&Á–¢ñbÜÜ2ó&V7BÜ6ÜB∆ÊˆFR∆Ü2ÊFF6WBÊ6ÜE&V7Fñˆ‚ó“ì∞¢&˜ÇÊFF6WBÊ6ÜD&˜VÊC“"#∂ñbÇ6VÊBÊFó6&∆VBñ&˜ÇÊFF6WBÊ6ÜE&VGì“'G'VR#∞¢ñbÜ&˜ÇÊFF6WBÊ6ÜEóFÜˆ‚bgGóVˆbóFÜˆÂ&ˆˆ”””“&gVÊ7Fñˆ‚"óóFÜˆ‰Á7vW'2Ü6ÜBƒ•4Ù‚Á'6RÜ&˜ÇÊFF6WBÊ6ÜEóFÜˆ‚íì∑&WGW&‚6ÜG–¢ÚÚ	˘“FF÷6ÜB◊óFÜˆ‚Ü6ÜEˆáF÷¬w2óFÜˆ‚ì¢óFÜˆ‚÷ˆGV∆RÁ7vW'2¬ñ‚FÜR6Ü&VB&ˆˆ“Ü7ñÊ2◊F6≤Êß2w2óFÜˆÂ&ˆˆ“í‚6ÜBÁóFÜˆ‚ÜÊ÷R¿¢ÚÚ&w2¬∑v&w2í7F'G2FÜR&ˆˆ“vÜV‚óB◊W7BÊB6∆«2óC≤FÜRFVfV«B&W7ˆÊB6∆«2FÜR÷ˆGV∆Rw2&W«ñvóFÇFÜRFWáB¬ÊBvóFÄ¢ÚÚ6ÜBÊ6ˆÁFWáBÇíáFÜRvRw2¬ñbÁíí2∂Wóv˜&B&wV÷VÁG2‚v&÷6ó2Ü˜rV&«íFÜR&ˆˆ“7F'G3¢&˜V‚"áFÜR6ÜB˜VÁ2˜"óG2&˜Çó0¢ÚÚF˜V6ÜVBí¬&Ü˜fW""Ü«6ÚÜÊBÊV"	˘*¬¬óG2&˜Ç˜"∆ñÊ≤FÚóBí¬&ñF∆R"Ü«6ÚvÜV‚FÜRvRó2ñF∆Rí¬&Ê˜r"ÜBˆÊ6Rí‚Ü˜fW"ÊBñF∆P¢ÚÚvóBˆ‚FF6fW"˜"$r∆ñÊR‚FÜR7FGW2∆ñÊR6ó2(˚2	˘“ávóFÇ‚ñÊFVfñÊóFRvVvRí¬)»R	˘“2ÁÇ¬˜")™˚àÚ	˘“(
b(	B	˘:BFÜV‚7F'G2óBvñ‚‡¶gVÊ7Fñˆ‚óFÜˆ‰Á7vW'2Ü6ÜB∆6fró∞¢6ˆÁ7BC◊c”ÁbbgGóVˆbc””“&ˆ&¶V7B"bgGóVˆbbÁW&√””“'7G&ñÊr#ˆÊWrU$¬ábÁW&¬∆∆ˆ6Fñˆ‚Êá&VbíÊá&Vcßb∆∆WfV√’≤&˜V‚"¬&Ü˜fW""¬&ñF∆R"¬&Ê˜r%“ÊñÊFWÑˆbÜ6frÁv&”ÛÚ&Ü˜fW""ì∞¢6ˆÁ7B∆˜7C÷W'&˜#”Á∂&ˆ˜FñÊs÷ÁV∆√∂6ÜBÁ7FGW2Ç.)™˚àÚ	˘“"µ7G&ñÊrÜW'&˜#ÚÊ÷W76vSÛˆW'&˜"íÁG&ñ“ÇíÁ7∆óBÇ%∆‚"íÁ˜Çíì∂6ÜBÁ&VGíÇó”∞¢6ˆÁ7B&ˆˆ”◊óFÜˆÂ&ˆˆ“á∑'VÁFñ÷S¶6frÁ'VÁFñ÷R«6˜W&6W3¶6frÁ6˜W&6W2∆÷ˆGV∆S¶6frÊ÷ˆGV∆R«6WGW¶6frÁ6WGWˆ6frÁ6WGWÊ÷ÜBì¶ÁV∆¬∆ˆ‰∆˜7C¶∆˜7G“ì∞¢∆WB&ˆ˜FñÊs÷ÁV∆¬«7F'FVC÷f«6S∞¢6ˆÁ7B&ˆ˜C“Çì”Á∂ñbá&ˆˆ“Á&VGíó&WGW&‚&ˆ÷ó6RÁ&W6ˆ«fRÇì∂ñbÜ&ˆ˜FñÊró&WGW&‚&ˆ˜FñÊs∑7F'FVC◊G'VS∂6ÜBÁ&VGíÜf«6Rì∂6ÜBÁ7FGW2Ç.(˚2	˘“ñˆFñFR(
b"«∑“ì∞¢&WGW&‚&ˆ˜FñÊs◊&ˆˆ“Ê&ˆ˜BÇíÁFÜV‚Çá∑óFÜˆ‚«6WGW“ì”Á∂&ˆ˜FñÊs÷ÁV∆√∂6ÜBÁ7FGW2Ç.)»R	˘“"∑óFÜˆ‚≤áGóVˆb6WGW””“'7G&ñÊr"bg6WGWÚ"+r"∑6WGW¢""íì∂6ÜBÁ&VGíÇó“¿¢W'&˜#”Á∂∆˜7BÜW'&˜"ì∑Fá&˜rW'&˜'“ó”∞¢6ˆÁ7Bg'Vv√“Çì”Á∂6ˆÁ7B3÷ÊfñvF˜"Ê6ˆÊÊV7Fñˆ„∑&WGW&‚Ü3ÚÁ6fTFF«¬ÚÖÁ¬“ì&rBÚÁFW7BÜ3ÚÊVffV7FófUGóSÛÚ""íó”∞¢6ˆÁ7BÜVC“Çì”Á∂ñbÇg'Vv¬Çíñ&ˆ˜BÇíÊ6F6ÇÇÇì”Á∑“ó”∞¢6ÜBÁóFÜˆ„÷7ñÊ2ÜÊ÷R∆&w3’µ“∆∑v&w2ì”Á∂vóB&ˆ˜BÇì∑&WGW&‚&ˆˆ“Ê6∆¬ÜÊ÷R∆&w2∆∑v&w2ó”∞¢ˆ&¶V7BÊ76ñv‚Ü6ÜBÁóFÜˆ‚«∂&ˆ˜B«&ˆˆ◊“ì∞¢ñbÜ6frÁ&W«íñ6ÜBÁ&W7ˆÊC◊FWáC”Ê6ÜBÁóFÜˆ‚Ü6frÁ&W«í≈∑FWáE“∆6ÜBÊ6ˆÁFWáCÚ‚Çíì∞¢6ˆÁ7B÷VÁS÷6ÜBÊ&˜ÇÊ6∆˜6W7BÇ%∂FF÷÷VÁS÷6ÜE“"í∆ÊV#÷S”ÊRÁF&vWBÊ6∆˜6W7CÚ‚Ç&∂á&VbC“r2"∂6ÜBÊ&˜ÇÊñB≤"u“"ó«¬Ü÷VÁRbf÷VÁRÊfó'7DV∆V÷VÁD6Üñ∆BÊ6ˆÁFñÁ2ÜRÁF&vWBíó«∆6ÜBÊ&˜ÇÊ6ˆÁFñÁ2ÜRÁF&vWBì∞¢f˜"Ü6ˆÁ7BGóRˆe≤&fˆ7W6ñ‚"¬'ˆñÁFW&F˜v‚%“ñ6ÜBÊ&˜ÇÊFDWfVÁD∆ó7FVÊW"áGóR¬Çì”Ê&ˆ˜BÇíÊ6F6ÇÇÇì”Á∑“íì∞¢Fˆ7V÷VÁBÊFDWfVÁD∆ó7FVÊW"Ç'Ví÷6á&ˆ÷R÷6ÜB"∆S”Á∂ñbÜRÊFWFñ√ÚÊ&˜É””÷6ÜBÊ&˜ÇbfRÊFWFñ¬Ê˜V‚ñ&ˆ˜BÇíÊ6F6ÇÇÇì”Á∑“ó“ì∞¢ñbÜ÷VÁSÚÊ˜V‚ñ&ˆ˜BÇíÊ6F6ÇÇÇì”Á∑“ì∞¢ñbÜ∆WfV√„”ñf˜"Ü6ˆÁ7BGóRˆe≤'ˆñÁFW&˜fW""¬&fˆ7W6ñ‚"¬'F˜V6á7F'B%“ñFˆ7V÷VÁBÊFDWfVÁD∆ó7FVÊW"áGóR∆S”Á∂ñbÜÊV"ÜRíñÜVBÇó“«∑76ófSßG'VW“ì∞¢ñbÜ∆WfV√”””"ó∂6ˆÁ7BñF∆S“Çì”‚Üv∆ˆ&≈FÜó2Á&WVW7DñF∆T6∆∆&6∑««6WEFñ÷V˜WBíÜÜVBì∂ñbÜFˆ7V÷VÁBÁ&VGï7FFS””“&6ˆ◊∆WFR"ññF∆RÇì∂V«6RFDWfVÁD∆ó7FVÊW"Ç&∆ˆB"∆ñF∆Ró–¢ñbÜ∆WfV√”””2ñ&ˆ˜BÇíÊ6F6ÇÇÇì”Á∑“ì∞¢FDWfVÁD∆ó7FVÊW"Ç'vVÜñFR"¬Çì”Á∂&ˆ˜FñÊs÷ÁV∆√∑&ˆˆ“Ê6∆˜6RÇó“ì∞¢FDWfVÁD∆ó7FVÊW"Ç'vW6Ü˜r"∆S”Á∂ñbÜRÁW'6ó7FVBbg7F'FVBñ&ˆ˜BÇíÊ6F6ÇÇÇì”Á∑“ó“ì∞ß–¶Wá˜'BgVÊ7Fñˆ‚&ñÊD6ÜBá&ˆ˜C÷Fˆ7V÷VÁB«∑&W7ˆÊB«&V7FñˆÁ7”◊∑“ó∑&WGW&Â≤‚‚Á&ˆ˜BÁVW'ï6V∆V7F˜$∆¬Ç%∂FF◊Ví÷6ÜE“"ï“Ê÷Ü&˜É”Á∞¢6ˆÁ7B6ÜC÷&˜ÇÁ7v$6ÜG«¬Ü&˜ÇÁ7v$6ÜC÷÷∂T6ÜBÜ&˜Çíì∂ñbá&W7ˆÊBñ6ÜBÁ&W7ˆÊC◊&W7ˆÊC∂ñbá&V7FñˆÁ2ñ6ÜBÁ&V7FñˆÁ3’≤‚‚Á&V7FñˆÁ5”∂6ÜBÊg&ˆ‘∆ñÊ≤Çì∑&WGW&‚6ÜG“ó–¶v∆ˆ&≈FÜó2Á7v$6ÜC◊∂6ÜE&V7B∆6ÜD∆ñÊ≤∆6ÜD÷W76vR∆6ÜD÷&∂F˜v‚∆&ñÊD6ÜG”∞¶ñbáGóVˆbFˆ7V÷VÁB”“'VÊFVfñÊVB"ñ&ñÊD6ÜBÇì∞¢"" ††¢2“““6˜VÁFW"˜&"&VF˜WBÜ∂WBf˜"◊ñˆ‚÷&ñˆñÊf˜&÷Fñ72ÊvóFáV"ÊñÚ˜67&óG2˜v˜&∆BÁíí“““““““““““““““““–§4ıTÂDU%ÙED4µÙı$%2“Ç/	˘JR"¬/	˘*r"¬/	¯À2"¬/	˘*"¬/	˘J‚"ê§4ıTÂDU%ÙÑT≈Ùı$%2“Ç.)⁄N˚àÚ"¬/	˘)¢"¬.) Ç"ê§4ıTÂDU%Ù‘ÖÙı$%2“`¶FVbˆ6˜VÁFW%ˆñÁBáf«VS¢Áí¬Ê÷S¢7G"í”‚ñÁC†¢ñbGóRáf«VRíó2Ê˜BñÁC†¢&ó6Rf«VTW'&˜"Üb'∂Ê÷W“◊W7B&R‚ñÁFVvW""ê¢&WGW&‚f«VP††¶FVb6˜VÁFW%ˆVffV7BÜ6˜VÁFW#¢ñÁBí”‚Fñ7E∑7G"¬Áï”†¢""%FÜRWß¶∆RbG&vˆÁ2◊7Gñ∆R&VF˜WC¢˜6óFófR6˜VÁG2FV¬F÷vR¬ÊVvFófRˆÊW2ÜV¬'íFÜVó"'6ˆ«WFRf«VS≤B÷˜7B6óÇ˜&'2&R6Ü˜v‚‚"" ¢6˜VÁFW"“ˆ6˜VÁFW%ˆñÁBÜ6˜VÁFW"¬&6˜VÁFW""ê¢ñb6˜VÁFW"”“†¢&WGW&‚≤&6˜VÁFW"#¢¬&÷˜VÁB#¢¬&ÜV¬#¢f«6R¬&ñF∆R#¢G'VR¬&˜&'2#¢µ◊–¢ÜV¬¬÷˜VÁB“6˜VÁFW"¬¬'2Ü6˜VÁFW"ê¢∆WGFR“4ıTÂDU%ÙÑT≈Ùı$%2ñbÜV¬V«6R4ıTÂDU%ÙED4µÙı$%0¢&WGW&‚≤&6˜VÁFW"#¢6˜VÁFW"¬&÷˜VÁB#¢÷˜VÁB¬&ÜV¬#¢ÜV¬¬&ñF∆R#¢f«6R¿¢&˜&'2#¢∑∆WGFU∂íR∆V‚á∆WGFRï“f˜"íñ‚&ÊvRÜ÷ñ‚Ü÷ÇÜ÷˜VÁB¬í¬4ıTÂDU%Ù‘ÖÙı$%2íï◊–††¶FVb6˜VÁFW%ˆ∆&V¬Ü6˜VÁFW#¢ñÁBí”‚7G#†¢""%FÜR∆ñÊRVÊFW"FÜR˜&'3¢	˘*RF÷vR6¬	˘)¢ÜV¬&˜"˜&'2&VGû(
fB¶W&Ú‚"" ¢VffV7B“6˜VÁFW%ˆVffV7BÜ6˜VÁFW"ê¢&WGW&‚$˜&'2&VGû(
b"ñbVffV7E≤&ñF∆R%“V«6RÜb/	˘)¢ÜV¬∂VffV7E≤v÷˜VÁBu◊“"ñbVffV7E≤&ÜV¬%“V«6Rb/	˘*RF÷vR∂VffV7E≤v÷˜VÁBu◊“"ê††¶FVbˆß6ˆÂˆÊˆÊfñÊóFRÜÊ÷S¢7G"í”‚Áì†¢""&'6Uˆ6ˆÁ7FÁFˆbFÜR7GVFñÚ'6W#¢Ê‚ÊBñÊfñÊóGí&R&VgW6VBvóFÇFÜVó"Ê÷R‚"" ¢&ó6Rf«VTW'&˜"Üb&Êˆ‚÷fñÊóFR•4Ù‚6ˆÁ7FÁC¢∂Ê÷W“"ê††¶FVbˆß6ˆÂˆfñÊóFUˆf∆ˆBá&s¢7G"í”‚f∆ˆC†¢""&'6Uˆf∆ˆFÜÊBFÜR&6Rˆb'6UˆñÁFíˆbFÜR7GVFñÚ'6W#¢ÁV÷&W"&WñˆÊBFÜRF˜V&∆R&ÊvRó2&VgW6VB‚"" ¢f«VR“f∆ˆBá&rê¢ñbÊ˜B÷FÇÊó6fñÊóFRáf«VRì†¢&ó6Rf«VTW'&˜"Ç$•4Ù‚ÁV÷&W"˜WBˆb&ÊvR"ê¢&WGW&‚f«VP††¢2FÜR6ˆ÷÷ÊB∆ñÊR7V∑2ñ‚ñ6ˆÁ2fó'7BÜ∆ñ∂RFÜRvW2ì¢v«óÇ∆VG2V6Ç˜Fñˆ‚w2ÜV«ÊBV6ÇáV÷‚∆ñÊRˆ‚7FFW'"‡¢2÷6ÜñÊR˜WGWBá7FF˜WB•4Ù‚ÙÖD‘¬¬FÜR∆ó7FVÊñÊv∆ñÊRíó2VÁF˜V6ÜVB¬ÊB7G&V“FÜB6ÊÊ˜B6Ü˜rv«óÇÜ‚ˆ∆B6ˆFRvRívWG2FÜR∆ñ‚v˜&G2‡§4ƒïÙî4ÙÂ2“∞¢'FóF∆R#¢/	¯˚~˚àÚ"¬'FÜV÷R#¢/	¯ÍÇ"¬&772#¢/	˘(R"¬&6F∆ˆr#¢/	˘9¢"¬'v˜&∆B#¢/	¯»“"¬&WÜ◊∆R#¢/	˙z¢"¬&'FµˆFFW"#¢/	˘H¬"¬'W&¬#¢/	˘Ir"¿¢'6óFR#¢/	¯˘~˚àÚ"¬'FÜV÷U˜v∆¬#¢/	¯Í“"¬&775ˆ'VÊF∆R#¢/	˘:b"¬&76WEˆ&6R#¢/	˘8"¿¢'vóFÖ˜67&óG2#¢/	˘9¬"¬&V÷&VE˜Ví#¢/	˙{"¬&÷ˆGV∆Uˆ÷ˆFR#¢.)©û˚àÚ"¬'G'W7FVEˆáF÷¬#¢/	˘I2"¬'7&í#¢/	˘I"¿¢&˜fW&∆í#¢/	˙z¢"¬&÷ˆFV≈ˆ˜WGWB#¢/	˙{"¬&˜fW&∆ïˆ÷ˆFV¬#¢/	˙z¢"¬&˜WGWEˆFó"#¢/	˘8""¿¢'7GVFñı˜&VÊFW"#¢/	˘hŒ˚àÚ"¬'7GVFñıˆ&6ScB#¢/	˘J"¬&f˜&÷B#¢/	˘9"¬'66∆R#¢/	˘H“"¬&FF˜W&í#¢/	˘8‚"¬&˜WGWB#¢/	˘+‚"¬&f˜&6R#¢.)õæ˚àÚ"¿ß–††¶FVbˆ6∆ïˆv«óÇÜv«óÉ¢7G"¬7G&V”¢Áí“ÊˆÊRí”‚7G#†¢""&v«óÜÊB76R¬˜"Ê˜FÜñÊrvÜV‚FÜR7G&V“w2VÊ6ˆFñÊr6ÊÊ˜Bw&óFRóB‚"" ¢VÊ6ˆFñÊr“vWFGG"á7G&V“˜"7ó2Á7FFW'"¬&VÊ6ˆFñÊr"¬ÊˆÊRê¢G'ì†¢v«óÇÊVÊ6ˆFRÜVÊ6ˆFñÊrñbó6ñÁ7FÊ6RÜVÊ6ˆFñÊr¬7G"íV«6R'WFb”Ç"ê¢WÜ6WBÖVÊñ6ˆFTW'&˜"¬∆ˆˆ∑WW'&˜"ì†¢&WGW&‚" ¢&WGW&‚v«óÇ≤" ††¶FVb˜6íÜv«óÉ¢7G"¬FWáC¢7G"í”‚ÊˆÊS†¢""$ˆÊRáV÷‚∆ñÊRˆ‚7FFW'#¢)πB&VgW6¬¬)™˚àÚ6ˆ÷WFÜñÊr6∂óVB¬)ÿ¬fñ∆VBFW7B‚"" ¢&ñÁBÖˆ6∆ïˆv«óÇÜv«óÇí≤FWáB¬fñ∆S◊7ó2Á7FFW'"ê††¶6∆72Ùñ6ˆÂ'6W"Ü&w'6R‰&wV÷VÁE'6W"ì†¢FVbW'&˜"á6V∆b¬÷W76vS¢7G"í”‚Áì¢2&w'6Rw2˜v‚∆ñÊR¬∆VB'í)πBÜ6∆∆W'2FÜB∆ˆˆ≤f˜"&W'&˜#¢"7Fñ∆¬fñÊBóBê¢6V∆bÁ&ñÁE˜W6vRá7ó2Á7FFW'"ê¢6V∆bÊWÜóBÉ"¬b'µˆ6∆ïˆv«óÇÇ~)πBró◊∑6V∆bÁ&ˆw”¢W'&˜#¢∂÷W76vW’∆‚"ê††¢2“““	˘“óFÜˆ‚∆#¢óFÜˆ‚÷ˆGV∆RFÜBñˆFñFR'VÁ2ñ‚v˜&∂W"Á7vW'2FÜRvR2•4Ù‚Ö∆˜F«ífñwW&W2¬7FGW2¬óFV◊2¬∂Êˆ'2¬FÜRFVfñÊóFñˆ‡¢2FWáBí¬ÊBFÜRvRG&w2óB‚ˆÊR'Bf˜"WfW'í∆"ˆbFÜRf∆VWBÑde52w2	¯»¢f∆˜r∆"fó'7Bì≤FÜR÷ˆGV∆Ró2FÜR∆"¬FÜó2ó2ˆÊ«íóG2FW6≤‡¶FVbñ∆%ˆáF÷¬Ç¢¬6˜W&6W3¢7G"¬÷ˆGV∆S¢7G"¬ñˆFñFS¢7G"¬&VÊFW&W#¢7G"¬&W6WG3¢6WVVÊ6U¥÷ñÊu∑7G"¬7G%’““Çí¬FóF∆S¢7G"“/	˘“óFÜˆ‚8ÓZÈ˛öâ>X˚"¿¢&VÊFW&W%ˆ˜FñˆÁ3¢÷ñÊr¬ÊˆÊR“ÊˆÊR¬FWáEˆ∆&V√¢7G"“/	˘9¬ZÈÆ{Íí"¬óFV’ˆ∆&V√¢7G"“/	¯ÍÚ"¬66WC¢7G"“""¬ñÁFW'f≈ˆ◊3¢ñÁB“¿¢7FñˆÁ3¢6WVVÊ6U∑7G%““Ç''V‚"¬'7FW"¬'&W6WB"¬'ñ6≤"¬'7Fñ◊V∆FR"¬&Fñ◊2"íí”‚7G#†¢""/	˘“óFÜˆ‚∆"26V÷ÁFñ2ÖD‘¬áñ∆"Êß2&ñÊG2óB¬∂FF◊Ví◊ñ∆%÷í‚ñˆFñFR'VÁ2÷ˆGV∆Vñ‚v˜&∂W"&W6ñFR6˜W&6W6áFÜRU$¬ˆ`¢•4Ù‚∂fñ∆S¢FWáG÷¬&V∆FófRFÚFÜRvS≤6∂vRw2fñ∆R2fˆ∆FW"ˆfñ∆Ví‚&VÊFW&W&Ê÷W26∆∆W"◊6W'fVBU2÷ˆGV∆RvÜ˜6P¢&VÊFW$fñwW&Rá&ˆ˜B¬fñwW&R¬˜FñˆÁ2ñWá˜'BG&w2V6Ç&W7V«B‚&VÊFW&W%ˆ˜FñˆÁ6ó276VBVÊ6ÜÊvVC≤FÜR6∆∆W"˜vÁ2fñwW&P¢∆ñ˜WBÊBFÜV÷R6Üˆñ6W2‚‘¥î‘Ù‰Úw2FV∆ófW&VB∆˜F«í÷ˆGV∆Rñ◊∆V÷VÁG2FÜó26ˆÁG&7B‚WfW'í6∆¬Á7vW'2FÜR6÷R•4Ù„£††¢≤&fñwW&W2#¢µ∆˜F«ífñwW&R¬(
e“¬'7FGW2#¢7G"¬&FWFñ«2#¢7G"¬&óFV◊2#¢µ∑f«VR¬∆&V≈“¬(
e“¬&fˆ7W2#¢f«VR¿¢&∂Êˆ'2#¢∑≤&ñÊFWÇ#¢ñÁB¬&∆&V¬#¢7G"¬'f«VR#¢ÁV÷&W"¬&÷ñ‚#Û¢ÁV÷&W"¬&÷Ç#Û¢ÁV÷&W'“¬(
e“¬'FWáB#¢7G'–†¢	˘8¢‚óFV“vóFÇFÜó&BV∆V÷VÁBÜ∑f«VR¬∆&V¬¬6Ü˜vÂ÷¢vÜBóBÜˆ∆G2Ê˜rívWG2ˆÊRFó7∆í¬	¯È≤∂Êˆ"ˆÊRñÁWC≤&˜FÇ&˜w2&RˆÊP¢w&ñBˆbWV¬6V∆«2ÜóG2f«VR˜"ñÁWBBFÜRfˆ˜BˆbóG26V∆¬¬6ÚˆÊR&˜rw2fñV∆G2∆ñÊRWÜ˜vWfW"óG2Ê÷W2w&í¬6Ú66P¢vóFÇ÷˜&RFÊ∑2˜"óW2FG26V∆«2¬Ê˜BÊWr∆ñ˜WB‡†¢∂Êˆ"÷í˜BñÁFÚÊFófR6∆ñFW"vóFÇ6ˆÁG&ˆ√¢'&ÊvR&¬fñÊóFP¢ñÊ6«W6ófR÷ñ‚ˆ÷Ç¬˜6óFófR7FWÊB‚˜FñˆÊ¬FWáBVÊóB‚FÜRVÁFó&P¢&ÊvRÊBóG27W'&VÁBf«VR◊W7B∆ñv‚vóFÇFÜB7FWÜB÷˜7B7FW2í‡¢6∆ñFW"&WfñWw2óG2f«VRvÜñ∆RG&vvñÊrÊB6∆«2&WGVÊRˆÊ«íˆ‚6ÜÊvS∞¢FÜRv˜&∂W"&W7V«B&V÷ñÁ2WFÜ˜&óFFófR‚˜&FñÊ'íÁV÷&W"ñÁWG2&RVÊ6ÜÊvVB‡†¢FÜR÷ˆGV∆Rw2gVÊ7FñˆÁ3¢∆ˆBáFWáBñè	˘9¬FÜRFVfñÊóFñˆ„¢&W6WB¬GóVB¬˜"fñ∆Rí¬Fñ6≤Ü‚ñé(˙”≤)kn˚àÚWfW'íñÁFW'f≈ˆ◊6vÜñ∆RFÜR∆"ó0¢6Ü˜v‚í¬&W6WBÇñ	˘HB¬fñWrÜFñ◊2¬fˆ7W2ñè	˙x¢$BÚ4BÊB	¯ÍÚ‚óFV”≤ÊˆÊR∂VW2VóFÜW"í¬&WGVÊRÜñÊFWÇ¬f«VRñ	¯È≤¬ñ6≤á6VVBñ	¯Î"Ê@¢7Fñ◊V∆FRÜóFV“¬ñ)™‚∂Êˆ"w2÷ñÊÚ÷ÜÜñÊ6«W6ófR¬˜FñˆÊ¬í&V6ˆ÷RFÜRñÁWBw2˜v„≤f«VRFÜR÷ˆGV∆R&VgW6W2Ü‚W'&˜"ê¢vˆW2&6≤FÚFÜRˆÊRóBÜˆ∆G2‚7FñˆÁ66Üˆ˜6W2FÜR'WGFˆÁ2Ü'VÊ¬7FW¬&W6WF¬ñ6∂¬7Fñ◊V∆FV¬Fñ◊6í‚6∆«2vÚˆÊRB¢Fñ÷Rñ‚FÜR˜&FW"6∂VC≤FÜR6V7Fñˆ‚ó2&ñ÷'W7ñvÜñ∆RÁívóG2ÊBvWG2FF◊ñ∆"◊&VGñgFW"7V66W76gV¬∆ˆB‚&W6WG6 ¢&R≤&∆&V¬"¬'FWáB'÷≤FÜRfó'7Bó2∆ˆFVB‚6˜W&6W3“"&G&w2FÜRFW6≤ˆÊ«íÜÊ˜FÜñÊrFÚ'V‚ñWC¢FÜR7FGW26ó26Úí‚FóF∆S“"& ¢∆VfW2FÜRÜVFñÊrFÚFÜRvR&˜VÊBóB‚ñbñÊóFñ∆ó¶Fñˆ‚¬∆ˆFñÊr¬˜"v˜&∂W"6ˆ÷◊VÊñ6Fñˆ‚fñ«2Ü˜"FÜRvRó2∆VgBí¬FÜR∆"7F˜2¿¢6∆V'2FF◊ñ∆"◊&VGñÊBFó66&G2VWVVB˜W&FñˆÁ2‚FÜRW6W"6‚«íFÜR7W'&VÁBFVfñÊóFñˆ‚FÚ7F'BÊWrWáW&ñ÷VÁC≤∆˜7@¢˜W&FñˆÁ2&RÊ˜B&W∆ñVB‚7FFVgV¬6ˆÁG&ˆ«27FíFó6&∆VBVÁFñ¬FÜB∆ˆB7V66VVG2‚&W6WG2ÊBfñ∆W26‚&W&P¢FÜRFVfñÊóFñˆ‚vÜñ∆R7F˜VB‚ˆÊ«í«ññÊróB7F'G2ÊWrWáW&ñ÷VÁB‚"" ¢ñbÊ˜B&RÊgV∆∆÷F6Çá"%¥’¶◊•ı’«r¢Ö¬Â¥’¶◊•ı’«r¢í¢"¬÷ˆGV∆R˜"""ì†¢&ó6Rf«VTW'&˜"Ç&÷ˆGV∆Ró2F˜GFVBóFÜˆ‚Ê÷R"ê¢ñbÊ˜BáñˆFñFRÁ7F'G7vóFÇÇ&áGG3¢ÚÚ"íÊBñˆFñFRÊVÊG7vóFÇÇ"Ú"íí˜"ÁíÜ2Êó776RÇíf˜"2ñ‚ñˆFñFRì†¢&ó6Rf«VTW'&˜"Ç'ñˆFñFRó2FÜRÖEE2fˆ∆FW"ˆbñˆFñFRÊ÷ß2¬VÊFñÊrñ‚Ú"ê¢&VÊFW&W"“˜7V5ˆá&Vbá&VÊFW&W"ê¢ñb&VÊFW&W%ˆ˜FñˆÁ2ó2Ê˜BÊˆÊRÊBÊ˜Bó6ñÁ7FÊ6Rá&VÊFW&W%ˆ˜FñˆÁ2¬÷ñÊrì†¢&ó6Rf«VTW'&˜"Ç'&VÊFW&W%ˆ˜FñˆÁ2◊W7B&R÷ñÊr"ê¢6˜W&6W2“˜7V5ˆá&Vbá6˜W&6W2íñb6˜W&6W2V«6R" ¢∂Ê˜v‚“Ç''V‚"¬'7FW"¬'&W6WB"¬'ñ6≤"¬'7Fñ◊V∆FR"¬&Fñ◊2"ê¢ñb∆V‚á6WBÜ7FñˆÁ2íí“∆V‚Ü7FñˆÁ2í˜"Ê˜B6WBÜ7FñˆÁ2í√“6WBÜ∂Ê˜v‚ì†¢&ó6Rf«VTW'&˜"Üb&7FñˆÁ2&RFó7FñÊ7BˆÊW2ˆb≤r¬rÊ¶ˆñ‚Ü∂Ê˜v‚ó“"ê¢ñbGóRÜñÁFW'f≈ˆ◊2íó2Ê˜BñÁB˜"Ê˜B√“ñÁFW'f≈ˆ◊2√“c†¢&ó6Rf«VTW'&˜"Ç&ñÁFW'f≈ˆ◊2ó2‚ñÁFVvW"g&ˆ“FÚc"ê¢&˜w2“∂Fñ7Báíf˜"ñ‚&W6WG5–¢ñbÊ˜B∆¬á6WBáí”“≤&∆&V¬"¬'FWáB'“ÊB∆¬Üó6ñÁ7FÊ6Ráb¬7G"íf˜"bñ‚Áf«VW2ÇííÊB≤&∆&V¬%“f˜"ñ‚&˜w2ì†¢&ó6Rf«VTW'&˜"Ç&&W6WBó2≤v∆&V¬s¢7G"¬wFWáBs¢7G'“"ê¢6ˆÊfñr“67&óEˆß6ˆ‚á≤'6˜W&6W2#¢6˜W&6W2¬&÷ˆGV∆R#¢÷ˆGV∆R¬'ñˆFñFR#¢ñˆFñFR¬'&VÊFW&W"#¢&VÊFW&W"¿¢'&VÊFW&W%ˆ˜FñˆÁ2#¢Fñ7Bá&VÊFW&W%ˆ˜FñˆÁ2˜"∑“í¬'&W6WG2#¢&˜w2¿¢&ñÁFW'f¬#¢ñÁFW'f≈ˆ◊7“¬∆∆˜uˆÊ„‘f«6Rê¢'WGFˆ‚“≤''V‚#¢.)kn˚àÚôhæZx≤"¬'7FW#¢.(˙“ò.8(8(≤"¬'&W6WB#¢/	˘HBXâﬁi…˛X…b"¬'ñ6≤#¢/	¯Î"òé8b"¬'7Fñ◊V∆FR#¢.)™XãÆk¯"¬&Fñ◊2#¢/	˙x¢4B'–¢'WGFˆÁ2“""Ê¶ˆñ‚Übs∆'WGFˆ‚6∆73“'Ví÷'WGFˆ‚"GóS“&'WGFˆ‚"FF◊ñ∆"◊∂“r≤Çr&ñ◊&W76VC“&f«6R"rñb”“&Fñ◊2"V«6R""ê¢≤brFó6&∆VCÁ∂'WGFˆÂ∂◊”¬ˆ'WGFˆ„‚rf˜"ñ‚∂Ê˜v‚ñbñ‚7FñˆÁ2ê¢6VVB“Çs∆∆&V√Ô	¯Î"6VVB∆ñÁWB6∆73“'Ví÷ñÁWB"GóS“&ÁV÷&W""f«VS“#"÷ñ„“#"÷É“#C#ìCìcs#ìR"7FW“#"FF◊ñ∆"◊6VVC„¬ˆ∆&V√‚p¢ñb'ñ6≤"ñ‚7FñˆÁ2V«6R""ê¢&WGW&‚Übs«6V7Fñˆ‚6∆73“'Ví◊ÊV¬Ví◊ñ∆""FF◊Ví◊ñ∆"&ñ÷'W7ì“'≤'G'VR"ñb6˜W&6W2V«6R&f«6R'“#‚p¢bs«67&óBGóS“&∆ñ6Fñˆ‚ˆß6ˆ‚"FF◊ñ∆"÷6ˆÊfñsÁ∂6ˆÊfñw”¬˜67&óC‚r≤Übs∆É#Á∂W66RáFóF∆Ró”¬ˆÉ#‚rñbFóF∆RV«6R""í∞¢s∆Fób6∆73“'Ví◊ñ∆"◊&˜r#‚r≤Übs∆∆&V√Ô	˘9¢«6V∆V7B6∆73“'Ví÷ñÁWB"FF◊ñ∆"◊&W6WB&ñ÷∆&V√“.89~8:Æ8+æ88>88Ç#„¬˜6V∆V7C„¬ˆ∆&V√‚rñb&˜w2V«6R""ê¢≤bs∆∆&V√Á∂W66RÜóFV’ˆ∆&V¬ó“«6V∆V7B6∆73“'Ví÷ñÁWB"FF◊ñ∆"÷óFV“&ñ÷∆&V√“.ö^y∫‚#„¬˜6V∆V7C„¬ˆ∆&V√Á∑6VVG”¬ˆFóc‚p¢s∆Fób6∆73“'Ví◊ñ∆"÷w&ñB"FF◊ñ∆"÷vVvW2&ñ÷∆&V√“/	˘8¢#„¬ˆFóc„∆Fób6∆73“'Ví◊ñ∆"÷w&ñB"FF◊ñ∆"÷∂Êˆ'2&ñ÷∆&V√“/	¯È≤#„¬ˆFóc‚p¢bs∆Fób6∆73“'Ví◊ñ∆"◊&˜r#Á∂'WGFˆÁ7”¬ˆFóc‚p¢s∆Ê˜67&óC„«Ó)©û˚àÚXπ^8æ8û8æ8Ú¶f67&óB8ÇñˆFñFR8Œäh8(Æ8Ó8û8#¬˜„¬ˆÊ˜67&óC‚p¢s«6∆73“'Ví÷◊WFVB"&ˆ∆S“'7FGW2"&ñ÷∆ófS“'ˆ∆óFR"FF◊ñ∆"◊7FGW3‚p¢≤Ç.(˚2	˘“óFÜˆÓ˚»ÖñˆFñF^˚»û8).ä™ﬁ8˛ãÎŒ8˛Käﬁ(
b"ñb6˜W&6W2V«6R.(˚ÇXπ^8æ8íóFÜˆ‚8Œ8Ó88Æ8B"í≤s¬˜‚p¢s∆Fób6∆73“'Ví◊ñ∆"÷fñwW&W2"FF◊ñ∆"÷fñwW&W3„¬ˆFóc„«&R6∆73“'Ví÷˜WGWB"FF◊ñ∆"÷FWFñ«3„¬˜&S‚p¢bs∆FWFñ«3„«7V÷÷'ìÁ∂W66RáFWáEˆ∆&V¬ó”¬˜7V÷÷'ì„«FWáF&V6∆73“'Ví÷ñÁWB"&˜w3“#""7V∆∆6ÜV6≥“&f«6R"FF◊ñ∆"◊FWáBp¢br&ñ÷∆&V√“'∂W66RáFWáEˆ∆&V¬¬V˜FS’G'VRó“#„¬˜FWáF&V„∆Fób6∆73“'Ví◊ñ∆"◊&˜r#‚p¢bs∆∆&V√Ô	˘8"∆ñÁWB6∆73“'Ví÷ñÁWB"GóS“&fñ∆R"66WC“'∂W66RÜ66WB¬V˜FS’G'VRó“"FF◊ñ∆"÷fñ∆RFF÷6á&ˆ÷R÷ñÛ“'∂W66RáFWáEˆ∆&V¬¬V˜FS’G'VRó“#„¬ˆ∆&V√‚p¢s∆'WGFˆ‚6∆73“'Ví÷'WGFˆ‚"GóS“&'WGFˆ‚"FF◊ñ∆"÷∆ˆBFó6&∆VCÓ)»RòûyJÉ¬ˆ'WGFˆ„„¬ˆFóc„¬ˆFWFñ«3„¬˜6V7Fñˆ„‚rê††•Ù555≤'ñ∆"Ê772%““Ç$∆ñW"6ˆ◊ˆÊVÁG7≤ÁVí◊ñ∆'∂Fó7∆ì¶w&ñC∂w&ñB◊FV◊∆FR÷6ˆ«V÷Á3¶÷ñÊ÷ÇÉ√g"ì∂÷ñ‚◊vñGFÉ£∂v£áá“ÁVí◊ñ∆"É'∂÷&vñ„£“ ¢"ÁVí◊ñ∆"◊&˜w∂Fó7∆ì¶f∆WÉ∂f∆WÇ◊w&ßw&∂v£áÉ∂∆ñv‚÷óFV◊3¶VÊG“ÁVí◊ñ∆"◊&˜r∆&V«∂Fó7∆ì¶w&ñC∂v£áÉ∂÷ñ‚◊vñGFÉ£∂÷Ç◊vñGFÉ£S∂w&ñB◊FV◊∆FR÷6ˆ«V÷Á3¶÷ñÊ÷ÇÉ√g"ó“ÁVí◊ñ∆"◊&˜rÁVí÷ñÁWG∂÷ñ‚◊vñGFÉ£∂÷Ç◊vñGFÉ£W“ ¢"ÁVí◊ñ∆"÷w&ñG∂Fó7∆ì¶w&ñC∂w&ñB◊FV◊∆FR÷6ˆ«V÷Á3ß&WVBÜWFÚ÷fñ∆¬∆÷ñÊ÷ÇÉCGÇ√g"íì∂v£áá“ÁVí◊ñ∆"÷w&ñC¶V◊Gó∂Fó7∆ì¶ÊˆÊW“ ¢"ÁVí◊ñ∆"÷w&ñC‚ß∂Fó7∆ì¶w&ñC∂w&ñB◊FV◊∆FR◊&˜w3£g"WFÛ∂v£áÉ∂÷ñ‚◊vñGFÉ£∂˜fW&f∆˜r◊w&¶ÁóvÜW&W“ÁVí◊ñ∆"∂FF◊ñ∆"÷∂Êˆ'5“ñÁWG∑vñGFÉ£S∂&˜Ç◊6ó¶ñÊs¶&˜&FW"÷&˜á“ ¢"ÁVí◊ñ∆"∂FF◊ñ∆"÷vVvW5“"¬ÁVí◊ñ∆"∂FF◊ñ∆"◊&ÊvR◊f«VU◊∂fˆÁB◊f&ñÁB÷ÁV÷W&ñ3ßF'V∆"÷ÁV◊7“ ¢"ÁVí◊ñ∆"∂FF◊ñ∆"◊&ÊvR◊f«VU◊∑FWáB÷∆ñv„¶VÊG“ÁVí◊ñ∆"FWáF&V∑vñGFÉ£S∂&˜Ç◊6ó¶ñÊs¶&˜&FW"÷&˜É∂fˆÁB÷f÷ñ«ìßf"Ç“◊Ví÷fˆÁB÷÷ˆÊÚ∆÷ˆÊ˜76Ró“ ¢"ÁVí◊ñ∆"÷fñwW&W7∂Fó7∆ì¶w&ñC∂w&ñB◊FV◊∆FR÷6ˆ«V÷Á3¶÷ñÊ÷ÇÉ√g"ì∂÷ñ‚◊vñGFÉ£∂v£áá“ÁVí◊ñ∆"÷fñwW&W3ÊFóg∑vñGFÉ£S∂÷ñ‚◊vñGFÉ£∂÷ñ‚÷ÜVñváC£3#á“ ¢"ÁVí◊ñ∆"&W∑vÜóFR◊76Sß&R◊w&∂˜fW&f∆˜r◊w&¶ÁóvÜW&S∂÷&vñ„£◊“"ê•Ù•5≤'ñ∆"Êß2%““""""Ú¢5t"ñ∆#¢	˘“óFÜˆ‚÷ˆGV∆RFÜBñˆFñFR'VÁ2ñ‚v˜&∂W"Á7vW'2FÜRvR2•4Ù‚(	B∆˜F«ífñwW&W2¬7FGW2¬FWFñ«2¬óFV◊2¬∂Êˆ'0¶ÊBFÜRFVfñÊóFñˆ‚FWáB(	BÊBFÜRvRG&w2óBáñ∆%ˆáF÷¬ó2FÜR÷&∑WÊBFÜR6ˆÁG&7Bí‚óG2óFÜˆ‚&ˆˆ“ó27ñÊ2◊F6≤Êß2w2óFÜˆÂ&ˆˆ“‚¢¶Wá˜'B6ˆÁ7Bñ∆$W'&˜"“ÜW'&˜"í”‚.)™˚àÚ"≤7G&ñÊrÜW'&˜#ÚÊ÷W76vRÛÚW'&˜"íÁG&ñ“ÇíÁ7∆óBÇ%∆‚"íÁ˜Çì≤ÚÚóFÜˆ‚G&6V&6≤w2∆7B∆ñÊP¶Wá˜'BgVÊ7Fñˆ‚&ñÊEñ∆"á&ˆ˜B¬∑óFÜˆÂ&ˆˆ“¬7F'EF6≤¬v˜&∂W"“v∆ˆ&≈FÜó2Âv˜&∂W"¬∆ˆE&VÊFW&W"“6˜W&6R”‚ñ◊˜'Bá6˜W&6Ró““∑“í∞¢6ˆÁ7B6fr“•4Ù‚Á'6Rá&ˆ˜BÁVW'ï6V∆V7F˜"Ç%∂FF◊ñ∆"÷6ˆÊfñu“"íÁFWáD6ˆÁFVÁBì∞¢6ˆÁ7BB“ÜÊ÷Rí”‚&ˆ˜BÁVW'ï6V∆V7F˜"Ç%∂FF◊ñ∆"“"≤Ê÷R≤%“"ì∞¢ÚÚ	˘“FÜR6Ü&VB&ˆˆ”¢7F'FVB'í∆ˆBè	˘9¬8ŒòûyJé8“íˆÊ«ì≤∆˜7B&WGvVV‚6∆«2¬FÜR∆"7F˜2BˆÊ6P¢6ˆÁ7B&ˆˆ““óFÜˆÂ&ˆˆ“á∑'VÁFñ÷S¢6frÁñˆFñFR¬6˜W&6W3¢6frÁ6˜W&6W2¬÷ˆGV∆S¢6frÊ÷ˆGV∆R¬v˜&∂W"¬ˆ‰∆˜7C¢ÜW'&˜"í”‚&W7F'Báñ∆$W'&˜"ÜW'&˜"íó“ì∞¢∆WBFñ÷W"“ÁV∆¬¬VWVR“&ˆ÷ó6RÁ&W6ˆ«fRÇí¬vóFñÊr“¬&VGí“f«6R¬vVÊW&Fñˆ‚“¬∂Êˆ%f«VW2“µ“¬&VÊFW&W"¬&VÊFW&W%F6≤¬&VÊFW&W$GFV◊B“∞¢6ˆÁ7B'W7í“Çí”‚&ˆ˜BÁ6WDGG&ñ'WFRÇ&&ñ÷'W7í"¬7G&ñÊrávóFñÊr‚íì∞¢gVÊ7Fñˆ‚&ÊvT∂Êˆ"Ü∂Êˆ"í∞¢6ˆÁ7B∂6ˆÁG&ˆ¬“&ÁV÷&W""¬ñÊFWÇ¬∆&V¬¬÷ñ‚¬÷Ç¬7FW¬f«VR¬VÊóB“"'““∂Êˆ#∞¢ñbÜ6ˆÁG&ˆ¬””“&ÁV÷&W""í&WGW&‚f«6S∞¢6ˆÁ7B6˜VÁB“Ü÷Ç“÷ñ‚íÚ7FW¬˜6óFñˆ‚“áf«VR“÷ñ‚íÚ7FW∞¢6ˆÁ7B∆ñvÊVB“‚”‚ÁV÷&W"Êó4fñÊóFRÜ‚íbb÷FÇÊ'2Ü‚“÷FÇÁ&˜VÊBÜ‚íí√“R”É∞¢ñbÜ6ˆÁG&ˆ¬”“'&ÊvR"«¬ÁV÷&W"Êó56fTñÁFVvW"ÜñÊFWÇí«¬ñÊFWÇ¬«¿¢GóVˆb∆&V¬”“'7G&ñÊr"«¬∆&V¬ÁG&ñ“Çí«¬GóVˆbVÊóB”“'7G&ñÊr"«¬VÊóBÊ∆VÊwFÇ‚3"«¿¢∂÷ñ‚¬÷Ç¬7FW¬f«VU“ÊWfW'íÑÁV÷&W"Êó4fñÊóFRí«¬Ü÷Ç‚÷ñ‚bb7FW‚í«¿¢f«VR¬÷ñ‚«¬f«VR‚÷Ç«¬6˜VÁB¬«¬6˜VÁB‚«¬∆ñvÊVBÜ6˜VÁBí«¬∆ñvÊVBá˜6óFñˆ‚íê¢Fá&˜rÊWrW'&˜"Ç$ñÁf∆ñBñ∆"&ÊvR∂Êˆ""ì∞¢&WGW&‚G'VS∞¢–¢gVÊ7Fñˆ‚&ÊvU&VF˜WBÜfñV∆B¬f«VRí∞¢6ˆÁ7BñÁWB“fñV∆BÊ∆7D6Üñ∆B¬˜WB“fñV∆BÊ6Üñ∆G&VÂ∂fñV∆BÊ6Üñ∆G&V‚Ê∆VÊwFÇ“%”∞¢˜WBÁFWáD6ˆÁFVÁB“7G&ñÊráf«VRí≤ÜñÁWBÊFF6WBÁVÊóBÚ""≤ñÁWBÊFF6WBÁVÊóB¢""ì∞¢–¢gVÊ7Fñˆ‚&W7F˜&T∂Êˆ"ÜfñV∆B¬f«VRí∞¢6ˆÁ7BñÁWB“fñV∆BÊ∆7D6Üñ∆C∞¢ñÁWBÁf«VR“f«VS∞¢ñbÜñÁWBÁGóR””“'&ÊvR"í∞¢FV∆WFRñÁWBÊFF6WBÊVFóFñÊs∞¢&ÊvU&VF˜WBÜfñV∆B¬ñÁWBÁf«VRì∞¢–¢–¢7ñÊ2gVÊ7Fñˆ‚6Ü˜rÜß6ˆ‚¬GW&‚í≤ÚÚ	˘“WfW'í6∆¬Á7vW'2FÜR6÷R•4Ù‡¢6ˆÁ7Bb“•4Ù‚Á'6RÜß6ˆ‚í¬fñwW&W2“BÇ&fñwW&W2"í¬óFV““BÇ&óFV“"í¬∂Êˆ'2“BÇ&∂Êˆ'2"í¬vVvW2“BÇ&vVvW2"ì∞¢ÚÚÊFófR&ÊvRñÁWG26ñ∆VÁF«í6∆◊˜&˜VÊBñÁf∆ñBFVfñÊóFñˆÁ2‚&V¶V7BFÜP¢ÚÚ&˜fñFW"&W7ˆÁ6R&Vf˜&RWFFñÊrÁíFó7∆ñVBFFñÁ7FVB‡¢6ˆÁ7B&ÊvW2“bÊ∂Êˆ'2Ê÷á&ÊvT∂Êˆ"ì∞¢vÜñ∆RÜfñwW&W2Ê6Üñ∆G&V‚Ê∆VÊwFÇ¬bÊfñwW&W2Ê∆VÊwFÇífñwW&W2ÊVÊBÑˆ&¶V7BÊ76ñv‚ÜFˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇ&Fób"í¬∑&ˆ∆S¢&ñ÷r'“íì∞¢vÜñ∆RÜfñwW&W2Ê6Üñ∆G&V‚Ê∆VÊwFÇ‚bÊfñwW&W2Ê∆VÊwFÇífñwW&W2Ê∆7D6Üñ∆BÁ&V÷˜fRÇì∞¢vóB&ˆ÷ó6RÊ∆¬ábÊfñwW&W2Ê÷ÇÜfñwW&R¬íí”‚≤fñwW&W2Ê6Üñ∆G&VÂ∂ï“Ê&ñ∆&V¬“fñwW&RÊ∆ñ˜WCÚÁFóF∆SÚÁFWáB«¬&fñwW&R"≤Üí≤ì∞¢&WGW&‚&VÊFW&W"Á&VÊFW$fñwW&RÜfñwW&W2Ê6Üñ∆G&VÂ∂ï“¬fñwW&R¬6frÁ&VÊFW&W%ˆ˜FñˆÁ2ì≤“íì∞¢ñbáGW&‚”“vVÊW&Fñˆ‚í&WGW&„∞¢BÇ'7FGW2"íÁFWáD6ˆÁFVÁB“bÁ7FGW3∞¢BÇ&FWFñ«2"íÁFWáD6ˆÁFVÁB“bÊFWFñ«2ÛÚ"#∞¢ñbáGóVˆbbÁFWáB””“'7G&ñÊr"íBÇ'FWáB"íÁf«VR“bÁFWáC∞¢6ˆÁ7BóFV◊2“•4Ù‚Á7G&ñÊvñgíábÊóFV◊2ì∞¢ñbÜóFV“ÊFF6WBÊ∂Wí”“óFV◊2í≤óFV“ÊFF6WBÊ∂Wí“óFV◊3≤óFV“Á&W∆6T6Üñ∆G&V‚Ç‚‚ÁbÊóFV◊2Ê÷ÇÖ∑f«VR¬∆&V≈“í”‚ÊWr˜Fñˆ‚Ü∆&V¬¬f«VRííì≤–¢6ˆÁ7BÜV∆B“bÊóFV◊2Êfñ«FW"á&˜r”‚&˜rÊ∆VÊwFÇ‚"í¬6Ü˜v‰∂Wí“•4Ù‚Á7G&ñÊvñgíÜÜV∆BÊ÷ÇÖ∑f«VR¬∆&V≈“í”‚∑f«VR¬∆&V≈“íì∞¢ñbÜvVvW2ÊFF6WBÊ∂Wí”“6Ü˜v‰∂Wíí≤ÚÚ	˘8¢ˆÊRFó7∆íW"óFV“FÜB6ó2vÜBóBÜˆ∆G0¢vVvW2ÊFF6WBÊ∂Wí“6Ü˜v‰∂Wì∞¢vVvW2Á&W∆6T6Üñ∆G&V‚Ç‚‚ÊÜV∆BÊ÷ÇÖ≤¬∆&V≈“í”‚≤6ˆÁ7B˜WB“Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇ&˜WGWB"ì≤˜WBÊVÊBÇ/	˘8¢"≤∆&V¬¬Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇ&""íì≤&WGW&‚˜WC≤“íì∞¢–¢ÜV∆BÊf˜$V6ÇÇÖ≤¬¬Ê˜u“¬íí”‚≤vVvW2Ê6Üñ∆G&VÂ∂ï“Ê∆7D6Üñ∆BÁFWáD6ˆÁFVÁB“7G&ñÊrÜÊ˜rì≤“ì∞¢óFV“Áf«VR“bÊfˆ7W2ÛÚ"#∞¢6ˆÁ7B∂Wí“•4Ù‚Á7G&ñÊvñgíábÊ∂Êˆ'2Ê÷Çá∂ñÊFWÇ¬∆&V¬¬÷ñ‚¬÷Ç¬6ˆÁG&ˆ¬¬7FW¬VÊóG“í”‡¢∂ñÊFWÇ¬∆&V¬¬÷ñ‚¬÷Ç¬6ˆÁG&ˆ¬ÛÚ&ÁV÷&W""¬7FW¬VÊóE“íì∞¢ñbÜ∂Êˆ'2ÊFF6WBÊ∂Wí”“∂Wíí≤ÚÚ	¯È≤ˆÊRñÁWBW"6ˆVffñ6ñVÁBFÜR÷ˆGV∆RˆffW'0¢∂Êˆ'2ÊFF6WBÊ∂Wí“∂Wì∞¢∂Êˆ'2Á&W∆6T6Üñ∆G&V‚Ç‚‚ÁbÊ∂Êˆ'2Ê÷Çá∂ñÊFWÇ¬∆&V¬¬÷ñ‚¬÷Ç¬7FW¬VÊóG“¬íí”‚∞¢6ˆÁ7BfñV∆B“Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇ&∆&V¬"í¬ñÁWB“ˆ&¶V7BÊ76ñv‚ÜFˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇ&ñÁWB"í¿¢∂6∆74Ê÷S¢'Ví÷ñÁWB"¬GóS¢&ÊvW5∂ï“Ú'&ÊvR"¢&ÁV÷&W""¬7FW¢&ÊvW5∂ï“Ú7G&ñÊrá7FWí¢&Áí'“ì∞¢ñbÑÁV÷&W"Êó4fñÊóFRÜ÷ñ‚ííñÁWBÊ÷ñ‚“÷ñ„∞¢ñbÑÁV÷&W"Êó4fñÊóFRÜ÷ÇííñÁWBÊ÷Ç“÷É∞¢ñbá&ÊvW5∂ï“í∞¢6ˆÁ7B˜WB“Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇ'7‚"ì∞¢˜WBÁ6WDGG&ñ'WFRÇ&FF◊ñ∆"◊&ÊvR◊f«VR"¬""ì∞¢ñÁWBÊFF6WBÁVÊóB“VÊóBÛÚ"#∞¢fñV∆BÊVÊBÇ/	¯È≤"≤∆&V¬¬˜WB¬ñÁWBì∞¢ñÁWBÊˆÊñÁWB“Çí”‚∞¢ñÁWBÊFF6WBÊVFóFñÊr“'G'VR#∞¢&ÊvU&VF˜WBÜfñV∆B¬ñÁWBÁf«VRì∞¢”∞¢ñÁWBÊˆÊ&«W"“Çí”‚∞¢ñbÜñÁWBÊFF6WBÊVFóFñÊrí&W7F˜&T∂Êˆ"ÜfñV∆B¬∂Êˆ%f«VW5∂ï“ì∞¢”∞¢“V«6RfñV∆BÊVÊBÇ/	¯È≤"≤∆&V¬¬ñÁWBì∞¢ñÁWBÊˆÊ6ÜÊvR“Çí”‚∞¢ñbá&ÊvW5∂ï“í∞¢FV∆WFRñÁWBÊFF6WBÊVFóFñÊs∞¢&ÊvU&VF˜WBÜfñV∆B¬ñÁWBÁf«VRì∞¢–¢ñbÜñÁWBÁ&W˜'Ef∆ñFóGíÇíbbÁV÷&W"Êó4fñÊóFRÜñÁWBÁf«VT4ÁV÷&W"íí7BÇ'&WGVÊR"¬ñÊFWÇ¬ñÁWBÁf«VT4ÁV÷&W"ì∞¢”∞¢&WGW&‚fñV∆C∞¢“íì∞¢–¢bÊ∂Êˆ'2Êf˜$V6ÇÇá∑f«VW“¬íí”‚≤ÚÚFÜR÷ˆGV∆Rw2f«VRó2FÜRG'WFÇÜ&VgW6VBˆÊRvˆW2&6≤ê¢6ˆÁ7BfñV∆B“∂Êˆ'2Ê6Üñ∆G&VÂ∂ï“¬ñÁWB“fñV∆BÊ∆7D6Üñ∆C∞¢ñbá&ÊvW5∂ï“í∞¢ñbÇñÁWBÊFF6WBÊVFóFñÊrí&W7F˜&T∂Êˆ"ÜfñV∆B¬f«VRì∞¢“V«6RñbÜñÁWB”“Fˆ7V÷VÁBÊ7FófTV∆V÷VÁB«¬ñÁWBÊ6ÜV6µf∆ñFóGíÇííñÁWBÁf«VR“f«VS∞¢“ì∞¢∂Êˆ%f«VW2“bÊ∂Êˆ'2Ê÷Çá∑f«VW“í”‚f«VRì∞¢–¢gVÊ7Fñˆ‚7BÜÊ÷R¬‚‚Ê&w2í≤ÚÚ	˙{RˆÊR6∆¬BFñ÷R¬ñ‚FÜR˜&FW"6∂V@¢ñbÇ6frÁ6˜W&6W2«¬ÜÊ÷R”“&∆ˆB"bb&VGííí&WGW&‚&ˆ÷ó6RÁ&W6ˆ«fRÇì∞¢6ˆÁ7BGW&‚“vVÊW&Fñˆ„∞¢vóFñÊr≤≥≤'W7íÇì∞¢VWVR“VWVRÁFÜV‚Ü7ñÊ2Çí”‚∞¢ñbáGW&‚”“vVÊW&Fñˆ‚í&WGW&„∞¢ñbÜÊ÷R”“&∆ˆB"bbÇ&VGí«¬&ˆˆ“Á&VGííí&WGW&‚&W7F'BÇì∞¢ñbÜÊ÷R””“&∆ˆB"í∞¢ñbÇ&VÊFW&W"í∞¢6ˆÁ7B6˜W&6R“ÊWrU$¬Ü6frÁ&VÊFW&W"¬v∆ˆ&≈FÜó2Ê∆ˆ6Fñˆ‚Êá&Vbì∞¢ñbá&VÊFW&W$GFV◊Bí6˜W&6RÁ6V&6Ö&◊2Á6WBÇ'ñ∆%ˆGFV◊B"¬&VÊFW&W$GFV◊Bì∞¢&VÊFW&W%F6≤“7F'EF6≤ÇÇí”‚∆ˆE&VÊFW&W"á6˜W&6RÊá&Vbíì∞¢6ˆÁ7B∆ˆFVB“vóB&VÊFW&W%F6≤Á&ˆ÷ó6S∞¢ñbáGW&‚”“vVÊW&Fñˆ‚í&WGW&„∞¢ñbáGóVˆb∆ˆFVBÁ&VÊFW$fñwW&R”“&gVÊ7Fñˆ‚"íFá&˜rÊWrGóTW'&˜"Ç'&VÊFW&W"◊W7BWá˜'B&VÊFW$fñwW&R"ì∞¢&VÊFW&W"“∆ˆFVC∞¢&VÊFW&W%F6≤“ÁV∆√∞¢–¢ñbáGW&‚”“vVÊW&Fñˆ‚í&WGW&„∞¢vóB&ˆˆ“Ê&ˆ˜BÇì∞¢–¢ñbáGW&‚”“vVÊW&Fñˆ‚í&WGW&„∞¢6ˆÁ7B&W7V«B“vóB&ˆˆ“Ê6∆¬ÜÊ÷R¬&w2ì∞¢ñbáGW&‚”“vVÊW&Fñˆ‚í&WGW&„∞¢&VÊFW&W%F6≤“7F'EF6≤ÇÇí”‚6Ü˜rá&W7V«B¬GW&‚íì∞¢vóB&VÊFW&W%F6≤Á&ˆ÷ó6S∞¢&VÊFW&W%F6≤“ÁV∆√∞¢ñbáGW&‚”“vVÊW&Fñˆ‚í&WGW&„∞¢ñbÜÊ÷R””“&∆ˆB"í6WE&VGíáG'VRì∞¢“íÊ6F6ÇÇÜW'&˜"í”‚∞¢ñbáGW&‚”“vVÊW&Fñˆ‚í&WGW&„∞¢7F˜Çì∞¢ñbá&VÊFW&W%F6≤«¬&ˆˆ“Á&VGí«¬&VGí«¬Ê÷R””“&∆ˆB"í&W7F'Báñ∆$W'&˜"ÜW'&˜"íì∞¢V«6R≤ÚÚ	¯È≤&VgW6VBf«VS¢FÜR∂Êˆ'26Ü˜rvÜBFÜR÷ˆGV∆R7Fñ∆¬Üˆ∆G0¢BÇ'7FGW2"íÁFWáD6ˆÁFVÁB“ñ∆$W'&˜"ÜW'&˜"ì∞¢∂Êˆ%f«VW2Êf˜$V6ÇÇáf«VR¬íí”‚≤6ˆÁ7BfñV∆B“BÇ&∂Êˆ'2"íÊ6Üñ∆G&VÂ∂ï”≤ñbÜfñV∆CÚÊ∆7D6Üñ∆Bí&W7F˜&T∂Êˆ"ÜfñV∆B¬f«VRì≤“ì∞¢–¢“ê¢ÊfñÊ∆«íÇÇí”‚≤vóFñÊr“”≤'W7íÇì≤“ì∞¢&WGW&‚VWVS∞¢–¢gVÊ7Fñˆ‚7F˜Çí∞¢ñbáFñ÷W"”“ÁV∆¬í6∆V$ñÁFW'f¬áFñ÷W"ì∞¢Fñ÷W"“ÁV∆√∞¢ñbÇBÇ''V‚"ííBÇ''V‚"íÁFWáD6ˆÁFVÁB“.)kn˚àÚôhæZx≤#∞¢ñbÇBÇ'7FW"ííBÇ'7FW"íÊFó6&∆VB“&VGì∞¢–¢gVÊ7Fñˆ‚6WE&VGíáf«VRí∞¢&VGí“f«VS∞¢f˜"Ü6ˆÁ7BÊ÷Rˆb≤''V‚"¬'7FW"¬'&W6WB"¬'ñ6≤"¬'6VVB"¬'7Fñ◊V∆FR"¬&Fñ◊2"¬&óFV“%“íñbÇBÜÊ÷RííBÜÊ÷RíÊFó6&∆VB“&VGì∞¢f˜"Ü6ˆÁ7BñÁWBˆbBÇ&∂Êˆ'2"íÁVW'ï6V∆V7F˜$∆¬Ç&ñÁWB"ííñÁWBÊFó6&∆VB“&VGì∞¢ñbá&VGíí&ˆ˜BÊFF6WBÁñ∆%&VGí“'G'VR#∞¢V«6RFV∆WFR&ˆ˜BÊFF6WBÁñ∆%&VGì∞¢–¢gVÊ7Fñˆ‚&W7F'BÜ÷W76vR“.)™˚àÚZÈ˛öâ>8ŒXŒj⁄.8~8Ó8~8Ú"í∞¢vVÊW&Fñˆ‚≤≥≤ÚÚˆ∆BVWVVB7FñˆÁ2ÊWfW"&V6ÇÊWrWáW&ñ÷VÁ@¢ñbá&VÊFW&W%F6≤í∞¢&VÊFW&W%F6≤Ê6Ê6V¬Çì∞¢ñbÇ&VÊFW&W"í&VÊFW&W$GFV◊B≤≥≤ÚÚñÁFW''WFVBˆfñ∆VBñ◊˜'G2&V÷ñ‚ñ‚FÜR'&˜w6W"w2÷ˆGV∆R66ÜP¢&VÊFW&W%F6≤“ÁV∆√∞¢BÇ&fñwW&W2"íÁ&W∆6T6Üñ∆G&V‚Çì≤ÚÚ∆FR&VÊFW&ñÊr6‚ˆÊ«íF˜V6ÇFWF6ÜVBÊˆFW0¢–¢&ˆˆ“Ê6∆˜6RÇì∞¢6WE&VGíÜf«6Rì∞¢7F˜Çì∞¢ñbÇBÇ&Fñ◊2"íí≤BÇ&Fñ◊2"íÁ6WDGG&ñ'WFRÇ&&ñ◊&W76VB"¬&f«6R"ì≤BÇ&Fñ◊2"íÁFWáD6ˆÁFVÁB“/	˙x¢4B#≤–¢'W7íÇì∞¢BÇ'7FGW2"íÁFWáD6ˆÁFVÁB“÷W76vR≤.8.8ŒòûyJé8ﬁ8~8x˚ÓY é8ÓZÈÆ{Íû8æ8(ûZÈ˛öâ>8).i»Xâﬁ8æ8(û8(N8(ÆyªN8æ8Ó8û8"#∞¢–¢6ˆÁ7B6Ü˜v‚“Çí”‚Fˆ7V÷VÁBÊÜñFFV‚bbá&ˆ˜BÊ6ÜV6µfó6ñ&ñ∆óGìÚ‚ÇíÛÚG'VRì≤ÚÚ	˘ÊÚFñ6∑2vÜñ∆RÊˆ&ˆGí∆ˆˆ∑0¢6ˆÁ7Bˆ‚“ÜÊ÷R¬ÜÊF∆W"¬GóR“&6∆ñ6≤"í”‚BÜÊ÷RìÚÊFDWfVÁD∆ó7FVÊW"áGóR¬ÜÊF∆W"ì∞¢6ˆÁ7B&W6WG2“6frÁ&W6WG2ÛÚµ”∞¢ñbÇBÇ'&W6WB"ííBÇ'&W6WB"íÁ&W∆6T6Üñ∆G&V‚Ç‚‚Á&W6WG2Ê÷Çá∂∆&V«“í”‚ÊWr˜Fñˆ‚Ü∆&V¬ííì∞¢ñbá&W6WG2Ê∆VÊwFÇíBÇ'FWáB"íÁf«VR“&W6WG5≥“ÁFWáC∞¢ˆ‚Ç''V‚"¬Çí”‚∞¢ñbáFñ÷W"”“ÁV∆¬í&WGW&‚7F˜Çì∞¢Fñ÷W"“6WDñÁFW'f¬ÇÇí”‚≤ñbÇvóFñÊrbb6Ü˜v‚Çíí7BÇ'Fñ6≤"¬ì≤“¬6frÊñÁFW'f¬ÛÚì∞¢BÇ''V‚"íÁFWáD6ˆÁFVÁB“.(˙ÚKàiò.XŒj⁄"#∞¢ñbÇBÇ'7FW"ííBÇ'7FW"íÊFó6&∆VB“G'VS∞¢“ì∞¢ˆ‚Ç'7FW"¬Çí”‚7BÇ'Fñ6≤"¬íì∞¢ˆ‚Ç'&W6WB"¬Çí”‚≤7F˜Çì≤7BÇ'&W6WB"ì≤“ì∞¢ˆ‚Ç'ñ6≤"¬Çí”‚≤ñbÇBÇ'6VVB"íÁ&W˜'Ef∆ñFóGíÇíí7BÇ'ñ6≤"¬BÇ'6VVB"íÁf«VT4ÁV÷&W"ì≤“ì∞¢ˆ‚Ç'7Fñ◊V∆FR"¬Çí”‚7BÇ'7Fñ◊V∆FR"¬BÇ&óFV“"íÁf«VR¬íì∞¢ˆ‚Ç&óFV“"¬Çí”‚7BÇ'fñWr"¬ÁV∆¬¬BÇ&óFV“"íÁf«VRí¬&6ÜÊvR"ì∞¢ˆ‚Ç&Fñ◊2"¬Çí”‚∞¢6ˆÁ7BFVW“BÇ&Fñ◊2"íÊvWDGG&ñ'WFRÇ&&ñ◊&W76VB"í”“'G'VR#∞¢BÇ&Fñ◊2"íÁ6WDGG&ñ'WFRÇ&&ñ◊&W76VB"¬7G&ñÊrÜFVWíì∞¢BÇ&Fñ◊2"íÁFWáD6ˆÁFVÁB“FVWÚ/	˘{¢$B"¢/	˙x¢4B#∞¢7BÇ'fñWr"¬FVWÚ2¢"ì∞¢“ì∞¢ˆ‚Ç&∆ˆB"¬Çí”‚≤7F˜Çì≤7BÇ&∆ˆB"¬BÇ'FWáB"íÁf«VRì≤“ì∞¢ˆ‚Ç'&W6WB"¬Çí”‚≤BÇ'FWáB"íÁf«VR“&W6WG5≤BÇ'&W6WB"íÁ6V∆V7FVDñÊFWÖ“ÁFWáC≤ñbá&VGííBÇ&∆ˆB"íÊ6∆ñ6≤Çì≤“¬&6ÜÊvR"ì∞¢ˆ‚Ç&fñ∆R"¬7ñÊ2Çí”‚∞¢6ˆÁ7Bfñ∆R“BÇ&fñ∆R"íÊfñ∆W5≥”∞¢ñbÇfñ∆Rí&WGW&„∞¢ñbÜfñ∆RÁ6ó¶R‚í≤BÇ'7FGW2"íÁFWáD6ˆÁFVÁB“.)™˚àÚ¥"8Ó8r#≤&WGW&„≤–¢6ˆÁ7BGW&‚“vVÊW&Fñˆ„∞¢G'í∞¢6ˆÁ7BFWáB“vóBfñ∆RÁFWáBÇì∞¢ñbáGW&‚”“vVÊW&Fñˆ‚í&WGW&„∞¢BÇ'FWáB"íÁf«VR“FWáC∞¢ñbá&VGííBÇ&∆ˆB"íÊ6∆ñ6≤Çì∞¢“6F6ÇÜW'&˜"í∞¢ñbáGW&‚””“vVÊW&Fñˆ‚íBÇ'7FGW2"íÁFWáD6ˆÁFVÁB“ñ∆$W'&˜"ÜW'&˜"ì∞¢–¢“¬&6ÜÊvR"ì∞¢6WE&VGíÜf«6Rì∞¢FDWfVÁD∆ó7FVÊW"Ç'vVÜñFR"¬Çí”‚&W7F'BÇ.ZÈ˛öâ>8).{X.K®n8~8Ó8~8Ú"íì∞¢BÇ&∆ˆB"íÊFó6&∆VB“6frÁ6˜W&6W3∞¢ñbÜ6frÁ6˜W&6W2í7BÇ&∆ˆB"¬BÇ'FWáB"íÁf«VRì∞¢&WGW&‚∂7B¬7F˜¬&ˆˆ◊”∞ß–¢"" ††•Ù555≤&¶˜W&Ê¬Ê772%““Ç$∆ñW"6ˆ◊ˆÊVÁG7≤ÁVí÷¶˜W&Ê¬÷f˜&◊∂Fó7∆ì¶w&ñC∂w&ñB◊FV◊∆FR÷6ˆ«V÷Á3ß&WVBÜWFÚ÷fóB∆÷ñÊ÷ÇÜ÷ñ‚ÉR√##GÇí√g"íì∂v£áÇgÉ∂÷&vñ„£áÇ“ ¢"ÁVí÷¶˜W&Ê¬÷f˜&“∆&V«∂Fó7∆ì¶w&ñC∂v£áÉ∂6ˆ∆˜#ßf"Ç“◊Ví÷◊WFVBó“ÁVí÷¶˜W&Ê¬÷f˜&“ÁVí÷ñÁWG∑vñGFÉ£S∂&˜Ç◊6ó¶ñÊs¶&˜&FW"÷&˜á“ ¢"ÁVí÷¶˜W&Ê¬◊vñFW∂w&ñB÷6ˆ«V÷„£Ú”“ÁVí÷¶˜W&Ê¬÷f˜&“FWáF&V∂÷ñ‚÷ÜVñváC£ìgá“ÁVí÷¶˜W&Ê¬÷∆ó7G∂∆ó7B◊7Gñ∆S¶ÊˆÊS∂÷&vñ„£áÇ∑FFñÊs£∂Fó7∆ì¶w&ñC∂v£áá“ ¢"ÁVí÷¶˜W&Ê¬÷VÁG'íÉ7∂÷&vñ„£áÇ“ÁVí÷¶˜W&Ê¬÷VÁG'ï∂FF◊6VVE◊∂&˜&FW"◊7Gñ∆S¶F6ÜVG“ÁVí÷¶˜W&Ê¬÷Ê˜FW∑vÜóFR◊76Sß&R◊w&“ ¢"ÁVí÷¶˜W&Ê¬∆&V¬ÁVí÷'WGFˆÁ∂7W'6˜#ßˆñÁFW'◊“"ê•Ù•5≤&¶˜W&Ê¬Êß2%““Ç"Ú¢5t"¶˜W&Ê√¢VÁG&ñW2&V6˜&FVBñ‚FÜRvRÊB∂WBñ‚FÜó2'&˜w6W"Ü∂VWW#¢Ví÷¶˜W&Ê√§îBí&W6ñFRFÜRvRw2˜v‚è	˘8¬í¬vóFÇf6WB¬ ¢"6V&6ÇÊB˜&FW"¬&Fñ˜2¬ó"F&∆R¬)»˛˚àÚ	˘y˚àÚÊB(i>(i•4Ù‚‚6ÜV6¥VÁG'íw&VW2vóFÇóFÜˆ‚w2¶˜W&Ê≈ˆVÁG'í‚¢ı∆‚ ¢b&Wá˜'B6ˆÁ7B§ıU$‰≈ı5DDU3◊∂ß6ˆ‚ÊGV◊2Ö∂∆ó7Bá2íf˜"2ñ‚5DUı5DEU4U5“¬VÁ7W&Uˆ66ñì‘f«6Ró”µ∆‚"≤""" ¶6ˆÁ7BVÊóG3◊3”Á2Ê∆VÊwFÉ∞¶gVÊ7Fñˆ‚f∆ñDFFRábó∂6ˆÁ7B”“ı‚Ö∆G≥G“í“Ö∆G≥'“í“Ö∆G≥'“ïBÖ∆G≥'“ì¢Ö∆G≥'“íBÚÊWÜV2ábì∂ñbÇ“ó&WGW&‚f«6S∂6ˆÁ7B∑í∆÷Ú∆B∆Ç∆÷ï”÷“Á6∆ñ6RÉíÊ÷ÑÁV÷&W"ì∂6ˆÁ7BC÷ÊWrFFRÑFFRÂUD2áí∆÷Ú”∆B∆Ç∆÷ííì∞¢&WGW&‚ì„”ìbgBÊvWEUD4gV∆≈ñV"Çì””◊íbgBÊvWEUD4÷ˆÁFÇÇì””÷÷Ú”bgBÊvWEUD4FFRÇì””÷BbfÉ√#Bbf÷ì√c–¶gVÊ7Fñˆ‚f∆ñD∆ñÊ≤ábó∂ñbÇıÊáGG3Û•¬ı¬ÚˆíÁFW7Bábó«¬ı«2ÚÁFW7Bábó««VÊóG2ábì„#ó&WGW&‚f«6S∑G'ó∑&WGW&‚ÊWrU$¬ábíÊÜ˜7FÊ÷W÷6F6á∑&WGW&‚f«6W◊–¢Ú¢¢	˙{‚ˆÊRVÁG'í2FÜR¶˜W&Ê¬∂VW2óBÜñBfó'7B¬WfW'ífñV∆B7G&ñÊs≤‚V◊Gí7FFRó2FˆFÚí¬˜"‚W'&˜"vóFÇFÜR÷W76vRFÜRvR6Ü˜w2‚¢¶Wá˜'BgVÊ7Fñˆ‚6ÜV6¥VÁG'íá7V2«&ró∞¢ñbÇ&w««GóVˆb&r”“&ˆ&¶V7B'«ƒ'&íÊó4'&íá&ríóFá&˜rÊWrW'&˜"Ç/	˙{‚äâéòÀ.8˛8*Æ89n8+é8*~8*˛88Ç"ì∞¢6ˆÁ7BñC◊&rÊñC∂ñbáGóVˆbñB”“'7G&ñÊr'«¬ıÂ¥’¶◊£”ïÚ„¢’◊≥√#“BÚÁFW7BÜñBíóFá&˜rÊWrW'&˜"Ç/	¯iBäâéòÀ$îN8ŒKàﬁj⁄2"ì∞¢6ˆÁ7B˜WC◊∂ñG“«7FFW3‘§ıU$‰≈ı5DDU2Ê÷á3”Á5≥“ì∞¢f˜"Ü6ˆÁ7Bbˆb7V2ÊfñV∆G2ó∂∆WBc◊&u∂bÊÊ÷U”∂ñbác””◊VÊFVfñÊVG««c””÷ÁV∆¬óc“"#∂V«6RñbáGóVˆbc””“&ÁV÷&W""bdÁV÷&W"Êó4ñÁFVvW"ábíóc’7G&ñÊrábì∞¢ñbáGóVˆbb”“'7G&ñÊr"óFá&˜rÊWrW'&˜"ÜbÊ∆&V¬≤.˚…Æih~ZŸ~8~h»~ZÈ¢"ì∞¢ñbÜbÊ∂ñÊC””“'7FFR"bgc””“""óc“'FˆFÚ#∞¢ñbÜbÁ&WVó&VBbbbÁG&ñ“ÇíóFá&˜rÊWrW'&˜"ÜbÊ∆&V¬≤.˚…Æ[¯^öÇ"ì∞¢ñbábó∂∆WB&C“"#∞¢ñbÇÜbÊ∂ñÊC””“'FWáB'«∆bÊ∂ñÊC””“&Ê˜FR"íbgVÊóG2ábì‚ÜbÊ∂ñÊC””“'FWáB#Û£Éíñ&C“.ô[~8û8Ó8(≤#∞¢V«6RñbÜbÊ∂ñÊC””“&6Üˆñ6R"bbbÊ˜FñˆÁ2ÊñÊ6«VFW2ábíñ&C“.òéh©Óà*.8æ8Æ8B#∞¢V«6RñbÜbÊ∂ñÊC””“'7FFR"bb7FFW2ÊñÊ6«VFW2ábíñ&C“.x´nhXæ8ŒKàﬁj⁄2#∞¢V«6RñbÜbÊ∂ñÊC””“&FFWFñ÷R"bbf∆ñDFFRábíñ&C“.iz^iò.8Úïïïí‘‘“‘DEDÑÉ§‘“#∞¢V«6RñbÜbÊ∂ñÊC””“&6˜VÁB"bbÇıÂ≥”ï“≤BÚÁFW7BábíbdÁV÷&W"ábì√‘ÁV÷&W"‰‘Öı4dUÙîÂDTtU"íñ&C“#K∫^KàÆ8Ói[Ni[#∞¢V«6RñbÜbÊ∂ñÊC””“&∆ñÊ≤"bbf∆ñD∆ñÊ≤ábíñ&C“&áGGá2í8‚U$¬#∞¢ñbÜ&BóFá&˜rÊWrW'&˜"ÜbÊ∆&V¬≤.˚…¢"∂&Bó–¢˜WE∂bÊÊ÷U”◊g–¢6ˆÁ7B∆&V√÷„”Á7V2ÊfñV∆G2ÊfñÊBÜc”ÊbÊÊ÷S””÷‚íÊ∆&V√∞¢f˜"Ü6ˆÁ7Bbˆb7V2ÊfñV∆G2ññbÜbÁvÜV‚bf˜WE∂bÊÊ÷U“bf˜WE∂bÁvÜV‚ÊfñV∆E“”÷bÁvÜV‚Áf«VRóFá&˜rÊWrW'&˜"ÜbÊ∆&V¬≤.˚…¢"∂∆&V¬ÜbÁvÜV‚ÊfñV∆Bí≤.8Œ8¬"∂bÁvÜV‚Áf«VR≤.8ﬁ8Ó8é8ﬁ88"ì∞¢f˜"Ü6ˆÁ7B"ˆb7V2Á&Fñ˜2ó∂6ˆÁ7B÷˜WE∑"Êˆe“∆#÷˜WE∑"ÁW%”∂ñbÜbbÇ'«ƒÁV÷&W"Üì‰ÁV÷&W"Ü"ííóFá&˜rÊWrW'&˜"á"Ê∆&V¬≤.˚…¢"∂∆&V¬á"Êˆbí≤"(öB"∂∆&V¬á"ÁW"íó–¢&WGW&‚˜WG–¢Ú¢¢ˆb˜W"ááÇÁáÇRì≤(	BvÜV‚VóFÜW"ó2V◊Gí¬Xànj¯ﬁ8+Œ8:“f˜"¶W&ÚW"‚¢¶Wá˜'BgVÊ7Fñˆ‚&FñıFWáBÜ∆"ó∂ñbÜ””“"'«∆#””“"'«∆”÷ÁV∆««∆#”÷ÁV∆¬ó&WGW&‚.(	B#∑&WGW&‚ÁV÷&W"Ü"ì”””ˆG∂“ÚG∂'“éXànj¯ﬁ8+Œ8:“ñ¶G∂“ÚG∂'“ÇG≤É§ÁV÷&W"ÜíÙÁV÷&W"Ü"ííÁFÙfóÜVBÉ"ó“Rñ–¢Ú¢¢FÜRó"F&∆Rw2&˜w3¢∂∂Wíf«VW2¬∂6ˆ«V÷„¢∆FW7BVÁG'ó’“f˜"FÜRVÁG&ñW2FÜB6Ü&RWfW'í'ñf«VRÊBÜfR6ˆ«V÷‚w27∆óBf«VR‚¢¶Wá˜'BgVÊ7Fñˆ‚¶˜W&Ê≈ó'2á7V2∆VÁG&ñW2ó∂6ˆÁ7B◊7V2Áó'3∂ñbÇó&WGW&Âµ”∂6ˆÁ7Bw&˜W3÷ÊWr÷∞¢f˜"Ü6ˆÁ7BRˆb≤‚‚ÊVÁG&ñW5“Á6˜'BÇáÇ«íì”ÁÖ∑7V2ÊFFU”«ï∑7V2ÊFFU”Ú”ßÖ∑7V2ÊFFU”Áï∑7V2ÊFFU”Û£íññbáÊ'íÊWfW'íÜc”ÊU∂e“íbgÊ6ˆ«V÷Á2ÊñÊ6«VFW2ÜU∑Á7∆óE“íó∞¢6ˆÁ7B≥‘•4Ù‚Á7G&ñÊvñgíáÊ'íÊ÷Üc”ÊU∂e“íì∂ñbÇw&˜W2ÊÜ2Ü≤íñw&˜W2Á6WBÜ≤≈∑Ê'íÊ÷Üc”ÊU∂e“í«∑’“ì∂w&˜W2ÊvWBÜ≤ï≥’∂U∑Á7∆óE’”÷W–¢&WGW&Â≤‚‚Êw&˜W2Áf«VW2Çï◊–¶6ˆÁ7BV√“áFr«&˜3◊∑“¬‚‚Ê∂ñG2ì”Á∂6ˆÁ7B„÷Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBáFrì∂f˜"Ü6ˆÁ7E∂≤«e÷ˆbˆ&¶V7BÊVÁG&ñW2á&˜2íññbÜ≤Á7F'G5vóFÇÇ&FF“"ó«∆≥””“'&ˆ∆R"ñ‚Á6WDGG&ñ'WFRÜ≤«bì∂V«6RÂ∂µ”◊c∂‚ÊVÊBÇ‚‚Ê∂ñG2Êfñ«FW"Ü≥”Ê≤”÷ÁV∆¬bf≤”“""íì∑&WGW&‚Á”∞¢Ú¢¢	˙{‚&ñÊG2WfW'í∂FF◊Ví÷¶˜W&Ê≈“VÊFW"&ˆ˜BˆÊ6S¢∆ˆG2FÜR∂WBVÁG&ñW2¬&VÊFW'2FÜR∆ó7BÊBvó&W2FÜRf˜&“¬FÜR&"¬)»˛˚àÚ	˘y˚àÚÊB(i>(i•4Ù‚‚¢¶Wá˜'BgVÊ7Fñˆ‚&ñÊD¶˜W&Ê¬á&ˆ˜C÷Fˆ7V÷VÁBó∞¢6ˆÁ7B&ˆ&G3’≤‚‚‚á&ˆ˜BÊ÷F6ÜW2bg&ˆ˜BÊ÷F6ÜW2Ç%∂FF◊Ví÷¶˜W&Ê≈“"ìı∑&ˆ˜E”•µ“í¬‚‚Á&ˆ˜BÁVW'ï6V∆V7F˜$∆¬Ç%∂FF◊Ví÷¶˜W&Ê≈“"ï“Êfñ«FW"Ü#”ÊˆÊ6RÇ&¶˜W&Ê¬"∆"íì∞¢&WGW&‚&ˆ&G2Ê÷Ü&ˆ&C”Á∞¢6ˆÁ7B◊3”Ê&ˆ&BÁVW'ï6V∆V7F˜"á2í«7V3‘•4Ù‚Á'6RáÇ%∂FF◊Ví÷¶˜W&Ê¬÷FF“"íÁFWáD6ˆÁFVÁBí∆∂Wì“'Ví÷¶˜W&Ê√¢"∑7V2ÊñC∞¢6ˆÁ7Bf˜&”◊Ç%∂FF◊Ví÷¶˜W&Ê¬÷f˜&’“"í∆∆ó7C◊Ç%∂FF◊Ví÷¶˜W&Ê¬÷∆ó7E“"í«7FGW3◊Ç%∂FF◊Ví÷¶˜W&Ê¬◊7FGW5“"í∆6˜VÁC◊Ç%∂FF◊Ví÷¶˜W&Ê¬÷6˜VÁE“"ì∞¢6ˆÁ7Bf6WD&˜É◊Ç%∂FF◊Ví÷¶˜W&Ê¬÷f6WE“"í«6V&6É◊Ç%∂FF◊Ví÷¶˜W&Ê¬◊6V&6Ö“"í∆˜&FW#◊Ç%∂FF◊Ví÷¶˜W&Ê¬÷˜&FW%“"í«ó'4&˜É◊Ç%∂FF◊Ví÷¶˜W&Ê¬◊ó'5“"ì∞¢6ˆÁ7Bf6WC◊7V2ÊfñV∆G2ÊfñÊBÜc”ÊbÊf6WBí«7FFTfñV∆C◊7V2ÊfñV∆G2ÊfñÊBÜc”ÊbÊ∂ñÊC””“'7FFR"í«v˜&G3‘ˆ&¶V7BÊg&ˆ‘VÁG&ñW2Ñ§ıU$‰≈ı5DDU2í∆∆&V√÷„”Á7V2ÊfñV∆G2ÊfñÊBÜc”ÊbÊÊ÷S””÷‚íÊ∆&V√∞¢6ˆÁ7B6ì◊C”Á∑7FGW2ÁFWáD6ˆÁFVÁC◊G”∂∆WB6fVC’µ“∆VFóFñÊs÷ÁV∆√∞¢6ˆÁ7E∑&VB«w&óFU”÷∂VWW"Ü∂Wíì∞¢G'ó∂6ˆÁ7B&s◊&VBÇì∂ñbá&r”÷ÁV∆¬ó∂6ˆÁ7BC‘•4Ù‚Á'6Rá&rì∂ñbÜBÁfW'6ñˆ‚””«¬'&íÊó4'&íÜBÊVÁG&ñW2íóFá&˜rÊWrW'&˜"Çì∑6fVC÷BÊVÁG&ñW2Ê÷ÜS”Ê6ÜV6¥VÁG'íá7V2∆Ríó◊–¢6F6á∑6íÇ.)™˚àÚK˘ﬁZŸéäâéòÀ.8).ä™ﬁ8(8Æ8N˚»é(i•4Ù‚8~hãæ8æ8(æ˚»í"ó–¢6ˆÁ7BW'6ó7C“Çì”Áw&óFRÑ•4Ù‚Á7G&ñÊvñgíá∑fW'6ñˆ„£∆VÁG&ñW3ß6fVG“íó«¬á6íÇ.)™˚àÚ89n8:û8*n8+n8æK˘ﬁZŸé8~8ﬁ8Æ8N˚»é(i2•4Ù‚8~jËæ8û˚»í"í∆f«6Rì∞¢6ˆÁ7BÊ˜s“Çì”Á∂6ˆÁ7BC÷ÊWrFFRÇí«÷„”Â7G&ñÊrÜ‚íÁE7F'BÉ"¬#"ì∑&WGW&ÊG∂BÊvWDgV∆≈ñV"Çó““G∑ÜBÊvWD÷ˆÁFÇÇí≥ó““G∑ÜBÊvWDFFRÇíó’BG∑ÜBÊvWDÜ˜W'2Çíó”¢G∑ÜBÊvWD÷ñÁWFW2Çíó÷”∞¢6ˆÁ7B&W6WC“Çì”Á∂f˜&“Á&W6WBÇì∂f˜&“ÊV∆V÷VÁG5∑7V2ÊFFU“Áf«VS÷Ê˜rÇì∂VFóFñÊs÷ÁV∆√∑Ç%∂FF◊Ví÷¶˜W&Ê¬◊6fU“"íÁFWáD6ˆÁFVÁC“.)ÈRäâéòÀ"#∑Ç%∂FF◊Ví÷¶˜W&Ê¬÷6Ê6V≈“"íÊÜñFFV„◊G'VW”∞¢6ˆÁ7BóFV”÷S”Á∞¢6ˆÁ7BFw3◊7V2ÊfñV∆G2Êfñ«FW"Üc”‚ÜbÊ∂ñÊC””“&6Üˆñ6R'«∆bÊ∂ñÊC””“'7FFR"íbfU∂bÊÊ÷U“íÊ÷Üc”ÊV¬Ç'7‚"«∂6∆74Ê÷S¢'Ví◊Fr"«FWáD6ˆÁFVÁC¶bÊ∂ñÊC””“'7FFR#˜v˜&G5∂U∂bÊÊ÷U’”¶U∂bÊÊ÷U◊“íì∞¢6ˆÁ7Bf7G3÷V¬Ç&F¬"«∂6∆74Ê÷S¢'Ví÷f7G2'“ì∂f˜"Ü6ˆÁ7Bbˆb7V2ÊfñV∆G2ññbÇÜbÊ∂ñÊC””“'FWáB'«∆bÊ∂ñÊC””“&6˜VÁB"íbfbÊÊ÷R”◊7V2ÁFóF∆TfñV∆BbfU∂bÊÊ÷U“ñf7G2ÊVÊBÜV¬Ç&GB"«∑FWáD6ˆÁFVÁC¶bÊ∆&V«“í∆V¬Ç&FB"«∑FWáD6ˆÁFVÁC¶U∂bÊÊ÷U◊“íì∞¢6ˆÁ7B&Fñ˜3◊7V2Á&Fñ˜2Êfñ«FW"á#”ÊU∑"Êˆe◊«∆U∑"ÁW%“íÊ÷á#”ÊV¬Ç'"«∑FWáD6ˆÁFVÁCß"Ê∆&V¬≤""∑&FñıFWáBÜU∑"Êˆe“∆U∑"ÁW%“ó“íì∞¢6ˆÁ7BÊ˜FW3◊7V2ÊfñV∆G2Êfñ«FW"Üc”ÊbÊ∂ñÊC””“&Ê˜FR"bfU∂bÊÊ÷U“íÊ÷Üc”ÊV¬Ç'"«∂6∆74Ê÷S¢'Ví÷¶˜W&Ê¬÷Ê˜FR"«FWáD6ˆÁFVÁC¶U∂bÊÊ÷U◊“íì∞¢6ˆÁ7B∆ñÊ∑3◊7V2ÊfñV∆G2Êfñ«FW"Üc”ÊbÊ∂ñÊC””“&∆ñÊ≤"bfU∂bÊÊ÷U“bgf∆ñD∆ñÊ≤ÜU∂bÊÊ÷U“ííÊ÷Üc”ÊV¬Ç&"«∂á&Vc¶U∂bÊÊ÷U“«F&vWC¢%ˆ&∆Ê≤"«&V√¢&Êˆ˜VÊW""«FWáD6ˆÁFVÁC¢/	˘Ir"∂bÊ∆&V«“íì∞¢6ˆÁ7BFˆˆ«3÷RÁ6VVCˆV¬Ç'6÷∆¬"«∑FWáD6ˆÁFVÁC¢/	˘8¬'“ì¶V¬Ç'7‚"«∑“∆V¬Ç&'WGFˆ‚"«∂6∆74Ê÷S¢'Ví÷'WGFˆ‚"«GóS¢&'WGFˆ‚"¬&FF◊Ví÷¶˜W&Ê¬÷VFóB#¶RÊñB«FWáD6ˆÁFVÁC¢.)»˛˚àÚ'“í¬""∆V¬Ç&'WGFˆ‚"«∂6∆74Ê÷S¢'Ví÷'WGFˆ‚"«GóS¢&'WGFˆ‚"¬&FF◊Ví÷¶˜W&Ê¬÷FV∆WFR#¶RÊñB«FWáD6ˆÁFVÁC¢/	˘y˚àÚ'“íì∞¢6ˆÁ7B∆ì÷V¬Ç&∆í"«∂6∆74Ê÷S¢'Ví÷6&BVí÷¶˜W&Ê¬÷VÁG'í"¬&FF◊Ví÷óFV“#¢""¬&FF◊7FGW2#ß7FFTfñV∆CˆU∑7FFTfñV∆BÊÊ÷U”¢"'“¿¢V¬Ç'"«∑“∆V¬Ç'6÷∆¬"«∑FWáD6ˆÁFVÁC¢/	˘8R"∂U∑7V2ÊFFU“Á&W∆6RÇ%B"¬""í≤"'“í¬‚‚ÁFw2í∆V¬Ç&É2"«∑FWáD6ˆÁFVÁC¶U∑7V2ÁFóF∆TfñV∆E◊“í∆f7G2Ê6Üñ∆DV∆V÷VÁD6˜VÁCˆf7G3¢""¬‚‚Á&Fñ˜2¬‚‚ÊÊ˜FW2¬‚‚Ê∆ñÊ∑2Ê∆VÊwFÉı∂V¬Ç'"«∑“¬‚‚Ê∆ñÊ∑2ï”•µ“«Fˆˆ«2ì∞¢ñbÜRÁ6VVBñ∆íÁ6WDGG&ñ'WFRÇ&FF◊6VVB"¬""ì∑&WGW&‚∆ó”∞¢6ˆÁ7Bó'5F&∆S“Çì”Á∂6ˆÁ7B&˜w3÷¶˜W&Ê≈ó'2á7V2≈≤‚‚Á7V2ÊVÁG&ñW2¬‚‚Á6fVE“í«◊7V2Áó'2«#◊7V2Á&Fñ˜2ÊfñÊBáÉ”ÁÇÊ∆&V√””◊Á&FñÚì∞¢ñbÇ&˜w2Ê∆VÊwFÇó&WGW&‚V¬Ç'"«∂6∆74Ê÷S¢'Ví÷◊WFVB"«FWáD6ˆÁFVÁC¢/	¯i¢(àR'“ì∞¢6ˆÁ7BÜVC÷V¬Ç'G""«∑“∆V¬Ç'FÇ"«∑FWáD6ˆÁFVÁCßÊ'íÊ÷Ü∆&V¬íÊ¶ˆñ‚Ç"+r"ó“í¬‚‚ÁÊ6ˆ«V÷Á2Ê÷Ü3”ÊV¬Ç'FÇ"«∑FWáD6ˆÁFVÁC¶2≤""∑"Ê∆&V«“ííì∞¢6ˆÁ7B&ˆGì◊&˜w2Ê÷ÇÖ∂≤∆6V∆«5“ì”ÊV¬Ç'G""«∑“∆V¬Ç'FB"«∑FWáD6ˆÁFVÁC¶≤Ê¶ˆñ‚Ç"+r"ó“í¬‚‚ÁÊ6ˆ«V÷Á2Ê÷Ü3”ÊV¬Ç'FB"«∑FWáD6ˆÁFVÁC¶6V∆«5∂5”˜&FñıFWáBÜ6V∆«5∂5’∑"Êˆe“∆6V∆«5∂5’∑"ÁW%“ì¢.(	B'“íííì∞¢&WGW&‚V¬Ç&Fób"«∂6∆74Ê÷S¢'Ví◊6ÜV∆¬◊67&ˆ∆¬"¬&FF◊Ví◊67&ˆ∆¬#¢'F&∆R'“∆V¬Ç'F&∆R"«∂6∆74Ê÷S¢'Ví◊F&∆R'“∆V¬Ç'FÜVB"«∑“∆ÜVBí∆V¬Ç'F&ˆGí"«∑“¬‚‚Ê&ˆGíííó”∞¢6ˆÁ7B&VÊFW#“Çì”Á∂6ˆÁ7Bc÷f6WD&˜Éˆf6WD&˜ÇÁf«VS¢""«FWáC◊6V&6ÇÁf«VRÁG&ñ“ÇíÁFÙ∆˜vW$66RÇí∆63÷˜&FW"Áf«VS””“&62#∞¢6ˆÁ7B6Ü˜v„’≤‚‚Á7V2ÊVÁG&ñW2Ê÷ÜS”‚á≤‚‚ÊR«6VVCßG'VW“íí¬‚‚Á6fVE“Êfñ«FW"ÜS”‚Çg«∆U∂f6WBÊÊ÷U”””÷bíbbÇFWáG«ƒ•4Ù‚Á7G&ñÊvñgíÜRíÁFÙ∆˜vW$66RÇíÊñÊ6«VFW2áFWáBííê¢Á6˜'BÇÜ∆"ì”‚Ü∑7V2ÊFFU”∆%∑7V2ÊFFU”Ú”¶∑7V2ÊFFU”Ê%∑7V2ÊFFU”Û£í¢Ü63Û¢”íì∞¢∆ó7BÁ&W∆6T6Üñ∆G&V‚Ç‚‚Á6Ü˜v‚Ê÷ÜóFV“íì∂6˜VÁBÁFWáD6ˆÁFVÁC’7G&ñÊrá6Ü˜v‚Ê∆VÊwFÇì∂ñbáó'4&˜Çóó'4&˜ÇÁ&W∆6T6Üñ∆G&V‚áó'5F&∆RÇíó”∞¢f˜&“ÊFDWfVÁD∆ó7FVÊW"Ç'7V&÷óB"∆WfVÁC”Á∂WfVÁBÁ&WfVÁDFVfV«BÇì∂6ˆÁ7Bv3÷VFóFñÊr«&s‘ˆ&¶V7BÊg&ˆ‘VÁG&ñW2ÜÊWrf˜&‘FFÜf˜&“íì∑&rÊñC◊v7«¬&¢“"¥FFRÊÊ˜rÇíÁFı7G&ñÊrÉ3bí≤"“"¥÷FÇÁ&ÊFˆ“ÇíÁFı7G&ñÊrÉ3bíÁ6∆ñ6RÉ"√Çì∞¢G'ó∂6ˆÁ7BS÷6ÜV6¥VÁG'íá7V2«&rì∑6fVC◊6fVBÊfñ«FW"áÉ”ÁÇÊñB”÷RÊñBíÊ6ˆÊ6BÖ∂U“ì∂6ˆÁ7Bˆ≥◊W'6ó7BÇì∑&W6WBÇì∑&VÊFW"Çì∂ñbÜˆ≤ó6íáv3Ú/	˘+‚iªNik#¢.)»RäâéòÀ""ó÷6F6ÇÜW'&˜"ó∑6íÇ.)™˚àÚ"∂W'&˜"Ê÷W76vRó◊“ì∞¢Ç%∂FF◊Ví÷¶˜W&Ê¬÷6Ê6V≈“"íÊFDWfVÁD∆ó7FVÊW"Ç&6∆ñ6≤"¬Çì”Á∑&W6WBÇì∑6íÇ""ó“ì∞¢∆ó7BÊFDWfVÁD∆ó7FVÊW"Ç&6∆ñ6≤"∆WfVÁC”Á∂6ˆÁ7BVFóC÷WfVÁBÁF&vWBÊ6∆˜6W7BÇ%∂FF◊Ví÷¶˜W&Ê¬÷VFóE“"í∆G&˜÷WfVÁBÁF&vWBÊ6∆˜6W7BÇ%∂FF◊Ví÷¶˜W&Ê¬÷FV∆WFU“"ì∞¢ñbÜVFóBó∂6ˆÁ7BS◊6fVBÊfñÊBáÉ”ÁÇÊñC””÷VFóBÊFF6WBÁVî¶˜W&ÊƒVFóBì∂ñbÇRó&WGW&„∂f˜"Ü6ˆÁ7Bbˆb7V2ÊfñV∆G2ñf˜&“ÊV∆V÷VÁG5∂bÊÊ÷U“Áf«VS÷U∂bÊÊ÷U”∂VFóFñÊs÷RÊñC∞¢Ç%∂FF◊Ví÷¶˜W&Ê¬◊6fU“"íÁFWáD6ˆÁFVÁC“/	˘+‚iªNik#∑Ç%∂FF◊Ví÷¶˜W&Ê¬÷6Ê6V≈“"íÊÜñFFV„÷f«6S∂f˜&“ÊV∆V÷VÁG5∑7V2ÁFóF∆TfñV∆E“Êfˆ7W2Çó–¢ñbÜG&˜ó∂ñbÜG&˜ÊFF6WBÊ&÷VB”◊VÊFVfñÊVBó∑6fVC◊6fVBÊfñ«FW"áÉ”ÁÇÊñB”÷G&˜ÊFF6WBÁVî¶˜W&ÊƒFV∆WFRì∑W'6ó7BÇì∑&VÊFW"Çì∑6íÇ/	˘y˚àÚXòÆôöB"ó÷V«6W∂G&˜ÊFF6WBÊ&÷VC“"#∂G&˜ÁFWáD6ˆÁFVÁC“/	˘y˚àÛÚ'◊◊“ì∞¢f˜"Ü6ˆÁ7B6ˆÁG&ˆ¬ˆe∂f6WD&˜Ç∆˜&FW%“ññbÜ6ˆÁG&ˆ¬ñ6ˆÁG&ˆ¬ÊFDWfVÁD∆ó7FVÊW"Ç&6ÜÊvR"«&VÊFW"ì∑6V&6ÇÊFDWfVÁD∆ó7FVÊW"Ç&ñÁWB"«&VÊFW"ì∞¢Ç%∂FF◊Ví÷¶˜W&Ê¬÷Wá˜'E“"íÊFDWfVÁD∆ó7FVÊW"Ç&6∆ñ6≤"¬Çì”Á∂6ˆÁ7B&∆ˆ#÷ÊWr&∆ˆ"Ö¥•4Ù‚Á7G&ñÊvñgíá∂∂ñÊC¢'Ví÷¶˜W&Ê¬"∆ñCß7V2ÊñB«fW'6ñˆ„£∆Wá˜'FVEˆC¶ÊWrFFRÇíÁFÙï4ı7G&ñÊrÇí∆VÁG&ñW3ß6fVG“∆ÁV∆¬√"ï“«∑GóS¢&∆ñ6Fñˆ‚ˆß6ˆ‚'“ì∞¢6ˆÁ7B÷V¬Ç&"«∂á&Vc•U$¬Ê7&VFTˆ&¶V7EU$¬Ü&∆ˆ"í∆F˜vÊ∆ˆCß7V2Êfñ∆W“ì∂Fˆ7V÷VÁBÊ&ˆGíÊVÊBÜì∂Ê6∆ñ6≤Çì∂Á&V÷˜fRÇì∑6WEFñ÷V˜WBÇÇì”ÂU$¬Á&Wfˆ∂Tˆ&¶V7EU$¬ÜÊá&Vbí√ì∑6íÇ.(i2"∑6fVBÊ∆VÊwFÇó“ì∞¢Ç%∂FF◊Ví÷¶˜W&Ê¬÷ñ◊˜'E“"íÊFDWfVÁD∆ó7FVÊW"Ç&6ÜÊvR"∆7ñÊ2WfVÁC”Á∂6ˆÁ7Bfñ∆S÷WfVÁBÁF&vWBÊfñ∆W5≥”∂WfVÁBÁF&vWBÁf«VS“"#∂ñbÇfñ∆Ró&WGW&„∞¢G'ó∂ñbÜfñ∆RÁ6ó¶S„&SbóFá&˜rÊWrW'&˜"Ç.(i$‘"8Ó8r"ì∂6ˆÁ7BC‘•4Ù‚Á'6RÜvóBfñ∆RÁFWáBÇíì∂ñbÇG«∆BÁfW'6ñˆ‚””«¬'&íÊó4'&íÜBÊVÁG&ñW2ó«∆BÊVÁG&ñW2Ê∆VÊwFÉ„#óFá&˜rÊWrW'&˜"Ç.(iVí÷¶˜W&Ê¬8‚•4ÙÓ˚»áfW'6ñˆ‚˚»í"ì∞¢6ˆÁ7BñÊ6ˆ÷ñÊs÷BÊVÁG&ñW2Ê÷ÜS”Ê6ÜV6¥VÁG'íá7V2∆Ríí∆ñG3÷ÊWr6WBÜñÊ6ˆ÷ñÊrÊ÷ÜS”ÊRÊñBíì∂ñbÜñG2Á6ó¶R”÷ñÊ6ˆ÷ñÊrÊ∆VÊwFÇóFá&˜rÊWrW'&˜"Ç/	¯iBòxﬁäHr"ì∞¢ñbá7V2ÊVÁG&ñW2Á6ˆ÷RÜS”ÊñG2ÊÜ2ÜRÊñBííóFá&˜rÊWrW'&˜"Ç/	˘8¬89Æ8;Œ8+é8ÓäâéòÀ.8éYŒ8ÑîB"ì∞¢6fVC’≤‚‚ÊÊWr÷Ö≤‚‚Á6fVB¬‚‚ÊñÊ6ˆ÷ñÊu“Ê÷ÜS”Â∂RÊñB∆U“ííÁf«VW2Çï”∑W'6ó7BÇì∑&VÊFW"Çì∑6íÇ.(i"∂ñÊ6ˆ÷ñÊrÊ∆VÊwFÇó÷6F6ÇÜW'&˜"ó∑6íÇ.)™˚àÚ"∂W'&˜"Ê÷W76vRó◊“ì∞¢&W6WBÇì∑&VÊFW"Çì∑&WGW&Á∑&VÊFW"∆vWBVÁG&ñW2Çó∑&WGW&‚6fVG◊◊“ó–¶ñbáGóVˆbFˆ7V÷VÁB”“'VÊFVfñÊVB"ó∂6ˆÁ7B7F'C“Çì”Ê&ñÊD¶˜W&Ê¬ÜFˆ7V÷VÁBì∂ñbÜFˆ7V÷VÁBÁ&VGï7FFS””“&∆ˆFñÊr"ñFˆ7V÷VÁBÊFDWfVÁD∆ó7FVÊW"Ç$DÙ‘6ˆÁFVÁD∆ˆFVB"«7F'B«∂ˆÊ6SßG'VW“ì∂V«6R7F'BÇì∞¢Fˆ7V÷VÁBÊFDWfVÁD∆ó7FVÊW"Ç'Ví÷6á&ˆ÷R◊fñWr"∆WfVÁC”Á∂6ˆÁ7B&ˆ˜C÷WfVÁBÊFWFñ¬bfWfVÁBÊFWFñ¬Á&ˆ˜C∂ñbá&ˆ˜Bbg&ˆ˜BÊÊˆFUGóS”””bg&ˆ˜BÊ˜vÊW$Fˆ7V÷VÁC””÷Fˆ7V÷VÁBñ&ñÊD¶˜W&Ê¬á&ˆ˜Bó“ó–¢"""ê†††††•Ù555≤&ñ÷vW7GVFñÚÊ772%““Ç$∆ñW"6ˆ◊ˆÊVÁG7≤ÁVí÷ñ÷vW7GVFñÚ∆&V«∂Fó7∆ì¶&∆ˆ6≥∂÷&vñ„£áÇ“ÁVí÷ñ÷vW7GVFñÚFWáF&V∑vñGFÉ£S∂&˜Ç◊6ó¶ñÊs¶&˜&FW"÷&˜É∂fˆÁB÷f÷ñ«ìßf"Ç“◊Ví÷fˆÁB÷÷ˆÊÚ∆÷ˆÊ˜76Ró“ ¢"ÁVí÷ñ÷vW7GVFñÚÁVí÷ñÁWG∂÷Ç◊vñGFÉ£S∂&˜Ç◊6ó¶ñÊs¶&˜&FW"÷&˜á“ÁVí÷ó2◊7FGW7∂÷&vñ„£áÇ∂fˆÁB◊vVñváC£c∂˜fW&f∆˜r◊w&¶ÁóvÜW&W“ÁVí÷ñ÷vW7GVFñı∂FF÷W'&˜%“ÁVí÷ó2◊7FGW7∂6ˆ∆˜#ßf"Ç“◊Ví÷FÊvW"ó“ ¢"ÁVí÷ó2÷&ˆ&G∑˜6óFñˆ„ß&V∆FófS∑vñGFÉ£S∂÷Ç◊vñGFÉ£#ÉÉ∂˜fW&f∆˜s¶ÜñFFV„∂∆ñÊR÷ÜVñváC£∂&˜&FW#ßFÜñ‚6ˆ∆ñBf"Ç“◊Ví÷&˜&FW"ì∑F˜V6Ç÷7Fñˆ„ß‚◊ì≤ ¢&&6∂w&˜VÊC¶6ˆÊñ2÷w&FñVÁBÇ6ffb#RR¬6CÜCÜCÇSR¬6ffbsRR¬6CÜCÜCÇíÛgÇgá“ÁVí÷ó2÷&ˆ&E∂FF÷6GW&U◊∑F˜V6Ç÷7Fñˆ„¶ÊˆÊW“ ¢"ÁVí÷ó2÷&ˆ&B7fw∂Fó7∆ì¶&∆ˆ6≥∑vñGFÉ£S∂ÜVñváC¶WF˜“ÁVí÷ó2÷&ˆ&C¶fˆ7W2◊fó6ñ&∆W∂˜WF∆ñÊS¶÷VFóV“6ˆ∆ñBf"Ç“◊Ví÷66VÁBì∂˜WF∆ñÊR÷ˆfg6WC£áá“ ¢"ÁVí÷ó2÷&'∂Fó7∆ì¶f∆WÉ∂f∆WÇ◊w&ßw&∂∆ñv‚÷óFV◊3¶6VÁFW#∂v£áÇgÉ∂÷&vñ„£áÇ∑FFñÊs£∂&˜&FW#£“ÁVí÷ó2÷&"∆VvVÊG∑FFñÊs£áá“ ¢"ÁVí÷ó2÷&"∆&V¬¬ÁVí÷ó2÷&"ÁVí÷ñÁWG∂Fó7∆ì¶ñÊ∆ñÊR÷f∆WÉ∂f∆WÇ◊w&ßw&∂∆ñv‚÷óFV◊3¶6VÁFW#∂v£áÉ∂÷&vñ„£∂÷ñ‚◊vñGFÉ£∂÷Ç◊vñGFÉ£W“ÁVí÷ó2÷&"ÁVí÷ñÁWG∑vñGFÉ¶WF˜“ ¢"ÁVí÷ó2÷w&ñG∂Fó7∆ì¶w&ñC∂w&ñB◊FV◊∆FR÷6ˆ«V÷Á3ß&WVBÜWFÚ÷fóB∆÷ñÊ÷ÇÉGÇ√g"íì∂v£gá“ÁVí÷ó2÷w&ñC‚ß∂÷ñ‚◊vñGFÉ£“ÁVí÷ó2÷w&ñBñÁWE∑GóS÷ÁV÷&W%◊∑vñGFÉ£W“ ¢"ÁVí÷ñ÷vW7GVFñÚñÁWE∑GóS◊&ÊvU◊∑vñGFÉ£S∂÷ñ‚◊vñGFÉ£∂&˜Ç◊6ó¶ñÊs¶&˜&FW"÷&˜á“ ¢"ÁVí÷ó2÷∆ñW'7∂Fó7∆ì¶f∆WÉ∂f∆WÇ◊w&ßw&∂v£áÉ∂÷&vñ„£áÇ“ÁVí÷ó2÷∆ñW'2'WGFˆÂ∂&ñ◊&W76VC◊G'VU◊∂&6∂w&˜VÊCßf"Ç“◊Ví÷66VÁBì∂6ˆ∆˜#ßf"Ç“◊Ví÷&ró“ ¢"ÁVí÷ñ÷vW7GVFñÚñÁWE∑GóS÷6ˆ∆˜%◊∑vñGFÉ£CáÉ∂ÜVñváC£CÉ∑FFñÊs£“ÁVí÷ó2÷Üó7F˜'ó∂÷&vñ„£áÇ∑FFñÊr÷∆VgC£#Gá“ÁVí÷ó2÷Üó7F˜'í∆ó∂÷&vñ„£áÇ“ ¢"ÁVí÷ó2÷fñ∆W∂÷Ç◊vñGFÉ£S∂÷ñ‚◊vñGFÉ£“ÁVí÷ñ÷vW7GVFñÚFWFñ«7∂÷&vñ„£áÇ“ÁVí÷ñ÷vW7GVFñÚFWFñ«27V÷÷'ó∂7W'6˜#ßˆñÁFW'◊“"ê††††††¢2	˘;ﬁ˚àÚ6WfW&¬66VÊW2ˆbFÜRñ÷vR7GVFñÚ2ˆÊRFV6≤Ñó&ˆÊ÷FRw2ˆÊR6∆ñFRVFóF˜"¬fó'7Bw&óGFV‚FÜW&Rì¢FÚ# ¢266VÊW2ˆbˆÊR6ó¶RÊBFóF∆R¬∂WB2•4Ù‚¬vW2FFVB¬6˜ñVB¬FV∆WFVBÊB÷˜fVB‚FÜR&VgW6«2&RFÜRvRw2FWá@¢2Ñ¶ÊW6Rí¬27GVFñÙW'&˜&‚	¯˙“FÜó2ó2FÜR&ñ∆óGíFÚ'Vñ∆B7GVFñÛ¢	˘“FÜRˆffñ6RÑ‘¬ó2w&óGFV‚'íó&ˆÊ÷FRw0¢2vUˆˆ˜Ü÷¬ÊFV6µ˜GÜáfVÊF˜&VBñ‚7v∆ñ"Úí¬ñÁFÚ6∂vR6ÜV∆¬FÜR6ˆÁ7V÷W"7W∆ñW3≤ñ‚FÜRvR¬ó&ˆÊ÷FRw26∆ñFR7GVFñÚw&óFW2óB‡•4ƒîDUÙDT4µı44ÑT‘“&ó&ˆÊ÷FR◊6∆ñFR÷FV6≤Û •ı4ƒîDUÙDT4µÙƒî‘ïB“3"¢#B¢#@††¶FVb6∆ñFUˆFV6µ˜f∆ñFFRÜFV6≥¢Áíí”‚Fñ7E∑7G"¬Áï”†¢""%FÜRFV6≤ñbóBó2vV∆¬f˜&÷VB¬26˜ì¢≤'66ÜV÷#¢&ó&ˆÊ÷FR◊6∆ñFR÷FV6≤Û"¬'FóF∆R"¬'6∆ñFW2#¢∑66VÊR¬‚‚Â◊÷vóFÇFÚ# ¢66VÊW2Ü7GVFñı˜f∆ñFFVíˆbˆÊRvñGFÇÊBÜVñváB¬B÷˜7B3"÷î"2•4Ù‚¬FóF∆RˆbB÷˜7B#6Ü&7FW'2Üó&ˆÊ÷FV ¢vÜV‚∆VgB˜WBí‚FWáB&˜ÇFÜB6ó2Ê˜FÜñÊr&˜WBw&ñÊrw&2‚"" ¢g&ˆ“7v∆ñ"Á7GVFñÚñ◊˜'B˜7GUˆÊVVB¬ß5ˆß6ˆ‚¬7GVFñı˜f∆ñFFR2	˘hŒ˚àÚ3ss¢FÜR7GVFñÚ∆ófW2ñ‚7v∆ñ"˜7GVFñÚÁê¢˜7GUˆÊVVBÜó6ñÁ7FÊ6RÜFV6≤¬Fñ7BíÊBFV6≤ÊvWBÇ'66ÜV÷"í”“4ƒîDUÙDT4µı44ÑT‘ÊBó6ñÁ7FÊ6RÜFV6≤ÊvWBÇ'6∆ñFW2"í¬∆ó7Bê¢ÊB√“∆V‚ÜFV6µ≤'6∆ñFW2%“í√“#¬.8+û8:û8*N88û8Û8	√#iÈÆ8~8û8""ê¢6ó¶R¬6∆ñFW2“¬µ–¢f˜"66VÊRñ‚FV6µ≤'6∆ñFW2%”†¢6ó¶R≥“∆V‚Üß5ˆß6ˆ‚á66VÊRíÊVÊ6ˆFRÇ'WFb”Ç"¬'7W'&ˆvFW72"íê¢˜7GUˆÊVVBá6ó¶R√“ı4ƒîDUÙDT4µÙƒî‘ïB¬.XZé8+û8:û8*N88û8Û3$÷î.K∫^Kàæ8æ8~8n8˛88^8N8""ê¢6ÜV6∂VB“7GVFñı˜f∆ñFFRá66VÊRê¢f˜"∆ñW"ñ‚6ÜV6∂VE≤&∆ñW'2%”†¢ñb∆ñW%≤&∂ñÊB%“”“'FWáB"ÊBÊ˜B∆ñW"ÊvWBÇ&÷ˆÊÚ"íÊB'w&"Ê˜Bñ‚∆ñW#†¢∆ñW%≤'w&%““G'VP¢6∆ñFW2ÊVÊBÜ6ÜV6∂VBê¢˜7GUˆÊVVBÜ∆¬á66VÊU≤'vñGFÇ%“”“6∆ñFW5≥’≤'vñGFÇ%“ÊB66VÊU≤&ÜVñváB%“”“6∆ñFW5≥’≤&ÜVñváB%“f˜"66VÊRñ‚6∆ñFW2í¬.XZé8+û8:û8*N88û8).YŒ8é[ò^8;æöπé8^8æ8~8n8˛88^8N8""ê¢FóF∆R“FV6µ≤'FóF∆R%“ñbó6ñÁ7FÊ6RÜFV6≤ÊvWBÇ'FóF∆R"í¬7G"íV«6R$ó&ˆÊ÷FR ¢˜7GUˆÊVVBáWFceˆ∆VÊwFÇáFóF∆Rí√“#¬.ã8~iiûYﬁ8Û#ih~ZŸ~K∫^Kàæ8~8û8""ê¢&WGW&‚≤'66ÜV÷#¢4ƒîDUÙDT4µı44ÑT‘¬'FóF∆R#¢FóF∆R¬'6∆ñFW2#¢6∆ñFW7–††¶FVb6∆ñFUˆFV6µ˜FWáBÜFV6≥¢Áíí”‚7G#†¢""%FÜR6ÜV6∂VBFV6≤2•4Ù‚¬FÜRfñ∆RFÜRvW26fRÊB˜V‚ÜB÷˜7B3"÷î"í‚"" ¢g&ˆ“7v∆ñ"Á7GVFñÚñ◊˜'B˜7GUˆÊVVB¬ß5ˆß6ˆ‚2	˘hŒ˚àÚ3ss¢FÜR7GVFñÚ∆ófW2ñ‚7v∆ñ"˜7GVFñÚÁê¢FWáB“ß5ˆß6ˆ‚á6∆ñFUˆFV6µ˜f∆ñFFRÜFV6≤íê¢˜7GUˆÊVVBÜ∆V‚áFWáBÊVÊ6ˆFRÇ'WFb”Ç"¬'7W'&ˆvFW72"íí√“ı4ƒîDUÙDT4µÙƒî‘ïB¬.XZé8+û8:û8*N88û8Û3$÷î.K∫^Kàæ8æ8~8n8˛88^8N8""ê¢&WGW&‚FWá@††¶FVb6∆ñFUˆFV6µ˜'6RáFWáC¢Áíí”‚Fñ7E∑7G"¬Áï”†¢""%FÜRFV6≤ñ‚6fVBfñ∆RÜ6∆ñFUˆFV6µ˜FWáFí¬6ÜV6∂VB‚"" ¢g&ˆ“7v∆ñ"Á7GVFñÚñ◊˜'B˜7GUˆÊVVB¬7GVFñı˜'6R2	˘hŒ˚àÚ3ss¢FÜR7GVFñÚ∆ófW2ñ‚7v∆ñ"˜7GVFñÚÁê¢˜7GUˆÊVVBÜó6ñÁ7FÊ6RáFWáB¬7G"íÊB∆V‚áFWáBÊVÊ6ˆFRÇ'WFb”Ç"¬'7W'&ˆvFW72"íí√“ı4ƒîDUÙDT4µÙƒî‘ïB¬.XZé8+û8:û8*N88î•4ÙÓ8Û3$÷î.K∫^Kàæ8~8û8""ê¢&WGW&‚6∆ñFUˆFV6µ˜f∆ñFFRá7GVFñı˜'6RáFWáBíê††¶FVb6∆ñFU˜FV◊∆FRávñGFÉ¢Áí“#É¬ÜVñváC¢Áí“s#¬FóF∆S¢7G"“.8+û8:û8*N88û8Ó8+˛8*N88é8:≤"¬&ˆGì¢7G"“.8>8>8æi Œih~8).XZ^X©æ8~8Ó8û8""í”‚Fñ7E∑7G"¬Áï”†¢""$66VÊRvóFÇFóF∆RÊB&ˆGí¬GvÚFWáB&˜ÜW2FÜBw&¢FV6≤g&ˆ“vW2ˆbFWáBó0¢≤'66ÜV÷#¢4ƒîDUÙDT4µı44ÑT‘¬'6∆ñFW2#¢∑6∆ñFU˜FV◊∆FRÉ#É¬s#¬FóF∆R¬&ˆGííf˜"FóF∆R¬&ˆGíñ‚vW5◊÷‚"" ¢g&ˆ“7v∆ñ"Á7GVFñÚñ◊˜'B5ETDîıı44ÑT‘¬7GVFñı˜f∆ñFFR2	˘hŒ˚àÚ3ss¢FÜR7GVFñÚ∆ófW2ñ‚7v∆ñ"˜7GVFñÚÁê¢FVbFWáBÜ∆ñW%ˆñC¢7G"¬f«VS¢7G"¬É¢Áí¬ì¢Áí¬s¢Áí¬É¢Áí¬6ó¶S¢Áí¬&ˆ∆C¢&ˆˆ¬í”‚Fñ7E∑7G"¬Áï”†¢&WGW&‚≤&ñB#¢∆ñW%ˆñB¬&∂ñÊB#¢'FWáB"¬&Ê÷R#¢∆ñW%ˆñB¬'Ç#¢Ç¬'í#¢í¬'r#¢r¬&Ç#¢Ç¬'&˜FFñˆ‚#¢¬&˜6óGí#¢¬'FWáB#¢f«VR¿¢&fñ∆¬#¢"3"¬&fˆÁE6ó¶R#¢÷ÇÉB¬6ó¶Rí¬&fˆÁB#¢'6Á2"¬&÷ˆÊÚ#¢f«6R¬&&ˆ∆B#¢&ˆ∆B¬'w&#¢G'VW–¢&WGW&‚7GVFñı˜f∆ñFFRá≤'66ÜV÷#¢5ETDîıı44ÑT‘¬'vñGFÇ#¢vñGFÇ¬&ÜVñváB#¢ÜVñváB¬&&6∂w&˜VÊB#¢"4dddddb"¬&∆ñW'2#¢∞¢FWáBÇ'FóF∆R"¬FóF∆R¬vñGFÇ¢„sR¬ÜVñváB¢„Ç¬vñGFÇ¢„ÉR¬ÜVñváB¢„b¬vñGFÇ¢„CR¬G'VRí¿¢FWáBÇ&&ˆGí"¬&ˆGí¬vñGFÇ¢„sR¬ÜVñváB¢„2¬vñGFÇ¢„ÉR¬ÜVñváB¢„SR¬vñGFÇ¢„#r¬f«6Rï◊“ê††¶FVb6∆ñFUˆFV6µˆVFóBÜFV6≥¢Áí¬7Fñˆ„¢7G"¬7FófS¢ñÁB“í”‚GW∆U∂Fñ7E∑7G"¬Áï“¬ñÁE”†¢""$ˆÊRvR˜W&Fñˆ‚¬ÜFV6≤¬vRFÚ6Ü˜rÊWáBñ¢&FB&Ü&∆Ê≤vRˆbFÜRFV6≤w26ó¶RgFW"vR7FófVí¿¢&GW∆ñ6FR&¬&FV∆WFR&¬'W&˜"&F˜v‚&‚FÜRFV6≤6ˆ÷W2&6≤6ÜV6∂VC≤#7BvRó2&VgW6VB¬FÜR∆7BvRó0¢ÊWfW"FV∆WFVBÊBFÜRVÊG2FÚÊ˜Bw&áFÜRFV6≤ÊBFÜRvR7Fí2FÜWí&Rí‚"" ¢g&ˆ“7v∆ñ"Á7GVFñÚñ◊˜'B5ETDîıı44ÑT‘¬˜7GUˆÊVVB¬7GVFñıˆ6∆ˆÊR2	˘hŒ˚àÚ3ss¢FÜR7GVFñÚ∆ófW2ñ‚7v∆ñ"˜7GVFñÚÁê¢FV6≤“6∆ñFUˆFV6µ˜f∆ñFFRÜFV6≤ê¢6∆ñFW2“FV6µ≤'6∆ñFW2%–¢˜7GUˆÊVVBáGóRÜ7FófRíó2ñÁBÊB√“7FófR¬∆V‚á6∆ñFW2í¬.8+û8:û8*N88û8ÓKÿﬁ{⁄Ó8ŒKàﬁj⁄>8~8û8""ê¢ñb7Fñˆ‚ñ‚Ç&FB"¬&GW∆ñ6FR"ì†¢˜7GUˆÊVVBÜ∆V‚á6∆ñFW2í¬#¬.8+û8:û8*N88û8˛i»ZJs#iÈÆ8~8û8""ê¢6∆ñFW2ÊñÁ6W'BÜ7FófR≤¬≤'66ÜV÷#¢5ETDîıı44ÑT‘¬'vñGFÇ#¢6∆ñFW5≥’≤'vñGFÇ%“¬&ÜVñváB#¢6∆ñFW5≥’≤&ÜVñváB%“¬&&6∂w&˜VÊB#¢"4dddddb"¬&∆ñW'2#¢µ◊–¢ñb7Fñˆ‚”“&FB"V«6R7GVFñıˆ6∆ˆÊRá6∆ñFW5∂7FófU“íê¢&WGW&‚FV6≤¬7FófR≤¢ñb7Fñˆ‚”“&FV∆WFR#†¢ñb∆V‚á6∆ñFW2í‚†¢FV¬6∆ñFW5∂7FófU–¢&WGW&‚FV6≤¬÷ñ‚Ü7FófR¬∆V‚á6∆ñFW2í“ê¢˜7GUˆÊVVBÜ7Fñˆ‚ñ‚Ç'W"¬&F˜v‚"í¬.8+û8:û8*N88û8Ói8ﬁKŸŒ8ŒKàﬁj⁄>8~8û8""ê¢ñÊFWÇ“7FófR≤Ç”ñb7Fñˆ‚”“'W"V«6Rê¢ñbÊ˜B√“ñÊFWÇ¬∆V‚á6∆ñFW2ì†¢&WGW&‚FV6≤¬7FófP¢6∆ñFW5∂7FófU“¬6∆ñFW5∂ñÊFWÖ““6∆ñFW5∂ñÊFWÖ“¬6∆ñFW5∂7FófU–¢&WGW&‚FV6≤¬ñÊFWÄ††¶FVb6∆ñFUˆ∆ñW%ˆÊFófRÜ∆ñW#¢Fñ7E∑7G"¬Áï“í”‚&ˆˆ√†¢""%vÜWFÜW"FÜR∆ñW"ó2∆ñ‚6ÜR˜"FWáB&˜Ç¬vÜñ6Ç6∆ñFRfñ∆R6‚∂VWVFóF&∆R¬ÊBÊ˜B6ˆ÷WFÜñÊrˆÊ«íñ7GW&R6‡¢6''ì¢&V7FÊv∆W2¬V∆∆ó6W2¬G&ñÊv∆W2¬FWáBFÜBó2Ê˜B7F◊¬'&˜w2vóFÇG&ñÊwV∆"ÜVBÑó&ˆÊ÷FRw2FV6µˆ∆ñW%ˆÊFófVí‚"" ¢ñ◊˜'B7v∆ñ"2	¯˚r6˜W&6R6ÜV6∂˜WBfñÊG2FÜRÜV∆Bó&ˆÊ∆ñ"áfVÊF˜"ˆó&ˆÊ∆ñ"íFá&˜VvÇ7v∆ñ ¢g&ˆ“ó&ˆÊ∆ñ"ÁvUˆˆ˜Ü÷¬ñ◊˜'BFV6µˆ∆ñW%ˆÊFófR2	¯˚ró&ˆÊ÷FRw2FV6≤w&óFW"ÜfóÜVB’4ÑfVÊF˜"ê¢&WGW&‚FV6µˆ∆ñW%ˆÊFófRÜ∆ñW"ê††¶FVb¶ó˜7F˜&VBÜfñ∆W3¢Fñ7E∑7G"¬Áï“í”‚'óFW3†¢""$§ïˆbfñ∆W6ÜÊ÷RFÚFWáB˜"'óFW2íñ‚FÜVó"˜&FW"¬7F˜&VBvóFÜ˜WB6ˆ◊&W76ñˆ‚¬UDb”ÇÊ÷W2¬ˆÊRfóÜVBFFP¢É#””í¬6ÚFÜR6÷Rfñ∆W2vófRFÜR6÷R'óFW3≤B÷˜7B3"÷î"Ñó&ˆÊ÷FRw2¶ó˜7F˜&VFí‚"" ¢g&ˆ“7v∆ñ"Á7GVFñÚñ◊˜'B7GVFñÙW'&˜"2	˘hŒ˚àÚ3ss¢FÜR7GVFñÚ∆ófW2ñ‚7v∆ñ"˜7GVFñÚÁê¢ñ◊˜'B7v∆ñ"2	¯˚r6˜W&6R6ÜV6∂˜WBfñÊG2FÜRÜV∆Bó&ˆÊ∆ñ"áfVÊF˜"ˆó&ˆÊ∆ñ"íFá&˜VvÇ7v∆ñ ¢g&ˆ“ó&ˆÊ∆ñ"ñ◊˜'BvUˆˆ˜Ü÷¬2	¯˚ró&ˆÊ÷FRw2FV6≤w&óFW"ÜfóÜVB’4ÑfVÊF˜"ê¢G'ì†¢&WGW&‚vUˆˆ˜Ü÷¬Á¶ó˜7F˜&VBÜfñ∆W2ê¢WÜ6WBf«VTW'&˜"2W'&˜#†¢&ó6R7GVFñÙW'&˜"á7G"ÜW'&˜"ííg&ˆ“ÊˆÊP††¶FVb6∆ñFUˆFV6µ˜GÇÜFV6≥¢Áí¬6ÜV∆√¢Fñ7E∑7G"¬7G%“¬ñ÷vUˆf˜%ˆ∆ñW#¢Áí“ÊˆÊRí”‚Fñ7E∑7G"¬Áï”†¢""%FÜRFV6≤2EÉ¢≤&FF#¢'óFW2¬&ÊFófR"¬&ñ÷vW2"¬'6∆ñFW2'÷‚6ÜV∆∆ó2FÜRV◊Gí6∂vRFÜR6∆ñFW2vÚñÁFÚ¬'@¢Ê÷RFÚFWáBÜ6ˆÁFVÁBGóW2¬&W6VÁFFñˆ‚¬÷7FW"¬∆ñ˜WB¬FÜV÷S≤ó&ˆÊ÷FR÷∂W2óG2˜v‚vóFÇGÑvV‰•2í‚FÜRFV6≤ó26ÜV6∂V@¢ÜW&RÊBóG2FWáB∆ñB˜WB'í7GVFñı˜FWáEˆ∆ñ˜WFÜ'&˜w6W"FÜB÷V7W&W2&V¬v«óá2÷í'&V≤∆ñÊW2V«6WvÜW&Rì≤	˘“ó&ˆÊ÷FRw0¢FV6µ˜GÜw&óFW2FÜRˆffñ6RÑ‘¬‚FWáB&˜ÜW2¬&V7FÊv∆W2¬V∆∆ó6W2¬G&ñÊv∆W2ÊB'&˜w27FíVFóF&∆RÊB&R6˜VÁFVBñ‡¢ÊFófV≤f˜"Áí˜FÜW"∆ñW"ñ÷vUˆf˜%ˆ∆ñW"Ü∆ñW"¬66VÊRñvófW2‰r'óFW2¬ÊBWV¬ñ7GW&W2&R7F˜&VBˆÊ6R‚"" ¢g&ˆ“7v∆ñ"Á7GVFñÚñ◊˜'B7GVFñÙW'&˜"¬7GVFñıˆ'&˜uˆvVˆ÷WG'í¬7GVFñıˆ6∆ˆÊR¬7GVFñı˜FWáEˆ∆ñ˜WB2	˘hŒ˚àÚ3ss¢FÜR7GVFñÚ∆ófW2ñ‚7v∆ñ"˜7GVFñÚÁê¢ñ◊˜'B7v∆ñ"2	¯˚r6˜W&6R6ÜV6∂˜WBfñÊG2FÜRÜV∆Bó&ˆÊ∆ñ"áfVÊF˜"ˆó&ˆÊ∆ñ"íFá&˜VvÇ7v∆ñ ¢g&ˆ“ó&ˆÊ∆ñ"ñ◊˜'BvUˆˆ˜Ü÷¬2	¯˚ró&ˆÊ÷FRw2FV6≤w&óFW"ÜfóÜVB’4ÑfVÊF˜"ê¢FV6≤“6∆ñFUˆFV6µ˜f∆ñFFRÜFV6≤ê¢ñ7GW&R“Ü∆÷&F∆ñW"¬66VÊS¢ñ÷vUˆf˜%ˆ∆ñW"á7GVFñıˆ6∆ˆÊRÜ∆ñW"í¬66VÊRííñb6∆∆&∆RÜñ÷vUˆf˜%ˆ∆ñW"íV«6RÊˆÊP¢G'ì†¢&WGW&‚vUˆˆ˜Ü÷¬ÊFV6µ˜GÇÜFV6≤¬6ÜV∆¬¬ñ7GW&R¬FWáEˆ∆ñÊW3◊7GVFñı˜FWáEˆ∆ñ˜WB¬'&˜u˜ˆñÁG3÷∆÷&F√¢7GVFñıˆ'&˜uˆvVˆ÷WG'íÄ¢≈≤'r%“¬≈≤&Ç%“¬¬ÊvWBÇ&ÜVE6ó¶R"¬#Çí¬¬ÊvWBÇ&ÜVE∆6V÷VÁB"¬'Fó"íï≤'ˆñÁG2%“ê¢WÜ6WBf«VTW'&˜"2W'&˜#†¢ñbó6ñÁ7FÊ6RÜW'&˜"¬7GVFñÙW'&˜"ì†¢&ó6P¢&ó6R7GVFñÙW'&˜"á7G"ÜW'&˜"ííg&ˆ“ÊˆÊP†¢2	¯˙“FÜRvW2ˆbó&ˆÊ÷FRw27GVFñÚ2ó&ˆÊ÷FRG&w2FÜV“Üñ÷vR7GVFñÚ¬'&˜w6W"Fˆˆ«2¬FÜRˆÊR6∆ñFRVFóF˜"í¬'ê¢2∆&ˆGíFF◊vS“'7GVFñÚ#ÊÚ'Fˆˆ«2&Ú'6∆ñFW2&¢FÜRFá&VR÷6ˆ«V÷‚v˜&∑76R¬FÜP¢2&ˆ&BÊBóG2ÜÊF∆W2¬FÜR6ÜV∆b6&G2¬FÜRñÁ7V7F˜"¬FÜRFˆˆ¬6V7FñˆÁ2¬FÜR6∆ñFR6ˆÁG&ˆ«2ÊBFÜRñÊÊVB6∆ñFR‚WfW'ê¢26V∆V7F˜"vóG2f˜"óG2FF◊vVá¶W&Ú7V6ñfñ6óGí¬6ÚFÜR666FRó2FÜRvRw2í¬6ÚFÜR6ÜVWBFˆW2Ê˜FÜñÊrÁóvÜW&RV«6R‡¢2FÜR6ˆ∆˜W'2&RFÜRFÜV÷Rw2Fˆ∂VÁ2ˆÊ«í¬6ÚFÜRvW2&VBVÊFW"WfW'í∆WGFR¬∆ñváB˜"F&≥≤FÜRˆÊR∆óFW&¬6ˆ∆˜W'2∆VgB&P¢2FÜRñ7GW&Rw2áFÜR&ˆ&Bw2¬FáV÷&Êñ«2rÊBóÜV¬&WfñWrw2G&Á7&VÊ7í6ÜV6∂W"¬FÜRvÜóFR6∆ñFRÊBóG26ÜF˜rí‚VÊ∆ñW&VB¿¢2∆ñ∂RFÜRvR552óBv3¢6ˆÁ7V÷W"∆ˆG2óBgFW"6˜&Uˆ772Üw&óFUˆ'VÊF∆RÜWáG&ˆ773÷775˜6˜W&6RÇ'7GVFñÚ◊vW2Ê772"íñí‡•Ù555≤'7GVFñÚ◊vW2Ê772%““"""Ú¢7GVFñÚ∆ñ˜WB¢¶&ˆGìßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“ó∂fˆÁB◊6ó¶S£7É∂∆ñÊR÷ÜVñváC£„S∂÷&vñ„£–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“í'WGFˆ„ßvÜW&RÉ¶Ê˜BÇÁVí◊Fˆˆ∆&"◊&˜s‚¢íí√ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÊ'WGFˆÁ∂Fó7∆ì¶ñÊ∆ñÊR÷f∆WÉ∂∆ñv‚÷óFV◊3¶6VÁFW#∂ßW7Fñgí÷6ˆÁFVÁC¶6VÁFW#∂v£WÉ∑FWáB÷FV6˜&Fñˆ„¶ÊˆÊS∂÷ñ‚÷ÜVñváC£3áÉ∑FFñÊs£Ç'á–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÊ'WGFˆÁ∂fˆÁC¶ñÊÜW&óC∂7W'6˜#ßˆñÁFW#∂&6∂w&˜VÊCßf"Ç“◊Ví◊ÊV¬ì∂6ˆ∆˜#ßf"Ç“◊Ví÷frì∂&˜&FW#£Ç6ˆ∆ñBf"Ç“◊Ví÷&˜&FW"ì∂&˜&FW"◊&FóW3ßf"Ç“◊Ví◊&FóW2ó–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“í'WGFˆ„¶Ü˜fW"√ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÊ'WGFˆ„¶Ü˜fW'∂&˜&FW"÷6ˆ∆˜#ßf"Ç“◊Ví÷66VÁBì∂&6∂w&˜VÊC¶6ˆ∆˜"÷÷óÇÜñ‚7&v"«f"Ç“◊Ví÷66VÁBí"R«f"Ç“◊Ví◊ÊV¬íó–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÁ&ñ÷'ó∂&6∂w&˜VÊCßf"Ç“◊Ví÷66VÁBì∂&˜&FW"÷6ˆ∆˜#ßf"Ç“◊Ví÷66VÁBì∂6ˆ∆˜#ßf"Ç“◊Ví÷&rì∂fˆÁB◊vVñváC£s–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íñÁWE∑GóS÷fñ∆U◊∂Fó7∆ì¶ÊˆÊW–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“í÷ñÁ∂Fó7∆ì¶w&ñC∂w&ñB◊FV◊∆FR÷6ˆ«V÷Á3£#SÇ÷ñÊ÷ÇÉ√g"í#3áÉ∂÷ñ‚÷ÜVñváC£fá–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“í6ñFW∑FFñÊs£#GÇ#É∂&6∂w&˜VÊCßf"Ç“◊Ví◊ÊV¬ó–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“í6ñFRÁFˆˆ«7∂&˜&FW"◊&ñváC£Ç6ˆ∆ñBf"Ç“◊Ví÷&˜&FW"ó–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“í6ñFRÊñÁ7V7F˜'∂&˜&FW"÷∆VgC£Ç6ˆ∆ñBf"Ç“◊Ví÷&˜&FW"ó–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÉ∂fˆÁB◊6ó¶S£#WÉ∂∆ñÊR÷ÜVñváC£„SS∂∆WGFW"◊76ñÊs¢”É∂÷&vñ„£'Ç–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÉ'∂fˆÁB◊6ó¶S£WÉ∂∆ñÊR÷ÜVñváC£„c∂÷&vñ„£áÇ–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÊWñV'&˜w∂fˆÁB◊6ó¶S£É∂∆WGFW"◊76ñÊs£'É∂fˆÁB◊vVñváC£É∂6ˆ∆˜#ßf"Ç“◊Ví÷◊WFVBì∂÷&vñ„£'á–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÊÜñÁB√ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÊÊ˜FW∂fˆÁB◊6ó¶S£É∂6ˆ∆˜#ßf"Ç“◊Ví÷◊WFVBì∂∆ñÊR÷ÜVñváC£„ÉW–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÊÊ˜FW∂÷&vñ‚◊F˜£áá–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÁGv˜∂Fó7∆ì¶w&ñC∂w&ñB◊FV◊∆FR÷6ˆ«V÷Á3£g"g#∂v£wá–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÁFˆˆ«3‚ÁVí◊Fˆˆ∆&'∂÷&vñ„£#GÇgá–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÊ7FófW∂&6∂w&˜VÊC¶6ˆ∆˜"÷÷óÇÜñ‚7&v"«f"Ç“◊Ví÷66VÁBí#"R«f"Ç“◊Ví◊ÊV¬ííñ◊˜'FÁC∂&˜&FW"÷6ˆ∆˜#ßf"Ç“◊Ví÷66VÁBíñ◊˜'FÁC∂6ˆ∆˜#ßf"Ç“◊Ví÷fríñ◊˜'FÁC∂fˆÁB◊vVñváC£s–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“í∆&V«∂Fó7∆ì¶&∆ˆ6≥∂fˆÁB◊6ó¶S£É∂÷&vñ„£'Çwá–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íñÁWB√ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íFWáF&V√ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“í6V∆V7G∂Fó7∆ì¶&∆ˆ6≥∑vñGFÉ£S∂fˆÁB◊6ó¶S£7É∑FFñÊs£óÉ∂÷&vñ‚◊F˜£Wá–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“í6V∆V7G∑vñGFÉ¶WFÛ∂÷Ç◊vñGFÉ£S∑FFñÊs£áá–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íñÁWE∑GóS÷6ˆ∆˜%◊∂ÜVñváC£3WÉ∑FFñÊs£7á–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íñÁWE∑GóS◊&ÊvU◊∑FFñÊs£–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íñÁWE∑GóS÷6ÜV6∂&˜Ö◊∂Fó7∆ì¶ñÊ∆ñÊS∑vñGFÉ¶WFÛ∂÷&vñ„£wÇ–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÊ6ÜV6∑∂Fó7∆ì¶f∆WÉ∂∆ñv‚÷óFV◊3¶6VÁFW'–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÁvñFW∑vñGFÉ£S∂÷&vñ„£gÇ–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÁ6V7FñˆÁ∂&˜&FW"◊F˜£Ç6ˆ∆ñBf"Ç“◊Ví÷&˜&FW"ì∑FFñÊr◊F˜£#É∂÷&vñ‚◊F˜£#'á–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÁv˜&∑76W∑FFñÊs£3É∂÷ñ‚◊vñGFÉ£–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÊ6Áf2÷ÜVFñÊw∂Fó7∆ì¶f∆WÉ∂ßW7Fñgí÷6ˆÁFVÁCß76R÷&WGvVV„∂∆ñv‚÷óFV◊3¶VÊC∂v£'É∂÷&vñ„£WÇ#Gá–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÊ6Áf2÷ÜVFñÊrÉ'∂fˆÁB◊6ó¶S£#'É∂fˆÁB◊vVñváC£S∂∆WGFW"◊76ñÊs¢“„Wá–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÊ6Áf2÷ÜVFñÊr7Á∂fˆÁB◊6ó¶S£É∑vÜóFR◊76S¶Ê˜w&∂6ˆ∆˜#ßf"Ç“◊Ví÷◊WFVBó–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÊ&ˆ&G∑˜6óFñˆ„ß&V∆FófS∂7V7B◊&FñÛ£bÛì∂&6∂w&˜VÊCß&WVFñÊr÷6ˆÊñ2÷w&FñVÁBÇ6SFSñS"#RR¬6cvcñcBSRíÛ#Ç#É∂&˜Ç◊6ÜF˜s£'ÇCWÇ6ˆ∆˜"÷÷óÇÜñ‚7&v"«f"Ç“◊Ví÷fríÇR«G&Á7&VÁBì∂˜WF∆ñÊS¶ÊˆÊS∑F˜V6Ç÷7Fñˆ„¶ÊˆÊW–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÊ&ˆ&B7fw∑vñGFÉ£S∂ÜVñváC£S∂Fó7∆ì¶&∆ˆ6≥∑W6W"◊6V∆V7C¶ÊˆÊW–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÊ&ˆ&Bu∂FF÷∆ñW%◊∂7W'6˜#¶÷˜fW–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÊ&ˆ&BÁ6V∆V7FñˆÁ∑ˆñÁFW"÷WfVÁG3¶ÊˆÊW–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÊ&ˆ&BÊÜÊF∆W∑ˆñÁFW"÷WfVÁG3¶∆√∂7W'6˜#¶Áw6R◊&W6ó¶W–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÊ6Áf2÷fˆ˜FW'∂Fó7∆ì¶f∆WÉ∂ßW7Fñgí÷6ˆÁFVÁCß76R÷&WGvVV„∂v£É∂fˆÁB◊6ó¶S£É∂∆ñÊR÷ÜVñváC£„S∂6ˆ∆˜#ßf"Ç“◊Ví÷◊WFVBì∂÷&vñ„£gÇ–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÊ6Áf2◊6WGFñÊw7∂Fó7∆ì¶f∆WÉ∂f∆WÇ◊w&ßw&∂v£áÉ∂∆ñv‚÷óFV◊3¶6VÁFW#∂&˜&FW"◊F˜£Ç6ˆ∆ñBf"Ç“◊Ví÷&˜&FW"ì∑FFñÊr◊F˜£#GÉ∂÷&vñ‚◊F˜£3á–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÊ6Áf2◊6WGFñÊw2∆&V«∂÷&vñ„£∂÷Ç◊vñGFÉ£sgá–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÊ6Áf2◊6WGFñÊw2ñÁWE∑GóS÷6ˆ∆˜%◊∑vñGFÉ£CWá–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÊ6Áf2◊6WGFñÊw2ñÁWE∑GóS÷ÁV÷&W%◊∑vñGFÉ£cáá–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÊ6Áf2◊6WGFñÊw2Ê6ÜV6∑∂÷Ç◊vñGFÉ¶ÊˆÊW–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÊ∆ñW'7∂÷Ç÷ÜVñváC£#CÉ∂˜fW&f∆˜s¶WFÛ∂÷&vñ‚÷&˜GFˆ”£'á–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÊ∆ñW'2'WGFˆÁ∑vñGFÉ£S∂ßW7Fñgí÷6ˆÁFVÁCß76R÷&WGvVV„∂÷&vñ‚÷&˜GFˆ”£WÉ∑FWáB÷∆ñv„¶∆VgG–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÊ∆ñW'26÷∆«∂6ˆ∆˜#ßf"Ç“◊Ví÷◊WFVBì∂fˆÁB◊6ó¶S£óá–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“í˜WGWG∂f∆ˆCß&ñváC∂6ˆ∆˜#ßf"Ç“◊Ví÷66VÁBó–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÊñÁ7V7F˜"É'∂fˆÁB◊6ó¶S£GÉ∂÷&vñ‚÷&˜GFˆ”£#á–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íFñ∆ˆw∂&˜&FW#£Ç6ˆ∆ñBf"Ç“◊Ví÷&˜&FW"ì∂&˜&FW"◊&FóW3£GÉ∂÷Ç◊vñGFÉ£CÉÉ∑FFñÊs£3É∂6ˆ∆˜#ßf"Ç“◊Ví÷fró–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íFñ∆ˆs£¶&6∂G&˜∂&6∂w&˜VÊC¶6ˆ∆˜"÷÷óÇÜñ‚7&v"«f"Ç“◊Ví÷&rícR«G&Á7&VÁBó–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íFñ∆ˆrFWáF&V∂÷Ç◊vñGFÉ£S∑v˜&B÷'&V≥¶'&V≤÷∆«–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“í6W'&˜"◊FWáG∑vÜóFR◊76Sß&R◊w&∂∆ñÊR÷ÜVñváC£„á–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“í76ÜV∆b÷Fñ∆ˆr√ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“í6&6ScB÷Fñ∆ˆw∑vñGFÉ¶÷ñ‚ÉcÇ√ì'grì∂÷Ç◊vñGFÉ£cá–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÁ6ÜV∆b÷7FñˆÁ7∂Fó7∆ì¶f∆WÉ∂v£É∂÷&vñ„£'Ç–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÁ6ÜV∆b÷∆ó7G∂÷Ç÷ÜVñváC£3#É∂˜fW&f∆˜r◊ì¶WFÛ∂÷&vñ„£WÇ∂Fó7∆ì¶f∆WÉ∂f∆WÇ÷Fó&V7Fñˆ„¶6ˆ«V÷„∂v£á–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÁ6ÜV∆b÷6&G∂Fó7∆ì¶f∆WÉ∂∆ñv‚÷óFV◊3¶6VÁFW#∂ßW7Fñgí÷6ˆÁFVÁCß76R÷&WGvVV„∂&6∂w&˜VÊCßf"Ç“◊Ví◊ÊV¬ì∂&˜&FW#£Ç6ˆ∆ñBf"Ç“◊Ví÷&˜&FW"ì∂&˜&FW"◊&FóW3£áÉ∑FFñÊs£ÇGÉ∂v£'á–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÁ6ÜV∆b÷6&B÷ñÊf˜∂Fó7∆ì¶f∆WÉ∂∆ñv‚÷óFV◊3¶6VÁFW#∂v£'É∂˜fW&f∆˜s¶ÜñFFVÁ–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÁ6ÜV∆b◊FáV÷'∑vñGFÉ£CáÉ∂ÜVñváC£CáÉ∂ˆ&¶V7B÷fóC¶6ˆÁFñ„∂&6∂w&˜VÊCß&WVFñÊr÷6ˆÊñ2÷w&FñVÁBÇ6SFSñS"#RR¬6cvcñcBSRíÛÇÉ∂&˜&FW#£Ç6ˆ∆ñBf"Ç“◊Ví÷&˜&FW"ì∂&˜&FW"◊&FóW3£GÉ∂f∆WÇ◊6á&ñÊ≥£–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÁ6ÜV∆b÷FWFñ«7∂fˆÁB◊6ó¶S£É∂˜fW&f∆˜s¶ÜñFFVÁ–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÁ6ÜV∆b÷FWFñ«27G&ˆÊw∂Fó7∆ì¶&∆ˆ6≥∂fˆÁB◊6ó¶S£'É∂6ˆ∆˜#ßf"Ç“◊Ví÷frì∑vÜóFR◊76S¶Ê˜w&∂˜fW&f∆˜s¶ÜñFFV„∑FWáB÷˜fW&f∆˜s¶V∆∆ó6ó7–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÁ6ÜV∆b÷FWFñ«27Á∂6ˆ∆˜#ßf"Ç“◊Ví÷◊WFVBó–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÁ6ÜV∆b÷6&B÷7FñˆÁ7∂Fó7∆ì¶f∆WÉ∂v£gÉ∂f∆WÇ◊6á&ñÊ≥£–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“í6&6ScB◊FWáG∂fˆÁC£Çf"Ç“◊Ví÷fˆÁB÷÷ˆÊÚì∑&W6ó¶SßfW'Fñ6«–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“í6&6ScB÷Fñ∆ˆrf˜&◊∂Fó7∆ì¶ñÊ∆ñÊW–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“í6&6ScB÷Fñ∆ˆr∂fˆÁB◊6ó¶S£'É∂∆ñÊR÷ÜVñváC£„á–§÷VFñÊ˜B∆¬ÊBÜ÷Ç◊vñGFÉ£#Çó≥ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÁv˜&∑76W∑FFñÊs£CGá◊–§÷VFñÜ÷Ç◊vñGFÉ£#Çó≥ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“í÷ñÁ∂w&ñB◊FV◊∆FR÷6ˆ«V÷Á3£#Ç÷ñÊ÷ÇÉ√g"ó”ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÊñÁ7V7F˜'∂w&ñB÷6ˆ«V÷„£Ú”∂Fó7∆ì¶w&ñC∂w&ñB◊FV◊∆FR÷6ˆ«V÷Á3£g"g"g#∂v£#á”ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÊñÁ7V7F˜#‚ÊWñV'&˜w∂Fó7∆ì¶ÊˆÊW”ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÊñÁ7V7F˜#‚Á6V7FñˆÁ∂÷&vñ„£∂&˜&FW#£∑FFñÊs£”ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÁv˜&∑76W∑FFñÊs£#'á◊–§÷VFñÜ÷Ç◊vñGFÉ£cÇó≥ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“í÷ñÁ∂Fó7∆ì¶f∆WÉ∂f∆WÇ÷Fó&V7Fñˆ„¶6ˆ«V÷Á”ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÁv˜&∑76W∂˜&FW#¢”∑FFñÊs£áá”ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÊ6Áf2÷ÜVFñÊrÉ'∂fˆÁB◊6ó¶S£wá”ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÊ6Áf2÷ÜVFñÊw∂÷&vñ‚÷&˜GFˆ”£gá”ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÊ6Áf2÷fˆ˜FW'∂Fó7∆ì¶&∆ˆ6∑”ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÊ6Áf2÷fˆ˜FW"7Á∂Fó7∆ì¶&∆ˆ6≥∂÷&vñ„£WÇ”ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÁFˆˆ«7∂Fó7∆ì¶&∆ˆ6∑”ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÁFˆˆ«2É√ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÁFˆˆ«3‚ÊÜñÁG∂Fó7∆ì¶ÊˆÊW”ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÁFˆˆ«3‚ÁVí◊Fˆˆ∆&'∂÷&vñ„£áÇ”ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÊñÁ7V7F˜'∂Fó7∆ì¶&∆ˆ6∑”ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÊñÁ7V7F˜#‚Á6V7FñˆÁ∂÷&vñ‚◊F˜£#á”ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÊ6Áf2◊6WGFñÊw7∂÷&vñ‚◊F˜£#É∑FFñÊr◊F˜£Wá”ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÊ&ˆ&G∑vñGFÉ£W”ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“í6ñFW∑FFñÊs£áá”ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“íÁFˆˆ«3‚Á6V7FñˆÁ∂÷&vñ‚◊F˜£Wá◊–†£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“í7óÜV¬÷VFóF˜"Áv˜&∑76W∂Fó7∆ì¶&∆ˆ6≥∑FFñÊs£–£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“í7óÜV¬÷VFóF˜"6w&ñG∑vñGFÉ¶÷ñ‚ÉR√3#Çì∂ÜVñváC¶WFÛ∂ñ÷vR◊&VÊFW&ñÊsßóÜV∆FVC∂7W'6˜#¶7&˜76Üó'–†¢Ú¢	˘+≤(xB	˘;‚V÷ˆ¶íf6RÜ6ˆÁG&ˆ¬vóFÇFF◊Ví◊v˜&Bíó2&VBB#Ç¬Ê˜BBFÜR7GVFñÚw26÷∆¬FWáB6ó¶S≤Fˆˆ∆&"w2&RóG2˜v‚áFˆˆ∆&"Ê772í¢£ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“í'WGFˆÂ∂FF◊Ví◊v˜&E”ßvÜW&RÉ¶Ê˜BÇÁVí◊Fˆˆ∆&"◊&˜s‚¢íí√ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“í7V÷÷'ï∂FF◊Ví◊v˜&E“√ßvÜW&RÖ∂FF◊vW„“'7GVFñÚ%“í∆&V≈∂FF◊Ví◊v˜&E◊∂fˆÁB◊6ó¶S£#É∂∆ñÊR÷ÜVñváC£–†¢Ú¢	˘;ﬁ˚àÚFÜRˆÊR6∆ñFRVFóF˜"áÜˆÊR÷fó'7B¬FÜR6÷RvRˆ‚2ì¢FÜR6∆ñFRó2ñÊÊVBˆ‚F˜Öï6óñÂvT&ˆÚw2ÁVí◊7FvRíÊBFÜRV÷ˆ¶í6ˆÁG&ˆ«267&ˆ∆¬VÊFW"óBÜ∆ÊG66S¢&W6ñFRóBí¢¶&ˆGìßvÜW&RÖ∂FF◊vW„“'6∆ñFW2%“ó∂÷&vñ„£∂&6∂w&˜VÊCßf"Ç“◊Ví÷&ró–£ßvÜW&RÖ∂FF◊vW„“'6∆ñFW2%“íñÁWE∑GóS÷fñ∆U◊∂Fó7∆ì¶ÊˆÊW–£ßvÜW&RÖ∂FF◊vW„“'6∆ñFW2%“íÊ'WGFˆÁ∂Fó7∆ì¶ñÊ∆ñÊR÷f∆WÉ∂∆ñv‚÷óFV◊3¶6VÁFW#∂ßW7Fñgí÷6ˆÁFVÁC¶6VÁFW#∂&˜Ç◊6ó¶ñÊs¶&˜&FW"÷&˜É∂7W'6˜#ßˆñÁFW#∑FWáB÷FV6˜&Fñˆ„¶ÊˆÊS∂&6∂w&˜VÊCßf"Ç“◊Ví◊ÊV¬ì∂6ˆ∆˜#ßf"Ç“◊Ví÷frì∂&˜&FW#£Ç6ˆ∆ñBf"Ç“◊Ví÷&˜&FW"ì∂&˜&FW"◊&FóW3ßf"Ç“◊Ví◊&FóW2ó–£ßvÜW&RÖ∂FF◊vW„“'6∆ñFW2%“íÁ6∆ñFW7∂Fó7∆ì¶f∆WÉ∂f∆WÇ÷Fó&V7Fñˆ„¶6ˆ«V÷„∂ÜVñváC£GfÉ∂÷Ç◊vñGFÉ£ìcÉ∂÷&vñ„£WF˜–£ßvÜW&RÖ∂FF◊vW„“'6∆ñFW2%“íÁVí◊7FvW∂&6∂w&˜VÊC¢6ffc∂&˜&FW#£∂&˜Ç◊6ÜF˜s£áÇ#GÇ&v&É√√¬„bì∑F˜V6Ç÷7Fñˆ„¶ÊˆÊS∑W6W"◊6V∆V7C¶ÊˆÊS≤◊vV&∂óB◊W6W"◊6V∆V7C¶ÊˆÊS≤◊vV&∂óB◊F˜V6Ç÷6∆∆˜WC¶ÊˆÊW–£ßvÜW&RÖ∂FF◊vW„“'6∆ñFW2%“íÁ6∆ñFW2◊7fr7fw∑˜6óFñˆ„¶'6ˆ«WFS∂ñÁ6WC£∑vñGFÉ£S∂ÜVñváC£S∂Fó7∆ì¶&∆ˆ6∑–£ßvÜW&RÖ∂FF◊vW„“'6∆ñFW2%“íÁ6∆ñFW2◊ñ6∑∑˜6óFñˆ„¶'6ˆ«WFS∂&˜Ç◊6ó¶ñÊs¶&˜&FW"÷&˜É∂&˜&FW#£'ÇF6ÜVBf"Ç“◊Ví÷66VÁBì∑ˆñÁFW"÷WfVÁG3¶ÊˆÊW–£ßvÜW&RÖ∂FF◊vW„“'6∆ñFW2%“íÁ6∆ñFW2◊ñ6µ∂ÜñFFVÂ“√ßvÜW&RÖ∂FF◊vW„“'6∆ñFW2%“íÁ6∆ñFW2÷VFóE∂ÜñFFVÂ◊∂Fó7∆ì¶ÊˆÊW–£ßvÜW&RÖ∂FF◊vW„“'6∆ñFW2%“íÁ6∆ñFW2÷w&ó∑˜6óFñˆ„¶'6ˆ«WFS∑&ñváC¢”gÉ∂&˜GFˆ”¢”gÉ∑vñGFÉ£3'É∂ÜVñváC£3'É∂Fó7∆ì¶w&ñC∑∆6R÷óFV◊3¶6VÁFW#∂&˜&FW"◊&FóW3£SS∂&6∂w&˜VÊCßf"Ç“◊Ví÷66VÁBì∂6ˆ∆˜#ßf"Ç“◊Ví÷&rì∂fˆÁB◊6ó¶S£gÉ∑ˆñÁFW"÷WfVÁG3¶WFÛ∑F˜V6Ç÷7Fñˆ„¶ÊˆÊW–£ßvÜW&RÖ∂FF◊vW„“'6∆ñFW2%“íÁ6∆ñFW2÷VFóG∂f∆WÉ£S∂&˜Ç◊6ó¶ñÊs¶&˜&FW"÷&˜É∂÷&vñ„£∂÷ñ‚÷ÜVñváC£ÉáÉ∑FFñÊs£áÉ∂fˆÁB◊6ó¶S£gÉ∂∆ñÊR÷ÜVñváC£„S∂&˜&FW#£'Ç6ˆ∆ñBf"Ç“◊Ví÷66VÁBì∑&W6ó¶SßfW'Fñ6«–£ßvÜW&RÖ∂FF◊vW„“'6∆ñFW2%“íÁ6∆ñFW2÷FV6∑∂f∆WÉ£∂÷ñ‚÷ÜVñváC£∂˜fW&f∆˜s¶WFÛ∂Fó7∆ì¶f∆WÉ∂f∆WÇ◊w&ßw&∂∆ñv‚÷óFV◊3¶f∆WÇ◊7F'C∂∆ñv‚÷6ˆÁFVÁC¶f∆WÇ◊7F'C∂v£gÉ∑FFñÊs£gá–£ßvÜW&RÖ∂FF◊vW„“'6∆ñFW2%“íÁ6∆ñFW2◊Fˆˆ«7∂f∆WÉ£3#áÉ∂÷ñ‚◊vñGFÉ£–£ßvÜW&RÖ∂FF◊vW„“'6∆ñFW2%“íÁ6∆ñFW2◊7FGW7∂f∆WÉ£#áÉ∂÷&vñ„£∂∆ñv‚◊6V∆c¶6VÁFW#∂÷ñ‚÷ÜVñváC£#GÉ∂fˆÁB◊6ó¶S£gÉ∂˜fW&f∆˜r◊w&¶ÁóvÜW&W–£ßvÜW&RÖ∂FF◊vW„“'6∆ñFW2%“íÁ6∆ñFW2◊7FGW5∂FF÷W'&˜#◊G'VU◊∂6ˆ∆˜#ßf"Ç“◊Ví÷FÊvW"ó–§÷VFñÜ˜&ñVÁFFñˆ„¶∆ÊG66RíÊBÜ÷Ç÷ÜVñváC£ScÇí∆Ê˜B∆¬ÊBÜ÷Ç◊vñGFÉ£ìcÇó≥ßvÜW&RÖ∂FF◊vW„“'6∆ñFW2%“íÁ6∆ñFW7∂f∆WÇ÷Fó&V7Fñˆ„ß&˜s∂÷Ç◊vñGFÉ¶ÊˆÊW”ßvÜW&RÖ∂FF◊vW„“'6∆ñFW2%“íÁVí◊7FvW∂÷Ç◊vñGFÉ£s'gs≤“◊Ví◊7FvR◊&ˆˆ”£Gfá”ßvÜW&RÖ∂FF◊vW„“'6∆ñFW2%“íÁ6∆ñFW2÷FV6∑∂f∆WÇ÷Fó&V7Fñˆ„¶6ˆ«V÷„∂f∆WÇ◊w&¶Ê˜w&”ßvÜW&RÖ∂FF◊vW„“'6∆ñFW2%“íÁ6∆ñFW2◊Fˆˆ«2√ßvÜW&RÖ∂FF◊vW„“'6∆ñFW2%“íÁ6∆ñFW2◊7FGW7∂f∆WÉ¶ÊˆÊW◊–§÷VFñÊ˜B∆¬ÊBÜ÷Ç◊vñGFÉ£ìcÇó≥ßvÜW&RÖ∂FF◊vW„“'6∆ñFW2%“íÁVí◊7FvW∂÷Ç◊vñGFÉ¶6∆2Égr“3sgÇó◊–¢"" †††¢2“““∂WBÜV«W'3¢vÜóFW76R7G&óÜ6ˆ˜&FñÊFW2í¬UDb”b∆VÊwFÇÜñ÷vW7GVFñÚí¬6W76ñˆÂˆ6∆ó˜6fRÜ6á&ˆ÷Rí“““““““““““““““““““““““–¶FVb˜6ÜV∆e˜7G&óáFWáC¢7G"í”‚7G#†¢""%7G&óˆÊR∆VFñÊr$Ù“¬FÜV‚VÊñ6ˆFRvÜóFW76RávÜB7G"Á7G&óÊB¶f67&óBw2G&ñ÷6Ü&R¬«W2R≥ÉRÊBFÜRfñ∆R6W&F˜'2í‚"" ¢&WGW&‚áFWáE≥•“ñbFWáBÁ7F'G7vóFÇÇ%«VfVfb"íV«6RFWáBíÁ7G&óÇ"«E∆Â«%∆e«e«É5«ÉE«ÉU«Ée«ÉÉU«Ü®(((.(>(N(^(b ¢.(~(é(û(Æ(
é(
û(
˛(˛8"ê††•4U54îÙÂÙ4ƒïÙ‘ÖÙTÂE$îU2“3 •4U54îÙÂÙ4ƒïÙ‘ÖÙ4Ñ%2“Û ††¶FVbWFceˆ∆VÊwFÇáFWáC¢7G"í”‚ñÁC†¢""%FÜR∆VÊwFÇ¶f67&óBÊBF'BvófR7G&ñÊs¢UDb”b6ˆFRVÊóG2Ü‚V÷ˆ¶í6˜VÁG2"í‚"" ¢&WGW&‚∆V‚áFWáBÊVÊ6ˆFRÇ'WFb”b÷∆R"¬'7W'&ˆvFW72"ííÚÚ ††¶FVb6W76ñˆÂˆ6∆ó˜6fRÜVÁG&ñW3¢∆ó7E∑7G%“¬FWáC¢7G"¬ÊˆÊRí”‚GW∆U∂∆ó7E∑7G%“¬7G%”†¢""%6fR6˜ñVBFWáC¢ÜVÁG&ñW2¬˜WF6ˆ÷RñvóFÇ˜WF6ˆ÷R6fVF¬ÊıFWáFÜÊ˜FÜñÊrFÚ&VBí˜"FˆÙ∆&vVÜ˜fW"√VÊóG2í‚&WVFVBFWáB÷˜fW2FÚFÜRg&ˆÁ@¢ñÁ7FVBˆb&VñÊr∆ó7FVBGvñ6R¬ÊBB÷˜7B3VÁG&ñW2&R∂WB‚"" ¢ñbÊ˜BFWáC†¢&WGW&‚∆ó7BÜVÁG&ñW2í¬&ÊıFWáB ¢ñbWFceˆ∆VÊwFÇáFWáBí‚4U54îÙÂÙ4ƒïÙ‘ÖÙ4Ñ%3†¢&WGW&‚∆ó7BÜVÁG&ñW2í¬'FˆÙ∆&vR ¢&WGW&‚∑FWáB¬¢ÜRf˜"Rñ‚VÁG&ñW2ñbR“FWáBï’≥•4U54îÙÂÙ4ƒïÙ‘ÖÙTÂE$îU5“¬'6fVB ††•Ù555≤&Fˆ˜"Ê772%““Ç$∆ñW"6ˆ◊ˆÊVÁG7≤ÁVí÷Fˆ˜"∆&V«∂Fó7∆ì¶&∆ˆ6≥∂÷&vñ„£áÇGá“ÁVí÷Fˆ˜"◊&˜w∂Fó7∆ì¶f∆WÉ∂f∆WÇ◊w&ßw&∂∆ñv‚÷óFV◊3¶6VÁFW#∂v£áá“ ¢"ÁVí÷Fˆ˜"◊&˜rÁVí÷ñÁWG∂f∆WÉ£#SgÉ∂÷ñ‚◊vñGFÉ£“ÁVí÷Fˆ˜#‚ÁVí÷ñÁWG∑vñGFÉ£S∂&˜Ç◊6ó¶ñÊs¶&˜&FW"÷&˜á“ ¢"ÁVí÷Fˆ˜"◊Fá∂÷&vñ„£áÇ∑FFñÊr÷∆VgC£#Gá“ÁVí÷Fˆ˜"◊FÇ∂˜fW&f∆˜r◊w&¶ÁóvÜW&W“ ¢2Fˆ˜%ˆáF÷¬Ü6ˆ◊7C’G'VRì¢FÜRV∆¬÷F˜v‚∆ˆÊR¬ˆÊRSgÇ&˜s≤óG2Ê÷Ró2&VB¬Ê˜BG&v‡¢"ÁVí÷Fˆ˜"÷fˆ˜BÁVí÷6á&ˆ÷R÷ñ6ˆÁ∂Fó7∆ì¶&∆ˆ6≥∂f∆WÉ¶ÊˆÊS∑fW'Fñ6¬÷∆ñv„¶÷ñFF∆W“ ¢"ÁVí÷Fˆ˜"÷6ˆ◊7G∂Fó7∆ì¶f∆WÉ∂∆ñv‚÷óFV◊3¶6VÁFW#∂v£áÉ∂&˜Ç◊6ó¶ñÊs¶&˜&FW"÷&˜É∂÷ñ‚÷ÜVñváC£SgÉ∑FFñÊs£áá“ ¢"ÁVí÷Fˆ˜"ÁVí÷Fˆ˜"÷6ˆ◊7B∆&V«∂Fó7∆ì¶ñÊ∆ñÊR÷f∆WÉ∂÷&vñ„£∂fˆÁB◊6ó¶S£„#W&V”∂∆ñÊR÷ÜVñváC£“ ¢"ÁVí÷Fˆ˜"÷6ˆ◊7BÁVí÷ñÁWG∂f∆WÉ£WFÛ∂÷ñ‚◊vñGFÉ£∂÷Ç◊vñGFÉ£3ÉGÉ∂÷ñ‚÷ÜVñváC£CÉ∂&˜Ç◊6ó¶ñÊs¶&˜&FW"÷&˜á“ ¢" ¢2Fˆ˜%ˆáF÷¬Üfˆ˜C’G'VRì¢FÜB&˜r2FÜRvRw2fˆ˜B¬FÜV‚óG2∆ñÊ∑2ÊB	˘:bFÜRvRw26ó¶P¢26Ü˜'BvS¢FÜR&ˆGí&V6ÜW2FÜRvñÊF˜rw2fˆ˜BÊBF˜∂VW2FÜR&˜rÉSgÇ≤óG2∆ñÊRíFÜW&R¬ˆfbFÜR6á&ˆ÷Rw2	˘y.˚àÚ(∫¢&&ˆGì¶Ü2É‚ÁVí÷Fˆ˜"÷fˆ˜Bó∂÷ñ‚÷ÜVñváC£Gfá“ ¢"ÁVí÷Fˆ˜"÷fˆ˜G∑˜6óFñˆ„ß7Fñ6∑ì∑F˜¶6∆2ÉGfÇ“SgÇ“Çì∂&˜GFˆ”£∑¢÷ñÊFWÉ£3#∂Fó7∆ì¶f∆WÉ∂∆ñv‚÷óFV◊3¶6VÁFW#∂÷&vñ„£∑FFñÊs£∂&˜&FW"◊F˜£Ç6ˆ∆ñBf"Ç“◊Ví÷&˜&FW"ì≤ ¢&&6∂w&˜VÊCßf"Ç“◊Ví◊ÊV¬ì∂6ˆ∆˜#ßf"Ç“◊Ví÷frì∂fˆÁB÷f÷ñ«ìßf"Ç“◊Ví÷fˆÁBì∂fˆÁB◊6ó¶S£&V”∂∆ñÊR÷ÜVñváC£„W“ÁVí÷Fˆ˜"÷fˆ˜Bß∂&˜Ç◊6ó¶ñÊs¶&˜&FW"÷&˜á“ ¢"ÁVí÷Fˆ˜"÷fˆ˜BÁVí÷Fˆ˜'∂f∆WÉ£∂÷ñ‚◊vñGFÉ£∂÷&vñ„£∂&˜&FW#£∂&6∂w&˜VÊC¶ÊˆÊW“ ¢"ÁVí÷Fˆ˜"÷fˆ˜B6V∆V7G∂÷&vñ„£∑FFñÊs£áÉ∂fˆÁC¶ñÊÜW&óC∂6ˆ∆˜#ßf"Ç“◊Ví÷frì∂&6∂w&˜VÊCßf"Ç“◊Ví÷&rì∂&˜&FW#£Ç6ˆ∆ñBf"Ç“◊Ví÷&˜&FW"ì≤ ¢&&˜&FW"◊&FóW3ßf"Ç“◊Ví◊&FóW2ì∑FWáB÷˜fW&f∆˜s¶V∆∆ó6ó7“ ¢"ÁVí÷Fˆ˜"÷WáG&7∂Fó7∆ì¶f∆WÉ∂∆ñv‚÷óFV◊3¶6VÁFW#∂v£áÉ∂÷&vñ„£∑FFñÊs£áÉ∂fˆÁB◊6ó¶S¢„sW&V”∑vÜóFR◊76S¶Ê˜w&“ ¢"ÁVí÷Fˆ˜"÷WáG&2¬ÁVí÷Fˆ˜"÷6&B÷˜VÁ∂Fó7∆ì¶ñÊ∆ñÊR÷f∆WÉ∂∆ñv‚÷óFV◊3¶6VÁFW#∂ßW7Fñgí÷6ˆÁFVÁC¶6VÁFW#∑vñGFÉ£CÉ∂ÜVñváC£CÉ∂fˆÁB◊6ó¶S£„#W&V”≤ ¢'FWáB÷FV6˜&Fñˆ„¶ÊˆÊW“ÁVí÷Fˆ˜"÷6&B÷˜VÁ∑FFñÊs£∂&˜&FW#£∂&6∂w&˜VÊC¶ÊˆÊS∂6ˆ∆˜#¶ñÊÜW&óC∂fˆÁB÷f÷ñ«ì¶ñÊÜW&óC∂7W'6˜#ßˆñÁFW'“ ¢2	˘
bfˆ˜Bw26&Bá˜˜fW"ì¢vÜÚ÷FRFÜR6óFRÊBvÜW&RV«6RFÚfñÊBFÜV“¬˜fW"FÜRvRñ‚FÜRF˜∆ñW ¢"ÁVí÷Fˆ˜"÷6&G∂÷Ç÷ñÊ∆ñÊR◊6ó¶S¶÷ñ‚ÉCCáÇ∆6∆2Égr“3'Çíì∑FFñÊs£gÉ∂&˜&FW#£Ç6ˆ∆ñBf"Ç“◊Ví÷&˜&FW"ì∂&˜&FW"◊&FóW3ßf"Ç“◊Ví◊&FóW2ì≤ ¢&&6∂w&˜VÊCßf"Ç“◊Ví◊ÊV¬ì∂6ˆ∆˜#ßf"Ç“◊Ví÷frì∂fˆÁB÷f÷ñ«ìßf"Ç“◊Ví÷fˆÁBì∂∆ñÊR÷ÜVñváC£„W“ ¢"ÁVí÷Fˆ˜"÷6&B∂÷&vñ„£áá“ÁVí÷Fˆ˜"÷6&BV«∂Fó7∆ì¶f∆WÉ∂f∆WÇ◊w&ßw&∂v£áÉ∂÷&vñ„£∑FFñÊs£∂∆ó7B◊7Gñ∆S¶ÊˆÊW“ ¢$÷VFñÜ÷Ç◊vñGFÉ£cÇó≤ÁVí÷Fˆ˜"÷WáG&3¶Ü2Üì¶Ü2ÇÁVí÷Fˆ˜"◊6ó¶Ró∑˜6óFñˆ„ß&V∆FófS∑FFñÊr÷&˜GFˆ”£V”∂÷ñ‚÷ñÊ∆ñÊR◊6ó¶S£6á“ ¢"ÁVí÷Fˆ˜"÷WáG&3¶Ü2ÜíÁVí÷Fˆ˜"◊6ó¶W∑˜6óFñˆ„¶'6ˆ«WFS∂&˜GFˆ”£∂ñÁ6WB÷ñÊ∆ñÊR÷VÊC£∂ñÊ∆ñÊR◊6ó¶S¶÷Ç÷6ˆÁFVÁC∂÷ñ‚÷ñÊ∆ñÊR◊6ó¶S£S∑FWáB÷∆ñv„¶6VÁFW#∂∆ñÊR÷ÜVñváC£◊◊“"ê†¢2	˙{6á&ˆ÷UˆáF÷¬Çì¢FÜR6ÜVWBá∆ñ‚'V∆W3¢vRw2˜v‚∆&V«æ(
g“˜"FWFñ«7æ(
g“◊W7BÊ˜B&W6ÜRFÜR6á&ˆ÷RíÊBFÜR÷ˆGV∆R‡¢2WfW'í'V∆RvóG2f˜"ÁVí÷6á&ˆ÷RÉßvÜW&RFG2ÊÚ7V6ñfñ6óGíì¢FÜR6ÜVWBó2ñ‚'VÊF∆VEˆ772Çí¬ÊBv˜&∆Bw2˜v‚Ví◊v˜&∆B“¢'V∆W0¢2áFÜR˜'Ffˆ∆ñÚw2v˜&∆G2¬ñ‚∆ñW"í◊W7BÊ˜B&R˜WG&Ê∂VB'íFÜW6R∆ñ‚6˜ñW2‡•Ù555≤&6á&ˆ÷RÊ772%““Ä¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆E∂FF÷÷˜Fñˆ‚◊W6VE“ÁVí÷7F˜"√ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆E∂FF÷÷˜Fñˆ‚◊W6VE“ÁVí÷&ˆ&B◊'VÁ∂Êñ÷Fñˆ‚◊∆í◊7FFSßW6VBñ◊˜'FÁG“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí÷&ˆ&G∂Fó7∆ì¶f∆WÉ∂f∆WÇ◊w&ßw&∂∆ñv‚÷óFV◊3¶6VÁFW#∂v£GÇáÉ∑FFñÊs£GÇáÉ∂&˜&FW"÷&˜GFˆ”£Ç6ˆ∆ñBf"Ç“◊Ví÷&˜&FW"ì∂&6∂w&˜VÊCßf"Ç“◊Ví◊ÊV¬ì∂fˆÁB÷f÷ñ«ìßf"Ç“◊Ví÷fˆÁB÷÷ˆÊÚì∂fˆÁB◊6ó¶S¢„ÉW&V”∂˜fW&f∆˜s¶ÜñFFVÁ“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí÷&ˆ&C¶Ü2ÇÁVí÷&ˆ&B◊6Ü&VBó∂f∆WÇ◊w&ßw&”ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí÷&ˆ&B◊6Ü&VG∂f∆WÇ÷&6ó3£S∑vÜóFR◊76S¶Ê˜&÷√∂fˆÁB÷f÷ñ«ìßf"Ç“◊Ví÷fˆÁBì∂˜fW&f∆˜r◊w&¶ÁóvÜW&W“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí÷&ˆ&B◊6Ü&VBV«∂÷Ç÷ÜVñváC£G&V”∂˜fW&f∆˜s¶WF˜“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí÷&ˆ&B÷6∆ˆ6∑∑˜6óFñˆ„ß&V∆FófS∑¢÷ñÊFWÉ£∂f∆WÉ¶ÊˆÊS∑vÜóFR◊76S¶Ê˜w&∂&˜&FW#£Ç6ˆ∆ñBf"Ç“◊Ví÷66VÁBì∑FFñÊs£„W&V”∂&˜&FW"◊&FóW3ßf"Ç“◊Ví◊&FóW2ì∂&6∂w&˜VÊCßf"Ç“◊Ví◊ÊV¬ì∂fˆÁB◊f&ñÁB÷ÁV÷W&ñ3ßF'V∆"÷ÁV◊7“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí÷&ˆ&B÷6∆ˆ6≤≤ÁVí÷&ˆ&B◊G&6∑∂÷&vñ‚÷ñÊ∆ñÊR◊7F'C£áá“"2	˘[ˆÊRWáG&w&ñBVÊóB&Vf˜&RFÜR÷˜fñÊr¬fFVBFWá@¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí÷&ˆ&B◊G&6∑∂f∆WÉ£BG&V”∂÷ñ‚◊vñGFÉ£∂˜fW&f∆˜s¶ÜñFFV„∂6ˆÁFñ„ßñÁC∑vÜóFR◊76S¶Ê˜w&∑FFñÊr÷ñÊ∆ñÊS£gÉ≤"2	¯ ≤FÜRFñ6∂W"fFW2B&˜FÇVFvW2¬ÊWfW"7WB÷ñB◊v˜&BÇ3c#rê¢"◊vV&∂óB÷÷6≤÷ñ÷vS¶∆ñÊV"÷w&FñVÁBÉìFVr«G&Á7&VÁB¬3gÇ¬36∆2ÉR“gÇí«G&Á7&VÁBì≤"2	˘[óG2ñÁB7Fó2ñ‚óG2&˜É¢ÊWfW"˜fW"FÜR6∆ˆ6≤Ç3scê¢&÷6≤÷ñ÷vS¶∆ñÊV"÷w&FñVÁBÉìFVr«G&Á7&VÁB¬3gÇ¬36∆2ÉR“gÇí«G&Á7&VÁBó“ ¢2(˚é˚àÚ&ˆ&BFÜB7FÊG27Fñ∆¬é(˙˛˚àÚ¬˜"&VGV6VB÷˜Fñˆ‚í67&ˆ∆«26ñFWvó2ñÁ7FVB¬6ÚWfW'ív˜&BˆbóB6‚7Fñ∆¬&R&V@¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆E∂FF÷÷˜Fñˆ‚◊W6VE“ÁVí÷&ˆ&B◊G&6≤¬ÁVí÷6á&ˆ÷U∂FF÷÷˜Fñˆ‚◊W6VE“ÁVí÷&ˆ&B◊G&6∑∂˜fW&f∆˜r◊É¶WF˜“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí÷&ˆ&B◊'VÁ∂Fó7∆ì¶ñÊ∆ñÊR÷f∆WÉ∂Êñ÷Fñˆ„ßVí÷&ˆ&B◊67&ˆ∆¬#G2∆ñÊV"ñÊfñÊóFW”ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí÷&ˆ&B÷óFV◊∑FFñÊr◊&ñváC£7&V◊“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí÷&ˆ&B◊¶ˆÊW7∂Fó7∆ì¶f∆WÉ∂f∆WÇ◊w&ßw&∂v£'á”ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí÷&ˆ&B◊¶ˆÊW∂f∆WÉ¶ÊˆÊS∑vÜóFR◊76S¶Ê˜w&∂6ˆ∆˜#ßf"Ç“◊Ví÷◊WFVBó“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí÷&ˆ&B◊¶ˆÊR'∂6ˆ∆˜#ßf"Ç“◊Ví÷frì∂fˆÁB◊vVñváC£C∂fˆÁB◊f&ñÁB÷ÁV÷W&ñ3ßF'V∆"÷ÁV◊7“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí÷&ˆ&B◊7F◊∂÷&vñ‚◊&ñváC¢„#W&V”∂6ˆ∆˜#ßf"Ç“◊Ví÷◊WFVBì∂fˆÁB◊f&ñÁB÷ÁV÷W&ñ3ßF'V∆"÷ÁV◊7”ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí÷&ˆ&B÷vVvW∑vÜóFR◊76S¶Ê˜w&“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí÷&ˆ&B÷6V∆«7∂∆WGFW"◊76ñÊs¢„VV◊”ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí÷&ˆ&B◊7G∂fˆÁB◊f&ñÁB÷ÁV÷W&ñ3ßF'V∆"÷ÁV◊7”ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí÷&ˆ&B◊˜7G∂Fó7∆ì¶f∆WÉ∂v£GÉ∂f∆WÉ£7&V◊“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí÷&ˆ&B◊˜7BÁVí÷ñÁWG∂f∆WÉ£∂÷ñ‚◊vñGFÉ£∑vñGFÉ¶WFÛ∑FFñÊs¢„'&V“„W&V◊”ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí÷&ˆ&B◊˜7BÁVí÷'WGFˆÁ∑FFñÊs¢„'&V“„g&V◊“ ¢$∂Wñg&÷W2Ví÷&ˆ&B◊67&ˆ∆«∂g&ˆ◊∑G&Á6f˜&”ßG&Á6∆FUÇÉó◊F˜∑G&Á6f˜&”ßG&Á6∆FUÇÇ”SRó◊“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B◊6ñFW∂Fó7∆ì¶f∆WÉ∂f∆WÇ÷Fó&V7Fñˆ„¶6ˆ«V÷„∂v£áÉ∑FFñÊs£áÉ∑¢÷ñÊFWÉ£#∂&˜&FW"÷∆VgC£Ç6ˆ∆ñBf"Ç“◊Ví÷&˜&FW"ì∂&6∂w&˜VÊCßf"Ç“◊Ví◊ÊV¬ó“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷Rï∂FF◊Ví◊fñWr÷∆ˆFñÊu“ÁVí◊v˜&∆B◊6ñFR∂FF÷÷VÁS◊Fˆˆ≈◊∑fó6ñ&ñ∆óGì¶ÜñFFVÁ“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí÷6á&ˆ÷R÷ñ6ˆÁ∂Fó7∆ì¶&∆ˆ6≥∂f∆WÉ¶ÊˆÊS∑fW'Fñ6¬÷∆ñv„¶÷ñFF∆W“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B÷÷VÁU∂ÜñFFVÂ◊∂Fó7∆ì¶ÊˆÊW”ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B◊7˜G7∂Fó7∆ì¶&∆ˆ6∑“"2	˘y.˚àÚw2&˜w3¢v˜&∆Bˆ‚FÜRvRÜñFW2óG2˜v‚ÁVí◊v˜&∆B◊7˜G2W"f∆ˆ˜ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B÷÷VÁSÁ7V÷÷'ó∂Fó7∆ì¶f∆WÉ∂∆ñv‚÷óFV◊3¶6VÁFW#∂ßW7Fñgí÷6ˆÁFVÁC¶6VÁFW#∑vñGFÉ£CáÉ∂ÜVñváC£CáÉ∂&˜Ç◊6ó¶ñÊs¶&˜&FW"÷&˜É∂∆ó7B◊7Gñ∆S¶ÊˆÊS∂7W'6˜#ßˆñÁFW#∑W6W"◊6V∆V7C¶ÊˆÊS≤◊vV&∂óB◊W6W"◊6V∆V7C¶ÊˆÊS∂fˆÁB◊6ó¶S£„#W&V”∂∆ñÊR÷ÜVñváC£∂&˜&FW#£Ç6ˆ∆ñBf"Ç“◊Ví÷&˜&FW"ì∂&6∂w&˜VÊCßf"Ç“◊Ví÷&rì∂6ˆ∆˜#ßf"Ç“◊Ví÷frì∂&˜&FW"◊&FóW3ßf"Ç“◊Ví◊&FóW2ó“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B÷÷VÁSÁ7V÷÷'ì£¢◊vV&∂óB÷FWFñ«2÷÷&∂W'∂Fó7∆ì¶ÊˆÊW”ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B÷÷VÁU∂˜VÂ”Á7V÷÷'ó∂&6∂w&˜VÊCßf"Ç“◊Ví÷66VÁBì∂6ˆ∆˜#ßf"Ç“◊Ví÷&ró“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B÷Üˆ÷R√ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B◊Fˆˆ«∂Fó7∆ì¶f∆WÉ∂∆ñv‚÷óFV◊3¶6VÁFW#∂ßW7Fñgí÷6ˆÁFVÁC¶6VÁFW#∑vñGFÉ£CáÉ∂ÜVñváC£CáÉ∂&˜Ç◊6ó¶ñÊs¶&˜&FW"÷&˜É∑FWáB÷FV6˜&Fñˆ„¶ÊˆÊS∂6ˆ∆˜#ßf"Ç“◊Ví÷frì∂7W'6˜#ßˆñÁFW#∂fˆÁB◊6ó¶S£„#W&V”∂∆ñÊR÷ÜVñváC£∂&˜&FW#£Ç6ˆ∆ñBf"Ç“◊Ví÷&˜&FW"ì∂&6∂w&˜VÊCßf"Ç“◊Ví÷&rì∂&˜&FW"◊&FóW3ßf"Ç“◊Ví◊&FóW2ó“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B÷ÜVG∑˜6óFñˆ„ß&V∆FófS∑¢÷ñÊFWÉ£3∂Fó7∆ì¶f∆WÉ∂∆ñv‚÷óFV◊3¶6VÁFW#∂&˜&FW"÷&˜GFˆ”£Ç6ˆ∆ñBf"Ç“◊Ví÷&˜&FW"ì∂&6∂w&˜VÊCßf"Ç“◊Ví◊ÊV¬ó“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B÷ÜVBÁVí÷&ˆ&G∂f∆WÉ£∂÷ñ‚◊vñGFÉ£∂&˜&FW"÷&˜GFˆ”£”ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B÷ÜVBÁVí÷&ˆ&B◊G&6∑∂f∆WÉ£BG&V◊“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B◊Fˆˆ«7∂Fó7∆ì¶f∆WÉ∂f∆WÇ◊w&ßw&∂ßW7Fñgí÷6ˆÁFVÁC¶f∆WÇ÷VÊC∂v£áÉ∑FFñÊs£GÇáá“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B◊Fˆˆ«2ÁVí◊v˜&∆B÷Üˆ÷R√ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B◊Fˆˆ«2ÁVí◊v˜&∆B◊Fˆˆ¬√ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B◊Fˆˆ«2ÁVí◊v˜&∆B÷÷VÁSÁ7V÷÷'ó∑vñGFÉ£CÉ∂ÜVñváC£Cá“ ¢$÷VFñÜ÷Ç◊vñGFÉ£cÇó≥ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B÷ÜVG∂f∆WÇ◊w&ßw&”ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B÷ÜVBÁVí÷&ˆ&G∂f∆WÇ÷&6ó3£S∂&˜Ç◊6ó¶ñÊs¶&˜&FW"÷&˜á“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B÷ÜVBÁVí◊v˜&∆B◊Fˆˆ«7∑vñGFÉ£S∂&˜Ç◊6ó¶ñÊs¶&˜&FW"÷&˜á◊”ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B◊ÊV¬∂÷&vñ„£”ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B◊ÊV√Ê'WGFˆÁ∂÷ñ‚◊vñGFÉ£Cáá“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B◊ÊV¬'WGFˆÂ∂&ñ◊&W76VC◊G'VU◊∂&6∂w&˜VÊCßf"Ç“◊Ví÷66VÁBì∂6ˆ∆˜#ßf"Ç“◊Ví÷&ró“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí÷6á&ˆ÷R◊7V∆«∑vñGFÉ£W”ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí÷6á&ˆ÷R◊7V∆√Á7V÷÷'ó∂7W'6˜#ßˆñÁFW#∂÷ñ‚÷ÜVñváC£CÉ∂Fó7∆ì¶f∆WÉ∂∆ñv‚÷óFV◊3¶6VÁFW'“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí÷6á&ˆ÷R◊7V∆¬FWáF&V∑vñGFÉ£S∂÷ñ‚÷ÜVñváC£ìgÉ∂fˆÁB÷f÷ñ«ìßf"Ç“◊Ví÷fˆÁBì∂∆ñÊR÷ÜVñváC£„W“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí÷6á&ˆ÷R◊7V∆¬∂Fó7∆ì¶f∆WÉ∂f∆WÇ◊w&ßw&∂∆ñv‚÷óFV◊3¶6VÁFW#∂v£áá“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B◊Fˆˆ«2ÁVí◊v˜&∆B◊ÊV«∑F˜£S∑&ñváC£áÉ∑vñGFÉ¶÷ñ‚É3#Ç∆6∆2ÉR“gÇíì∂÷Ç÷ÜVñváC¶÷ñ‚ÉcfÇ√3ÉGÇó“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B◊6WGFñÊw2√ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B◊Fˆˆ«2ÁVí◊v˜&∆B◊ÊV«∂Fó7∆ì¶f∆WÉ∂f∆WÇ◊w&ßw&∂v£áá”ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B◊Fˆˆ«2ÁVí◊v˜&∆B◊ÊV≈∂ÜñFFVÂ◊∂Fó7∆ì¶ÊˆÊW“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B◊7F"√ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B÷&r◊&“√ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí÷6á&ˆ÷R÷6∆ó÷6˜ó∂f∆WÉ¶ÊˆÊS∂÷ñ‚◊vñGFÉ£CÉ∂÷ñ‚÷ÜVñváC£CÉ∂&˜&FW#£∂&6∂w&˜VÊC¶ÊˆÊS∂6ˆ∆˜#ßf"Ç“◊Ví÷66VÁBì∂fˆÁB◊6ó¶S£„#W&V”∂∆ñÊR÷ÜVñváC£∂7W'6˜#ßˆñÁFW#∂Fó7∆ì¶ÊˆÊW“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆E∂FF÷ß5“ÁVí◊v˜&∆B◊7F"√ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆E∂FF÷ß5“ÁVí◊v˜&∆B÷&r◊&◊∂Fó7∆ì¶ñÊ∆ñÊR÷f∆WÉ∂∆ñv‚÷óFV◊3¶6VÁFW#∂ßW7Fñgí÷6ˆÁFVÁC¶6VÁFW'“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B◊&˜w2∆ó∂Fó7∆ì¶f∆WÉ∂∆ñv‚÷óFV◊3¶6VÁFW'”ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B◊&˜w2∆ï∂ÜñFFVÂ◊∂Fó7∆ì¶ÊˆÊW”ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B◊&˜w2∆ìÊ∂f∆WÉ£∂÷ñ‚◊vñGFÉ£”ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B÷fg2√ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B÷&w∑vñGFÉ£W“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B÷fg3¶V◊Gí√ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B÷&s¶V◊Gó∂Fó7∆ì¶ÊˆÊW”ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B÷V◊Gó∂÷&vñ„£∑vñGFÉ£S∑FWáB÷∆ñv„¶6VÁFW#∂fˆÁB◊6ó¶S£„W&V”∂6ˆ∆˜#ßf"Ç“◊Ví÷◊WFVBó“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B÷V◊Gï∂FF÷fb÷V◊Gï◊∂fˆÁB◊6ó¶S£&V◊”ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B÷V◊Gï∂FF÷fb÷V◊Gï”Á7Â∂&ñ÷ÜñFFVÂ◊∂Fó7∆ì¶&∆ˆ6∑“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B◊ÊV√¶Ü2ÇÁVí◊v˜&∆B÷fg3¶Ê˜BÉ¶V◊Gíí¬ÁVí◊v˜&∆B÷&s¶Ê˜BÉ¶V◊GíííÁVí◊v˜&∆B÷V◊Gó∂Fó7∆ì¶ÊˆÊW“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B◊ÊV«∑˜6óFñˆ„¶'6ˆ«WFS∑F˜£áÉ∑&ñváC£s'É∑vñGFÉ¶÷ñ‚É3#Ç∆6∆2ÉR“ÉáÇíì∂÷Ç÷ÜVñváC¶6∆2ÉR“gÇì∂˜fW&f∆˜s¶WFÛ∂&˜Ç◊6ó¶ñÊs¶&˜&FW"÷&˜É∑FFñÊs£gÉ∂&˜&FW#£Ç6ˆ∆ñBf"Ç“◊Ví÷&˜&FW"ì∂&6∂w&˜VÊCßf"Ç“◊Ví◊ÊV¬ì∂6ˆ∆˜#ßf"Ç“◊Ví÷frì∂&˜&FW"◊&FóW3ßf"Ç“◊Ví◊&FóW2ì∂&˜Ç◊6ÜF˜s£áÇ#GÇ&v"ÉÚ„#Ró“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B◊ÊV¬É7∂÷&vñ„£áá”ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B◊ÊV¬'WGFˆÁ∂÷ñ‚÷ÜVñváC£Cá”ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B◊&˜w7∂∆ó7B◊7Gñ∆S¶ÊˆÊS∂÷&vñ„£∑FFñÊs£“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B◊&˜w2∂Fó7∆ì¶f∆WÉ∂∆ñv‚÷óFV◊3¶6VÁFW#∂v£áÉ∂÷ñ‚÷ÜVñváC£CÉ∑FFñÊs£áÉ∂6ˆ∆˜#¶ñÊÜW&óC∑FWáB÷FV6˜&Fñˆ„¶ÊˆÊS∂&˜&FW"◊&FóW3ßf"Ç“◊Ví◊&FóW2ó“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B◊7˜G2∆ï∂FF÷∆WfV√“s2u”Ê∑FFñÊr÷ñÊ∆ñÊR◊7F'C£gá”ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B◊7˜G2∆ï∂FF÷∆WfV√“sBu”Ê∑FFñÊr÷ñÊ∆ñÊR◊7F'C£3'á“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíßvÜW&RÇÁVí◊v˜&∆B◊&˜w2∆íìÊ'WGFˆ„¶Ê˜BÖ∂6∆75“ó∂Fó7∆ì¶f∆WÉ∂∆ñv‚÷óFV◊3¶6VÁFW#∂v£áÉ∂f∆WÉ£∂÷ñ‚◊vñGFÉ£∑vñGFÉ£S∂÷ñ‚÷ÜVñváC£CÉ∑FFñÊs£áÉ∂&˜&FW#£∂&˜&FW"◊&FóW3ßf"Ç“◊Ví◊&FóW2ì∂&6∂w&˜VÊC¶ÊˆÊS∂6ˆ∆˜#¶ñÊÜW&óC∂fˆÁC¶ñÊÜW&óC∑FWáB÷∆ñv„ß7F'C∂7W'6˜#ßˆñÁFW'“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíßvÜW&RÇÁVí◊v˜&∆B◊&˜w2∆íìÊ'WGFˆ„¶Ê˜BÖ∂6∆75“ì¶ó2É¶Ü˜fW"√¶fˆ7W2◊fó6ñ&∆Ró∂&6∂w&˜VÊCßf"Ç“◊Ví÷&ró“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí÷6á&ˆ÷R÷∆ˆG∂Fó7∆ì¶f∆WÉ∑˜6óFñˆ„ß&V∆FófS∂∆ñv‚÷óFV◊3¶6VÁFW#∂v£áÉ∂÷ñ‚÷ÜVñváC£CÉ∑FFñÊs£áÉ∂7W'6˜#ßˆñÁFW#∂&˜&FW"◊&FóW3ßf"Ç“◊Ví◊&FóW2ó“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí÷6á&ˆ÷R÷∆ˆCÊñÁWE∑GóS÷fñ∆U”¶Ê˜BÖ∂ÜñFFVÂ“ó∂Fó7∆ì¶&∆ˆ6≥∑˜6óFñˆ„¶'6ˆ«WFS∂ñÊ∆ñÊR◊6ó¶S£É∂&∆ˆ6≤◊6ó¶S£É∂÷ñ‚◊vñGFÉ£∂÷ñ‚÷ÜVñváC£∂÷&vñ„£∑FFñÊs£∂&˜&FW#£∂˜fW&f∆˜s¶ÜñFFV„∂6∆ó◊FÉ¶ñÁ6WBÉSRì∂˜6óGì£“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí÷6á&ˆ÷R÷∆ˆC¶fˆ7W2◊vóFÜñÁ∂˜WF∆ñÊS£'Ç6ˆ∆ñBf"Ç“◊Ví÷66VÁBì∂˜WF∆ñÊR÷ˆfg6WC¢”'á“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí÷6á&ˆ÷R÷∆ˆC¶Ü˜fW"√ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí÷6á&ˆ÷R÷∆ˆC¶fˆ7W2◊vóFÜñÁ∂&6∂w&˜VÊCßf"Ç“◊Ví÷&ró”ßvÜW&RÇÁVí÷6á&ˆ÷Rí∂FF◊6fR◊6ñE“√ßvÜW&RÇÁVí÷6á&ˆ÷Rí∂FF÷˜V‚◊6ñE“√ßvÜW&RÇÁVí÷6á&ˆ÷Rí∂FF÷6∆ó◊6ñE◊∂Fó7∆ì¶&∆ˆ6∑“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷Rí∂FF÷6∆ó÷ÜV∆E“∆ìÊ'WGFˆÁ∂Fó7∆ì¶&∆ˆ6≥∂˜fW&f∆˜s¶ÜñFFV„∑FWáB÷˜fW&f∆˜s¶V∆∆ó6ó3∑vÜóFR◊76S¶Ê˜w&∂∆ñÊR÷ÜVñváC£Cá“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B◊&˜w2¶Ü˜fW"√ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B◊&˜w2¶fˆ7W2◊fó6ñ&∆W∂&6∂w&˜VÊCßf"Ç“◊Ví÷&ró”ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B÷'&˜w∂f∆WÉ¶ÊˆÊS∑vñGFÉ£&V”∑FWáB÷∆ñv„¶6VÁFW'“ ¢$÷VFñá&VfW'2◊&VGV6VB÷÷˜Fñˆ„ß&VGV6Ró≥ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆Bß∑G&Á6óFñˆ„¶ÊˆÊRñ◊˜'FÁG”ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí÷7F˜"√ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí÷&ˆ&B◊'VÁ∂Êñ÷Fñˆ‚◊∆í◊7FFSßW6VBñ◊˜'FÁG”ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí÷&ˆ&B◊G&6∑∂˜fW&f∆˜r◊É¶WF˜◊“ ¢"ÁVí÷6á&ˆ÷W∑˜6óFñˆ„ß&V∆FófS∑¢÷ñÊFWÉ£3#∂÷&vñ„£∑FFñÊs£∂v£∂fˆÁB÷f÷ñ«ìßf"Ç“◊Ví÷fˆÁBì∂fˆÁB◊6ó¶S£&V”∂∆ñÊR÷ÜVñváC£„S∂6ˆ∆˜#ßf"Ç“◊Ví÷frì∑FWáB÷∆ñv„¶∆VgG“ ¢"ÁVí÷6á&ˆ÷R¬ÁVí÷6á&ˆ÷Rß∂&˜Ç◊6ó¶ñÊs¶&˜&FW"÷&˜á“ ¢"ÁVí÷6á&ˆ÷RÁVí◊v˜&∆B◊Fˆˆ«2¬ÁVí÷6á&ˆ÷RÁVí◊v˜&∆B÷÷VÁR¬ÁVí÷6á&ˆ÷RÁVí◊v˜&∆B◊&˜w2¬ÁVí÷6á&ˆ÷RÁVí◊v˜&∆B◊&˜w2∆ó∂÷&vñ„£∂&˜&FW#£∂&6∂w&˜VÊC¶ÊˆÊW“ ¢"ÁVí÷6á&ˆ÷RÁVí◊v˜&∆B÷÷VÁR¬ÁVí÷6á&ˆ÷RÁVí◊v˜&∆B◊&˜w2∆ó∑FFñÊs£“ÁVí÷6á&ˆ÷RÁVí◊v˜&∆B÷÷VÁSÁ7V÷÷'ó∂÷&vñ„£∑FFñÊs£“ ¢"ÁVí÷6á&ˆ÷U∂FF÷ß5“ÁVí◊v˜&∆B◊7F"¬ÁVí÷6á&ˆ÷U∂FF÷ß5“ÁVí÷6á&ˆ÷R÷6∆ó÷6˜ó∂Fó7∆ì¶ñÊ∆ñÊR÷f∆WÉ∂∆ñv‚÷óFV◊3¶6VÁFW#∂ßW7Fñgí÷6ˆÁFVÁC¶6VÁFW'“ ¢"ÁVí÷6á&ˆ÷U∂FF÷÷˜Fñˆ‚◊W6VE“ÁVí÷&ˆ&B◊'VÁ∂Êñ÷Fñˆ‚◊∆í◊7FFSßW6VBñ◊˜'FÁG“ ¢"ÁVí÷6á&ˆ÷RÁVí◊v˜&∆B◊ÊV«∑F˜£S∑&ñváC£áÉ∑vñGFÉ¶÷ñ‚É3#Ç∆6∆2ÉR“gÇíì∂÷Ç÷ÜVñváC¶÷ñ‚ÉcfÇ√3ÉGÇó“ ¢"ÁVí÷6á&ˆ÷R∂FF÷÷VÁS◊6WGFñÊw5’∂˜VÂ“ÁVí◊v˜&∆B◊ÊV«∑¢÷ñÊFWÉ£7“"2∂VWFÜR˜V‚6WGFñÊw2ÊV¬&˜fR6ñFR6ˆÁG&ˆ«0¢"ÁVí÷6á&ˆ÷RÁVí◊v˜&∆B◊&˜w2∂&ñ÷7W'&VÁE◊∂fˆÁB◊vVñváC£s“ ¢"ÁVí÷6á&ˆ÷RÁVí◊v˜&∆B◊ÊV√Ê'WGFˆÁ∂÷ñ‚◊vñGFÉ£CáÉ∂&˜&FW#£Ç6ˆ∆ñBf"Ç“◊Ví÷&˜&FW"ì∂&˜&FW"◊&FóW3ßf"Ç“◊Ví◊&FóW2ì∂&6∂w&˜VÊCßf"Ç“◊Ví÷&rì∂6ˆ∆˜#ßf"Ç“◊Ví÷frì∂fˆÁB◊6ó¶S£„#W&V”∂∆ñÊR÷ÜVñváC£∂7W'6˜#ßˆñÁFW'“ ¢"ÁVí÷6á&ˆ÷RÁVí◊v˜&∆B◊ÊV√Ê'WGFˆÂ∂&ñ◊&W76VC◊G'VU◊∂&6∂w&˜VÊCßf"Ç“◊Ví÷66VÁBì∂6ˆ∆˜#ßf"Ç“◊Ví÷&ró“ ¢"ÁVí÷6á&ˆ÷R∂FF÷÷VÁS÷÷˜&U“ÁVí◊v˜&∆B◊ÊV«∂Fó7∆ì¶f∆WÉ∂f∆WÇ◊w&ßw&∂v£áá“ ¢2	˘*¬FÜR6ÜC¢FÜR6Ü&VB&˜GFˆ“6ÜVWBá6ÜVWBÊ772íˆ‚ÜˆÊR¬óG2ÊV¬ÊÚ&˜ÇˆbóG2˜v„≤g&ˆ“ìcÇFÜRÊV¬ó26ˆ«V÷‚FÜB7Fó0¢2&W6ñFRFÜRvRÊBFÜR6ÜVWB∆ñW2f∆Bñ‚ó@¢"ÁVí÷6á&ˆ÷R∂FF÷÷VÁS÷6ÜE“ÁVí◊v˜&∆B◊ÊV«∂Fó7∆ì¶6ˆÁFVÁG7“ ¢"ÁVí÷6á&ˆ÷R∂FF÷÷VÁS÷6ÜE“ÁVí◊6ÜVWE∂˜VÂ◊∂Fó7∆ì¶f∆WÉ∂f∆WÇ÷Fó&V7Fñˆ„¶6ˆ«V÷„∂ÜVñváC¶÷ñ‚ÉÉWfÇ√cCÇì∂ÜVñváC¶÷ñ‚ÉÉVGfÇ√cCÇì∂˜fW&f∆˜s¶ÜñFFVÁ“ ¢"ÁVí÷6á&ˆ÷R∂FF÷÷VÁS÷6ÜE“ÁVí◊6ÜVWB÷&ˆGó∂f∆WÉ£∂÷ñ‚÷ÜVñváC£∂Fó7∆ì¶f∆WÉ∂f∆WÇ÷Fó&V7Fñˆ„¶6ˆ«V÷Á“ ¢"ÁVí÷6á&ˆ÷R∂FF÷÷VÁS÷6ÜE”Á7V÷÷'ó∑˜6óFñˆ„ß&V∆FófW“ ¢"ÁVí÷6á&ˆ÷R∂FF÷÷VÁS÷6ÜE”Á7V÷÷'ï∂FF÷÷&µ”¶Ê˜BÖ∂FF÷÷&≥“ru“ì£¶gFW'∂6ˆÁFVÁC¶GG"ÜFF÷÷&≤ì∑˜6óFñˆ„¶'6ˆ«WFS∑&ñváC£∂&˜GFˆ”£∂fˆÁB◊6ó¶S¢„sW&V”∂∆ñÊR÷ÜVñváC£“ ¢"ÁVí÷6á&ˆ÷R∂FF÷÷VÁS÷6ÜE“ÁVí÷6ÜG∂f∆WÉ£∂÷ñ‚÷ÜVñváC£“ÁVí÷6á&ˆ÷R∂FF÷÷VÁS÷6ÜE“ÁVí÷6ÜB÷∆ˆw∂f∆WÉ£∂ÜVñváC¶WFÛ∂÷ñ‚÷ÜVñváC£“ ¢"ÁVí÷6á&ˆ÷R∂FF÷÷VÁS÷6ÜE“ÁVí÷6ÜB÷f˜&◊∑˜6óFñˆ„ß7FFñ3∑FFñÊs£∂&6∂w&˜VÊC¶ÊˆÊW“ ¢"ÁVí÷6á&ˆ÷RÁVí◊v˜&∆B◊6ñFW∂f∆WÇ÷Fó&V7Fñˆ„ß&˜s∑FFñÊs£GÇáÇGÇ∂&˜&FW"÷∆VgC£∂&6∂w&˜VÊC¶ÊˆÊW“ ¢"ÁVí÷6á&ˆ÷RÁVí◊v˜&∆B◊6ñFRÁVí◊v˜&∆B÷÷VÁSÁ7V÷÷'í¬ÁVí÷6á&ˆ÷RÁVí◊v˜&∆B◊6ñFRÁVí◊v˜&∆B◊Fˆˆ«∑vñGFÉ£CÉ∂ÜVñváC£Cá“ ¢2∂VW˜FñˆÊ¬6ñFV&"7FñˆÁ2g&ˆ“7VVW¶ñÊrFÜR6Ü&VBÊfñvFñˆ‚ñÁFÚWáG&&˜w2‡¢$÷VFñÜ÷Ç◊vñGFÉ£cÇó≤ÁVí÷6á&ˆ÷RÁVí◊v˜&∆B◊Fˆˆ«7∑vñGFÉ¶WFÛ∂f∆WÉ£“ ¢"ÁVí÷6á&ˆ÷RÁVí◊v˜&∆B◊6ñFW∂f∆WÇ÷&6ó3£S∂f∆WÇ◊w&ßw&∂ßW7Fñgí÷6ˆÁFVÁC¶f∆WÇ÷VÊG◊“ ¢$÷VFñÊ˜B∆¬ÊBÜ÷Ç◊vñGFÉ£ìcÇó≤ÁVí÷6á&ˆ÷RÁVí◊v˜&∆B◊6ñFW∑˜6óFñˆ„¶fóÜVC∑&ñváC£∑F˜£SS∑G&Á6f˜&”ßG&Á6∆FUíÇ”SRì∂f∆WÇ÷Fó&V7Fñˆ„¶6ˆ«V÷„∑FFñÊs£áÉ∂&˜&FW#£Ç6ˆ∆ñBf"Ç“◊Ví÷&˜&FW"ì∂&˜&FW"◊&ñváC£∂&6∂w&˜VÊCßf"Ç“◊Ví◊ÊV¬ó“ ¢"ÁVí÷6á&ˆ÷RÁVí◊v˜&∆B◊6ñFRÁVí◊v˜&∆B÷÷VÁSÁ7V÷÷'í¬ÁVí÷6á&ˆ÷RÁVí◊v˜&∆B◊6ñFRÁVí◊v˜&∆B◊Fˆˆ«∑vñGFÉ£CáÉ∂ÜVñváC£Cáá“ ¢"ÁVí÷6á&ˆ÷RÁVí◊v˜&∆B◊Fˆˆ«2ÁVí◊v˜&∆B◊ÊV«∑&ñváC£s'á“"2ÜVFW"÷VÁRG&˜2&W6ñFRFÜR6ñFR&"¬Ê˜B˜fW"óG2V÷ˆ¶ê¢"ÁVí÷6á&ˆ÷RÁVí◊v˜&∆B◊6ñFRÁVí◊v˜&∆B◊ÊV«∑F˜£SS∑&ñváC£s'É∑G&Á6f˜&”ßG&Á6∆FUíÇ”SRì∑vñGFÉ¶÷ñ‚É3#Ç∆6∆2Égr“ÉáÇíì∂÷Ç÷ÜVñváC¶÷ñ‚ÉÉfÇ√CÉÇó“ ¢"ÁVí÷6á&ˆ÷R∂FF÷÷VÁS÷6ÜE“ÁVí◊v˜&∆B◊ÊV«∂Fó7∆ì¶f∆WÉ∂f∆WÇ÷Fó&V7Fñˆ„¶6ˆ«V÷„∑˜6óFñˆ„¶fóÜVC∑F˜¶WFÛ∂∆VgC¶WFÛ∑&ñváC£s'É∂&˜GFˆ”£áÉ≤ ¢'vñGFÉ¶÷ñ‚É3ÉGÇ∆6∆2Égr“ÉáÇíì∂ÜVñváC¶÷ñ‚ÉÉGfÇ√cCÇì∂÷Ç÷ÜVñváC¶ÊˆÊS∑FFñÊs£áÇáá“ ¢"ÁVí÷6á&ˆ÷R∂FF÷÷VÁS÷6ÜE“ÁVí◊6ÜVWE∂˜VÂ◊∑˜6óFñˆ„ß7FFñ3∂f∆WÉ£∂÷ñ‚÷ÜVñváC£∑vñGFÉ¶WFÛ∂÷Ç◊vñGFÉ¶ÊˆÊS∂ÜVñváC¶WFÛ∂÷Ç÷ÜVñváC¶ÊˆÊS∂÷&vñ„£∑FFñÊs£≤ ¢&&˜&FW#£∂&˜&FW"◊&FóW3£∂&6∂w&˜VÊC¶ÊˆÊS∂6ˆ∆˜#¶ñÊÜW&óG“ ¢"ÁVí÷6á&ˆ÷RÁVí◊v˜&∆B◊6ñFR∂FF÷÷VÁS÷6ÜE“ÁVí◊v˜&∆B◊ÊV«∑˜6óFñˆ„¶'6ˆ«WFS∑F˜£SS∂&˜GFˆ”¶WFÛ∂÷Ç÷ÜVñváC¶ÊˆÊW“ ¢'“ ¢2	˘IÇ)©û˚àÚw27vóF6ÜW2Ü&˜rvóFÇ&ˆ‚"ì¢7vóF6ÇÊ772w2G&6≤ñ‚FÜR6á&ˆ÷Rw2˜v‚66˜R¬CáÇ&˜rf˜"fñÊvW ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B◊7vóF6á∂Fó7∆ì¶ñÊ∆ñÊR÷f∆WÉ∂∆ñv‚÷óFV◊3¶6VÁFW#∂v£áÉ∂÷ñ‚÷ÜVñváC£CáÉ∂7W'6˜#ßˆñÁFW#∑F˜V6Ç÷7Fñˆ„¶÷ÊóV∆FñˆÁ“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B◊7vóF6ÇñÁWG∂V&Ê6S¶ÊˆÊS≤◊vV&∂óB÷V&Ê6S¶ÊˆÊS∂f∆WÉ£WFÛ∑˜6óFñˆ„ß&V∆FófS∂&˜Ç◊6ó¶ñÊs¶&˜&FW"÷&˜É∑vñGFÉ£CáÉ∂ÜVñváC£#GÉ∂÷&vñ„£≤ ¢&&˜&FW#£'Ç6ˆ∆ñBf"Ç“◊Ví÷◊WFVBì∂&˜&FW"◊&FóW3£'É∂&6∂w&˜VÊCßf"Ç“◊Ví◊ÊV¬ì∂7W'6˜#ßˆñÁFW'“ ¢sßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B◊7vóF6ÇñÁWC£¶&Vf˜&W∂6ˆÁFVÁC¢"#∑˜6óFñˆ„¶'6ˆ«WFS∑F˜£'É∂∆VgC£'É∑vñGFÉ£gÉ∂ÜVñváC£gÉ∂&˜&FW"◊&FóW3£SS∂&6∂w&˜VÊCßf"Ç“◊Ví÷◊WFVBó“p¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B◊7vóF6ÇñÁWC¶6ÜV6∂VG∂&˜&FW"÷6ˆ∆˜#ßf"Ç“◊Ví÷66VÁBì∂&6∂w&˜VÊCßf"Ç“◊Ví÷66VÁBó“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B◊7vóF6ÇñÁWC¶6ÜV6∂VC£¶&Vf˜&W∂∆VgC£#gÉ∂&6∂w&˜VÊCßf"Ç“◊Ví÷&ró“ ¢$÷VFñÜf˜&6VB÷6ˆ∆˜'3¶7FófRó≥ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B◊7vóF6ÇñÁWG∂&˜&FW"÷6ˆ∆˜#§6Áf5FWáG”ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B◊7vóF6ÇñÁWC£¶&Vf˜&W∂&6∂w&˜VÊC§6Áf5FWáG“ ¢#ßvÜW&RÇÁVí÷6á&ˆ÷RíÁVí◊v˜&∆B◊7vóF6ÇñÁWC¶6ÜV6∂VG∂&6∂w&˜VÊC§ÜñvÜ∆ñváG◊“ ¢ê¶FVbˆ6á&ˆ÷Uˆ6F∆ˆwVRávS¢7G"¬ÊˆÊR“ÊˆÊRí”‚7G#†¢""/	¯…6á&ˆ÷RÊß2w24Ö$Ù‘UıDUÖC¢FÜR6á&ˆ÷Rw2v˜&G2áFÜR7FÊB÷ñ‚∆ñÊRó2'Vñ«Bñ‚óFÜˆ‚íÊBFÜRv˜&G2FÜó2÷ˆGV∆Rw&óFW2ñÁFÚvRw0¢&ˆGíÜıtUıtı$E6ì≤vófV‚vV¬ˆÊ«íFÜR&ˆGíw2v˜&G2óBÜˆ∆G2Üf˜&÷B'íóG26ÜRí¬6ÚvR6'&ñW2vÜBóB6ó2‚"" ¢FVbÜV∆Báv˜&C¢7G"í”‚&ˆˆ√†¢ñb'≥“"Ê˜Bñ‚v˜&C†¢&WGW&‚v˜&Bñ‚vR˜"W66Ráv˜&B¬V˜FS‘f«6Ríñ‚vP¢&WGW&‚&RÁ6V&6Çá&RÁ7V"á"%≈≈«µ∆E≈≈«“"¬"‚≥Ú"¬&RÊW66Ráv˜&Bíí¬vRíó2Ê˜BÊˆÊP¢v˜&G2“≤¢ß∂≥¢bf˜"≤¬bñ‚Ù4Ö$Ù‘Uıtı$E2ÊóFV◊2Çíñb≤Ê˜Bñ‚Ç&&˜WB"¬&&˜WC""ó“¿¢¢ß∂≥¢bf˜"≤¬bñ‚ıtUıtı$E2ÊóFV◊2ÇíñbvRó2ÊˆÊR˜"ÜV∆Báe≥“ó◊–¢&WGW&‚ß6ˆ‚ÊGV◊2á∂≥¢∆ó7Bábíf˜"≤¬bñ‚v˜&G2ÊóFV◊2Çó“¬VÁ7W&Uˆ66ñì‘f«6R¬6W&F˜'3“Ç"¬"¬#¢"íê††¶FVb6ÜV∆≈ˆß2áv˜&G3¢Fñ7E∑7G"¬6WVVÊ6U∑7G%’“¬ÊˆÊR“ÊˆÊR¬vS¢7G"¬ÊˆÊR“ÊˆÊRí”‚7G#†¢""/	˙{	¯»“FÜR67&óBv˜&∆Bw26ÜV∆¬ÊBFÜR6á&ˆ÷RˆbFˆˆ¬vR6Ü&S¢FÜR6F∆ˆwVRÜ4Ö$Ù‘UÙƒ‰u6¬4Ö$Ù‘UıDUÖF¢FÜP¢6á&ˆ÷Rw2v˜&G2¬FÜRv˜&G2FÜó2÷ˆGV∆Rw&óFW2ñÁFÚ&ˆGí(	BvófV‚vV¬ˆÊ«íFÜ˜6RóBÜˆ∆G2(	BÊBv˜&G6¬v˜&∆Bw2˜v‚¿¢∂∂Wì¢V∆WfV‚v˜&G7÷í¬6á&ˆ÷Uv˜&F¬	¯…ÜFEv˜&G6¬6îñÊ¬6î&˜VÊFí¬FÜR&ˆ&BÜ&ñÊD&ˆ&FÊBóG26∆ˆ6∑2í¿¢FÜR÷VÁW2Ü&ñÊD÷VÁW6íÊBFÜRˆÊR66ÜR6ÜV∆¬∂VW2Ü7F˜&VFí‚6á&ˆ÷RÊß6ó2FÜó2¬)©û˚àÚw2	¯ÍÇÊB&ñÊD6á&ˆ÷V≤¢v˜&∆Bw267&óB7F'G2vóFÇóB¬6Ú	¯…&VG2FÜR6÷RWfW'óvÜW&RÊBv˜&Bó2w&óGFV‚ˆÊ6R‚"" ¢f˜"∂Wí¬&˜rñ‚áv˜&G2˜"∑“íÊóFV◊2Çì†¢ñbÊ˜Bó6ñÁ7FÊ6RÜ∂Wí¬7G"í˜"∆V‚á&˜rí“∆V‚Ñ4Ö$Ù‘UÙƒ‰u2í˜"Ê˜B∆¬Üó6ñÁ7FÊ6Rár¬7G"íÊBrÁ7G&óÇíf˜"rñ‚&˜rì†¢&ó6Rf«VTW'&˜"Üb'v˜&G2÷2∂WíFÚóG2∂∆V‚Ñ4Ö$Ù‘UÙƒ‰u2ó“v˜&G2¬ñ‚4Ö$Ù‘UÙƒ‰u2˜&FW""ê¢6F∆ˆwVR“ˆ6á&ˆ÷Uˆ6F∆ˆwVRávRê¢ñbv˜&G3†¢6F∆ˆwVR“ß6ˆ‚ÊGV◊2á≤¢¶ß6ˆ‚Ê∆ˆG2Ü6F∆ˆwVRí¬¢ß∂≥¢∆ó7Bábíf˜"≤¬bñ‚v˜&G2ÊóFV◊2Çó◊“¬VÁ7W&Uˆ66ñì‘f«6R¬6W&F˜'3“Ç"¬"¬#¢"íê¢&WGW&‚Ç&6ˆÁ7B4Ö$Ù‘UÙƒ‰u3“"≤ß6ˆ‚ÊGV◊2Ö∂6ˆFRf˜"6ˆFR¬Úñ‚4Ö$Ù‘UÙƒ‰u5“¬6W&F˜'3“Ç"¬"¬#¢"íí≤"ƒ4Ö$Ù‘UıDUÖC“"≤6F∆ˆwVR≤#µ∆‚"≤""""ÚÚ	¯…ˆÊR6F∆ˆwVRv˜&Bñ‚∆ÊwVvRá≥“fñ∆∆VBñ„≤v˜&B÷ó76ñÊrFÜW&Ró2FÜRVÊv∆ó6ÇˆÊRí‡¶Wá˜'B6ˆÁ7B6á&ˆ÷Uv˜&C“Ü∆Êr∆∂Wí¬‚‚Êì”Á∂6ˆÁ7B&˜s‘4Ö$Ù‘UıDUÖE∂∂Wï”∑&WGW&‚á&˜u¥4Ö$Ù‘UÙƒ‰u2ÊñÊFWÑˆbÜ∆Êrï”Û˜&˜u≥“íÁ&W∆6RÇı«≤Ö∆Bï«“ˆr¬ÖÚ∆íì”Ê∂ï“ó”∞¢ÚÚ)H)HFÜR6ÜV∆√¢vÜBv˜&∆Bw2ÜVFW"ÊB6ñFR6Ü&RvóFÇ	˙{FÜR6á&ˆ÷RˆbFˆˆ¬vRÜ6á&ˆ÷UˆáF÷¬í)H)H ¶Wá˜'BgVÊ7Fñˆ‚÷ñÁWFW5VÁFñ¬ÜÊ˜r∆Bó∑&WGW&‚÷FÇÊ6Vñ¬ÇÇÜB÷Ê˜ríSCC≥CCíSCCó–¶Wá˜'BgVÊ7Fñˆ‚&ˆ&D6∆ˆ6≤ÜÊ˜r∆ˆfg6WBó∂6ˆÁ7B6V6ˆÊG3“ÇÜÊ˜r∂ˆfg6WB£cíSÉcC≥ÉcCíSÉcC«vÜˆ∆S‘÷FÇÊf∆ˆ˜"á6V6ˆÊG2ì∑&WGW&Á∂6∆ˆ6≥•¥÷FÇÊf∆ˆ˜"ávÜˆ∆RÛ3cíƒ÷FÇÊf∆ˆ˜"ávÜˆ∆RÛcíSc«vÜˆ∆RSc“Ê÷ác”Â7G&ñÊrábíÁE7F'BÉ"¬#"ííÊ¶ˆñ‚Ç#¢"í∆÷ñÁWFW3ß6V6ˆÊG2Ûc◊–¶Wá˜'BgVÊ7Fñˆ‚&ˆ&E6V6ˆÊG2Ü6Ü'2∆73”Çó∑&WGW&‚÷FÇÊ÷ÇÉÇƒ÷FÇÁ&˜VÊBÜ6Ü'2ˆ72£íÛó–¶Wá˜'BgVÊ7Fñˆ‚vVvU7FFRÜÊ˜r«7F'B∆VÊB∆6V∆«2ó∂6ˆÁ7B”÷„”‚ÇÜ‚SCCí≥CCíSCC«7„÷“ÜVÊB◊7F'Bó«√CC∆V√÷“ÜÊ˜r◊7F'Bì∂ñbÜV√«7‚ó&WGW&Â¥÷FÇÊf∆ˆ˜"ÜV¬¶6V∆«2˜7‚íƒ÷FÇÊf∆ˆ˜"ÜV¬£˜7‚í¬&7FófR%”∑&WGW&‚“á7F'B÷Ê˜rì√÷“ÜÊ˜r÷VÊBìı≥√¬&&Vf˜&R%”•∂6V∆«2√¬&gFW"%◊–¶Wá˜'BgVÊ7Fñˆ‚vVvT6V∆«2Üfñ∆∆VB∆6V∆«2∆FˆÊR«FˆFÚó∑&WGW&‚FˆÊRÁ&WVBÜfñ∆∆VBí∑FˆFÚÁ&WVBÜ6V∆«2÷fñ∆∆VBó–¶Wá˜'BgVÊ7Fñˆ‚6∆ˆ6¥∆&V¬Ü÷ñÁWFW2ó∂6ˆÁ7BÉ‘÷FÇÊf∆ˆ˜"Ü÷ñÁWFW2ÛcíS#B∆”÷÷ñÁWFW2Sc∑&WGW&‚7G&ñÊrÜÇíÁE7F'BÉ"¬#"í≤#¢"µ7G&ñÊrÜ“íÁE7F'BÉ"¬#"ó–¶Wá˜'BgVÊ7Fñˆ‚¶ˆÊTˆfg6WBá&˜w2«Bó∂∆WB∆Û”∆Üì◊&˜w2Ê∆VÊwFÇÛ"”∑vÜñ∆RÜ∆Û∆Üíó∂6ˆÁ7B÷ñC“Ü∆Ú∂Üí≥ì„„∂ñbá&˜w5≥"¶÷ñE”√◊Bñ∆Û÷÷ñC∂V«6RÜì÷÷ñB”◊&WGW&‚&˜w5≥"¶∆Ú≥◊–¶Wá˜'BgVÊ7Fñˆ‚WF4ˆfg6WD∆&V¬Üˆfg6WBó∂ñbÜˆfg6WC”””ó&WGW&‚%UD2#∂6ˆÁ7B‘÷FÇÊ'2Üˆfg6WBí∆É‘÷FÇÊf∆ˆ˜"ÜÛcí∆”÷Sc∑&WGW&‚%UD2"≤Üˆfg6WC„Ú"≤#¢"“"í∂Ç≤Ü”Ú#¢"µ7G&ñÊrÜ“íÁE7F'BÉ"¬#"ì¢""ó–¢ÚÚ'&˜w6W"w27FÊF&B6∆ˆ6≤FFW"fˆ∆∆˜w2FÜR6÷Rˆ'6W'fFñˆ‚fñV∆G22ñ˜W'6V∆bÊ6∆ˆ6µˆf7G2‡¢ÚÚFÜRFWfñ6Ró2FÜRFñ÷R6˜W&6Rˆ‚7FFñ2vV'6óFR¬Ê˜BFÜR'Vñ∆B˜"6W'fW"Ü˜7B‡¶Wá˜'BgVÊ7Fñˆ‚6∆ˆ6¥ˆ'6W'fFñˆ‚ÜFFS÷ÊWrFFRÇí∆fóÜVDˆfg6WC÷ÁV∆¬ó∞¢6ˆÁ7B◊3÷FFRÊvWEFñ÷RÇì∞¢ñbÇÁV÷&W"Êó4fñÊóFRÜ◊2íóFá&˜rÊWr&ÊvTW'&˜"Ç&ñÁf∆ñB6∆ˆ6≤ñÁ7FÁB"ì∞¢6ˆÁ7Bˆfg6WEˆ÷ñÁWFW3÷fóÜVDˆfg6WC””÷ÁV∆√ÚÇ‘÷FÇÁ&˜VÊBÜFFRÊvWEFñ÷W¶ˆÊTˆfg6WBÇíó«√ì¶fóÜVDˆfg6WC∞¢ñbÇÁV÷&W"Êó4ñÁFVvW"Üˆfg6WEˆ÷ñÁWFW2ó«ƒ÷FÇÊ'2Üˆfg6WEˆ÷ñÁWFW2ì„ÉCóFá&˜rÊWr&ÊvTW'&˜"Ç&ñÁf∆ñB6∆ˆ6≤ˆfg6WB"ì∞¢6ˆÁ7B6ñv„÷ˆfg6WEˆ÷ñÁWFW3√Ú"“#¢"≤"∆‘÷FÇÊ'2Üˆfg6WEˆ÷ñÁWFW2í«÷„”Â7G&ñÊrÜ‚íÁE7F'BÉ"¬#"ì∞¢6ˆÁ7BFñ÷W¶ˆÊS÷fóÜVDˆfg6WC””÷ÁV∆√ÚÑñÁF¬‰FFUFñ÷Tf˜&÷BÇíÁ&W6ˆ«fVD˜FñˆÁ2ÇíÁFñ÷U¶ˆÊW«∆ÁV∆¬ì¶ÁV∆√∞¢&WGW&‚∑VÊóÖ˜6V6ˆÊG3¶◊2Û∆ˆ'6W'fVEˆE˜WF3¶FFRÁFÙï4ı7G&ñÊrÇí¿¢∆ˆ6≈˜Fñ÷S¶ÊWrFFRÜ◊2∂ˆfg6WEˆ÷ñÁWFW2£cíÁFÙï4ı7G&ñÊrÇíÁ6∆ñ6RÉ¬”í∑6ñv‚∑Ñ÷FÇÊf∆ˆ˜"ÜÛcíí≤#¢"∑ÜScí¿¢Fñ÷W¶ˆÊR∆ˆfg6WEˆ÷ñÁWFW7”∞ß–¢ÚÚFÜRñÊfÚ&ˆ&C¢óG26∆ˆ6≤ÑÑÉ§‘”•52¬ˆÊ6R6V6ˆÊBí¬&ñ‚‚÷ñ‚"¬vVvW2ÊB¶ˆÊR6∆ˆ6∑2ÑÑÉ§‘“í‚&WGW&Á2∑Fñ6≤¬6∆ˆ6¥Ê˜w“‡¶Wá˜'BgVÊ7Fñˆ‚&ñÊD&ˆ&BÜ&ˆ&Bó∂6ˆÁ7BÜ”◊C”Á∂6ˆÁ7E∂Ç∆’”◊BÁ7∆óBÇ#¢"íÊ÷ÑÁV÷&W"ì∑&WGW&‚Ç£c∂◊“∆6∆ˆ6¥Ê˜s“Çì”Á∂6ˆÁ7B6◊∆S÷6∆ˆ6¥ˆ'6W'fFñˆ‚ÜÊWrFFRÇí∆&ˆ&BÊFF6WBÊˆfg6WC””“"#ˆÁV∆√§ÁV÷&W"Ü&ˆ&BÊFF6WBÊˆfg6WBíì∑&WGW&Á≤‚‚Á6◊∆R¬‚‚Ê&ˆ&D6∆ˆ6≤á6◊∆RÁVÊóÖ˜6V6ˆÊG2«6◊∆RÊˆfg6WEˆ÷ñÁWFW2ó◊“∆6Üó3’≤‚‚Ê&ˆ&BÁVW'ï6V∆V7F˜$∆¬Ç%∂FF◊¶ˆÊR÷ñE“"ï“Ê÷á£”‚á∂ñCß¢ÊFF6WBÁ¶ˆÊTñB«&˜w3§•4Ù‚Á'6Rá¢ÊFF6WBÁ&˜w2í∆˜WCß¢ÁVW'ï6V∆V7F˜"Ç%∂FF◊¶ˆÊR÷6∆ˆ6µ“"ó“íí«Fñ6≥“Çì”Á∂6ˆÁ7B6∆ˆ6≥÷6∆ˆ6¥Ê˜rÇí«C÷6∆ˆ6≤ÁVÊóÖ˜6V6ˆÊG2«¶ˆÊW3÷ÊWr÷Ü6Üó2Ê÷á£”Á∂6ˆÁ7B3÷&ˆ&D6∆ˆ6≤áB«¶ˆÊTˆfg6WBá¢Á&˜w2«Bíì∑¢Ê˜WBÁFWáD6ˆÁFVÁC÷2Ê6∆ˆ6≤Á6∆ñ6RÉ√Rì∑&WGW&Â∑¢ÊñB∆5◊“íí∆C÷””‚Ü“ÊFF6WBÁ¶ˆÊS˜¶ˆÊW2ÊvWBÜ“ÊFF6WBÁ¶ˆÊRì¶6∆ˆ6≤íÊ÷ñÁWFW2∆3÷&ˆ&BÁVW'ï6V∆V7F˜"Ç%∂FF÷6∆ˆ6µ“"ì∂2ÁFWáD6ˆÁFVÁC÷6∆ˆ6≤Ê6∆ˆ6≤≤Ü&ˆ&BÊFF6WBÊˆfg6WD∆&V¬”◊VÊFVfñÊVCÚ""∑WF4ˆfg6WD∆&V¬Ü6∆ˆ6≤Êˆfg6WEˆ÷ñÁWFW2ì¢""ì∂f˜"Ü6ˆÁ7B“ˆb&ˆ&BÁVW'ï6V∆V7F˜$∆¬Ç%∂FF÷E“"íó∂6ˆÁ7B∆VgC÷÷ñÁWFW5VÁFñ¬ÜBÜ“í∆Ü“Ü“ÊFF6WBÊBíì∂6ˆÁ7B∆Ês÷&ˆ&BÊ6∆˜6W7BÇu∂∆Êu“rìÚÊ∆Ês∂“ÁFWáD6ˆÁFVÁC÷∆VgC”””ˆ6á&ˆ÷Uv˜&BÜ∆Êr¬&Ê˜r"ì¶6á&ˆ÷Uv˜&BÜ∆Êr¬&ñ‚"∆∆VgBó÷f˜"Ü6ˆÁ7Brˆb&ˆ&BÁVW'ï6V∆V7F˜$∆¬Ç"ÁVí÷&ˆ&B÷vVvR"íó∂6ˆÁ7B6V∆«3‘ÁV÷&W"ÜrÊFF6WBÊ6V∆«2í≈∂fñ∆∆VB«7E”÷vVvU7FFRÑ÷FÇÊf∆ˆ˜"ÜBÜríí∆Ü“ÜrÊFF6WBÊg&ˆ“í∆Ü“ÜrÊFF6WBÁFÚí∆6V∆«2ì∂rÁVW'ï6V∆V7F˜"Ç"ÁVí÷&ˆ&B÷6V∆«2"íÁFWáD6ˆÁFVÁC÷vVvT6V∆«2Üfñ∆∆VB∆6V∆«2∆rÊFF6WBÊFˆÊR∆rÊFF6WBÁFˆFÚì∂rÁVW'ï6V∆V7F˜"Ç"ÁVí÷&ˆ&B◊7B"íÁFWáD6ˆÁFVÁC◊7B≤"R'◊”∞¶6ˆÁ7B'V„÷&ˆ&BÁVW'ï6V∆V7F˜"Ç"ÁVí÷&ˆ&B◊'V‚"ì∂ñbá'V‚ó'V‚Á7Gñ∆RÊÊñ÷Fñˆ‰GW&Fñˆ„÷&ˆ&E6V6ˆÊG2ÑÁV÷&W"Ü&ˆ&BÊFF6WBÊ6Ü'2íí≤'2#≤ÚÚ«6ÚvÜW&R7G&ñ7B55G&˜2FÜR7Gñ∆RGG&ñ'WFP¢ÚÚ	˘9Ú∆ñÊRWBñ‚óG2∆6RÜfñWr6ó2vÜBóBó2ì¢óG26Rg&ˆ“óG2˜v‚∆VÊwFÇ¬ÊBóB7F'G2vñ‚BóG2fó'7Bv˜&BÇ3c#rê¶ñbá'V‚bgGóVˆb◊WFFñˆ‰ˆ'6W'fW"”“'VÊFVfñÊVB"ñÊWr◊WFFñˆ‰ˆ'6W'fW"ÇÇì”Á∂6ˆÁ7B6Ü'3’≤‚‚Á'V‚Ê6Üñ∆G&VÂ“Êfñ«FW"Ü„”‚‚ÊÜ4GG&ñ'WFRÇ&&ñ÷ÜñFFV‚"ííÁ&VGV6RÇÜ‚∆óFV“ì”Ê‚∂óFV“ÁFWáD6ˆÁFVÁBÊ∆VÊwFÇ√ì∞¢&ˆ&BÊFF6WBÊ6Ü'3’7G&ñÊrÜ6Ü'2ì∑'V‚Á7Gñ∆RÊÊñ÷Fñˆ‰GW&Fñˆ„÷&ˆ&E6V6ˆÊG2Ü6Ü'2í≤'2#∂f˜"Ü6ˆÁ7Bˆb'V‚ÊvWDÊñ÷FñˆÁ3Ú‚ÇìÛıµ“ñÊ7W'&VÁEFñ÷S”“íÊˆ'6W'fRá'V‚«∂6Üñ∆D∆ó7CßG'VW“ì∞ßFñ6≤Çì∂6ˆÁ7BFñ÷W#◊6WDñÁFW'f¬ÇÇì”Á∂ñbÜ&ˆ&BÊó46ˆÊÊV7FVBóFñ6≤Çì∂V«6R6∆V$ñÁFW'f¬áFñ÷W"ó“√ì∑&WGW&Á∑Fñ6≤∆6∆ˆ6¥Ê˜w◊–¢ÚÚ	˘y.˚àÚ(∫Ú*Ÿ)©û˚àÚÊBFÜRV÷ˆ¶íˆbñ˜W"˜v„¢6Ü&VB∆FWFñ«2Ê÷S‚w&˜W2&˜fñFRWÜ6«W6ófR˜VÊñÊs≤6Ü˜r&VGí÷VÁW2ÊB∂VWWá∆ñ6óBFó6÷ó76¬‡¶gVÊ7Fñˆ‚&ñÊD÷VÁW2ÜV¬ó∂6ˆÁ7B÷VÁW3’≤‚‚ÊV¬ÁVW'ï6V∆V7F˜$∆¬ÇrÁVí◊v˜&∆B÷÷VÁRrï”∂f˜"Ü6ˆÁ7B“ˆb÷VÁW2ñ“ÊÜñFFV„÷f«6S∑&WGW&‚∂VW”Á∂f˜"Ü6ˆÁ7B“ˆb÷VÁW2ññbÜ“”÷∂VWñ“Ê˜V„÷f«6W◊–¢ÚÚ6÷∆¬66ÜRñ‚FÜó2'&˜w6W"¬ˆÊR∂WíW"v˜&∆B˜"6á&ˆ÷S¢∂∆ˆB¬6fRá'Bï“¬∂WB'íVíÊß2w2∂VWW"ÜóG2∆ñÊW2í‚Ê˜FÜñÊrV«6Ró2w&óGFV‚‡¢"""≤ˆß5˜F∂RÇ'VíÊß2"¬&∂VWW""í≤"""&6ˆÁ7B7F˜&VC◊6∆˜C”Á∂6ˆÁ7E∑&VB«w&óFU”÷∂VWW"á6∆˜Bí∆∆ˆC“Çì”Á∑G'ó∂6ˆÁ7Bc‘•4Ù‚Á'6Rá&VBÇíì∑&WGW&‚bbgGóVˆbc””“vˆ&¶V7Bs˜cß∑◊÷6F6á∑&WGW&Á∑◊◊”∑&WGW&Â∂∆ˆB«'C”Áw&óFRÑ•4Ù‚Á7G&ñÊvñgíá≤‚‚Ê∆ˆBÇí¬‚‚Á'G“íï◊”∞¢ÚÚ	¯…FÜRv˜&G2ñ‚ˆÊRˆbV∆WfV‚∆ÊwVvW3¢&ñ÷∆&V«2ÊBFˆˆ«Fó2ÜFF◊BÊ÷W26F∆ˆwVRv˜&B¬FF÷∆&V«26'&ñW2'Bw2˜v‡¢ÚÚv˜&G2íÊBFWáBñ‚óG2˜v‚∆ÊwVvW2ÜFF◊FWáG3≤Fó#÷WFÚ¬6Ú&&ñ2&VG2&ñváBFÚ∆VgBñ‚óG2∆6Rí‚÷ñÊV∂VW2ÊˆFRˆ`¢ÚÚÊ˜FÜW"6á&ˆ÷R˜"v˜&∆B˜WB‚FÜV‚WfW'í˜FÜW"FWáBÊB∆&V¬Ü˜fW"6WfW&¬∆ñÊW2FˆÚíFÜBó26F∆ˆwVRv˜&Bñ‚Áí∆ÊwVvR¿¢ÚÚ∆ˆÊR˜"vóFÇ‚V÷ˆ¶í˜"‚'&˜r&˜VÊBóBÇ/	¯˙89ﬁ8;Œ88é89^8*û8:Æ8*¢"¬.YÀYª>8Ç(i""í¬˜"f˜&÷B'íóG26ÜRÜóG2≥“≥“∂WBí¿¢ÚÚGW&Á2ñÁFÚFÜó2∆ÊwVvS¢FÜRv˜&G2FÜó2÷ˆGV∆Rw&˜FRñÁFÚFÜRvRw2&ˆGíÜ'VÊ&ˆˆ≤¬	˙zíFÜRgV∆¬∆ó7B¬FÜP¢ÚÚF'2WfW'íwVñFR6Ü&W2í¬vÜVÊWfW"FÜWívW&Rw&óGFV‚‚6ˆFR¬f˜&“w2GóñÊrÊBG&Á6∆FS÷ÊÚ7Fí2FÜWí&R‡¶6ˆÁ7Btı$C÷ÊWr÷Çíƒdı$’3’µ“≈4îC’≤v&ñ÷∆&V¬r¬wFóF∆Rr¬w∆6VÜˆ∆FW"r¬v«Br¬vFF◊Ví÷6˜ñVBr¬vFF◊Ví÷6˜í÷fñ∆VBr¬vFF◊Ví÷◊6r÷∆ˆFVBr¬vFF◊Ví÷◊6r◊7F∆Rr¬vFF◊Ví÷◊6r÷&Bu”∞¢ÚÚ÷˜&Rv˜&G2¶ˆñ‚FÜR6F∆ˆwVS¢∂∂Wì¢∂V∆WfV‚v˜&G5◊“¬˜"6óFRw2Ê÷W2∂¶¢∑FÜRFV‚˜FÜW'5◊“áFÜR6á&ˆ÷Rw2FF◊v˜&G2íVÊFW"6óFS¢‡¶Wá˜'BgVÊ7Fñˆ‚FEv˜&G2á&˜w2«6óFS÷f«6Ró∂f˜"Ü6ˆÁ7E∂≤«%÷ˆbˆ&¶V7BÊVÁG&ñW2á&˜w7««∑“íó∂6ˆÁ7B∂Wì◊6óFSÚw6óFS¢r∂≥¶≤«&˜s◊6óFSı∂≤¬‚‚Á%”ß#¥4Ö$Ù‘UıDUÖE∂∂Wï”◊&˜s∞¢f˜"Ü6ˆÁ7Brˆb&˜ró∂6ˆÁ7BC’≤‚‚ÁrÊ÷F6Ñ∆¬Çı«≤Ö∆Bï«“ˆrï“Ê÷Ü””‚∂’≥“ì∂ñbÜBÊ∆VÊwFÇîdı$’2ÁW6ÇÖ∂∂Wí∆B∆ÊWr&VtWáÇu‚r∑rÁ&W∆6RÇı≤‚¢≥ı‚BÇó≈µ≈’≈≈“ˆr¬u≈¬BbríÁ&W∆6RÇı«µ∆E«“ˆr¬rÇ‚≥Úírí≤rBrï“ì∂V«6RñbÇtı$BÊÜ2áríïtı$BÁ6WBár∆∂Wíó◊◊–¶FEv˜&G2á≤‚‚‰4Ö$Ù‘UıDUÖG“ì∞¶6ˆÁ7B6ïv˜&C“Ü∆Êr«FWáBì”Á∂6ˆÁ7BC◊FWáBÁG&ñ“Çì∂ñbÇBó&WGW&‚ÁV∆√∂ñbÖtı$BÊÜ2áBíó&WGW&‚FWáBÁ&W∆6RáB¬Çì”Ê6á&ˆ÷Uv˜&BÜ∆Êr≈tı$BÊvWBáBííì∞¢6ˆÁ7E≤∆∆VB∆6˜&R«G&ñ≈”◊BÊ÷F6ÇÇı‚ÖµÂ«¥«’«¥Á’“¢íÇ‚£ÚíÖµÂ«¥«’«¥Á’“¢íB˜7Rì∂ñbÜ6˜&R”◊Bbetı$BÊÜ2Ü6˜&Ríó&WGW&‚FWáBÁ&W∆6RáB¬Çì”Ê∆VB∂6á&ˆ÷Uv˜&BÜ∆Êr≈tı$BÊvWBÜ6˜&Ríí∑G&ñ¬ì≤ÚÚ/	¯È‚tîn[z^hãÚ"¬.YÀYª>8Ç(i" ¢f˜"Ü6ˆÁ7E∂∂Wí∆B«&U÷ˆbdı$’2ó∂6ˆÁ7B”◊BÊ÷F6Çá&Rì∂ñbÜ“ó∂6ˆÁ7B’µ”∂BÊf˜$V6ÇÇÜ‚∆íì”Á∂∂Â”÷’∂í≥◊“ì∑&WGW&‚FWáBÁ&W∆6RáB¬Çì”Ê6á&ˆ÷Uv˜&BÜ∆Êr∆∂Wí¬‚‚Êíó◊–¢ñbáBÊñÊ6«VFW2Çr(¢ríó∂6ˆÁ7BÊ÷W3◊BÁ7∆óBÇr(¢rí«6ñC÷Ê÷W2Ê÷Ü„”Á6ïv˜&BÜ∆Êr∆‚íì∂ñbá6ñBÁ6ˆ÷Rás”Ár”÷ÁV∆¬íó&WGW&‚FWáBÁ&W∆6RáB¬Çì”Á6ñBÊ÷Çár∆íì”ÁsÛˆÊ÷W5∂ï“íÊ¶ˆñ‚Çr(¢ríó“ÚÚ/	¯»“iŸ(¢	¯À"j:‚#¢FÇˆbÊ÷W2¬Ê÷R'íÊ÷P¢&WGW&‚ÁV∆«”∞¶Wá˜'B6ˆÁ7B6îñ„“á&ˆ˜B∆∆Êr∆÷ñÊS“Çì”ÁG'VRì”Á∂6ˆÁ7Bñ6≥÷””Ê’∂∆Êu◊«∆“ÊVÁ«∆“Ê¶∂f˜"Ü6ˆÁ7B‚ˆb&ˆ˜BÁVW'ï6V∆V7F˜$∆¬Çu∂FF◊E“≈∂FF÷∆&V«5“≈∂FF◊FWáG5“ríó∂ñbÇ÷ñÊRÜ‚íñ6ˆÁFñÁVS∞¢ñbÜ‚ÊFF6WBÁG«∆‚ÊFF6WBÊ∆&V«2ó∂6ˆÁ7Bs÷‚ÊFF6WBÊ∆&V«3˜ñ6≤Ñ•4Ù‚Á'6RÜ‚ÊFF6WBÊ∆&V«2íì¶6á&ˆ÷Uv˜&BÜ∆Êr∆‚ÊFF6WBÁBì∂‚Á6WDGG&ñ'WFRÇv&ñ÷∆&V¬r«rì∂ñbÜ‚ÊÜ4GG&ñ'WFRÇwFóF∆Rró«∆‚Ê÷F6ÜW2Çv'WGFˆ‚ríñ‚Á6WDGG&ñ'WFRÇwFóF∆Rr«ró–¢ñbÜ‚ÊFF6WBÁFWáG2ó∂‚ÁFWáD6ˆÁFVÁC◊ñ6≤Ñ•4Ù‚Á'6RÜ‚ÊFF6WBÁFWáG2íì∂‚ÊFó#“vWFÚw◊–¢6ˆÁ7B∂VW÷„”‚÷ñÊRÜ‚ó«∆‚Ê6∆˜6W7BÇw67&óB«7Gñ∆R«&R∆6ˆFR«FWáF&V≈∂6ˆÁFVÁFVFóF&∆U“≈∑G&Á6∆FS÷Êı“≈∂FF◊FWáG5“rì∞¢ñbá&ˆ˜BÊ7&VFUG&VUv∆∂W'««&ˆ˜BÊ˜vÊW$Fˆ7V÷VÁCÚÊ7&VFUG&VUv∆∂W"ó∂6ˆÁ7BFˆ3◊&ˆ˜BÊ7&VFUG&VUv∆∂W#˜&ˆ˜Cß&ˆ˜BÊ˜vÊW$Fˆ7V÷VÁB«v∆≥÷Fˆ2Ê7&VFUG&VUv∆∂W"á&ˆ˜BÊ&ˆGìÛ˜&ˆ˜B√Bì∞¢f˜"Ü∆WBC≤áC◊v∆≤ÊÊWáDÊˆFRÇíì≤ó∂6ˆÁ7B◊BÁ&VÁDV∆V÷VÁC∂ñbÇ«∆∂VWáíñ6ˆÁFñÁVS∂6ˆÁ7Bs◊6ïv˜&BÜ∆Êr«BÊÊˆFUf«VRì∂ñbár”÷ÁV∆¬bgr”◊BÊÊˆFUf«VRóBÊÊˆFUf«VS◊w◊–¢f˜"Ü6ˆÁ7B‚ˆb&ˆ˜BÁVW'ï6V∆V7F˜$∆¬Ö4îBÊ÷Ü”‚u≤r∂≤u“ríÊ¶ˆñ‚Çr¬rííó∂ñbÜ∂VWÜ‚ó«∆‚ÊFF6WBÁG«∆‚ÊFF6WBÊ∆&V«2ñ6ˆÁFñÁVS∂f˜"Ü6ˆÁ7Bˆb4îBó∂6ˆÁ7Bc÷‚ÊvWDGG&ñ'WFRÜì∂ñbác””÷ÁV∆¬ñ6ˆÁFñÁVS∂6ˆÁ7Bs◊6ïv˜&BÜ∆Êr«bì∂ñbár”÷ÁV∆¬bgr”◊bñ‚Á6WDGG&ñ'WFRÜ«ró◊◊”∞¢ÚÚ	¯…FÜR6óFRw2'G2&˜VÊB6á&ˆ÷R˜"v˜&∆Bfˆ∆∆˜r∆ÊwVvS¢FÜRFˆ˜"w2fˆ˜B6ó2óB¬Fˆ˜"&V∆&V«2óG2V∆¬÷F˜v‚ÜóG0¢ÚÚ6F∆ˆwVRv˜&G2ÊB"Ü7W'&VÁBí"ñ‚FÜR∆ÊwVvRí¬ÊBvRˆbóG2˜v‚ÜV'2Ví÷∆Êvˆ‚Fˆ7V÷VÁBá∂∆Êr¬v˜&BÜ∂Wí¬(
bó“í‡¶Wá˜'BgVÊ7Fñˆ‚6î&˜VÊBÜ∆Êr∆÷ñÊS“Çì”ÁG'VRó∂f˜"Ü6ˆÁ7BbˆbFˆ7V÷VÁBÁVW'ï6V∆V7F˜$∆¬ÇrÁVí÷Fˆ˜"÷fˆ˜BríññbÜ÷ñÊRÜbíñbÊ∆Ês÷∆Ês∞¢6ˆÁ7Bv˜&G3‘•4Ù‚Á7G&ñÊvñgíÑˆ&¶V7BÊg&ˆ‘VÁG&ñW2Ñˆ&¶V7BÊVÁG&ñW2Ñ4Ö$Ù‘UıDUÖBíÊ÷ÇÖ∂≤«&˜u“ì”Â∑&˜u≥“∆6á&ˆ÷Uv˜&BÜ∆Êr∆≤ï“ííì∞¢f˜"Ü6ˆÁ7BBˆbFˆ7V÷VÁBÁVW'ï6V∆V7F˜$∆¬Çu∂FF◊Ví÷Fˆ˜%“ríññbÜ÷ñÊRÜBíó∂BÊFF6WBÊ∆Ês÷∆Ês∂BÊFF6WBÊÜW&S÷6á&ˆ÷Uv˜&BÜ∆Êr¬v7W'&VÁBrì∂BÊFF6WBÁv˜&G3◊v˜&G3∂BÊFó7F6ÑWfVÁBÜÊWr7W7Fˆ‘WfVÁBÇwVí÷∆Êrríó–¢Fˆ7V÷VÁBÊFó7F6ÑWfVÁBÜÊWr7W7Fˆ‘WfVÁBÇwVí÷∆Êrr«∂FWFñ√ß∂∆Êr«v˜&C¢Ü∂Wí¬‚‚Êì”Ê6á&ˆ÷Uv˜&BÜ∆Êr∆∂Wí¬‚‚Êó◊“íó–¢"""ê††¢2	¯ÍÇ'B6ˆ∆˜'3¢‚ˆ&¶V7BvÜ˜6RVFóBFF«&VGí7∆óG2Ê÷VB'G2Ü‚5drw2ñG2¬	˙∫rw2552&˜W'FñW2¬óÜV¬w&ñBw2∆WGFP¢26∆˜G2íó2&V6ˆ∆˜&VB'B'í'Bˆ‚ˆÊRñ6∂W"¬ÊBWB&6≤FÚóG2FVfV«G3≤ˆÊ«ívÜBFñffW'2g&ˆ“FVfV«Bó2∂WB‚FÜP¢26ˆÁ7V÷W'2rFFÊBFÜRóÜV¬÷w&ñBÜV«W'2&R7v∆ñ"Êˆ&¶V7E˜'Eˆ6ˆ∆˜'3≤FÜRñ6∂W"ó2ÜW&R¬6ÚFÜR6á&ˆ÷Rw2)©û˚àÚè	˙∫ríÜ2óB‡•ÙÙ$§T5Eı%EıîÂB“g&˜¶VÁ6WBá≤&fñ∆¬"¬'7G&ˆ∂R'“ê•ÙÙ$§T5Eı%EÙîB“&RÊ6ˆ◊ñ∆Rá"%Â¥’¶◊£”ï’¥’¶◊£”ïÚ’◊≥√c7“B"í2∆WGFR6∆˜Bw2ñBó2óG2ÁV÷&W •ÙÙ$§T5EıD$tUEÙîB“&RÊ6ˆ◊ñ∆Rá"%Â¥’¶◊•’¥’¶◊£”ïÚ‚’◊≥√#w“B"ê•ÙÙ$§T5Eı%Eı44ıR“&RÊ6ˆ◊ñ∆Rá"%Â¥’¶◊•’¥’¶◊£”ïÚ’◊≥√c7“B"ê††¶FVbÊ˜&÷∆ó¶Uˆˆ&¶V7E˜'G2á'G3¢6WVVÊ6U¥÷ñÊu∑7G"¬Áï’“í”‚GW∆U∂Fñ7E∑7G"¬Áï“¬‚‚Â”†¢""%f∆ñFFRÊBÊ˜&÷∆ó¶R'BFVfñÊóFñˆÁ2‚F&vWG6ÜV∆V÷VÁBñG2íÊBñÁFÜfñ∆∆˜"7G&ˆ∂VívÚFˆvWFÜW#≤¢'BvóFÇÊVóFÜW"ó2ñÁFVB'íFÜR6ˆÁ7V÷W"áFÜR&ñÊFW"w2ñÁFí‚"" ¢ñbÊ˜B'G3†¢&ó6Rf«VTW'&˜"Ç''G2◊W7B&RÊˆ‚÷V◊Gí6WVVÊ6R"ê¢6VV„¢6WE∑7G%““6WBÇê¢˜WC¢∆ó7E∂Fñ7E∑7G"¬Áï’““µ–¢f˜"&rñ‚'G3†¢ñbÊ˜Bó6ñÁ7FÊ6Rá&r¬÷ñÊrì†¢&ó6RGóTW'&˜"Ç&V6Ç'B◊W7B&R÷ñÊr"ê¢ñB“&rÊvWBÇ&ñB"ê¢∆&V¬“&rÊvWBÇ&∆&V¬"ê¢F&vWG2“&rÊvWBÇ'F&vWG2"¬&rÊvWBÇ&ÊˆFW2"íê¢FVfV«B“&rÊvWBÇ&FVfV«B"¬&rÊvWBÇ&FVfV«Eˆ6ˆ∆˜""íê¢ñÁB“&rÊvWBÇ'ñÁB"¬&rÊvWBÇ&GG&ñ'WFR"íê¢ñbÊ˜Bó6ñÁ7FÊ6RáñB¬7G"í˜"Ê˜BÙÙ$§T5Eı%EÙîBÊ÷F6ÇáñBí˜"ñBñ‚6VV„†¢&ó6Rf«VTW'&˜"Üb&ñÁf∆ñB˜"GW∆ñ6FR'BñB∑ñB'“"ê¢6VV‚ÊFBáñBê¢ñbÊ˜Bó6ñÁ7FÊ6RÜ∆&V¬¬7G"í˜"Ê˜B∆&V¬Á7G&óÇì†¢&ó6Rf«VTW'&˜"Üb''B∑ñB'“ÊVVG2Êˆ‚÷V◊Gí∆&V¬"ê¢ñbÊ˜BF&vWG2ÊBñÁBó2ÊˆÊS¢2ñÁFVB'íFÜR6ˆÁ7V÷W"Ü&ñÊFW"w2ñÁC“ì¢552&˜W'FñW2¬∆WGFR6∆˜@¢Ê˜&’˜F&vWG3¢GW∆U∑7G"¬‚‚Â““Çê¢V«6S†¢ñbÊ˜Bó6ñÁ7FÊ6RáF&vWG2¬Ü∆ó7B¬GW∆Ríí˜"Ê˜BF&vWG3†¢&ó6RGóTW'&˜"Üb''B∑ñB'“ÊVVG2Êˆ‚÷V◊GíF&vWG26WVVÊ6R"ê¢Ê˜&’˜F&vWG2“GW∆RáBf˜"Bñ‚F&vWG2ê¢f˜"Bñ‚Ê˜&’˜F&vWG3†¢ñbÊ˜Bó6ñÁ7FÊ6RáB¬7G"í˜"Ê˜BÙÙ$§T5EıD$tUEÙîBÊ÷F6ÇáBì†¢&ó6Rf«VTW'&˜"Üb&ñÁf∆ñBF&vWBñB∑B'“ˆ‚'B∑ñB'“"ê¢ñbñÁBÊ˜Bñ‚ÙÙ$§T5Eı%EıîÂC†¢&ó6Rf«VTW'&˜"Üb''B∑ñB'“ñÁB◊W7B&Rfñ∆¬˜"7G&ˆ∂R¬v˜B∑ñÁB'“"ê¢ñbÊ˜Bó6ñÁ7FÊ6RÜFVfV«B¬7G"í˜"Ê˜Bı%EÙÑUÉbÊ÷F6ÇÜFVfV«Bì†¢&ó6Rf«VTW'&˜"Üb''B∑ñB'“FVfV«B◊W7B&R5%$tt$"¬v˜B∂FVfV«B'“"ê¢˜WBÊVÊBá∞¢&ñB#¢ñB¿¢&∆&V¬#¢∆&V¬Á7G&óÇí¿¢'F&vWG2#¢Ê˜&’˜F&vWG2¿¢&FVfV«B#¢FVfV«BÊ∆˜vW"Çí¿¢'ñÁB#¢ñÁB¿¢“ê¢&WGW&‚GW∆RÜ˜WBê††¶FVb˜f∆ñFFU˜'E˜66˜Rá66˜S¢7G"¬Ê÷S¢7G"“'66˜R"í”‚7G#†¢""/	˙™¢FÜRˆÊR6ÜV6≤f˜"66˜R˜"‚V∆V÷VÁBñBÜ∆WGFW"¬FÜV‚WFÚc2∆WGFW'2¬FñvóG2¬Ú˜"“í¬6Ü&VB'íFÜR'@¢ñ6∂W"¬7v∆ñ"w2V∆V÷VÁEˆV&Ê6R¬ˆ&¶V7E˜'Eˆ6ˆ∆˜'2¬WF6Ö˜6∂WF6Ö˜Ví¬ó&÷ñE˜6˜'E˜vfRÊBFWG&ó5ˆ&ˆ&BÇ3c"í‚"" ¢ñbÊ˜Bó6ñÁ7FÊ6Rá66˜R¬7G"í˜"Ê˜BÙÙ$§T5Eı%Eı44ıRÊgV∆∆÷F6Çá66˜Rì†¢&ó6Rf«VTW'&˜"Üb'∂Ê÷W“◊W7B÷F6ÇµÙÙ$§T5Eı%Eı44ıRÁGFW&‚'“¬v˜B∑66˜R'“"ê¢&WGW&‚66˜P††¶FVbˆ&¶V7E˜'Eˆ6ˆ∆˜%ˆ6ˆÁG&ˆ«5ˆáF÷¬Ä¢¢¿¢66˜S¢7G"¿¢'G3¢6WVVÊ6U¥÷ñÊu∑7G"¬Áï’“¿¢ˆ&¶V7Eˆ∆&V√¢7G"“.8*Æ89n8+é8*~8*˛88Ç"¿¢'E˜6V∆V7Eˆ∆&V√¢7G"“.ò:éKÿ“"¿¢&W6WE˜'Eˆ∆&V√¢7G"“/	˙{“iz.ZÈÆ8æhãæ8í"¿¢&W6WEˆ∆≈ˆ∆&V√¢7G"“/	˙{“8û8û8niz.ZÈÆ8≤"¿¢6ˆÁG&ˆ≈ˆ6∆73¢7G"“&7G&¬÷'F‚"¿¢ñÊóFñ≈ˆ6ˆ∆˜#¢7G"¬ÊˆÊR“ÊˆÊR¿¢∆&V√¢7G"¬ÊˆÊR“ÊˆÊR¿¢6ˆ◊7C¢&ˆˆ¬“f«6R¿¢í”‚7G#†¢""%6Ü&VB	¯ÍÇñ6∂W"&˜rÜñG2∑66˜W“◊'F¬◊'B÷6ˆ∆˜&¬◊&W6WB◊'F¬◊&W6WB◊'G6ì¢'B6V∆V7B¬6ˆ∆˜"ñÁWB¿¢WBFÜR'B&6≤FÚóG2FVfV«B¬WBWfW'í'B&6≤‚&ñÊDˆ&¶V7E'D6ˆ∆˜'6ÜÙ$§T5Eı%EÙ4Ùƒı%5Ù•6í&ñÊG2óB‡¢∆&V∆Ê÷W2FÜR&˜rÜ'íFVfV«B'∂ˆ&¶V7Eˆ∆&V«ﬁ8Á∑'E˜6V∆V7Eˆ∆&V«ﬁ8Óàõ""ì≤6á&ˆ÷R76W26F∆ˆwVRv˜&B¬6Ú	¯…6ó2óB‡¢6ˆ◊7F6Ü˜w2ñ6ˆÁ2ˆÊ«íè	˙{“ˆÊR'B¬	˙{ﬂ	˙{“WfW'í'C≤FÜRv˜&G27FíFÜVó"Ê÷W2ÊBFˆˆ«Fó2í¬f˜"Ê'&˜r÷VÁR‚"" ¢62“˜f∆ñFFU˜'E˜66˜Rá66˜Rê¢Ê˜&÷∆ó¶VB“Ê˜&÷∆ó¶Uˆˆ&¶V7E˜'G2á'G2ê¢fó'7B“ñÊóFñ≈ˆ6ˆ∆˜"ñbñÊóFñ≈ˆ6ˆ∆˜"ó2Ê˜BÊˆÊRV«6RÊ˜&÷∆ó¶VE≥’≤&FVfV«B%–¢ñbÊ˜Bó6ñÁ7FÊ6RÜfó'7B¬7G"í˜"Ê˜Bı%EÙÑUÉbÊ÷F6ÇÜfó'7Bì†¢&ó6Rf«VTW'&˜"Ç&ñÊóFñ≈ˆ6ˆ∆˜"◊W7B&R5%$tt$"vÜV‚&˜fñFVB"ê¢R“∆÷&FFWáC¢W66RáFWáB¬V˜FS’G'VRê¢˜FñˆÁ2“""Ê¶ˆñ‚Übs∆˜Fñˆ‚f«VS“'∂Rá≤&ñB%“ó“#Á∂Rá≤&∆&V¬%“ó”¬ˆ˜Fñˆ„‚rf˜"ñ‚Ê˜&÷∆ó¶VBê¢Ê÷VB“∆&V¬ñb∆&V¬ó2Ê˜BÊˆÊRV«6Rb'∂ˆ&¶V7Eˆ∆&V«ﬁ8Á∑'E˜6V∆V7Eˆ∆&V«ﬁ8Óàõ" ¢FVb&W6WBÜ∂ñÊB¬6ñB¬ñ6ˆ‚ì†¢6Ü˜v‚“bv&ñ÷∆&V√“'∂Rá6ñBó“"FóF∆S“'∂Rá6ñBó“#Á∂ñ6ˆÁ“rñb6ˆ◊7BV«6RbsÁ∂Rá6ñBó“p¢&WGW&‚bs∆'WGFˆ‚GóS“&'WGFˆ‚"ñC“'∑67“◊∂∂ñÊG“"6∆73“'∂RÜ6ˆÁG&ˆ≈ˆ6∆72ó“"∑6Ü˜vÁ”¬ˆ'WGFˆ„‚p¢v˜&G2“""ñb6ˆ◊7BV«6RRá'E˜6V∆V7Eˆ∆&V¬ê¢&WGW&‚Übs∆Fób6∆73“&ˆ&¶V7B◊'B÷6ˆ∆˜'2"&ˆ∆S“&w&˜W"&ñ÷∆&V√“'∂RÜÊ÷VBó“"FF÷ˆ&¶V7B◊'B◊66˜S“'∑67“#‚p¢bs∆∆&V√Á∑v˜&G7”«6V∆V7BñC“'∑67“◊'B"&ñ÷∆&V√“'∂Rá'E˜6V∆V7Eˆ∆&V¬ó“#Á∂˜FñˆÁ7”¬˜6V∆V7C„¬ˆ∆&V√‚p¢bs∆∆&V√Ô	¯ÍÉ∆ñÁWBGóS“&6ˆ∆˜""ñC“'∑67“◊'B÷6ˆ∆˜""f«VS“'∂fó'7G“"&ñ÷∆&V√“'∂Rá'E˜6V∆V7Eˆ∆&V¬≤.8Óàõ""ó“#„¬ˆ∆&V√‚p¢≤&W6WBÇ'&W6WB◊'B"¬&W6WE˜'Eˆ∆&V¬Á&V÷˜fW&VfóÇÇ/	˙{“"íñb6ˆ◊7BV«6R&W6WE˜'Eˆ∆&V¬¬/	˙{“"ê¢≤&W6WBÇ'&W6WB◊'G2"¬&W6WEˆ∆≈ˆ∆&V¬Á&V÷˜fW&VfóÇÇ/	˙{“"íñb6ˆ◊7BV«6R&W6WEˆ∆≈ˆ∆&V¬¬/	˙{ﬂ	˙{“"í≤s¬ˆFóc‚rê††¢2'&˜w6W"ÜV«W"&ñÊDˆ&¶V7E'D6ˆ∆˜'2á66˜R¬'G2¬˜FñˆÁ2ñ¢&ñÊBFÜRñ6∂W"&˜rˆb66˜VFÚóG2'G2‡¢0¢2˜FñˆÁ6Ü∆¬˜FñˆÊ¬ì¢&ˆ˜FávÜW&RFÜR&˜ró2¬FVfV«BFˆ7V÷VÁF≤&˜rÊ˜BñWBˆ‚FÜRvRv˜&∑2FˆÚí¬ñÁF ¢2Üá'B¬ÜWÇñ¬ÜWÜÁV∆¬f˜"FÜRFVfV«C≤'íFVfV«BFÜR'Bw2F&vWG6vWBóG2ñÁFGG&ñ'WFRí¬6fVF ¢2Ü∂ñC¢"7'&vv&"'÷FÚ7F'Bg&ˆ“íÊBˆ‰6ÜÊvVÜ6∆∆VBvóFÇFÜR6ÜÊvVB6ˆ∆˜'2¬g&W6Ç∂ñC¢"7'&vv&"'÷Üˆ∆FñÊrˆÊ«ê¢2FÜR'G2FÜBFñffW"g&ˆ“FÜVó"FVfV«Bí‚&WGW&Á2∑7ñÊ2¬6ÜÊvVB¬6WB¬∆ˆG÷Ü∆ˆBÜ6ˆ∆˜'2ñ7F'G2˜fW"g&ˆ“˜FÜW"∂W@¢26ˆ∆˜'2¬2&W7F˜&VBfñ∆R˜"7V∆¬'&ñÊw2FÜV“¬vóFÜ˜WBˆ‰6ÜÊvRí‡§Ù$§T5Eı%EÙ4Ùƒı%5Ù•2“"""&gVÊ7Fñˆ‚&ñÊDˆ&¶V7E'D6ˆ∆˜'2á66˜R¬'G2¬∑&ˆ˜B“Fˆ7V÷VÁB¬ñÁB¬6fVB“∑“¬ˆ‰6ÜÊvW““∑“í∞¢6ˆÁ7BB“7VffóÇ”‚&ˆ˜BÁVW'ï6V∆V7F˜"Ü∂ñC“"G∑66˜W““G∑7Vffóá“%÷ì∞¢6ˆÁ7B'E6V¬“BÇw'Brí¬'D6ˆ∆˜"“BÇw'B÷6ˆ∆˜"rì∞¢6ˆÁ7B'D'îñB“ñB”‚'G2ÊfñÊBá”‚ÊñB””“ñBì∞¢6ˆÁ7B6ÜÊvVB“ˆ&¶V7BÊ7&VFRÜÁV∆¬ì∞¢6ˆÁ7BG&r“ñÁB«¬Çá7V2¬ÜWÇí”‚∞¢f˜"Ü6ˆÁ7BñBˆb7V2ÁF&vWG2íFˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÜñBìÚÁ6WDGG&ñ'WFRá7V2ÁñÁB¬ÜWÇ«¬7V2ÊFVfV«Bì∞¢“ì∞¢6ˆÁ7BWB“á7V2¬ÜWÇí”‚∞¢6ˆÁ7Bf«VR“GóVˆbÜWÇ””“w7G&ñÊrrbbı‚5≥”ñ÷e◊≥g“BˆíÁFW7BÜÜWÇíÚÜWÇÁFÙ∆˜vW$66RÇí¢ÁV∆√∞¢ñbáf«VRbbf«VR”“7V2ÊFVfV«Bí6ÜÊvVE∑7V2ÊñE““f«VS≤V«6RFV∆WFR6ÜÊvVE∑7V2ÊñE”∞¢G&rá7V2¬6ÜÊvVE∑7V2ÊñE“«¬ÁV∆¬ì∞¢”∞¢6ˆÁ7B7ñÊ2“Çí”‚∞¢6ˆÁ7B7V2“'D'îñBá'E6V¬Áf«VRì∞¢ñbá7V2í'D6ˆ∆˜"Áf«VR“6ÜÊvVE∑7V2ÊñE“«¬7V2ÊFVfV«C∞¢”∞¢6ˆÁ7BFV∆¬“Çí”‚≤7ñÊ2Çì≤ˆ‰6ÜÊvSÚ‚á≤‚‚Ê6ÜÊvVG“ì≤”∞¢6ˆÁ7B6WB“ÜñB¬ÜWÇí”‚≤6ˆÁ7B7V2“'D'îñBÜñBì≤ñbá7V2í≤WBá7V2¬ÜWÇì≤FV∆¬Çì≤“”∞¢6ˆÁ7B∆ˆB“6ˆ∆˜'2”‚≤f˜"Ü6ˆÁ7B7V2ˆb'G2íWBá7V2¬6ˆ∆˜'2“ÁV∆¬bbˆ&¶V7BÊÜ4˜v‚Ü6ˆ∆˜'2¬7V2ÊñBíÚ6ˆ∆˜'5∑7V2ÊñE“¢ÁV∆¬ì≤7ñÊ2Çì≤”∞¢∆ˆBá6fVBì∞¢'E6V¬ÊFDWfVÁD∆ó7FVÊW"Çv6ÜÊvRr¬7ñÊ2ì∞¢'D6ˆ∆˜"ÊFDWfVÁD∆ó7FVÊW"ÇvñÁWBr¬Çí”‚6WBá'E6V¬Áf«VR¬'D6ˆ∆˜"Áf«VRíì∞¢BÇw&W6WB◊'BríÊFDWfVÁD∆ó7FVÊW"Çv6∆ñ6≤r¬Çí”‚6WBá'E6V¬Áf«VR¬ÁV∆¬íì∞¢BÇw&W6WB◊'G2ríÊFDWfVÁD∆ó7FVÊW"Çv6∆ñ6≤r¬Çí”‚≤f˜"Ü6ˆÁ7B7V2ˆb'G2íWBá7V2¬ÁV∆¬ì≤FV∆¬Çì≤“ì∞¢7ñÊ2Çì∞¢&WGW&‚∑7ñÊ2¬6WB¬∆ˆB¬6ÜÊvVC¢Çí”‚á≤‚‚Ê6ÜÊvVG“ó”∞ß–¢"" ††¶FVbˆ&¶V7E˜'Eˆ6ˆ∆˜'5˜'G5ˆß6ˆ‚á'G3¢6WVVÊ6U¥÷ñÊu∑7G"¬Áï’“í”‚7G#†¢""$•4Ù‚f˜"V÷&VBñ‚÷ˆGV∆R67&óG2ÖÖ52◊6fRf˜"¬í‚"" ¢Ê˜&÷∆ó¶VB“Ê˜&÷∆ó¶Uˆˆ&¶V7E˜'G2á'G2ê¢ñ∆ˆB“∞¢≤¢ß¬'F&vWG2#¢∆ó7Bá≤'F&vWG2%“ó“f˜"ñ‚Ê˜&÷∆ó¶V@¢–¢&WGW&‚67&óEˆß6ˆ‚áñ∆ˆB¬VÁ7W&Uˆ66ñì’G'VRê††•Ù•5≤&6á&ˆ÷RÊß2%““á6ÜV∆≈ˆß2Çí∞¢"ÚÚ	¯ÍÇ)©û˚àÚw2	˙∫r'G3¢Ù$§T5Eı%EÙ4Ùƒı%5Ù•2w2&ñÊDˆ&¶V7E'D6ˆ∆˜'5∆‚"≤Ù$§T5Eı%EÙ4Ùƒı%5Ù•2∞¢"ÚÚ	¯ÍÇ)©û˚àÚw26ˆ∆˜'3¢VíÊß2w2&ñÊEFÜV÷R¬FÜR6÷R∆ñÊW2ÜˆÊR6Üˆñ6R¬7v"◊FÜV÷R¬f˜"WfW'ívRˆbFÜó2˜&ñvñ‚ï∆‚"∞¢ˆß5˜F∂RÇ'VíÊß2"¬&&ñÊEFÜV÷R"í∞¢ˆß5˜F∂RÇ'VíÊß2"¬&6˜ïFWáB"í∞¢ˆß5˜F∂RÇ'VíÊß2"¬&ˆÊ6R"í∞¢"ÚÚ	˘9¬)©û˚àÚw27V∆√¢&V6˜&G2Êß2w26fUFWáBÚ6fU7FFRÊBvÜBFÜWí7FÊBˆ‚¬FÜR6÷R∆ñÊW5∆‚"∞¢&RÁ6V&6Çá"%Ê6ˆÁ7B¥‰“‚£ÚÉÛ’ÊgVÊ7Fñˆ‚∆ñ˜WD&óG2í"¬Ù•5≤'&V6˜&G2Êß2%“¬&R‰“¬&RÂ2ï≥“Á&W∆6RÇ&Wá˜'BgVÊ7Fñˆ‚"¬&gVÊ7Fñˆ‚"í≤""""ÚÚ	˙{FÜR6á&ˆ÷RˆbFˆˆ¬vS¢FÜR&ˆ&B¬FÜR÷VÁW2ÊB	¯…ˆbv˜&∆Bw26ÜV∆¬¬vóFÇÊÚ÷‡¢ÚÚ	˘y.˚àÚó2FÜó2vR(	Bˆ‚67&VV‚ˆbfñWw2¬FÜRfñWrFÜB6Ü˜w3¢óG6V∆bè	˘8“í¬óG26V7FñˆÁ2áFÜRÉ"ˆb∆÷ñ„‚íÊBFÜR&˜w2óBvfR¬V6ÇvóFÇ)àb‚*Ÿ∆ó7G2FÜR7F'&VB∆6W2ˆ`¢ÚÚWfW'ívR6Ü&ñÊrFÜR6á&ˆ÷Rw2ñBÜ∆6Ró2óG2FÇÊBg&v÷VÁBˆ‚FÜó26óFRí¬6ÚFÜWífˆ∆∆˜rñ˜Rg&ˆ“Fˆˆ¬FÚFˆˆ¬¬2	¯… ¢ÚÚFˆW2‚(˙˛˚àÚ7F˜2FÜR&ˆ&C≤(∫Ú÷˜fW2FÜó267&VV‚FÚóG2F˜¬VÊB˜"ÊV&W7B˜fW&f∆˜vñÊr67&ˆ∆≈ˆáF÷¬&Vvñˆ‚‚Ê˜FÜñÊrV«6Ró2∂WB˜"6VÁB‡¢Ú¢¢	˘9“vÜB‚V∆V÷VÁB6Ü˜w2¬2÷&∂F˜v„¢ÜVFñÊw2¬&w&á2¬∆ó7G2¬F&∆W2Ñtd“í¬V˜FW2¬6ˆFRÜfVÊ6R¬vóFÇóG2∆ÊwVvRvÜV‚FÜP¢&∆ˆ6≤6ó2ˆÊRí¬∆ñÊ∑2ÊBñ÷vW2'íFÜVó"FG&W72¬ÊFófR÷FÇ'íóG2FWáB¬fñwW&R¬6Áf2˜"∆ñW"'íóG2∆&V¬‚vÜBó2ÜñFFV‚¿¢67&óB¬7Gñ∆R¬FV◊∆FR¬6áWBFñ∆ˆrÊBFÜR6óFRw2˜v‚6á&ˆ÷RÊBfˆ˜B&R∆VgB˜WC≤f˜&“fñV∆BvófW2óG2f«VR‚¢¶Wá˜'BgVÊ7Fñˆ‚÷&∂F˜v‰&∆ˆ6∑2áFWáBó∂ñbáGóVˆbFWáB”“w7G&ñÊrróFá&˜rÊWrW'&˜"Çv÷&∂F˜v‚ó2FWáBrì≤ÚÚ	˙{óFÜˆ‚w2÷&∂F˜vÂˆ&∆ˆ6∑2¬&∆ˆ6≤f˜"&∆ˆ6∞¢6ˆÁ7Bv˜&G3◊C”ÁBÁ&W∆6RÇÚ≈≤ÖµÂ≈’“¢ï≈’¬Öµ‚ï“•¬íˆr¬rCríÁ&W∆6RÇı≈≤ÖµÂ≈’“¢ï≈’¬ÇÖµ‚ï“¢ï¬íˆr¬rCÇC"íríÁ&W∆6RÇˆÖµÊ“¢ñˆr¬rCríÁ&W∆6RÇÚÉÛ¬≈¬ï¬•¬£Úˆr¬rríÁ&W∆6RÇı≈¬Öµ≈∆•ı≈µ≈◊≈“íˆr¬rCrí¿¢∆ñÊW3◊FWáBÁ&W∆6RÇı«%∆‚ˆr¬u∆‚ríÁ7∆óBÇu∆‚rí∆&∆ˆ6∑3’µ”∂∆WBì”∞¢vÜñ∆RÜì∆∆ñÊW2Ê∆VÊwFÇó∂6ˆÁ7B∆ñÊS÷∆ñÊW5∂ï“∆fVÊ6S“ı‚Ü≥2«“íÖµ«r≤’“¢íBÚÊWÜV2Ü∆ñÊRì∞¢ñbÜfVÊ6Ró∂∆WBVÊC÷í≥∑vÜñ∆RÜVÊC∆∆ñÊW2Ê∆VÊwFÇbf∆ñÊW5∂VÊE“”÷fVÊ6U≥“ñVÊB≤≥∂&∆ˆ6∑2ÁW6Çá∂∂ñÊC¢v6ˆFRr∆∆Ês¶fVÊ6U≥%“«FWáC¶∆ñÊW2Á6∆ñ6RÜí≥∆VÊBíÊ¶ˆñ‚Çu∆‚ró“ì∂ì÷VÊB≥∂6ˆÁFñÁVW–¢6ˆÁ7BÜVFñÊs“ı‚Ç7≥√g“íÇ‚¢íBÚÊWÜV2Ü∆ñÊRí∆óFV”“ı‚Ç¢íÇ“≈∆Bµ¬‚íÇ‚¢íBÚÊWÜV2Ü∆ñÊRì∞¢ñbÇ∆ñÊRÁG&ñ“Çíñí≤≥∞¢V«6RñbÜÜVFñÊró∂&∆ˆ6∑2ÁW6Çá∂∂ñÊC¢vÜVFñÊrr∆∆WfV√¶ÜVFñÊu≥“Ê∆VÊwFÇ«FWáCßv˜&G2ÜÜVFñÊu≥%“ó“ì∂í≤∑–¢V«6RñbÜ∆ñÊS””“r“““ró∂&∆ˆ6∑2ÁW6Çá∂∂ñÊC¢w'V∆Rw“ì∂í≤∑–¢V«6RñbÜóFV“ó∂&∆ˆ6∑2ÁW6Çá∂∂ñÊC¢vóFV“r∆FWFÉ§÷FÇÊ÷ñ‚Ñ÷FÇÊf∆ˆ˜"ÜóFV’≥“Ê∆VÊwFÇÛ"í√Çí∆÷&≥¶óFV’≥%”””“r“sÚ~(
"s¶óFV’≥%“ÁG&ñ“ÇíÁ6∆ñ6RÉ√Çí«FWáCßv˜&G2ÜóFV’≥5“ó“ì∂í≤∑–¢V«6RñbÜ∆ñÊRÁ7F'G5vóFÇÇw¬ríbf∆ñÊRÊVÊG5vóFÇÇr¬ríó∂6ˆÁ7B&˜w3’µ”∞¢vÜñ∆RÜì∆∆ñÊW2Ê∆VÊwFÇbf∆ñÊW5∂ï“Á7F'G5vóFÇÇw¬ríbf∆ñÊW5∂ï“ÊVÊG5vóFÇÇr¬ríó∑&˜w2ÁW6ÇÜ∆ñÊW5∂ï“Á6∆ñ6RÉ"¬”"íÁ7∆óBÇÚÉÛ¬≈¬ï«¬ÚíÊ÷Ü3”Áv˜&G2Ü2ÁG&ñ“Çíííì∂í≤∑–¢&∆ˆ6∑2ÁW6Çá∂∂ñÊC¢wF&∆Rr«&˜w3ß&˜w2Êfñ«FW"Çá&˜r∆‚ì”Ê‚””««&˜rÁ6ˆ÷RÜ3”Ê2”“r“““ríó“ó–¢V«6W∂6ˆÁ7BV˜FS÷∆ñÊRÁ7F'G5vóFÇÇs‚rí«6ñC’µ”∞¢vÜñ∆RÜì∆∆ñÊW2Ê∆VÊwFÇbf∆ñÊW5∂ï“ÁG&ñ“Çíbf∆ñÊW5∂ï“Á7F'G5vóFÇÇs‚rì””◊V˜FRbbá6ñBÊ∆VÊwFÇbbı‚ÉÛ¶≥2«’µ«r≤’“ß¬7≥√g“‚ß¬““◊¬¢ÉÛ¢“≈∆Bµ¬‚í‚ß≈«¬‚¢«¬íBÚÁFW7BÜ∆ñÊW5∂ï“ííó∑6ñBÁW6ÇáV˜FSˆ∆ñÊW5∂ï“Á&W∆6RÇı„‚ÚÚ¬rrì¶∆ñÊW5∂ï“ì∂í≤∑–¢&∆ˆ6∑2ÁW6Çá∂∂ñÊCßV˜FSÚwV˜FRs¢wFWáBr«FWáCß6ñBÊ÷á'C”Áv˜&G2á'BÁ&W∆6RÇÚBÚ¬rríííÊ¶ˆñ‚Çu∆‚ró“ó◊–¢&WGW&‚&∆ˆ6∑7–¶Wá˜'BgVÊ7Fñˆ‚vT÷&∂F˜v‚á&ˆ˜Bó∂ñbÇ&ˆ˜Bó&WGW&‚rs∞¢6ˆÁ7B6∂ó“w67&óB«7Gñ∆R«FV◊∆FR∆Ê˜67&óB≈∂ÜñFFVÂ“≈∂&ñ÷ÜñFFV„“'G'VR%“∆Fñ∆ˆs¶Ê˜BÖ∂˜VÂ“í≈∂FF◊Ví÷6á&ˆ÷U“≈∂FF÷6á&ˆ÷R÷F˜FVE“¬ÁVí÷Fˆ˜"÷fˆ˜B¬ÁVí÷6á&ˆ÷Rr¿¢'3◊S”Á∑G'ó∑&WGW&‚ÊWrU$¬áR«&ˆ˜BÊ&6UU$ó«∆∆ˆ6Fñˆ‚Êá&VbíÊá&Vg÷6F6á∑&WGW&‚W◊“∆6∆V„◊C”ÁBÁ&W∆6RÇı«2≤ˆr¬rrí¿¢∆&V√÷„”‚Ü‚ÊvWDGG&ñ'WFRÇv&ñ÷∆&V¬ró«∆‚ÊvWDGG&ñ'WFRÇwFóF∆Rró«∆‚ÊvWDGG&ñ'WFRÇv«Bró«¬rríÁG&ñ“Çí¿¢∂ñG3“Ü‚∆bì”Â≤‚‚Ê‚Ê6Üñ∆DÊˆFW5“Ê÷ÜbíÊ¶ˆñ‚Çrrí¿¢ñÊ∆ñÊS÷„”Á∂ñbÜ‚ÊÊˆFUGóS”””2ó&WGW&‚6∆V‚Ü‚ÊÊˆFUf«VRíÁ&W∆6RÇÚÖµ≈∆•ı≈µ≈’“íˆr¬u≈¬Crì∂ñbÜ‚ÊÊˆFUGóR””«∆‚Ê÷F6ÜW2á6∂óíó&WGW&‚rs∞¢6ˆÁ7BC÷‚Ê∆ˆ6ƒÊ÷R«É“Çì”Ê∂ñG2Ü‚∆ñÊ∆ñÊRíÁG&ñ“Çì∞¢ñbáC””“v'"ró&WGW&‚r∆‚s∂ñbáC””“w7G&ˆÊrw««C””“v"ró∂6ˆÁ7Bc◊ÇÇì∑&WGW&‚cÚr¢¢r∑b≤r¢¢s¢rw÷ñbáC””“vV“w««C””“víró∂6ˆÁ7Bc◊ÇÇì∑&WGW&‚cÚr¢r∑b≤r¢s¢rw–¢ñbáC””“v6ˆFRw««C””“v∂&Bw««C””“w6◊ró&WGW&‚vr∂‚ÁFWáD6ˆÁFVÁBÁ&W∆6RÇˆˆr¬|∏≤rí≤vs∞¢ñbáC””“vró∂6ˆÁ7Bc◊ÇÇó«∆∆&V¬Ü‚í∆É÷‚ÊvWDGG&ñ'WFRÇvá&Vbrì∑&WGW&‚á«∆É””“r2w«¬ıÊ¶f67&óC¢ˆíÁFW7BÜÇì˜c¢u≤r∑b≤u“Çr∂'2ÜÇí≤ríw–¢ñbáC””“vñ÷rró∂6ˆÁ7B7&3÷‚ÊvWDGG&ñ'WFRÇw7&2ró«¬rs∑&WGW&‚r≤r∂∆&V¬Ü‚í≤u“Çr≤ÇıÊFF¢ˆíÁFW7Bá7&2ìÚrs¶'2á7&2íí≤ríw–¢ñbáC””“v÷FÇró&WGW&‚vr∂6∆V‚Ü‚ÁFWáD6ˆÁFVÁBíÁG&ñ“Çí≤vs∞¢ñbáC””“w7frw««C””“v6Áf2w««C””“wfñFVÚw««C””“vVFñÚw««C””“vñg&÷Rró∂6ˆÁ7Bc÷∆&V¬Ü‚ì∑&WGW&‚cÚu≤r∑b≤u“s¢rw–¢ñbáC””“vñÁWBró∑&WGW&‚‚ÁGóS””“v6ÜV6∂&˜Çw«∆‚ÁGóS””“w&FñÚsÚÜ‚Ê6ÜV6∂VCÚu∑Ö“s¢u≤“rì¶‚ÁGóS””“vÜñFFV‚w«∆‚ÁGóS””“vfñ∆Rw«∆‚ÁGóS””“w77v˜&BsÚrs¶6∆V‚Ü‚Áf«VRó–¢ñbáC””“w6V∆V7Bró&WGW&‚6∆V‚Ü‚Á6V∆V7FVD˜FñˆÁ5≥”ÚÁFWáD6ˆÁFVÁG«¬rrì∂ñbáC””“wFWáF&Vró&WGW&‚6∆V‚Ü‚Áf«VRì∞¢&WGW&‚∂ñG2Ü‚∆ñÊ∆ñÊRó“¿¢6V∆√÷„”Ê∂ñG2Ü‚∆ñÊ∆ñÊRíÁG&ñ“ÇíÁ&W∆6RÇı«¬ˆr¬u≈«¬ríÁ&W∆6RÇı∆‚ˆr¬rró«¬rr¿¢F&∆S÷„”Á∂6ˆÁ7B&˜w3’≤‚‚Ê‚ÁVW'ï6V∆V7F˜$∆¬ÇwG"rï“Êfñ«FW"á#”Á"Ê6∆˜6W7BÇwF&∆Rrì””÷‚íÊ÷á#”Â≤‚‚Á"Ê6Üñ∆G&VÂ“Ê÷Ü6V∆¬íì∂ñbÇ&˜w2Ê∆VÊwFÇó&WGW&‚rs∞¢6ˆÁ7BvñGFÉ‘÷FÇÊ÷ÇÇ‚‚Á&˜w2Ê÷á#”Á"Ê∆VÊwFÇíí∆∆ñÊS◊#”‚w¬rµ≤‚‚Á"¬‚‚‰'&íávñGFÇ◊"Ê∆VÊwFÇíÊfñ∆¬Çrrï“Ê¶ˆñ‚Çr¬rí≤r¬s∞¢&WGW&Â∂∆ñÊRá&˜w5≥“í∆∆ñÊRÑ'&íávñGFÇíÊfñ∆¬Çr“““ríí¬‚‚Á&˜w2Á6∆ñ6RÉíÊ÷Ü∆ñÊRï“Ê¶ˆñ‚Çu∆‚rí≤u∆Â∆‚w“¿¢∆ó7C“Ü‚∆FWFÇì”Â≤‚‚Ê‚Ê6Üñ∆G&VÂ“Êfñ«FW"Ü∆ì”Ê∆íÊ∆ˆ6ƒÊ÷S””“v∆írbb∆íÊ÷F6ÜW2á6∂óííÊ÷ÇÜ∆í∆íì”Á∞¢6ˆÁ7B˜v„’≤‚‚Ê∆íÊ6Üñ∆DÊˆFW5“Êfñ«FW"Ü3”‚Ü2ÊÊˆFUGóS”””bbÜ2Ê∆ˆ6ƒÊ÷S””“wV¬w«∆2Ê∆ˆ6ƒÊ÷S””“vˆ¬ríííÊ÷ÜñÊ∆ñÊRíÊ¶ˆñ‚ÇrríÁG&ñ“Çí¿¢ÊW7FVC’≤‚‚Ê∆íÊ6Üñ∆G&VÂ“Êfñ«FW"Ü3”Ê2Ê∆ˆ6ƒÊ÷S””“wV¬w«∆2Ê∆ˆ6ƒÊ÷S””“vˆ¬ríÊ÷Ü3”Ê∆ó7BÜ2∆FWFÇ≥ííÊ¶ˆñ‚Çrrì∞¢&WGW&‚rrÁ&WVBÜFWFÇí≤Ü‚Ê∆ˆ6ƒÊ÷S””“vˆ¬sÚÜí≥í≤r‚s¢r“rí∂˜v‚≤u∆‚r∂ÊW7FVG“íÊ¶ˆñ‚Çrrí¿¢&∆ˆ6≥÷„”Á∂ñbÜ‚ÊÊˆFUGóS”””2ó∂6ˆÁ7Bc÷6∆V‚Ü‚ÊÊˆFUf«VRíÁG&ñ“Çì∑&WGW&‚cˆñÊ∆ñÊRÜ‚íÁG&ñ“Çí≤u∆Â∆‚s¢rw÷ñbÜ‚ÊÊˆFUGóR””«∆‚Ê÷F6ÜW2á6∂óíó&WGW&‚rs∞¢6ˆÁ7BC÷‚Ê∆ˆ6ƒÊ÷R∆É“ıÊÇÖ≥”e“íBÚÊWÜV2áBì∞¢ñbÜÇó∂6ˆÁ7Bc÷∂ñG2Ü‚∆ñÊ∆ñÊRíÁG&ñ“Çì∑&WGW&‚cÚr2rÁ&WVBÑÁV÷&W"ÜÖ≥“íí≤rr∑b≤u∆Â∆‚s¢rw–¢ñbáC””“ww««C””“w7V÷÷'íw««C””“vfñv6Fñˆ‚w««C””“v∆&V¬w««C””“v'WGFˆ‚w««C””“v˜WGWBró∂6ˆÁ7Bc÷∂ñG2Ü‚∆ñÊ∆ñÊRíÁG&ñ“Çì∑&WGW&‚cÚáC””“w7V÷÷'ísÚr¢¢r∑b≤r¢¢sßbí≤u∆Â∆‚s¢rw–¢ñbáC””“wV¬w««C””“vˆ¬ró∂6ˆÁ7Bc÷∆ó7BÜ‚√ì∑&WGW&‚c˜b≤u∆‚s¢rw÷ñbáC””“wF&∆Rró&WGW&‚F&∆RÜ‚ì∂ñbáC””“vá"ró&WGW&‚r““’∆Â∆‚s∞¢ñbáC””“w&Rró∂6ˆÁ7B∆Ês“ÚÉÛ•Á≈«2ñ∆ÊwVvR“Öµ«r≤’“≤íÚÊWÜV2ÇÜ‚ÁVW'ï6V∆V7F˜"Çv6ˆFRró«∆‚íÊ6∆74Ê÷W«¬rrìÚÂ≥◊«¬rr«c÷‚ÁFWáD6ˆÁFVÁBÁ&W∆6RÇı∆‚BÚ¬rrì∞¢6ˆÁ7BfVÊ6S“vrÁ&WVBÑ÷FÇÊ÷ÇÉ2¬‚‚‚ábÊ÷F6ÇÇˆ≤ˆró«≈µ“íÊ÷Ü””Ê“Ê∆VÊwFÇ≥ííì∑&WGW&‚fVÊ6R∂∆Êr≤u∆‚r∑b≤u∆‚r∂fVÊ6R≤u∆Â∆‚w–¢ñbáC””“v&∆ˆ6∑V˜FRró∂6ˆÁ7Bc÷∂ñG2Ü‚∆&∆ˆ6≤íÁG&ñ“Çì∑&WGW&‚c˜bÁ7∆óBÇu∆‚ríÊ÷Ü√”‚s‚r∂¬íÊ¶ˆñ‚Çu∆‚rí≤u∆Â∆‚s¢rw–¢ñbáC””“v÷FÇw««C””“vñ÷rw««C””“w7frw««C””“v6Áf2w««C””“wfñFVÚw««C””“vVFñÚw««C””“vñg&÷Rw««C””“vñÁWBw««C””“w6V∆V7Bw««C””“wFWáF&Vw««C””“vw««C””“w7‚w««C””“w7G&ˆÊrw««C””“vV“w««C””“v6ˆFRw««C””“v"w««C””“víró∂6ˆÁ7Bc÷ñÊ∆ñÊRÜ‚íÁG&ñ“Çì∑&WGW&‚c˜b≤u∆Â∆‚s¢rw–¢6ˆÁ7Bf∆˜s’≤‚‚Ê‚Ê6Üñ∆DÊˆFW5“Á6ˆ÷RÜ3”Ê2ÊÊˆFUGóS”””2bf2ÊÊˆFUf«VRÁG&ñ“Çíì∞¢ñbÜf∆˜rbb≤‚‚Ê‚Ê6Üñ∆G&VÂ“Á6ˆ÷RÜ3”‚ı‚ÉÛ¶Ö≥”e◊««V«∆ˆ««F&∆W«&W∆&∆ˆ6∑V˜FW∆Fóg«6V7FñˆÁ∆'Fñ6∆W∆FWFñ«7∆fñwW&W∆f˜&◊∆fñV∆G6WG∆ÜVFW'∆fˆ˜FW'∆÷ñÁ∆Êg∆6ñFW∆á'∆F¬íBÚÁFW7BÜ2Ê∆ˆ6ƒÊ÷Rííó∂6ˆÁ7Bc÷∂ñG2Ü‚∆ñÊ∆ñÊRíÁG&ñ“Çì∑&WGW&‚c˜b≤u∆Â∆‚s¢rw–¢&WGW&‚∂ñG2Ü‚∆&∆ˆ6≤ó”∞¢&WGW&‚&∆ˆ6≤á&ˆ˜BíÁ&W∆6RÇı∆Á≥2«“ˆr¬u∆Â∆‚ríÁG&ñ“Çó–¢Ú¢¢ÊFófRfñV∆BÜñÁG2ˆ‚FÜR6óFR6ÜV∆¬¬ñÊ6«VFñÊr∆FW"fñWw2‚∂VWWFÜ˜&VB∆6VÜˆ∆FW'2ÊBÊWfW"6ÜÊvRfñV∆Bw2f«VS≤∆ñÊ∑2∂VWˆÊ«íWFÜ˜&VBFóF∆W2ÜÊÚ÷V6ÜÊñ6¬á&Vb6˜í¬3cÉrí‚¢¶gVÊ7Fñˆ‚&ñÊDfñV∆DÜñÁG2á&ˆ˜C÷Fˆ7V÷VÁBó∞¢ñbÇ&ˆ˜CÚÊFˆ7V÷VÁDV∆V÷VÁG«¬ˆÊ6RÇ&fñV∆B÷ÜñÁG2"«&ˆ˜Bíó&WGW&„∞¢6ˆÁ7BfñV∆G3“&ñÁWB«FWáF&V#∞¢6ˆÁ7BvVÊW&FVE∆6VÜˆ∆FW'3÷ÊWrvV¥÷Çì∞¢∆WBvT∆Ês◊&ˆ˜BÊFˆ7V÷VÁDV∆V÷VÁBÊ∆Ês∞¢6ˆÁ7BGóW3÷ÊWr6WBÖ≤'FWáB"¬'6V&6Ç"¬'FV¬"¬'W&¬"¬&V÷ñ¬"¬'77v˜&B"¬&ÁV÷&W"%“ì∞¢6ˆÁ7B6∆V„◊FWáC”‚áFWáG«¬""íÁG&ñ“ÇíÁ&W∆6RÇı«2≤ˆr¬""ì∞¢6ˆÁ7B∆&V√÷V√”Á∞¢6ˆÁ7BÊ÷VC÷6∆V‚ÇÜV¬ÊvWDGG&ñ'WFRÇ&&ñ÷∆&V∆∆VF'í"ó«¬""íÁ7∆óBÇı«2≤Úê¢Ê÷ÜñC”Á&ˆ˜BÊvWDV∆V÷VÁD'îñBÜñBìÚÁFWáD6ˆÁFVÁBíÊ¶ˆñ‚Ç""íì∞¢&WGW&‚Ê÷VG«∆6∆V‚ÜV¬ÊvWDGG&ñ'WFRÇ&&ñ÷∆&V¬"íó«¿¢6∆V‚Ö≤‚‚‚ÜV¬Ê∆&V«7«≈µ“ï“Ê÷ÜÊˆFS”ÊÊˆFRÁFWáD6ˆÁFVÁBíÊ¶ˆñ‚Ç""íì∞¢”∞¢6ˆÁ7BfñV∆C÷V√”Á∞¢6ˆÁ7B∆6VÜˆ∆FW#÷V¬ÊvWDGG&ñ'WFRÇ'∆6VÜˆ∆FW""ì∞¢ñbÇá∆6VÜˆ∆FW"”÷ÁV∆¬bg∆6VÜˆ∆FW"”÷vVÊW&FVE∆6VÜˆ∆FW'2ÊvWBÜV¬íó«∆V¬Á&VDˆÊ«ó«∆V¬ÊFó6&∆VG«¿¢ÜV¬Ê∆ˆ6ƒÊ÷S””“&ñÁWB"bbGóW2ÊÜ2ÜV¬ÁGóRííó&WGW&„∞¢6ˆÁ7B∆Ês÷V¬Ê6∆˜6W7BÇ%∂∆Êu”¶Ê˜BÜáF÷¬í"ìÚÊ∆Êw««vT∆Ês∞¢6ˆÁ7BÜñÁC÷∆&V¬ÜV¬ó«∆6á&ˆ÷Uv˜&BÜ∆ÊrÁFÙ∆˜vW$66RÇíÁ7∆óBÇ"“"ï≥“¬&fñV∆B÷ÜñÁB"ì∞¢6ˆÁ7Bf«VS÷ÜñÁBÊ∆VÊwFÉ√”#ˆÜñÁC¶ÜñÁBÁ6∆ñ6RÉ√íí≤.(
b#∞¢ñbáf«VR”◊∆6VÜˆ∆FW"ñV¬Á6WDGG&ñ'WFRÇ'∆6VÜˆ∆FW""«f«VRì∞¢vVÊW&FVE∆6VÜˆ∆FW'2Á6WBÜV¬«f«VRì∞¢”∞¢6ˆÁ7B66„÷ÊˆFS”Á∞¢ñbÜÊˆFRÊ÷F6ÜW3Ú‚ÜfñV∆G2íñfñV∆BÜÊˆFRì∞¢ÊˆFRÁVW'ï6V∆V7F˜$∆√Ú‚ÜfñV∆G2íÊf˜$V6ÇÜfñV∆Bì∞¢”∞¢6ˆÁ7Bg&÷S÷V√”Á∞¢ñbÇV¬Ê÷F6ÜW3Ú‚Ç&ñg&÷RÁVí◊fñWr÷g&÷U∑7&6Fˆ5“"íó&WGW&„∞¢6ˆÁ7BFˆ3÷V¬Ê6ˆÁFVÁDFˆ7V÷VÁC∞¢ñbÜFˆ3ÚÂU$¬Á7F'G5vóFÇÇ&&˜WCß7&6Fˆ2"íñ&ñÊDfñV∆DÜñÁG2ÜFˆ2ì∞¢”∞¢&ˆ˜BÊFDWfVÁD∆ó7FVÊW"Ç&∆ˆB"∆WfVÁC”Êg&÷RÜWfVÁBÁF&vWBí«G'VRì∞¢&ˆ˜BÊFDWfVÁD∆ó7FVÊW"Ç'Ví÷∆Êr"∆WfVÁC”Á∞¢ñbÇWfVÁBÊFWFñ√ÚÊ∆Êró&WGW&„∞¢vT∆Ês÷WfVÁBÊFWFñ¬Ê∆Ês∞¢&ˆ˜BÁVW'ï6V∆V7F˜$∆¬ÜfñV∆G2íÊf˜$V6ÇÜfñV∆Bì∞¢“ì∞¢&ˆ˜BÁVW'ï6V∆V7F˜$∆¬Ç&ñg&÷RÁVí◊fñWr÷g&÷U∑7&6Fˆ5“"íÊf˜$V6ÇÜg&÷Rì∞¢66‚á&ˆ˜Bì∞¢ñbáGóVˆb◊WFFñˆ‰ˆ'6W'fW#””“'VÊFVfñÊVB"ó&WGW&„∞¢ÊWr◊WFFñˆ‰ˆ'6W'fW"á&V6˜&G3”Á∞¢f˜"Ü6ˆÁ7B6ÜÊvRˆb&V6˜&G2ñf˜"Ü6ˆÁ7BÊˆFRˆb6ÜÊvRÊFFVDÊˆFW2ó66‚ÜÊˆFRì∞¢“íÊˆ'6W'fRá&ˆ˜BÊFˆ7V÷VÁDV∆V÷VÁB«∑7V'G&VSßG'VR∆6Üñ∆D∆ó7CßG'VW“ì∞ß–¶Wá˜'BgVÊ7Fñˆ‚&ñÊD6á&ˆ÷Rá&ˆ˜C÷Fˆ7V÷VÁBó∂&ñÊDfñV∆DÜñÁG2á&ˆ˜BÊ˜vÊW$Fˆ7V÷VÁG««&ˆ˜Bì∑&WGW&Â≤‚‚Á&ˆ˜BÁVW'ï6V∆V7F˜$∆¬Çu∂FF◊Ví÷6á&ˆ÷U“rï“Ê÷ÜV√”Á∂ñbÜV¬ÊÜ4GG&ñ'WFRÇvFF÷ß2ríó&WGW&‚V√∂V¬ÊFF6WBÊß3“rs∞¢6ˆÁ7B6áWC÷&ñÊD÷VÁW2ÜV¬í≈∂∆ˆB«6fU”◊7F˜&VBÇwVí÷6á&ˆ÷S¢r∂V¬ÊñBí∆∂WC÷∆ˆBÇí«6V√÷V¬ÁVW'ï6V∆V7F˜"Çu∂FF÷∆Êu“rí«vS◊”ÁÁ&W∆6RÇˆñÊFWÖ¬ÊáF÷¬BÚ¬rrì∂∆WB∆Ês÷V¬Ê∆Ês∞¢ñbÜV¬ÊFF6WBÁv˜&G2ñFEv˜&G2Ñ•4Ù‚Á'6RÜV¬ÊFF6WBÁv˜&G2í«G'VRì≤ÚÚ	¯…FÜR6óFRw2˜v‚Ê÷W0¢ÚÚ	¯…&V6ÜW2vÜBFÜó26á&ˆ÷R'&˜VváB∆ˆÊráFÜRFˆ˜"w2fˆ˜B¬	˙∫r¬FÜRví&6≤íÊBFV∆«2FÜR&W7Bá6î&˜VÊBí‡¢6ˆÁ7B÷ñÊS÷„”Á∂6ˆÁ7B3÷‚Ê6∆˜6W7BÇu∂FF◊Ví÷6á&ˆ÷U“≈∂FF◊Ví◊v˜&∆E“rì∑&WGW&‚7«∆3””÷V«“¿¢6ì◊#”Á6îñ‚á"∆∆Êr∆÷ñÊRí«6WD∆Ês◊FÛ”Á∂ñbÇ4Ö$Ù‘UÙƒ‰u2ÊñÊ6«VFW2áFÚíó&WGW&„∂∆Ês◊FÛ∂V¬Ê∆Ês◊FÛ∂ñbá6V¬ó6V¬Áf«VS◊FÛ∑6íÜFˆ7V÷VÁBì∞¢f˜"Ü6ˆÁ7BˆbV¬ÁVW'ï6V∆V7F˜$∆¬Çu∂FF÷ÜVE“ríó∂6ˆÁ7BÉ÷Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÜÊFF6WBÊÜVBì∂ñbÜÇñÊ∆7D6Üñ∆BÁFWáD6ˆÁFVÁC÷ÇÁFWáD6ˆÁFVÁBÁG&ñ“ÇíÁ6∆ñ6RÉ√Có“ÚÚ	˘y.˚àÚ6ó2FÜR6V7FñˆÁ22FÜWí&VBÊ˜p¢6î&˜VÊBáFÚ∆÷ñÊRó”∞¢&ñÊEFÜV÷RÜV¬ì≤ÚÚ	¯ÍÇóG26ˆÁG&ˆ«2&Rñ‚)©û˚à¢ÚÚ	˙∫rˆÊR7Gñ∆Rf˜"FÜR˜&ñvñ‚w2ÜVFW"f6S≤f∆Bó2FÜRFVfV«B¬6ˆ∆˜'27Fíñ‚FÜVó"WÜó7FñÊr'Bñ6∂W"‡¢6ˆÁ7Bf6U7Gñ∆S÷V¬ÁVW'ï6V∆V7F˜"Çu∂FF÷6á&ˆ÷R÷f6R◊7Gñ∆U“rì∞¢ñbÜf6U7Gñ∆Ró∂6ˆÁ7B∑&VE7Gñ∆R«w&óFU7Gñ∆U”÷∂VWW"Çw7v"÷f6R◊7Gñ∆Rrí¿¢«îf6U7Gñ∆S◊f«VS”Á∂6ˆÁ7B6Ü˜6V„◊f«VS””“w6ˆ∆ñBsÚw6ˆ∆ñBs¢vf∆Bs∂f6U7Gñ∆RÁf«VS÷6Ü˜6V„∞¢ñbÜ6Ü˜6V„””“w6ˆ∆ñBrñFˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÊFF6WBÁVîf6U7Gñ∆S÷6Ü˜6V„∞¢V«6RFV∆WFRFˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÊFF6WBÁVîf6U7Gñ∆S∑&WGW&‚6Ü˜6VÁ”∞¢«îf6U7Gñ∆Rá&VE7Gñ∆RÇíì∂f6U7Gñ∆RÊFDWfVÁD∆ó7FVÊW"Çv6ÜÊvRr¬Çì”Á∞¢6ˆÁ7B6Ü˜6V„÷«îf6U7Gñ∆RÜf6U7Gñ∆RÁf«VRì∑w&óFU7Gñ∆RÜ6Ü˜6V„””“vf∆BsˆÁV∆√¶6Ü˜6V‚ó“ó–¢ÚÚ	˙∫r)©û˚àÚw2&˜rˆbFÜR&˜VÊBf6Rw2'G3¢	¯ÍÇñÁG2FÜRvRw2“◊Ví÷v¶R”«'C‚ÜWfW'í	˙∫rÜW&Rfˆ∆∆˜w2í¬	˙{“WG2'B&6≥≤ˆÊ«íFÜP¢ÚÚ'G2FÜBFñffW"g&ˆ“FÜVó"FVfV«B&R∂WB¬ñ‚FÜó2'&˜w6W"¬f˜"WfW'ívRˆbFÜó2˜&ñvñ‚á7v"÷f6Rí¬2	¯ÍÇó2‡¢f˜"Ü6ˆÁ7B&˜rˆbV¬ÁVW'ï6V∆V7F˜$∆¬Çu∂FF÷6á&ˆ÷R÷f6U“ríó∂6ˆÁ7B7Gñ∆S÷Fˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÁ7Gñ∆R≈∑&VDf6R«w&óFTf6U”÷∂VWW"Çw7v"÷f6Rrì∂∆WB6fVC◊∑”∑G'ó∑6fVC‘•4Ù‚Á'6Rá&VDf6RÇíó««∑◊÷6F6á∑–¢&ñÊDˆ&¶V7E'D6ˆ∆˜'2á&˜rÁVW'ï6V∆V7F˜"Çu∂FF÷ˆ&¶V7B◊'B◊66˜U“ríÊFF6WBÊˆ&¶V7E'E66˜Rƒ•4Ù‚Á'6Rá&˜rÊFF6WBÁ'G2í«∑&ˆ˜Cß&˜r«6fVB¿¢ñÁC¢á'B∆ÜWÇì”ÊÜWÉ˜7Gñ∆RÁ6WE&˜W'GíÇr“◊Ví÷v¶R“r∑'BÊñB∆ÜWÇìß7Gñ∆RÁ&V÷˜fU&˜W'GíÇr“◊Ví÷v¶R“r∑'BÊñBí¿¢ˆ‰6ÜÊvS¶6ÜÊvVC”Áw&óFTf6RÑˆ&¶V7BÊ∂Wó2Ü6ÜÊvVBíÊ∆VÊwFÉÙ•4Ù‚Á7G&ñÊvñgíÜ6ÜÊvVBì¶ÁV∆¬ó“ó–¢ÚÚ	˘9¬ˆÊ«íÜ˜7Bw2Wá∆ñ6óF«í&Vvó7FW&VB∂Wó2&R˜'F&∆R¬WfV‚vÜV‚˜FÜW"6óFW26Ü&RóG2˜&ñvñ‚‡¢∆WB7V∆ƒ'W7ì÷f«6R«7V∆ƒWˆ6É”∞¢V¬ÊFDWfVÁD∆ó7FVÊW"Çv6∆ñ6≤r∆7ñÊ2S”Á∂6ˆÁ7B#÷RÁF&vWBÊ6∆˜6W7BÇu∂FF◊7V∆≈“rí«7V∆√÷#ÚÊ6∆˜6W7BÇu∂FF◊7V∆¬÷6ˆÊfñu“rì∞¢ñbÇ7V∆«««7V∆ƒ'W7ó««7V∆¬ÊÜñFFV‚ó&WGW&„∞¢6ˆÁ7B∑66˜R∆∂Wó7”‘•4Ù‚Á'6Rá7V∆¬ÊFF6WBÁ7V∆ƒ6ˆÊfñrí∆∆∆˜vVC÷ÊWr6WBÜ∂Wó2í¿¢&˜É◊7V∆¬ÁVW'ï6V∆V7F˜"Çu∂FF◊7V∆¬◊FWáE“rí«6ñC◊7V∆¬ÁVW'ï6V∆V7F˜"Çu∂FF◊7V∆¬◊6ñE“rí¿¢∂ñÊG3◊7V∆¬ÁVW'ï6V∆V7F˜"Çu∂FF◊7V∆¬÷∂ñÊG5“rí«FV∆√◊C”Á∑6ñBÁFWáD6ˆÁFVÁC◊G“∆Wˆ6É◊7V∆ƒWˆ6Ç¿¢7FófS“Çì”Á7V∆¬Êó46ˆÊÊV7FVBbb7V∆¬ÊÜñFFV‚bbÇ7V∆¬ÊÜ4GG&ñ'WFRÇvFF÷'Fñf7B◊7V∆¬ró«∆Wˆ6É””◊7V∆ƒWˆ6Çì∞¢7V∆ƒ'W7ì◊G'VS∑FV∆¬Çrrì∞¢6ˆÁ7B&W7F˜&S÷VÁG&ñW3”Á∞¢6ˆÁ7B6∆˜G3÷VÁG&ñW2Ê÷ÇÖ∂∂Wí«f«VU“ì”Â∂∂VWW"Ü∂Wíí«f«VU“í∆ˆ∆C◊6∆˜G2Ê÷ÇÖµ∑&VE’“ì”Á&VBÇíí«w&óGFV„’µ”∞¢f˜"Ü6ˆÁ7Bµ≤«w&óFU“«f«VU“ˆb6∆˜G2ó∂ñbÇw&óFRáf«VRíñ'&V≥∑w&óGFV‚ÁW6Çáw&óFRó–¢ñbáw&óGFV‚Ê∆VÊwFÉ””◊6∆˜G2Ê∆VÊwFÇó&WGW&‚G'VS∞¢ÚÚg&VRW76Rfó'7BÜ‚˜fW"◊V˜Fw&óFR÷íÜfRfñ∆VBí¬FÜV‚WB&6≤FÜR˜&ñvñÊ«2‡¢∆WB6ˆ◊∆WFS◊G'VS∞¢f˜"Ü6ˆÁ7Bw&óFRˆbw&óGFV‚ñ6ˆ◊∆WFS◊w&óFRÜÁV∆¬íbf6ˆ◊∆WFS∞¢w&óGFV‚Êf˜$V6ÇÇáw&óFR∆íì”Á∂ñbÜˆ∆E∂ï“”÷ÁV∆¬ñ6ˆ◊∆WFS◊w&óFRÜˆ∆E∂ï“íbf6ˆ◊∆WFW“ì∞¢FV∆¬Ç	˘J‚)™˚àÚr∂6á&ˆ÷Uv˜&BÜ∆Êr∆6ˆ◊∆WFSÚw7V∆¬÷fñ∆VBs¢w7V∆¬◊'Fñ¬ríì∑&WGW&‚f«6S∞¢”∞¢G'ó∂ñbÜ"ÊFF6WBÁ7V∆√””“ww&óFRró∂6ˆÁ7Bf«VW3‘ˆ&¶V7BÊg&ˆ‘VÁG&ñW2Ü∂Wó2Ê÷Ü≥”Â∂≤∆∂VWW"Ü≤ï≥“Çï“íÊfñ«FW"ÇÖ≤«e“ì”Áb”÷ÁV∆¬íì∞¢6ˆÁ7BFWáC÷vóB6fUFWáBá≤	˘9¬sßf«VW2«66˜W“∆∂ñÊG2Áf«VS””“&∂Ê#Ú&∂Ê#§ÁV÷&W"Ü∂ñÊG2Áf«VRíì∂ñbÜ7FófRÇíó∂&˜ÇÁf«VS◊FWáC∑FV∆¬Ç	˘9¬r¥ˆ&¶V7BÊ∂Wó2áf«VW2íÊ∆VÊwFÇó◊&WGW&Á–¢6ˆÁ7BFWáC÷&˜ÇÁf«VS∂∆WBv˜C÷ÁV∆√∞¢f˜"Ü6ˆÁ7B‚ˆbıµ«SFS’«Sñffe“ÚÁFW7BáFWáBìı≥Cìe”•≥cB¬&∂Ê"√#Ç√Cìe“ó∑G'ó∂v˜C÷vóB6fU7FFRáFWáB∆‚ì∂'&V∑÷6F6á∑◊–¢ñbÇv˜G««GóVˆbv˜B”“vˆ&¶V7Bw«¬ˆ&¶V7BÊÜ4˜v‚Üv˜B¬	˘9¬ríóFá&˜rÊWrW'&˜"ÇvÊ˜B7V∆¬ˆbFÜó26óFRrì≤ÚÚ	˘9¬FÜRˆÊRví¬Ê˜FÜñÊr76VBˆ‡¢6ˆÁ7Bf«VW3÷v˜E≤	˘9¬u”∞¢ñbÜv˜BÁ66˜R”◊66˜W«¬f«VW7««GóVˆbf«VW2”“vˆ&¶V7Bw«ƒ'&íÊó4'&íáf«VW2íóFá&˜rÊWrW'&˜"Çw7V∆¬66˜R˜"6ÜRrì∞¢6ˆÁ7BVÁG&ñW3‘ˆ&¶V7BÊVÁG&ñW2áf«VW2ì∞¢ñbÜVÁG&ñW2Á6ˆ÷RÇÖ∂∂Wí«f«VU“ì”‚∆∆˜vVBÊÜ2Ü∂Wíó««GóVˆbf«VR”“w7G&ñÊrríóFá&˜rÊWrW'&˜"ÇwVÁ&Vvó7FW&VB7V∆¬FFrì∞¢ñbÜ7FófRÇíbg&W7F˜&RÜVÁG&ñW2íñ∆ˆ6Fñˆ‚Á&V∆ˆBÇì∞¢÷6F6á∂ñbÜ7FófRÇíóFV∆¬Ç~)™˚àÚr∂6á&ˆ÷Uv˜&BÜ∆Êr¬w7V∆¬◊w&ˆÊrríó÷fñÊ∆«ó∑7V∆ƒ'W7ì÷f«6W◊“ê¢ÚÚ	˙{vÜBFÜR&˜w27FÊBñ‚f˜"ÜñFW2ˆÊ6RFÜó2'VÁ2ÜFF◊&W∆6W2í‚fñWrˆb67&VV‚ÜÊV¬¬g&÷VBí'&ñÊw2óG2˜v‚&˜w3†¢ÚÚñ‚)©û˚àÚÊB(∫ÚvÜñ∆RóB6Ü˜w2¬óG2∂Wó2vÚFÚóB¬ÊBvÜBFÜWí&W∆6RÜñFW2FÜW&R‚FÜR67&VV‚6ó2vÜñ6ÇáVí÷6á&ˆ÷R◊fñWs¢∂Ê÷R¬&ˆ˜G“í‡¢ÚÚ'Bˆbï6óñÂvT&ˆÚw2f˜VÊBñ‚FÜRfñWrè	˘+≤(xB	˘;í'&ñÊw2óG2&˜rˆ‚óG2˜v‚ÜFF÷6á&ˆ÷R÷WFÚí¬ÊBg&÷VBfñWrF∂W2	¯ÍÇFˆÚ‡¢ÚÚ	˘8≤	˘YÇvÜBv26˜ñVBá7v"÷6˜ñVBí˜"GóVBñÁFÚFÜRvRw2fñV∆G2¬ÊWvW7Bfó'7B¬2óFÜˆ‚w26W76ñˆÂˆ6∆ó˜6fR∂VW2óC∞¢ÚÚ∂WBñ‚FÜó2'&˜w6W"Ü∂VWW"í¬6Ú&V∆ˆB˜"Ê˜FÜW"vRˆbFÜR6óFR∂VW2óB¬ÊB	˙{í∆WG2óBvÚ‡¢6ˆÁ7B4ıîU3“wFWáF&V∂FF÷6á&ˆ÷R÷6˜ï“«&U∂FF÷6á&ˆ÷R÷6˜ï“∆∂FF÷6á&ˆ÷R÷6˜ï“∆'WGFˆÂ∂FF÷6á&ˆ÷R÷6˜ï“r¿¢6∆ó÷VÁS÷V¬ÁVW'ï6V∆V7F˜"Çu∂FF÷÷VÁS“&6∆ó%“rí∆ÜV∆D∆ó7C÷6∆ó÷VÁSÚÁVW'ï6V∆V7F˜"Çu∂FF÷6∆ó÷ÜV∆E“rí∆6∆ó6ñC◊C”Á∂6ˆÁ7BÛ÷6∆ó÷VÁSÚÁVW'ï6V∆V7F˜"Çu∂FF÷6∆ó◊6ñE“rì∂ñbÜÚñÚÁFWáD6ˆÁFVÁC◊G”∞¢6ˆÁ7E∂ÜV∆E&VB∆ÜV∆Ew&óFU”÷∂VWW"Çw7v"÷6∆órì∞¢∆WBÜV∆C“ÇÇì”Á∑G'ó∂6ˆÁ7Bc‘•4Ù‚Á'6RÜÜV∆E&VBÇíì∑&WGW&‚'&íÊó4'&íábì˜bÊfñ«FW"áC”ÁGóVˆbC””“w7G&ñÊrrbgBbgBÊ∆VÊwFÉ√’4U54îÙÂÙ4ƒïÙ‘ÖÙ4Ñ%2íÁ6∆ñ6RÉ≈4U54îÙÂÙ4ƒïÙ‘ÖÙTÂE$îU2ì•µ◊÷6F6á∑&WGW&Âµ◊◊“íÇì∞¢6ˆÁ7BG&tÜV∆C“Çì”Á∂ÜV∆Ew&óFRÜÜV∆BÊ∆VÊwFÉÙ•4Ù‚Á7G&ñÊvñgíÜÜV∆Bì¶ÁV∆¬ì∂ñbÇÜV∆D∆ó7Bó&WGW&„∂ÜV∆D∆ó7BÁ&W∆6T6Üñ∆G&V‚Ç‚‚ÊÜV∆BÊ÷ÇáB∆íì”Á∂6ˆÁ7B∆ì÷Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇv∆írí∆÷Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇv'WGFˆ‚rí∆∆ñÊS◊BÁ&W∆6RÇı«2≤ˆr¬rríÁG&ñ“Çì∞¢ÁGóS“v'WGFˆ‚s∂ÊFF6WBÊ6∆ó6˜ì’7G&ñÊrÜíì∂ÁFóF∆S◊BÁ6∆ñ6RÉ√S"ì∂ÁFWáD6ˆÁFVÁC“	˘YÇr≤Ü∆ñÊRÁ6∆ñ6RÉ√cBó«¬~)
2rì∂∆íÊVÊBÜì∑&WGW&‚∆ó“íì∞¢6∆ó÷VÁRÁVW'ï6V∆V7F˜"Çu∂FF÷6∆ó÷6∆V%“ríÊÜñFFV„“ÜV∆BÊ∆VÊwFá“¿¢∂VW÷S”Á∂6ˆÁ7BFWáC÷RÊFWFñ√ÚÁFWáC∂ñbáGóVˆbFWáB”“w7G&ñÊrró&WGW&„∂ÜV∆C◊6W76ñˆ‰6∆ó6fRÜÜV∆B«FWáBï≥”∂G&tÜV∆BÇó“¿¢ÚÚ)»˛˚àÚfñV∆Bw2FWáBˆÊ6RóBó26ÜÊvVC¢ÊWfW"6V7&WBÜ77v˜&B¬ˆÊR◊Fñ÷R6ˆFR¬6&C¢ÁíWFˆ6ˆ◊∆WFRFˆ∂V‚6ó26Úí˜ ¢ÚÚFF÷6á&ˆ÷R◊&ófFS≤WFˆ6ˆ◊∆WFS“&ˆfb"ˆÊ«íGW&Á2FÜR'&˜w6W"w27VvvW7FñˆÁ2ˆfbÜ6V&6Ç&˜Ç¬Ê÷Rí¬6ÚóBó2∂W@¢GóVC÷S”Á∂6ˆÁ7Bc÷RÁF&vWC∂ñbÇcÚÊ÷F6ÜW3Ú‚ÇwFWáF&V∆ñÁWC¶ó2Ö∑GóS◊FWáE“≈∑GóS◊6V&6Ö“≈∑GóS◊W&≈“≈∑GóS÷ÁV÷&W%“√¶Ê˜BÖ∑GóU“ííró«∆V¬Ê6ˆÁFñÁ2Übó«∆bÁ&VDˆÊ«ó«∆bÊ6∆˜6W7BÇu∂FF÷6á&ˆ÷R◊&ófFU“ríó&WGW&„∞¢ñbÇÚÖÁ≈«2íÜˆÊR◊Fñ÷R÷6ˆFW∆62◊∆7W'&VÁB◊77v˜&G∆ÊWr◊77v˜&BíˆíÁFW7BÜbÊvWDGG&ñ'WFRÇvWFˆ6ˆ◊∆WFRró«¬rríó&WGW&„∞¢6ˆÁ7BFWáC÷bÁf«VRÁG&ñ“Çì∂ñbáFWáBñ∂VWá∂FWFñ√ß∑FWáG◊“ó“¿¢∆ó7FV„÷Fˆ3”Á∂ñbÜFˆ3ÚÊFDWfVÁD∆ó7FVÊW"bfˆÊ6RÇv6∆ó¢r∂V¬ÊñB∆Fˆ2íó∂Fˆ2ÊFDWfVÁD∆ó7FVÊW"Çw7v"÷6˜ñVBr∆∂VWì∂Fˆ2ÊFDWfVÁD∆ó7FVÊW"Çv6ÜÊvRr«GóVBó◊“¿¢6∆ó÷7ñÊ2ÜB«&VBì”Á∂6ˆÁ7BFV∆√◊C”Á∂6ˆÁ7BÛ÷BÊ6∆˜6W7BÇu∂FF÷÷VÁU“rìÚÁVW'ï6V∆V7F˜"Çu∂FF÷6∆ó◊6ñE“≈∂FF◊6Ü&R◊6ñE“rì∂ñbÜÚñÚÁFWáD6ˆÁFVÁC◊G”≤ÚÚ	˘8≤óG2˜v‚¬(∫ÚFÜRvRw0¢FV∆¬Çrrì∑G'ó∂vóB6˜ïFWáBá&VBÇíì∂ñbÜBÊó46ˆÊÊV7FVBóFV∆¬Ç	˘8≤)»Rró÷6F6á∂ñbÜBÊó46ˆÊÊV7FVBóFV∆¬Ç	˘8≤)™˚àÚró◊”∞¢∆ó7FV‚ÜFˆ7V÷VÁBì∂G&tÜV∆BÇì∞¢ÜV∆D∆ó7CÚÊFDWfVÁD∆ó7FVÊW"Çv6∆ñ6≤r∆S”Á∂6ˆÁ7B÷RÁF&vWBÊ6∆˜6W7BÇu∂FF÷6∆ó÷6˜ï“rì∂ñbÇó&WGW&„∂RÁ&WfVÁDFVfV«BÇì∂RÁ7F˜&˜vFñˆ‚Çì∂6ˆÁ7BC÷ÜV∆E¥ÁV÷&W"ÜÊFF6WBÊ6∆ó6˜íï”∂ñbáB”◊VÊFVfñÊVBñ6∆óÜÜV∆D∆ó7B¬Çì”ÁBó“ì∞¢6∆ó÷VÁSÚÁVW'ï6V∆V7F˜"Çu∂FF÷6∆ó÷6∆V%“ríÊFDWfVÁD∆ó7FVÊW"Çv6∆ñ6≤r∆S”Á∂RÁ7F˜&˜vFñˆ‚Çì∂ÜV∆C’µ”∂G&tÜV∆BÇì∂6∆ó6ñBÇ	˙{í)»Rró“ì∞¢6ˆÁ7BÜñFS“á&ˆ˜B«6V¬ì”Á∂ñbá6V¬ñf˜"Ü6ˆÁ7B‚ˆb&ˆ˜BÁVW'ï6V∆V7F˜$∆¬á6V¬íó∂‚ÊÜñFFV„◊G'VS∂‚Á7Gñ∆RÁ6WE&˜W'GíÇvFó7∆ír¬vÊˆÊRr¬vñ◊˜'FÁBró◊”≤ÚÚ554Ù”¢g&÷Rw255∆∆˜w2ó@¢6ˆÁ7BÜ˜7Df˜&÷G3“ÜV¬ÊFF6WBÁvTf˜&÷G3ÛÚv÷&∂F˜v‚∆áF÷¬∆ß6ˆ‚ríÁ7∆óBÇr¬ríÊfñ«FW"Ñ&ˆˆ∆V‚ì∞¢∆WBfñWs÷ÁV∆¬«6Ü˜v‰Ê÷S÷ÁV∆¬∆7FófTf˜&÷G3÷Ü˜7Df˜&÷G2∆'Fñf7D÷ˆFS÷V¬ÊÜ4GG&ñ'WFRÇvFF◊vR÷f˜&÷G2ró«¬V¬ÁVW'ï6V∆V7F˜"Çu∂FF÷'Fñf7B◊7V∆¬◊&ˆ˜E“rì∞¢6ˆÁ7BFñÁC“Çì”Á∂6ˆÁ7BFˆ3◊fñWrbbáfñWrÊ˜vÊW$Fˆ7V÷VÁG««fñWrí∆#÷Fˆ2bfFˆ2”÷Fˆ7V÷VÁBbfFˆ2Ê&ˆGí«F˜÷Fˆ7V÷VÁBÊ&ˆGì∂ñbÇ"ó&WGW&„≤ÚÚ	¯ÍÇñÁFÚg&÷VBfñWp¢ñbÜ"ÊFF6WBÁVïFÜV÷UvS””◊VÊFVfñÊVBñ"ÊFF6WBÁVïFÜV÷UvS÷"ÊFF6WBÁVïFÜV÷W«¬rs∞¢ñbáF˜ÊFF6WBÁVïFÜV÷T6Ü˜6V‚”◊VÊFVfñÊVBó∂"ÊFF6WBÁVïFÜV÷T6Ü˜6V„◊F˜ÊFF6WBÁVïFÜV÷T6Ü˜6V„∂"ÊFF6WBÁVïFÜV÷S◊F˜ÊFF6WBÁVïFÜV÷T6Ü˜6VÁ÷V«6W∂FV∆WFR"ÊFF6WBÁVïFÜV÷T6Ü˜6V„∂"ÊFF6WBÁVïFÜV÷S÷"ÊFF6WBÁVïFÜV÷UvW◊“¿¢ÚÚF˜B˜B÷ñ‚5t"wVñFR˜VÊW'2¬Ê˜BFÜVó"6ˆÁFVÁG2˜"&VÜfñ˜"‡¢ÜV«6˜W&6W3“v'WGFˆÂ∂FF÷6á&ˆ÷R÷ÜV«“&ÜñÁB%“∆'WGFˆÂ∂FF÷6á&ˆ÷R÷ÜV«“&÷ÁV¬%“r¿¢ÜV«F&vWC“á&ˆ˜B«7&2ì”Á∂6ˆÁ7BF&vWC◊7&2Ê˜vÊW$Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBá7&2ÊvWDGG&ñ'WFRÇv&ñ÷6ˆÁG&ˆ«2ró«¬rrì∞¢&WGW&‚F&vWBbg&ˆ˜BÊ6ˆÁFñÁ2áF&vWBíbgF&vWBÊ÷F6ÜW2á7&2ÊFF6WBÊ6á&ˆ÷TÜV«””“vÜñÁBsÚu∂FF◊Ví◊F˜W%“s¢vFñ∆ˆu∂FF◊Ví◊6ÜVWE“rì˜F&vWC¶ÁV∆«“¿¢6∆˜6TÜV«◊&ˆ˜C”Á∂f˜"Ü6ˆÁ7B7&2ˆb&ˆ˜BÁVW'ï6V∆V7F˜$∆¬ÜÜV«6˜W&6W2íó∂6ˆÁ7BF&vWC÷ÜV«F&vWBá&ˆ˜B«7&2ì∂ñbÇF&vWBñ6ˆÁFñÁVS∞¢ñbáF&vWBÊ÷F6ÜW2ÇvFñ∆ˆu∂˜VÂ“ríóF&vWBÊ6∆˜6RÇw&W∆6VBrì∞¢f˜"Ü6ˆÁ7BFñ∆ˆrˆbF&vWBÁVW'ï6V∆V7F˜$∆¬ÇvFñ∆ˆu∂˜VÂ“ríñFñ∆ˆrÊ6∆˜6RÇw&W∆6VBró◊“¿¢ÚÚ)Ÿ2FÜRfñWrw2÷ÁV«2á6ÜVWEˆáF÷¬íÊB	˘*óG2ÜñÁG2áF˜W%ˆáF÷¬íñ‚FÜVó"˜v‚6ñFR÷VÁW2¬V6Ç6Ü˜v‚vÜñ∆RFÜRfñWrÜ2ˆÊS∞¢ÚÚvóFÇˆÊR¬óG2V÷ˆ¶í˜VÁ2óBBˆÊ6P¢ÜV«÷VÁW3◊∂÷ÁV√¢vÜV«r∆ÜñÁC¢vÜñÁBw“¿¢F˜DÜV«“Çì”Á∂f˜"Ü6ˆÁ7B‚ˆbV¬ÁVW'ï6V∆V7F˜$∆¬Çu∂FF÷6á&ˆ÷R÷ÜV«◊&˜u“ríñ‚Á&V÷˜fRÇì∞¢6ˆÁ7B&ˆ˜C◊fñWw«∆Fˆ7V÷VÁC∞¢f˜"Ü6ˆÁ7B7&2ˆb&ˆ˜BÁVW'ï6V∆V7F˜$∆¬ÜÜV«6˜W&6W2íó∞¢6ˆÁ7B÷VÁS÷V¬ÁVW'ï6V∆V7F˜"Çu∂FF÷÷VÁS“"r∂ÜV«÷VÁW5∑7&2ÊFF6WBÊ6á&ˆ÷TÜV«“≤r%“rí«ÊV√÷÷VÁSÚÁVW'ï6V∆V7F˜"ÇrÁVí◊v˜&∆B◊ÊV¬rì∞¢ñbÇÊV««∆V¬Ê6ˆÁFñÁ2á7&2ó««7&2ÊFó6&∆VG««7&2Ê6∆˜6W7BÇu∂ÜñFFVÂ“≈∂&ñ÷ÜñFFV„“'G'VR%“ró«¬ÜV«F&vWBá&ˆ˜B«7&2íñ6ˆÁFñÁVS∞¢6ˆÁ7B&˜w3÷Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇwV¬rí∆∆ì÷Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇv∆írí∆÷Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇv'WGFˆ‚rì∞¢&˜w2Ê6∆74Ê÷S“wVí◊v˜&∆B◊&˜w2s∑&˜w2ÊFF6WBÊ6á&ˆ÷TÜV«&˜s◊7&2ÊFF6WBÊ6á&ˆ÷TÜV«∞¢ÁGóS“v'WGFˆ‚s∂Á6WDGG&ñ'WFRÇv&ñ÷Ü7˜Wr¬vFñ∆ˆrrì∂ÁFWáD6ˆÁFVÁC◊7&2ÁFWáD6ˆÁFVÁBÁG&ñ“Çì∞¢ÊFDWfVÁD∆ó7FVÊW"Çv6∆ñ6≤r∆S”Á∂RÁ&WfVÁDFVfV«BÇì∂RÁ7F˜&˜vFñˆ‚Çì∞¢ñbÇáfñWw«∆Fˆ7V÷VÁBí”◊&ˆ˜G«¬7&2Êó46ˆÊÊV7FVG««7&2ÊFó6&∆VG««7&2Ê6∆˜6W7BÇu∂ÜñFFVÂ“≈∂&ñ÷ÜñFFV„“'G'VR%“ró«¬ÜV«F&vWBá&ˆ˜B«7&2íó&WGW&„∞¢6áWBÇì∂÷VÁRÁVW'ï6V∆V7F˜"Çw7V÷÷'írìÚÊfˆ7W2Çì∑7&2Ê6∆ñ6≤Çó“ì∞¢∆íÊVÊBÜì∑&˜w2ÊVÊBÜ∆íì∑ÊV¬ÊVÊBá&˜w2ì∞¢7&2Á7Gñ∆RÁ6WE&˜W'GíÇvFó7∆ír¬vÊˆÊRr¬vñ◊˜'FÁBrì∑7&2ÊFF6WBÊ6á&ˆ÷TF˜FVC“rs∞¢–¢f˜"Ü6ˆÁ7B∂ñÊBˆbˆ&¶V7BÁf«VW2ÜÜV«÷VÁW2íó∂6ˆÁ7B÷VÁS÷V¬ÁVW'ï6V∆V7F˜"Çu∂FF÷÷VÁS“"r∂∂ñÊB≤r%“rì∞¢ñbÜ÷VÁRó∂÷VÁRÊÜñFFV„“÷VÁRÁVW'ï6V∆V7F˜"Çu∂FF÷6á&ˆ÷R÷ÜV«◊&˜u“rì∂ñbÜ÷VÁRÊÜñFFV‚ñ÷VÁRÊ˜V„÷f«6W◊◊“¿¢ÚÚ	˙z“Ê˜FÜW"fñWrÜ&˜WFR6ÜÊvR¬óG2∆ˆFñÊrñÊ6«VFVBí6∆˜6W2FÜR6ñFRw2˜V‚÷VÁW2¬	˘*¬6ñFR¬ÊB6∆V'2vÜB	˘+‚	˘8"6ñB¬6ÚÊ¢ÚÚ÷VÁR7Fó2˜fW"FÜRÊWáBfñWrvóFÇFÜR∆7BˆÊRw2&˜w2˜"v˜&G2Ü◊ñˆ‚÷&ñˆñÊf˜&÷Fñ72ÊvóFáV"ÊñÚ3ÉÇí‡¢Ü˜7C“ÜÊ÷R«&ˆ˜B∆∆ˆFñÊs÷f«6Rì”Á∑7V∆ƒWˆ6Ç≤≥∂V¬ÁFˆvv∆TGG&ñ'WFRÇvFF◊Ví◊fñWr÷∆ˆFñÊrr∆∆ˆFñÊrì∞¢ñbÇÜÊ÷SÛˆÁV∆¬í”◊6Ü˜v‰Ê÷Ró∑6Ü˜v‰Ê÷S÷Ê÷SÛˆÁV∆√∑6áWBÜV¬ÁVW'ï6V∆V7F˜"Çu∂FF÷÷VÁS÷6ÜE“ríì∂f˜"Ü6ˆÁ7BÚˆbV¬ÁVW'ï6V∆V7F˜$∆¬Çu∂FF◊6fR◊6ñE“≈∂FF÷˜V‚◊6ñE“ríñÚÁFWáD6ˆÁFVÁC“rw÷ñbáfñWrbgfñWr”“á&ˆ˜G«∆Fˆ7V÷VÁBíñ6∆˜6TÜV«áfñWrì∂∆ó7FV‚á&ˆ˜CÚÊ˜vÊW$Fˆ7V÷VÁG««&ˆ˜Bì∞¢f˜"Ü6ˆÁ7B‚ˆbV¬ÁVW'ï6V∆V7F˜$∆¬Çu∂FF÷6á&ˆ÷R÷Ü˜7FVE“ríñ‚Á&V÷˜fRÇì∑fñWs◊&ˆ˜G«∆Fˆ7V÷VÁC∞¢6ˆÁ7B˜v„÷∆ˆFñÊsıµ”•≤‚‚ÊV¬ÁVW'ï6V∆V7F˜$∆¬ÇwFV◊∆FU∂FF÷6á&ˆ÷R◊fñWu“rï“Êfñ«FW"áC”ÁBÊFF6WBÊ6á&ˆ÷UfñWs””÷Ê÷Rí¿¢WFÛ÷∆ˆFñÊsıµ”•≤‚‚ÊV¬ÁVW'ï6V∆V7F˜$∆¬ÇwFV◊∆FU∂FF÷6á&ˆ÷R÷WFı“rï“Êfñ«FW"áC”ÁfñWrÁVW'ï6V∆V7F˜"áBÊFF6WBÊ6á&ˆ÷TWFÚíì∞¢7FófTf˜&÷G3÷∆ˆFñÊsıµ”¶˜vÂ≥”ÚÊFF6WBÁvTf˜&÷G2”◊VÊFVfñÊVCˆ˜vÂ≥“ÊFF6WBÁvTf˜&÷G2Á7∆óBÇr¬ríÊfñ«FW"Ñ&ˆˆ∆V‚ì¶Ü˜7Df˜&÷G3∞¢6ˆÁ7B˜vÂ7V∆√“˜vÂ≥”ÚÊ6ˆÁFVÁBÁVW'ï6V∆V7F˜"Çu∂FF÷'Fñf7B◊7V∆≈“rì∞¢f˜"Ü6ˆÁ7B‚ˆbV¬ÁVW'ï6V∆V7F˜$∆¬Çu∂FF÷'Fñf7B◊7V∆¬◊&ˆ˜E“ríó∂‚ÊÜñFFV„“ÜÊ÷RbfÊ÷R”“vÜˆ÷Rró«∆˜vÂ7V∆√∂ñbÜ‚ÊÜñFFV‚ó∂‚Ê˜V„÷f«6S∂‚ÁVW'ï6V∆V7F˜"Çu∂FF◊7V∆¬◊FWáE“ríÁf«VS“rw◊–¢'Fñf7D÷ˆFS÷V¬ÊÜ4GG&ñ'WFRÇvFF◊vR÷f˜&÷G2ró«∆˜vÂ≥”ÚÊFF6WBÁvTf˜&÷G2”◊VÊFVfñÊVG«∆˜vÂ7V∆««¬V¬ÁVW'ï6V∆V7F˜"Çu∂FF÷'Fñf7B◊7V∆¬◊&ˆ˜E“rì∞¢f˜"Ü6ˆÁ7BBˆe≤‚‚Ê˜v‚¬‚‚ÊWFı“ó∂f˜"Ü6ˆÁ7B'BˆbBÊ6ˆÁFVÁBÁVW'ï6V∆V7F˜$∆¬Çu∂FF÷6á&ˆ÷R◊6∆˜E“ríó∂6ˆÁ7BÊV√÷V¬ÁVW'ï6V∆V7F˜"Çu∂FF÷÷VÁS“"r∑'BÊFF6WBÊ6á&ˆ÷U6∆˜B≤r%“ÁVí◊v˜&∆B◊ÊV¬rì∞¢ñbáÊV¬ñf˜"Ü6ˆÁ7B‚ˆb'BÊ6Üñ∆G&V‚ó∂6ˆÁ7B3÷‚Ê6∆ˆÊTÊˆFRáG'VRí∆≥÷2ÁVW'ï6V∆V7F˜"Çu∂FF÷6á&ˆ÷R÷7FñˆÂ“rìÚÊFF6WBÊ6á&ˆ÷T7Fñˆ„≤ÚÚ∂WíˆÊ6S¢FV6∆&VB&˜rvñÁ0¢ñbÜ≤bfWFÚÊñÊ6«VFW2áBíbfV¬ÁVW'ï6V∆V7F˜"Çu∂FF÷6á&ˆ÷R÷Ü˜7FVE“∂FF÷6á&ˆ÷R÷7Fñˆ„“"r∂≤≤r%“ríñ6ˆÁFñÁVS∂2ÊFF6WBÊ6á&ˆ÷TÜ˜7FVC“rs∑ÊV¬ÊVÊBÜ2ó◊÷ÜñFRáfñWr«BÊFF6WBÁ&W∆6W2ó–¢F˜BÇì∂F˜DÜV«Çì∑FñÁBÇì∑6íÜV¬ì∑6Ü˜u7vóF6ÜW2Çó“¿¢ÚÚ	˘8"	˘+‚vRw2˜v‚víñ‚ÊB˜WB÷˜fW2ñÁFÚFÜRÜVFW#¢vÜBóB÷&∑2FF÷6á&ˆ÷R÷ñÛ“&∆&V¬"ó2∆ó7FVBñ‚	˘8"Üfñ∆RñÁWBí˜ ¢ÚÚ	˘+‚Ü6fR∆ñÊ≤¬F˜vÊ∆ˆB'WGFˆ‚ívÜñ∆RóB6Ü˜w2¬ÊBFÜRvRw2˜v‚6ˆÁG&ˆ¬ó2WB˜WBˆb6ñváB‚FÜR&˜rv˜&∑2FÜB6ˆÁG&ˆ√†¢ÚÚFÜR6Ü˜6V‚fñ∆W2&RvófV‚FÚFÜRñÁWBÜóG26ÜÊvRó2FÜRvRw2FÚÜV"í¬FÜR6fR6ˆÁG&ˆ¬ó2&W76VB‚&˜ró2FÜW&RˆÊ«ê¢ÚÚvÜñ∆RóG26ˆÁG&ˆ¬6˜V∆B&RW6VBÜÊ˜BÜñFFV‚¬Ê˜BFó6&∆VB¬∆ñÊ≤vóFÇ‚FG&W72¬Ê˜BñÁ6ñFRÜñFFV‚'BˆbFÜRvR¬vÜW&R¢ÚÚfñ∆RñÁWB÷íÜñFRóG6V∆bì≤	˘8"6Ü˜w2ˆÊ«ívÜñ∆RóBÜ2&˜r‡¢ÚÚ	˘8≤6˜ñW2vÚFÚ	˘8≤¬&˜fR	˘YÇÖˆ6á&ˆ÷Uˆ6∆óˆáF÷¬ì¢FWáBfñV∆B7Fó2ÊBóG2&˜r6˜ñW2vÜBóBÜˆ∆G2Ê˜r¿¢ÚÚ∆ñÊ≤∆VfW2f˜"	˘IrÜ˜V‚íÊB	˘8≤ÜóG2FG&W72í¬'WGFˆ‚∆VfW2ÊBóG2&˜r&W76W2óBávÜBóB6˜ñW2ó2∂WB&V∆˜rFÜR&˜w2í‡¢ÚÚ(∫Ú6˜í«6Ú÷&∂VBFF÷6á&ˆ÷R◊6Ü&RÜ÷w2ˆñÁBÊBóG2÷2FG&W76W2íó2∆ó7FVBñ‚(∫ÚñÁ7FVB¬&˜fRFÜRvRw2FG&W72¬V˜FRÊBÇ‡¢ÚÚ∂VWÊFófR&˜áí&˜rvÜñ∆RóG26˜W&6RÊBóG2&W6VÁFFñˆ‚7FíFÜR6÷S¢˜VÊñÊrFWFñ«2÷VÁP¢ÚÚFó7F6ÜW2Fˆvv∆R7ñÊ6á&ˆÊ˜W6«í¬ÊBFV∆WFñÊrfˆ7W6VB'WGFˆ‚˜"‚˜V‚fñ∆Rñ6∂W"FÜW&R∆˜6W2FÜR˜W&Fñˆ‚‡¢ñı&˜w3÷ÊWr÷Çí¿¢F˜C“Çì”Á∂6ˆÁ7BÊWáC÷ÊWr÷Çì∞¢6ˆÁ7B&ˆ˜C◊fñWrbgfñWr”÷Fˆ7V÷VÁCÚáfñWrÊ&ˆGó««fñWrì¶Fˆ7V÷VÁC∞¢6ˆÁ7B6˜ñ&∆S◊7&3”‚7&2ÊFó6&∆VBbb7&2Ê6∆˜6W7BÇu∂ÜñFFVÂ“≈∂&ñ÷ÜñFFV„“'G'VR%“ríbg7&2ÊFF6WBÊ6á&ˆ÷T6˜íÁG&ñ“Çì∞¢f˜"Ü6ˆÁ7B‚ˆb&ˆ˜BÁVW'ï6V∆V7F˜$∆¬Çu∂FF÷6á&ˆ÷R◊GvñÂ“ríññbÇV¬Ê6ˆÁFñÁ2Ü‚íbfV¬ÁVW'ï6V∆V7F˜"Çu∂FF÷6∆ó÷ÜV∆E“ríó∂‚Á7Gñ∆RÊFó7∆ì“vÊˆÊRs∂‚ÊFF6WBÊ6á&ˆ÷TF˜FVC“rw–¢f˜"Ü6ˆÁ7B7&2ˆb&ˆ˜BÁVW'ï6V∆V7F˜$∆¬Çu∂FF÷6á&ˆ÷R÷ñı“∆'WGFˆÂ∂FF÷6á&ˆ÷R◊6Ü&U”¶Ê˜BÖ∂FF÷6á&ˆ÷R÷6˜ï“í¬r¥4ıîU2íó∂ñbÜV¬Ê6ˆÁFñÁ2á7&2íñ6ˆÁFñÁVS∞¢6ˆÁ7B6˜ì◊7&2Ê÷F6ÜW2Ñ4ıîU2í«FWáC÷6˜íbg7&2Ê÷F6ÜW2ÇwFWáF&V«&Rrí∆fñ∆S“6˜íbg7&2Ê÷F6ÜW2ÇvñÁWE∑GóS÷fñ∆U“rí«6Ü&VC◊7&2ÊÜ4GG&ñ'WFRÇvFF÷6á&ˆ÷R◊6Ü&Rrí¿¢ÊV√÷V¬ÁVW'ï6V∆V7F˜"Çu∂FF÷÷VÁS“"r≤Üfñ∆SÚv˜V‚sß6Ü&VCÚv÷˜&Rs¶6˜ìÚv6∆ós¢w6fRrí≤r%“ÁVí◊v˜&∆B◊ÊV¬rì∂ñbÇÊV¬ñ6ˆÁFñÁVS∞¢ñbáFWáBó∂ñbÇ6˜ñ&∆Rá7&2íñ6ˆÁFñÁVW“ÚÚ‚Wá∆ñ6óF«íFV6∆&VBFWáB6˜W&6R7Fó2fó6ñ&∆S≤ˆÊ«íóG27Fñˆ‚&V∆ˆÊw2ñ‚FÜR6ñFP¢V«6W∞¢f˜"Ü6ˆÁ7B˜v‚ˆe∑7&2Ê6∆˜6W7BÇv∆&V¬ró««7&2¬‚‚‚á7&2ÊñC˜&ˆ˜BÁVW'ï6V∆V7F˜$∆¬Çv∆&V≈∂f˜#“"r¥552ÊW66Rá7&2ÊñBí≤r%“rì•µ“ï“ó∂˜v‚Á7Gñ∆RÊFó7∆ì“vÊˆÊRs∂˜v‚ÊFF6WBÊ6á&ˆ÷TF˜FVC“rw“ÚÚ˜WBˆb6ñváB¬ÊB˜WBˆbvÜB	˘+‚6ó2ó26Ü˜v‡¢ñbÇfñ∆Rbbá7&2ÊÜñFFVÁ««7&2ÊFó6&∆VG««7&2Ê÷F6ÜW2Çv¶Ê˜BÖ∂á&Ve“író«∆6˜íbb6˜ñ&∆Rá7&2ííñ6ˆÁFñÁVS∞¢ñbá7&2Á&VÁDV∆V÷VÁCÚÊ6∆˜6W7BÇu∂ÜñFFVÂ“≈∂&ñ÷ÜñFFV„“'G'VR%“ríñ6ˆÁFñÁVS∑“ÚÚfñ∆RñÁWB÷íÜñFRóG6V∆b¬'WBÊ˜BFÜR'BˆbFÜRvRóBó2ñ‚ÜÊ˜FÜW"6Üˆñ6R¬6V7Fñˆ‚Ê˜BñWB6Ü˜v‚ê¢ñbÜfñ∆Rbg7&2ÊFó6&∆VBñ6ˆÁFñÁVS∞¢6ˆÁ7B&V∆˜s“Ü6˜ó««6Ü&VBì˜ÊV¬ÁVW'ï6V∆V7F˜"á6Ü&VCÚsß66˜SÂ∂FF◊6Ü&R◊&˜w5“s¢sß66˜SÂ∂FF÷6∆ó÷ÜV∆E“rì¶ÁV∆¬¿¢∂Wì‘•4Ù‚Á7G&ñÊvñgíÖ∂6˜í«FWáB∆fñ∆R«6Ü&VB«7&2ÁFtÊ÷R«7&2ÊFF6WBÊ6á&ˆ÷TñÚ«7&2ÊFF6WBÊ6á&ˆ÷T6˜í«7&2ÊFF6WBÊ6á&ˆ÷U6Ü&R¿¢fñ∆S˜7&2Ê66WC¶ÁV∆¬∆fñ∆S˜7&2Ê◊V«Fó∆S¶ÁV∆¬∆fñ∆S˜7&2ÊvWDGG&ñ'WFRÇv6GW&Rrì¶ÁV∆¬∆6˜íbg7&2Ê÷F6ÜW2Çvrì˜7&2Êá&Vc¶ÁV∆≈“í¿¢ˆ∆C÷ñı&˜w2ÊvWBá7&2ì∞¢ñbÜˆ∆Bbfˆ∆BÁÊV√””◊ÊV¬bfˆ∆BÊ∂Wì””÷∂Wíbfˆ∆BÁ&˜w2Á&VÁDV∆V÷VÁC””◊ÊV¬ó∂ÊWáBÁ6WBá7&2«≤‚‚Êˆ∆B∆&V∆˜w“ì∂6ˆÁFñÁVW–¢6ˆÁ7B&˜w3÷Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇwV¬rí∆∆ì÷Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇv∆írì∑&˜w2Ê6∆74Ê÷S“wVí◊v˜&∆B◊&˜w2s∑&˜w2ÊFF6WBÊ6á&ˆ÷Tñı&˜s“rs∑&˜w2ÊVÊBÜ∆íì∞¢ñbÜfñ∆Ró∂6ˆÁ7B∆&V√÷Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇv∆&V¬rí∆ñÁWC÷Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇvñÁWBrì∂∆&V¬Ê6∆74Ê÷S“wVí÷6á&ˆ÷R÷∆ˆBs∂∆&V¬ÁFWáD6ˆÁFVÁC◊7&2ÊFF6WBÊ6á&ˆ÷TñÛ∞¢ñÁWBÁGóS“vfñ∆Rs∂ñÁWBÊ66WC◊7&2Ê66WC∂ñÁWBÊ◊V«Fó∆S◊7&2Ê◊V«Fó∆S∂ñbá7&2ÊÜ4GG&ñ'WFRÇv6GW&RríññÁWBÁ6WDGG&ñ'WFRÇv6GW&Rr«7&2ÊvWDGG&ñ'WFRÇv6GW&Rríì∂∆&V¬ÊVÊBÜñÁWBì∂∆íÊVÊBÜ∆&V¬ì∞¢ñÁWBÊFDWfVÁD∆ó7FVÊW"Çv6ÜÊvRr¬Çì”Á∂ñbÇñÁWBÊfñ∆W2Ê∆VÊwFÇó&WGW&„∂6ˆÁ7Bvñ„◊7&2Ê˜vÊW$Fˆ7V÷VÁBÊFVfV«EfñWr∆vófV„÷ÊWrvñ‚‰FFG&Á6fW"Çì∞¢f˜"Ü6ˆÁ7BbˆbñÁWBÊfñ∆W2ñvófV‚ÊóFV◊2ÊFBÜbì∂ñÁWBÁf«VS“rs∑7&2Êfñ∆W3÷vófV‚Êfñ∆W3∞¢f˜"Ü6ˆÁ7BGóRˆe≤vñÁWBr¬v6ÜÊvRu“ó7&2ÊFó7F6ÑWfVÁBÜÊWrvñ‚‰WfVÁBáGóR«∂'V&&∆W3ßG'VW“íì∑6áWBÇó“ó–¢V«6W∂6ˆÁ7B÷Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇv'WGFˆ‚rí∆∆ñÊ≥÷6˜íbg7&2Ê÷F6ÜW2Çvrì∂ÁGóS“v'WGFˆ‚s∂ÁFWáD6ˆÁFVÁC÷6˜ìÚÜ∆ñÊ≥Ú	˘Irs¢	˘8≤rí∑7&2ÊFF6WBÊ6á&ˆ÷T6˜ìß6Ü&VCÚ	˘;"r∑7&2ÊFF6WBÊ6á&ˆ÷U6Ü&Sß7&2ÊFF6WBÊ6á&ˆ÷TñÛ∂∆íÊVÊBÜì∞¢ñbáFWáBó∂ÊFF6WBÊ6á&ˆ÷T6˜ï&˜s“rs∂ÊFDWfVÁD∆ó7FVÊW"Çv6∆ñ6≤r∆S”Á∂RÁ&WfVÁDFVfV«BÇì∂RÁ7F˜&˜vFñˆ‚Çì∞¢6∆óÜ¬Çì”Á∂ñbÇ7&2Êó46ˆÊÊV7FVG«¬6˜ñ&∆Rá7&2íóFá&˜rÊWrW'&˜"Çv6˜í6˜W&6RVÊfñ∆&∆Rrì∑&WGW&‚7&2Ê÷F6ÜW2ÇwFWáF&Vrì˜7&2Áf«VSß7&2ÁFWáD6ˆÁFVÁG“ó“ó–¢V«6RñbÜ∆ñÊ≤ó∂6ˆÁ7B#÷Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇv'WGFˆ‚rì∂"ÁGóS“v'WGFˆ‚s∂"Ê6∆74Ê÷S“wVí÷6á&ˆ÷R÷6∆ó÷6˜ís∂"ÁFWáD6ˆÁFVÁC“	˘8≤s∂"ÊFF6WBÊ6á&ˆ÷T6˜ï&˜s“rs∞¢"Á6WDGG&ñ'WFRÇv&ñ÷∆&V¬r¬	˘8≤r∑7&2ÊFF6WBÊ6á&ˆ÷T6˜íì∂"ÁFóF∆S◊7&2Êá&Vc∂∆íÊVÊBÜ"ì∞¢"ÊFDWfVÁD∆ó7FVÊW"Çv6∆ñ6≤r∆S”Á∂RÁ&WfVÁDFVfV«BÇì∂RÁ7F˜&˜vFñˆ‚Çì∂6∆óÜ"¬Çì”Á∂ñbÇ7&2Êó46ˆÊÊV7FVG«¬7&2Êá&VbóFá&˜rÊWrW'&˜"Çv∆ñÊ≤vˆÊRrì∑&WGW&‚7&2Êá&Vg“ó“ì∞¢ÊFDWfVÁD∆ó7FVÊW"Çv6∆ñ6≤r∆S”Á∂RÁ&WfVÁDFVfV«BÇì∑7&2Ê6∆ñ6≤Çì∑6áWBÇó“ó–¢V«6RñbÜ6˜íó∂ÊFF6WBÊ6á&ˆ÷T6˜ï&˜s“rs∂ÊFDWfVÁD∆ó7FVÊW"Çv6∆ñ6≤r∆S”Á∂RÁ&WfVÁDFVfV«BÇì∂RÁ7F˜&˜vFñˆ‚Çì∂6ˆÁ7BÛ◊ÊV¬ÁVW'ï6V∆V7F˜"Çu∂FF÷6∆ó◊6ñE“≈∂FF◊6Ü&R◊6ñE“rì∂ñbÜÚñÚÁFWáD6ˆÁFVÁC“rs∑7&2Ê6∆ñ6≤Çó“ó“ÚÚFÜRvR6˜ñW3≤	˘YÇ∂VW2vÜBóB6˜ñV@¢V«6W∂ñbá6Ü&VBñÊFF6WBÊ6á&ˆ÷U6Ü&T7Fñˆ„“rs∂ÊFDWfVÁD∆ó7FVÊW"Çv6∆ñ6≤r∆S”Á∂RÁ&WfVÁDFVfV«BÇì∑7&2Ê6∆ñ6≤Çì∑6áWBÇó“ó◊–¢ÊWáBÁ6WBá7&2«∂∂Wí«ÊV¬«&˜w2∆&V∆˜w“ó–¢f˜"Ü6ˆÁ7B∑7&2∆ˆ∆E“ˆbñı&˜w2ññbÜÊWáBÊvWBá7&2ìÚÁ&˜w2”÷ˆ∆BÁ&˜w2ñˆ∆BÁ&˜w2Á&V÷˜fRÇì∞¢ÚÚ∆6R&˜w2ñ‚FÜR7W'&VÁB6˜W&6R˜&FW"¬vóFÜ˜WBFWF6ÜñÊrFÜ˜6R«&VGíñ‚∆6R‡¢6ˆÁ7BFñ«3÷ÊWr÷Çì∞¢f˜"Ü6ˆÁ7B&˜rˆb≤‚‚ÊÊWáBÁf«VW2Çï“Á&WfW'6RÇíó∂6ˆÁ7B∑ÊV¬«&˜w2∆&V∆˜w”◊&˜r«Fñ√◊Fñ«2ÊÜ2áÊV¬ì˜Fñ«2ÊvWBáÊV¬ì¶&V∆˜s∞¢ñbá&˜w2Á&VÁDV∆V÷VÁB”◊ÊV«««&˜w2ÊÊWáDV∆V÷VÁE6ñ&∆ñÊr”◊Fñ¬óÊV¬ÊñÁ6W'D&Vf˜&Rá&˜w2«Fñ¬ì∑Fñ«2Á6WBáÊV¬«&˜w2ó–¢ñı&˜w2Ê6∆V"Çì∂f˜"Ü6ˆÁ7B∑7&2«&˜u“ˆbÊWáBññı&˜w2Á6WBá7&2«&˜rì∞¢6ˆÁ7B6fñÊs÷V¬ÁVW'ï6V∆V7F˜"Çu∂FF÷÷VÁS“'6fR%“rí∆˜VÊñÊs÷V¬ÁVW'ï6V∆V7F˜"Çu∂FF÷÷VÁS“&˜V‚%“rì∞¢6ˆÁ7B˜v‰ß6ˆ„“6fñÊsÚÁVW'ï6V∆V7F˜"Çu∂FF÷6á&ˆ÷R÷7Fñˆ„“&ß6ˆ‚%“rì∞¢f˜"Ü6ˆÁ7Bˆb6fñÊsÚÁVW'ï6V∆V7F˜$∆¬Çu∂FF◊6fU“ró«≈µ“ñÁ&VÁDV∆V÷VÁBÊÜñFFV„“7FófTf˜&÷G2ÊñÊ6«VFW2ÜÊFF6WBÁ6fRó«¬6fñÊrÁVW'ï6V∆V7F˜"Çu∂FF÷6á&ˆ÷R÷7Fñˆ„“"r∂ÊFF6WBÁ6fR≤r%“rì∞¢6ˆÁ7B&W7F˜&S÷˜VÊñÊsÚÁVW'ï6V∆V7F˜"Çu∂FF◊6fR÷∆ˆE“rì∂ñbá&W7F˜&Ró∑&W7F˜&RÊFó6&∆VC÷'Fñf7D÷ˆFW«¬7FófTf˜&÷G2ÊñÊ6«VFW2Çvß6ˆ‚ró«∆˜v‰ß6ˆ„∑&W7F˜&RÊ6∆˜6W7BÇv∆íríÊÜñFFV„◊&W7F˜&RÊFó6&∆VG–¢ÚÚFÜRÊFófRñ6∂W"ó2fó7V∆«í6∆óVB¬Ê˜BÜñFFV„≤óG2∆&V¬ó2FÜRˆñÁFW"F&vWBÊBfˆ7W2&ñÊr‡¢6ˆÁ7BÜ5&˜w3÷÷VÁS”Â≤‚‚Ê÷VÁRÁVW'ï6V∆V7F˜$∆¬ÇrÁVí◊v˜&∆B◊&˜w2¬ÁVí◊v˜&∆B◊&˜w2∆ìÊ'WGFˆ„¶Ê˜BÖ∂6∆75“í¬ÁVí◊v˜&∆B◊&˜w2ñÁWE∑GóS÷fñ∆U“¬ÁVí◊v˜&∆B÷∆Êr6V∆V7B≈∂FF÷'Fñf7B◊7V∆≈“rï“Á6ˆ÷RÜ„”‡¢‚ÊFó6&∆VBbb‚ÊÜñFFV‚bb‚Ê6∆˜6W7BÇv∆ï∂ÜñFFVÂ“ríbbÇ‚Ê÷F6ÜW2ÇvñÁWE∑GóS÷fñ∆U“ró«¬‚Ê6∆˜6W7BÇv∆&V¬ÁVí÷6á&ˆ÷R÷∆ˆC¶Ê˜BÖ∂ÜñFFVÂ“írííì∞¢ñbÜ˜VÊñÊró∂˜VÊñÊrÊÜñFFV„“Ü5&˜w2Ü˜VÊñÊrì∂ñbÜ˜VÊñÊrÊÜñFFV‚ñ˜VÊñÊrÊ˜V„÷f«6W–¢6ˆÁ7B˜FVÁFñ√◊6V√”Â≤‚‚Á&ˆ˜BÁVW'ï6V∆V7F˜$∆¬á6V¬ï“Á6ˆ÷RÜ„”‚V¬Ê6ˆÁFñÁ2Ü‚íbb‚Ê÷F6ÜW2ÇvñÁWE∑GóS÷fñ∆U“ríì∞¢ñbá6fñÊró∑6fñÊrÊÜñFFV„“Ü5&˜w2á6fñÊríbb˜FVÁFñ¬Çu∂FF÷6á&ˆ÷R÷ñı“rì∂ñbá6fñÊrÊÜñFFV‚ó6fñÊrÊ˜V„÷f«6W–¢“¬ÚÚ	˘8"	˘+‚6Ü˜rvÜñ∆RFÜWíÜfR&˜w3≤	˘8≤ÊB(∫Ú&Rˆ‚WfW'ívP¢6VÊC“Ü‚∆FWFñ¬ì”Á∂6ˆÁ7BFÛ÷‚Ê6∆˜6W7BÇu∂FF÷6á&ˆ÷R÷Ü˜7FVE“ríbgfñWrbgfñWr”÷Fˆ7V÷VÁC˜fñWs¶V¬«vñ„“áFÚÊ˜vÊW$Fˆ7V÷VÁG««FÚíÊFVfV«EfñWw««vñÊF˜s∞¢FÚÊFó7F6ÑWfVÁBÜÊWrvñ‚‰7W7Fˆ‘WfVÁBÇwVí÷6á&ˆ÷R÷7Fñˆ‚r«∂'V&&∆W3ßG'VR∆FWFñ«“íó”∞¢ÚÚ	˘IÇFÜR7vóF6ÜW2Ü6WGFñÊw2&˜rvóFÇ&ˆ‚"¬∆ó7FVBVÊFW"	˘IÇ¬vÜñ6Ç6Ü˜w2vÜñ∆RóBÜ2ˆÊRì¢vÜBFÜRfó6óF˜"6WBó2∂WBvóFÇ	¯…ÊB*Ÿ¬6ñBˆ‚∆áF÷√‚2FF◊Ví÷ˆfbÚFF◊Ví÷ˆ‡¢ÚÚáFÜR∂Wó2¬6Ú552∆ˆÊR6‚fˆ∆∆˜ríÊBFˆ∆BFÚFÜRvRáVí÷6á&ˆ÷R÷7Fñˆ„¢∂Wí¬f«VR&ˆ‚"¬&ˆfb"í‡¢6ˆÁ7B7vóF6ÜW3‘ˆ&¶V7BÊg&ˆ‘VÁG&ñW2Ñˆ&¶V7BÊVÁG&ñW2Ü∂WBÁ7vóF6ÜW2bgGóVˆb∂WBÁ7vóF6ÜW3””“vˆ&¶V7Bsˆ∂WBÁ7vóF6ÜW3ß∑“íÊfñ«FW"ÇÖ∂≤«e“ì”‚ıÂ∂◊£”ï’∂◊£”í’“¢BÚÁFW7BÜ≤íbbác””“vˆ‚w««c””“vˆfbrííí¿¢6Ü˜u7vóF6ÜW3“Çì”Á∂6ˆÁ7Bg&÷VC◊GóVˆbfñWs””“vˆ&¶V7BrbgfñWrbbáfñWrÊ˜vÊW$Fˆ7V÷VÁG««fñWrí«&ˆ˜G3’∂Fˆ7V÷VÁB¬‚‚‚Üg&÷VBbfg&÷VB”÷Fˆ7V÷VÁCı∂g&÷VE”•µ“ï“Ê÷ÜC”ÊBÊFˆ7V÷VÁDV∆V÷VÁBíÊfñ«FW"á&ˆ˜C”Á&ˆ˜CÚÊFF6WBì≤ÚÚg&÷VBfñWrÜV'2óBFˆÚ¬2óBfˆ∆∆˜w2	¯ÍÄ¢f˜"Ü6ˆÁ7E∑b∆Ê÷U÷ˆeµ≤vˆ‚r¬wVîˆ‚u“≈≤vˆfbr¬wVîˆfbu’“ó∂6ˆÁ7B∂Wó3‘ˆ&¶V7BÊ∂Wó2á7vóF6ÜW2íÊfñ«FW"Ü≥”Á7vóF6ÜW5∂µ”””◊bì∂f˜"Ü6ˆÁ7B&ˆ˜Bˆb&ˆ˜G2ó∂ñbÜ∂Wó2Ê∆VÊwFÇó&ˆ˜BÊFF6WE∂Ê÷U”÷∂Wó2Ê¶ˆñ‚Çrrì∂V«6RFV∆WFR&ˆ˜BÊFF6WE∂Ê÷U◊◊–¢f˜"Ü6ˆÁ7B2ˆbV¬ÁVW'ï6V∆V7F˜$∆¬Çu∂FF÷6á&ˆ÷R◊7vóF6Ö“ríñ2Ê6ÜV6∂VC“á7vóF6ÜW5∂2ÊFF6WBÊ6á&ˆ÷U7vóF6Ö”Ûˆ2ÊFF6WBÊFVfV«Bì””“vˆ‚s∞¢6ˆÁ7B÷VÁS÷V¬ÁVW'ï6V∆V7F˜"Çu∂FF÷÷VÁS“'7vóF6ÜW2%“rì∂ñbÜ÷VÁRó∂÷VÁRÊÜñFFV„“÷VÁRÁVW'ï6V∆V7F˜"Çu∂FF÷6á&ˆ÷R◊7vóF6Ö“rì∂ñbÜ÷VÁRÊÜñFFV‚ñ÷VÁRÊ˜V„÷f«6W◊”∞¢6Ü˜u7vóF6ÜW2Çì∞¢ÚÚvRvÜ˜6R7vóF6Çó2Ê˜BFÜR&W72∆ˆÊRÜ6ˆÁ6VÁB¬fó'7B∆ˆBFÜB◊W7BfñÊó6Çí6ó2vÜBó2ñ‚VffV7C¢Ví÷6á&ˆ÷R◊7vóF6Ç∂∂Wí¬f«VW“‚óBó2∂WBÊB6Ü˜v‚¬Ê˜B6VÁB&6≤‡¢Fˆ7V÷VÁBÊFDWfVÁD∆ó7FVÊW"ÇwVí÷6á&ˆ÷R◊7vóF6Çr∆S”Á∂6ˆÁ7B≥÷RÊFWFñ√ÚÊ∂Wí«c÷RÊFWFñ√ÚÁf«VS∂ñbáGóVˆb≤”“w7G&ñÊrw«¬ıÂ∂◊£”ï’∂◊£”í’“¢BÚÁFW7BÜ≤ó«¬áb”“vˆ‚rbgb”“vˆfbríó&WGW&„∂ñbá7vóF6ÜW5∂µ“”◊bó∑7vóF6ÜW5∂µ”◊c∑6fRá∑7vóF6ÜW7“ó◊6Ü˜u7vóF6ÜW2Çó“ì∞¢V¬ÊFDWfVÁD∆ó7FVÊW"Çv6ÜÊvRr∆S”Á∂6ˆÁ7B3÷RÁF&vWBÊ6∆˜6W7BÇu∂FF÷6á&ˆ÷R◊7vóF6Ö“rì∂ñbÇ2ó&WGW&„∂6ˆÁ7Bf«VS÷2Ê6ÜV6∂VCÚvˆ‚s¢vˆfbs∑7vóF6ÜW5∂2ÊFF6WBÊ6á&ˆ÷U7vóF6Ö”◊f«VS∑6fRá∑7vóF6ÜW7“ì∑6Ü˜u7vóF6ÜW2Çì∑6VÊBÜ2«∂∂Wì¶2ÊFF6WBÊ6á&ˆ÷U7vóF6Ç«f«VW“ó“ì∞¢Fˆ7V÷VÁBÊFDWfVÁD∆ó7FVÊW"ÇwVí÷6á&ˆ÷R◊fñWrr∆S”ÊÜ˜7BÜRÊFWFñ√ÚÊÊ÷R∆RÊFWFñ√ÚÁ&ˆ˜Bíì∞¢Fˆ7V÷VÁBÊFDWfVÁD∆ó7FVÊW"ÇwVí◊fñWr÷∆ˆFñÊrr∆S”ÊÜ˜7BÜRÊFWFñ√ÚÊÊ÷R∆RÊFWFñ√ÚÁ&ˆ˜B«G'VRíì∞¢f˜"Ü6ˆÁ7B“ˆbV¬ÁVW'ï6V∆V7F˜$∆¬Çu∂FF÷÷VÁS“&˜V‚%“≈∂FF÷÷VÁS“'6fR%“≈∂FF÷÷VÁS“&6∆ó%“≈∂FF÷÷VÁS“&÷˜&R%“ríñ“ÊFDWfVÁD∆ó7FVÊW"ÇwFˆvv∆Rr¬Çì”Á∂ñbÜ“Ê˜V‚ñF˜BÇó“ì∞¢f˜"Ü6ˆÁ7B“ˆbV¬ÁVW'ï6V∆V7F˜$∆¬Çu∂FF÷÷VÁS“&ÜV«%“≈∂FF÷÷VÁS“&ÜñÁB%“ríñ“ÁVW'ï6V∆V7F˜"Çw7V÷÷'íríÊFDWfVÁD∆ó7FVÊW"Çv6∆ñ6≤r∆S”Á∞¢6ˆÁ7BˆÊS÷“ÁVW'ï6V∆V7F˜$∆¬Çu∂FF÷6á&ˆ÷R÷ÜV«◊&˜u“'WGFˆ‚rì∂ñbÜˆÊRÊ∆VÊwFÉ”””bb“Ê˜V‚ó∂RÁ&WfVÁDFVfV«BÇì∂ˆÊU≥“Ê6∆ñ6≤Çó◊“ì≤ÚÚ)Ÿ2	˘*ˆÊS¢˜V‚óBÚÚ2FÜRvRó2Ê˜s¢6fRFÜBÜ2ßW7B&V6ˆ÷R˜76ñ&∆P¢V¬ÁVW'ï6V∆V7F˜"Çu∂FF◊Ví◊FÜV÷R◊7vóF6Ö“rìÚÊFDWfVÁD∆ó7FVÊW"Çv6ÜÊvRr«FñÁBì∞¢ÚÚ	˘+‚FÜó2vR2fñ∆R¬÷FRÜW&RÊB6VÁBÊ˜vÜW&S¢	˘9“vÜBFÜRfñWr6Ü˜w22÷&∂F˜v‚ávT÷&∂F˜v‚í¬	¯…FÜRvRóG6V∆b2ÖD‘¬¿¢ÚÚ	˙{‚&˜FÇFÜR÷&∂F˜v‚ÊBvÜBFÜR6óFR∂VW2ñ‚FÜó2'&˜w6W"ÜˆÊ«íFÜR7V∆¬w2&Vvó7FW&VB∂Wó2í2•4Ù‚¬vÜñ6Ç	˘8"áFÜR÷VÁR&W6ñFP¢ÚÚóC¢vÜBFÜRvRF∂W2ñ‚íF∂W2&6≤‡¢ÚÚvóFÇ7V∆¬¬FÜR÷&∂F˜v‚ÊBFÜR•4Ù‚6''íFÜR7V∆¬FˆÚ‚&˜rFÜRvRFV6∆&VBvóFÇFÜR6÷R∂Wí7FÊG2ñ‚f˜"FÜR6á&ˆ÷Rw2‡¢ÚÚ&˜rˆbFÜRvRw2˜v‚è	¯Î¬‘îDí¬	˘8Bv˜&BíÜV'2vÜBó26Ü˜v‚vóFÇóG2∂Wì¢FóF∆R¬÷&∂F˜v‚ÊB&∆ˆ6∑2Ü÷&∂F˜v‰&∆ˆ6∑2í¬6¢ÚÚvÜˆWfW"˜vÁ2FÜBf˜&÷BˆÊ«íÜ2FÚw&óFRóC≤FÜR6á&ˆ÷R÷∂W2ÊÚ7V6Çfñ∆RóG6V∆b‡¢ÚÚ	˘9¬Ví◊Fˆˆ„¢DÙÙ‚ó2w&óGFV‚ÊB&VB'íÜ˜7BFÜB6∆ñ◊2FÜó2WfVÁBá&WfVÁDFVfV«BíÊBÁ7vW'2&W6ˆ«fR˜&V¶V7BáFÜP¢ÚÚ˜'Ffˆ∆ñÚw2ñˆFñFR&ˆˆ“'VÁ2ó&ˆÊ÷FRw2GV◊˜Fˆˆ‚Ú'6U˜Fˆˆ‚í‚vóFÇÜ˜7B¬	˙{‚•4Ù‚&V6ˆ÷W2	˘9¬DÙÙ„≤vóFÜ˜WBˆÊRóB7Fó2•4Ù‚‡¢6ˆÁ7BFˆˆ‰6≥“Ü˜∆ñÁWBì”ÊÊWr&ˆ÷ó6RÇá&W6ˆ«fR«&V¶V7Bì”Á∂ñbÜFˆ7V÷VÁBÊFó7F6ÑWfVÁBÜÊWr7W7Fˆ‘WfVÁBÇwVí◊Fˆˆ‚r«∂6Ê6V∆&∆SßG'VR∆FWFñ√ß∂˜∆ñÁWB«&W6ˆ«fR«&V¶V7G◊“ííó&V¶V7BÑW'&˜"ÇvÊÚDÙÙ‚Ü˜7Bríó“í¿¢FˆˆÂ&˜w3“Çì”Á∂ñbÜFˆ7V÷VÁBÊFó7F6ÑWfVÁBÜÊWr7W7Fˆ‘WfVÁBÇwVí◊Fˆˆ‚r«∂6Ê6V∆&∆SßG'VR∆FWFñ√ß∂˜¢w&ˆ&Rr«&W6ˆ«fRÇó∑“«&V¶V7BÇó∑◊◊“ííó&WGW&„∞¢f˜"Ü6ˆÁ7B&˜rˆbV¬ÁVW'ï6V∆V7F˜$∆¬Çu∂FF◊6fS“&ß6ˆ‚%“¬ÁVí÷6á&ˆ÷R÷∆ˆC¶Ü2Ö∂FF◊6fR÷∆ˆE“íríñf˜"Ü6ˆÁ7B‚ˆb&˜rÊ6Üñ∆DÊˆFW2ññbÜ‚ÊÊˆFUGóS”””2bf‚ÊFFÊñÊ6«VFW2Ç	˙{‚•4Ù‚ríñ‚ÊFF÷‚ÊFFÁ&W∆6RÇ	˙{‚•4Ù‚r¬	˘9¬DÙÙ‚ró”∞¢f˜"Ü6ˆÁ7B÷VÁRˆbV¬ÁVW'ï6V∆V7F˜$∆¬Çu∂FF÷÷VÁS“'6fR%“≈∂FF÷÷VÁS“&˜V‚%“ríñ÷VÁRÊFDWfVÁD∆ó7FVÊW"ÇwFˆvv∆Rr«FˆˆÂ&˜w2ì∞¢∆WB6Ü˜v‰Ê˜s÷ÁV∆√∞¢6ˆÁ7B6fñÊs÷V¬ÁVW'ï6V∆V7F˜"Çu∂FF÷÷VÁS“'6fR%“rì∞¢ñbá6fñÊró∂6ˆÁ7BÜV∆C‘•4Ù‚Á'6RÜV¬ÁVW'ï6V∆V7F˜"Çu∂FF÷÷VÁS“'6WGFñÊw2%“∂FF◊7V∆¬÷6ˆÊfñu“rìÚÊFF6WBÁ7V∆ƒ6ˆÊfñw«¬vÁV∆¬rí«6ñC◊6fñÊrÁVW'ï6V∆V7F˜"Çu∂FF◊6fR◊6ñE“rí¿¢FV∆√◊C”Á∑6ñBÁFWáD6ˆÁFVÁC◊G“∆Ê÷S“Çì”‚ÜFˆ7V÷VÁBÁFóF∆W«¬wvRríÁ&W∆6RÇıµ≈¬Û¢£Ú#√Á≈«S’«Se«5“≤ˆr¬rríÁG&ñ“ÇíÁ6∆ñ6RÉ√Éó«¬wvRr¿¢6Ü˜v„“Çì”ÁfñWrbgfñWr”÷Fˆ7V÷VÁCÚáfñWrÊ&ˆGó««fñWrì¢ÜFˆ7V÷VÁBÁVW'ï6V∆V7F˜"Çv÷ñ‚ró«∆Fˆ7V÷VÁBÊ&ˆGíí¿¢˜WC“ÜWáB«FWáB«GóRì”Á∂6ˆÁ7B÷Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇvrì∂Êá&Vc’U$¬Ê7&VFTˆ&¶V7EU$¬ÜÊWr&∆ˆ"Ö∑FWáE“«∑GóW“íì∂ÊF˜vÊ∆ˆC÷Ê÷RÇí≤r‚r∂WáC∂Ê6∆ñ6≤Çì∑6WEFñ÷V˜WBÇÇì”ÂU$¬Á&Wfˆ∂Tˆ&¶V7EU$¬ÜÊá&Vbí√ì∑FV∆¬Ç	˘+‚r∂ÊF˜vÊ∆ˆBó“¿¢7FFS“Çì”ÊÜV∆C˜∑66˜S¶ÜV∆BÁ66˜R¬	˘9¬s§ˆ&¶V7BÊg&ˆ‘VÁG&ñW2ÜÜV∆BÊ∂Wó2Ê÷Ü≥”Â∂≤∆∂VWW"Ü≤ï≥“Çï“íÊfñ«FW"ÇÖ≤«e“ì”Áb”÷ÁV∆¬íó”¶ÁV∆¬¿¢vS÷7ñÊ2ÜñÊ6«VFU7FFS◊G'VRì”Á∂6ˆÁ7B7C÷ñÊ6«VFU7FFS˜7FFRÇì¶ÁV∆¬«7V∆√◊7CˆvóB6fUFWáBá≤	˘9¬sß7E≤	˘9¬u“«66˜Sß7BÁ66˜W“√cBì¶ÁV∆√∞¢&WGW&Á∑66ÜV÷¢w7v"◊vR◊6fRÛr«FóF∆S¶Fˆ7V÷VÁBÁFóF∆R«W&√¶∆ˆ6Fñˆ‚Êá&Vb∆∆Ês¶Fˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÊ∆Êw«∆∆Êr«6fVC¶ÊWrFFRÇíÁFÙï4ı7G&ñÊrÇí∆÷&∂F˜v„ßvT÷&∂F˜v‚á6Ü˜v‚Çíí«7FFSß7B«7V∆«◊“¿¢Fˆ∆C÷÷FS”‚s‚r∂÷FRÁW&¬≤r+rr∂÷FRÁ6fVB≤u∆Â∆‚r∂÷FRÊ÷&∂F˜v‚≤Ü÷FRÁ7V∆√Úu∆Â∆‚““’∆Â∆Ô	˘9¬r∂6á&ˆ÷Uv˜&BÜ∆Êr¬w7V∆¬rí≤u∆Â∆Ê∆‚r∂÷FRÁ7V∆¬≤u∆Ês¢rrì∞¢6Ü˜v‰Ê˜s÷7ñÊ2Çì”Á∂6ˆÁ7B÷FS÷vóBvRÇ'Fñf7D÷ˆFRí∆÷&∂F˜v„◊Fˆ∆BÜ÷FRì∑&WGW&Á∑FóF∆S¶÷FRÁFóF∆R«6fVC¶÷FRÁ6fVB∆÷&∂F˜v‚∆&∆ˆ6∑3¶÷&∂F˜v‰&∆ˆ6∑2Ü÷&∂F˜v‚ó◊”∞¢6fñÊrÊFDWfVÁD∆ó7FVÊW"Çv6∆ñ6≤r∆7ñÊ2S”Á∂6ˆÁ7B÷RÁF&vWBÊ6∆˜6W7BÇu∂FF◊6fU“rì∂ñbÇó&WGW&„∂RÁ&WfVÁDFVfV«BÇì∂ñbÜÁ&VÁDV∆V÷VÁBÊÜñFFV‚ó&WGW&„∑FV∆¬Çrrì∞¢G'ó∂6ˆÁ7B∂ñÊC÷ÊFF6WBÁ6fS∞¢ñbÜ∂ñÊC””“váF÷¬ró∑6fñÊrÊ˜V„÷f«6S≤ÚÚ2óB&VG2Ê˜r¬vóFÇFÜRFG&W72óG2∆ñÊ∑27F'Bg&ˆ”≤w&óGFV‚2FWáB¬6ÚÊ˜FÜñÊró2∆ˆFVBvñ‡¢6ˆÁ7B&6S“s∆&6Rá&Vc“"r∂∆ˆ6Fñˆ‚Êá&VbÁ&W∆6RÇÚbˆr¬rf◊≤ríÁ&W∆6RÇÚ"ˆr¬rgV˜C≤rí≤r#‚s∞¢˜WBÇváF÷¬r¬s¬Fˆ7GóRáF÷√Â∆‚r∂Fˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÊ˜WFW$ÖD‘¬Á&W∆6RÇÛ∆ÜVBÖ«5µ„Â“¢ìÛ‚ˆí∆””Ê“∂&6Rí¬wFWáBˆáF÷¬rì∑&WGW&Á–¢6ˆÁ7B÷FS÷vóBvRÇ'Fñf7D÷ˆFRì∞¢ñbÜ∂ñÊC””“vß6ˆ‚ró∑G'ó∂˜WBÇwFˆˆ‚r∆vóBFˆˆ‰6≤ÇvGV◊r∆÷FRí¬wFWáB˜∆ñ„∂6Ü'6WC◊WFb”Çró÷6F6á∂˜WBÇvß6ˆ‚rƒ•4Ù‚Á7G&ñÊvñgíÜ÷FR∆ÁV∆¬√í¬v∆ñ6Fñˆ‚ˆß6ˆ‚ró◊&WGW&Á“ÚÚ	˘9¬DÙÙ‚Ü˜7Bw&óFW2FÜR˜&ñvñÊ√≤V«6R•4Ù‡¢˜WBÇv÷Br¬r2r∂÷FRÁFóF∆R≤u∆Â∆‚r∑Fˆ∆BÜ÷FRí≤u∆‚r¬wFWáBˆ÷&∂F˜v‚rê¢÷6F6á∑FV∆¬Ç	˘+‚)™˚àÚró◊“ì∞¢6ˆÁ7BÜV&C◊C”Á∂6ˆÁ7BÛ÷V¬ÁVW'ï6V∆V7F˜"Çu∂FF÷˜V‚◊6ñE“rì∂ñbÜÚñÚÁFWáD6ˆÁFVÁC◊G”≤ÚÚ	˘8"6ó2óG2˜v‚ñ‚óG2˜v‚÷VÁP¢V¬ÁVW'ï6V∆V7F˜"Çu∂FF◊6fR÷∆ˆE“rìÚÊFDWfVÁD∆ó7FVÊW"Çv6ÜÊvRr∆7ñÊ2S”Á∂6ˆÁ7Bfñ∆S÷RÁF&vWBÊfñ∆W5≥”∂RÁF&vWBÁf«VS“rs∂ñbÇfñ∆W«∆RÁF&vWBÊFó6&∆VBó&WGW&„∂6ˆÁ7BWˆ6É◊7V∆ƒWˆ6É∂ÜV&BÇrrì∞¢G'ó∂6ˆÁ7BFWáC÷vóBfñ∆RÁFWáBÇí∆v˜C“ıÂ∑µµ“ÚÁFW7BáFWáBÁG&ñ’7F'BÇíìÙ•4Ù‚Á'6RáFWáBì¶vóBFˆˆ‰6≤Çw'6Rr«FWáBí«7C÷v˜Bbfv˜BÁ66ÜV÷””“w7v"◊vR◊6fRÛsˆv˜BÁ7FFS¶ÁV∆¬«f«VW3◊7Bbg7E≤	˘9¬u”∞¢ñbÜ'Fñf7D÷ˆFW«∆Wˆ6Ç”◊7V∆ƒWˆ6á«¬ÜV∆G«¬7G««7BÁ66˜R”÷ÜV∆BÁ66˜W«¬f«VW7««GóVˆbf«VW2”“vˆ&¶V7Bw«ƒ'&íÊó4'&íáf«VW2íóFá&˜rÊWrW'&˜"ÇvÊ˜B6fRˆbFÜó26óFRrì∞¢6ˆÁ7BVÁG&ñW3‘ˆ&¶V7BÊVÁG&ñW2áf«VW2ì∞¢ñbÜVÁG&ñW2Á6ˆ÷RÇÖ∂∂Wí«f«VU“ì”‚ÜV∆BÊ∂Wó2ÊñÊ6«VFW2Ü∂Wíó««GóVˆbf«VR”“w7G&ñÊrríóFá&˜rÊWrW'&˜"ÇwVÁ&Vvó7FW&VB6fVBFFrì∞¢6ˆÁ7B6∆˜G3÷VÁG&ñW2Ê÷ÇÖ∂∂Wí«f«VU“ì”Â∂∂VWW"Ü∂Wíí«f«VU“í∆ˆ∆C◊6∆˜G2Ê÷ÇÖµ∑&VE’“ì”Á&VBÇíì∂∆WBFˆÊS”∞¢f˜"Ü6ˆÁ7Bµ≤«w&óFU“«f«VU“ˆb6∆˜G2ó∂ñbÇw&óFRáf«VRíñ'&V≥∂FˆÊR≤∑–¢ñbÜFˆÊS””◊6∆˜G2Ê∆VÊwFÇó∂∆ˆ6Fñˆ‚Á&V∆ˆBÇì∑&WGW&Á–¢6∆˜G2Á6∆ñ6RÉ∆FˆÊRíÊf˜$V6ÇÇÖµ≤«w&óFU’“∆íì”Á∑w&óFRÜÁV∆¬ì∂ñbÜˆ∆E∂ï“”÷ÁV∆¬ów&óFRÜˆ∆E∂ï“ó“ì≤ÚÚ	˘8"∆¬ˆbóB˜"ÊˆÊRˆbó@¢ÜV&BÇ	˘8")™˚àÚr∂6á&ˆ÷Uv˜&BÜ∆Êr¬w7V∆¬÷fñ∆VBríê¢÷6F6á∂ÜV&BÇ	˘8")™˚àÚr∂6á&ˆ÷Uv˜&BÜ∆Êr¬w7V∆¬◊w&ˆÊrríó◊“ó–¢6ˆÁ7B6Ü&ñÊs÷V¬ÁVW'ï6V∆V7F˜"Çu∂FF÷÷VÁS“&÷˜&R%“rì≤ÚÚ(∫Ú6Ü&W2ˆ‚WfW'ívS¢	˘;"FÜRFWfñ6Rw26ÜVWB¬FÜRFG&W72¬V˜FR¬Ä¢ñbá6Ü&ñÊró∑6Ü&ñÊrÊÜñFFV„÷f«6S∞¢6ˆÁ7B6ñC◊6Ü&ñÊrÁVW'ï6V∆V7F˜"Çu∂FF◊6Ü&R◊6ñE“rí«Ñ∆ñÊ≥◊6Ü&ñÊrÁVW'ï6V∆V7F˜"Çu∂FF◊6Ü&R◊Ö“rì∞¢ÚÚvVÊW&ñ2vR6Ü&ñÊrÊWfW"6'&ñW2VW'í˜"7W7Fˆ“g&v÷VÁB7FFRÜRÊr‚÷ñ‚í‡¢6ˆÁ7B6Ü&VEvS“Çì”Á∞¢6ˆÁ7BW&√÷ÊWrU$¬Ü∆ˆ6Fñˆ‚Êá&Vbí∆Ü6É◊W&¬ÊÜ6ÇÁ6∆ñ6RÉì∞¢W&¬Á6V&6É“rs∞¢ñbÇıÂ∂◊•’∂◊£”ïÚ’“¢BˆíÁFW7BÜÜ6Çó«¬Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÜÜ6ÇíóW&¬ÊÜ6É“rs∞¢&WGW&‚∑FóF∆S¢ÜFˆ7V÷VÁBÁFóF∆W«¬rríÁG&ñ“Çí«W&√ßW&¬Êá&Vg–¢”∞¢6ˆÁ7B7ñÊ5É“Çì”Á∂ñbáÑ∆ñÊ≤ó∂6ˆÁ7B∑FóF∆R«W&«”◊6Ü&VEvRÇì∑Ñ∆ñÊ≤Êá&Vc“váGG3¢Ú˜ÇÊ6ˆ“ˆñÁFVÁB˜GvVWCÚr∂ÊWrU$≈6V&6Ö&◊2á∑FWáCßFóF∆R«W&«“ó◊”∞¢6Ü&ñÊrÊFDWfVÁD∆ó7FVÊW"ÇwFˆvv∆Rr¬Çì”Á∂ñbá6Ü&ñÊrÊ˜V‚ó7ñÊ5ÇÇì∂V«6Rñbá6ñBó6ñBÁFWáD6ˆÁFVÁC“rw“ì∞¢Fˆ7V÷VÁBÊFDWfVÁD∆ó7FVÊW"ÇwVí÷6á&ˆ÷R◊fñWrr«7ñÊ5Çì∞¢vñÊF˜rÊFDWfVÁD∆ó7FVÊW"ÇvÜ6Ü6ÜÊvRr«7ñÊ5Çì∞¢f˜"Ü6ˆÁ7BWfVÁBˆb≤vfˆ7W2r¬wˆñÁFW&F˜v‚r¬v6∆ñ6≤r¬vWÜ6∆ñ6≤r¬v6ˆÁFWáF÷VÁRu“óÑ∆ñÊ≥ÚÊFDWfVÁD∆ó7FVÊW"ÜWfVÁB«7ñÊ5Çì∞¢6ˆÁ7B6˜ï6Ü&VC◊FWáC”Ê7ñÊ2Çì”Á∂ñbá6ñBó6ñBÁFWáD6ˆÁFVÁC“rs∞¢G'ó∂vóB6˜ïFWáBáFWáBá6Ü&VEvRÇííì∂ñbá6ñBó6ñBÁFWáD6ˆÁFVÁC“	˘:B)»Rw÷6F6á∂ñbá6ñBó6ñBÁFWáD6ˆÁFVÁC“	˘:B)™˚àÚw◊”∞¢6Ü&ñÊrÁVW'ï6V∆V7F˜"Çu∂FF◊6Ü&R◊V˜FU“rìÚÊFDWfVÁD∆ó7FVÊW"Çv6∆ñ6≤r∆6˜ï6Ü&VBÇá∑FóF∆R«W&«“ì”ÁFóF∆R≤u∆‚r∑W&¬íì∞¢6Ü&ñÊrÁVW'ï6V∆V7F˜"Çu∂FF◊6Ü&R÷∆ñÊµ“rìÚÊFDWfVÁD∆ó7FVÊW"Çv6∆ñ6≤r∆6˜ï6Ü&VBÇá∑W&«“ì”ÁW&¬íì∞¢6ˆÁ7BÊFófS◊6Ü&ñÊrÁVW'ï6V∆V7F˜"Çu∂FF◊6Ü&R÷ÊFófU“rí∆gV∆√◊6Ü&ñÊrÁVW'ï6V∆V7F˜"Çu∂FF÷gV∆«67&VVÂ“rì∞¢ÚÚ	˘;"FÜRFWfñ6Rw2˜v‚6Ü&R6ÜVWBÊB	˘j^˚àÚgV∆¬67&VV‚¬vÜW&RFÜó2'&˜w6W"Ü2FÜV“ÜÊfñvF˜"Á6Ü&R¬FÜRgV∆«67&VV‚íê¢ñbÜÊFófRbgGóVˆbÊfñvF˜"Á6Ü&S””“vgVÊ7Fñˆ‚ró∂ÊFófRÊÜñFFV„÷f«6S∂ÊFófRÊFDWfVÁD∆ó7FVÊW"Çv6∆ñ6≤r¬Çì”Á∑6áWBÇì∂ÊfñvF˜"Á6Ü&Rá6Ü&VEvRÇííÊ6F6ÇÇÇì”Á∑“ó“ó–¢ñbÜgV∆¬bfFˆ7V÷VÁBÊgV∆«67&VV‰VÊ&∆VBó∂gV∆¬ÊÜñFFV„÷f«6S∞¢6ˆÁ7B&W76VC“Çì”ÊgV∆¬Á6WDGG&ñ'WFRÇv&ñ◊&W76VBr≈7G&ñÊrÇFˆ7V÷VÁBÊgV∆«67&VV‰V∆V÷VÁBíì∑&W76VBÇì∂Fˆ7V÷VÁBÊFDWfVÁD∆ó7FVÊW"ÇvgV∆«67&VVÊ6ÜÊvRr«&W76VBì∞¢gV∆¬ÊFDWfVÁD∆ó7FVÊW"Çv6∆ñ6≤r¬Çì”Á∑6áWBÇì≤ÜFˆ7V÷VÁBÊgV∆«67&VV‰V∆V÷VÁCˆFˆ7V÷VÁBÊWÜóDgV∆«67&VV‚Çì¶Fˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÁ&WVW7DgV∆«67&VV‚ÇííÊ6F6ÇÇÇì”Á∑“ó“ó–¢6Ü&ñÊrÁVW'ï6V∆V7F˜"Çu∂FF◊&ñÁE“rìÚÊFDWfVÁD∆ó7FVÊW"Çv6∆ñ6≤r¬Çì”Á∑6áWBÇì∑&ñÁBÇó“ì∞¢7ñÊ5ÇÇó–¢ÜñFRÜFˆ7V÷VÁB∆V¬ÊFF6WBÁ&W∆6W2ì∂Ü˜7BÜÁV∆¬∆Fˆ7V÷VÁBì≤ÚÚFÜRvRóG6V∆bó2FÜRfñWrVÁFñ¬67&VV‚Ê÷W2ˆÊP¢ÚÚ(iN˚àÚˆÊ«íˆffW"6Ü˜'F7WBFÚ&VÊFW&VB¬˜fW&f∆˜vñÊr67&ˆ∆≈ˆáF÷¬&Vvñˆ‚ˆbFÜR7W'&VÁBfñWr‡¢ÚÚFÜR7GV¬Ü˜&ó¶ˆÁF¬÷˜fV÷VÁB¬'&˜w2ÊB∂Wñ&ˆ&B6ˆÁG&ˆ«2&V÷ñ‚˜vÊVB'í67&ˆ∆¬Êß2‡¢6ˆÁ7B÷˜&S÷V¬ÁVW'ï6V∆V7F˜"Çu∂FF÷÷VÁS“&÷˜&R%“rí∆ßV◊÷÷˜&SÚÁVW'ï6V∆V7F˜"Çu∂FF◊67&ˆ∆¬◊&VvñˆÂ“rì∞¢÷˜&SÚÊFDWfVÁD∆ó7FVÊW"ÇwFˆvv∆Rr¬Çì”Á∂ñbÜ÷˜&RÊ˜V‚ó∂F˜DÜV«Çì∑6íÜV¬ó◊“ì∞¢ñbÜßV◊ó∞¢6ˆÁ7BÊV&W7C“Çì”Á∞¢∆WB&W7C÷ÁV∆¬∆Fó7FÊ6S‘ñÊfñÊóGì∞¢f˜"Ü6ˆÁ7B‚ˆbáfñWw«∆Fˆ7V÷VÁBíÁVW'ï6V∆V7F˜$∆¬Çu∂FF◊Ví◊67&ˆ∆√“'&˜r%“≈∂FF◊Ví◊67&ˆ∆√“'F&∆R%“ríó∞¢ñbÜV¬Ê6ˆÁFñÁ2Ü‚ó«∆‚Ê6∆˜6W7BÇu∂ÜñFFVÂ“ró«¬‚Ê6∆ñVÁEvñGFá«∆‚Á67&ˆ∆≈vñGFÇ÷‚Ê6∆ñVÁEvñGFÉ√”«¬‚ÊvWD6∆ñVÁE&V7G2ÇíÊ∆VÊwFÇñ6ˆÁFñÁVS∞¢6ˆÁ7Bvñ„÷‚Ê˜vÊW$Fˆ7V÷VÁBÊFVfV«EfñWs∞¢ñbávñ‚ÊvWD6ˆ◊WFVE7Gñ∆RÜ‚íÁfó6ñ&ñ∆óGí”“wfó6ñ&∆Rrñ6ˆÁFñÁVS∞¢6ˆÁ7B&V7C÷‚ÊvWD&˜VÊFñÊt6∆ñVÁE&V7BÇí∆v‘÷FÇÊ÷ÇÉ¬◊&V7BÊ&˜GFˆ“«&V7BÁF˜◊vñ‚ÊñÊÊW$ÜVñváBì∞¢ñbÜv∆Fó7FÊ6Ró∂&W7C÷„∂Fó7FÊ6S÷v–¢–¢&WGW&‚&W7C∞¢”∞¢÷˜&RÊFDWfVÁD∆ó7FVÊW"ÇwFˆvv∆Rr¬Çì”Á∂ñbÜ÷˜&RÊ˜V‚ñßV◊ÊÜñFFV„“ÊV&W7BÇó“ì∞¢ßV◊ÊFDWfVÁD∆ó7FVÊW"Çv6∆ñ6≤r¬Çì”Á∞¢6ˆÁ7BF&vWC÷ÊV&W7BÇì∞¢ñbÇF&vWBó∂ßV◊ÊÜñFFV„◊G'VS∑&WGW&Á–¢6áWBÇì∞¢ñbÇF&vWBÊÜ4GG&ñ'WFRÇwF&ñÊFWÇríóF&vWBÁF$ñÊFWÉ”∞¢F&vWBÁ67&ˆ∆ƒñÁFıfñWrá∂&∆ˆ6≥¢vÊV&W7Br∆ñÊ∆ñÊS¢vÊV&W7Bw“ì∞¢F&vWBÊfˆ7W2á∑&WfVÁE67&ˆ∆√ßG'VW“ì∞¢“ì∞¢–¢6V√ÚÊFDWfVÁD∆ó7FVÊW"Çv6ÜÊvRr¬Çì”Á∑6WD∆Êrá6V¬Áf«VRì∑6fRá∂∆Êw“ó“ì∞¢V¬ÊFDWfVÁD∆ó7FVÊW"Çv6ÜÊvRr∆S”Á∂6ˆÁ7B3÷RÁF&vWBÊ6∆˜6W7BÇu∂FF÷6á&ˆ÷R÷6Üˆñ6U“rì∂ñbÜ2ó6VÊBÜ2«∂∂Wì¶2ÊFF6WBÊ6á&ˆ÷T6Üˆñ6R«f«VS¶2Áf«VW“ó“ì≤ÚÚ6Üˆñ6RˆbFÜRvRw2˜v‚ÜÊ˜FFñˆ‚¬∆ñ˜WBê¢∆WBÜW&R«FóF∆R«VÊC“rs∂6ˆÁ7B∂Wì÷”ÊÊ˜&ñvñ„””÷∆ˆ6Fñˆ‚Ê˜&ñvñ„˜vRÜÁFÜÊ÷Rí∂ÊÜ6É¶Êá&Vb¿¢&˜s“Üá&Vb«FWáB∆÷&≥“rrì”Á∂6ˆÁ7B∆ì÷Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇv∆írí∆÷Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇvrí∆'&˜s÷Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇw7‚rí∆#÷Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇv'WGFˆ‚rì∂Êá&Vc÷á&Vc∂'&˜rÊ6∆74Ê÷S“wVí◊v˜&∆B÷'&˜rs∂'&˜rÁ6WDGG&ñ'WFRÇv&ñ÷ÜñFFV‚r¬wG'VRrì∂'&˜rÁFWáD6ˆÁFVÁC÷÷&≥∂ÊVÊBÜ'&˜r«FWáBì∂"ÁGóS“v'WGFˆ‚s∂"Ê6∆74Ê÷S“wVí◊v˜&∆B◊7F"s∂"ÊFF6WBÁC“w7F"s∂∆íÊVÊBÜ∆"ì∑&WGW&‚∆ó“¿¢7˜G3÷V¬ÁVW'ï6V∆V7F˜"ÇrÁVí◊v˜&∆B◊7˜G2rí∆fg3÷V¬ÁVW'ï6V∆V7F˜"ÇrÁVí◊v˜&∆B÷fg2rì∞¢ÚÚ	˘y.˚àÚó2vÜB6Ü˜w3¢FÜRvR¬˜"FÜRfñWr67&VV‚6ó2ó2˜V‚áVí÷6á&ˆ÷R◊fñWrí(	BóG26Ê÷RVÊFW"FÜRF"w2FóF∆R¬FÜV‚óG26ˆÁFVÁG2¿¢ÚÚFÜRÉ"FÚÉBˆbóG2˜v‚&ˆ˜B¬V6Ç∆WfV¬6WBñ‚Üg&÷VBfñWr∂VW2óG26V7FñˆÁ2FÚóG6V∆bí‚ÜVFñÊrvóFÇÊÚñBvWG0¢ÚÚ«fñWs‚◊'B‘‚áFÜRvRw3¢∆6á&ˆ÷S‚◊'B‘‚í‚	˘kŒ˚àÚg&÷RóB6Ü˜w2ÊB÷í&VBÜ&WfñWs≤Ê˜Bg&÷VBfñWrw2˜v‚íFG2óG0¢ÚÚÉ"FÚÉBFÜBÜfR‚ñB¬ñ‚óG2∆6S¢7V6Ç&˜r67&ˆ∆«2FÚóG2ÜVFñÊrÊBÜ2ÊÚ)àbávÜB&WfñWr6Ü˜w26ˆ÷W2ÊBvˆW2í‡¢ÚÚ	˘y.˚àÚ&VG2vñ‚V6ÇFñ÷RóB˜VÁ2‡¢∆WB6Ü˜v„’µ”∞¢6ˆÁ7B∆6S“ÜÊ÷R«&ˆ˜Bì”Á∑6Ü˜v„’∂Ê÷R«&ˆ˜E”∂f˜"Ü6ˆÁ7B∆íˆb7˜G2ÁVW'ï6V∆V7F˜$∆¬Çu∂FF÷ÜW&U“ríñ∆íÁ&V÷˜fRÇì∞¢6ˆÁ7B66˜S“Ê÷W«¬&ˆ˜G««&ˆ˜C””÷Fˆ7V÷VÁCˆFˆ7V÷VÁCß&ˆ˜BÊ˜vÊW$Fˆ7V÷VÁC””÷Fˆ7V÷VÁC˜&ˆ˜C¶ÁV∆¬«vÜˆ∆S◊66˜S””÷Fˆ7V÷VÁC∞¢ÜW&S◊vRÜ∆ˆ6Fñˆ‚ÁFÜÊ÷Rí≤ÜÊ÷SÚr2r∂Ê÷S¢rrì∑FóF∆S“ÜFˆ7V÷VÁBÁFóF∆RÁG&ñ“Çó«∆ÜW&RíÁ6∆ñ6RÉ√Cì∞¢6ˆÁ7BÜVG3◊66˜Sı≤‚‚Á66˜RÁVW'ï6V∆V7F˜$∆¬ávÜˆ∆SÚv÷ñ‚¶ó2ÜÉ"∆É2∆ÉBís¢vÉ"∆É2∆ÉBrï“Êfñ«FW"ÜÉ”‚V¬Ê6ˆÁFñÁ2ÜÇíbfÇÁFWáD6ˆÁFVÁBÁG&ñ“ÇíbbÜÇÁFtÊ÷S””“tÉ"w«∆ÇÊñBbfÇÊFF6WBÁ'C””◊VÊFVfñÊVBíbbávÜˆ∆W«∆ÇÊvWD6∆ñVÁE&V7G2ÇíÊ∆VÊwFÇíì•µ”≤ÚÚfñWrw3¢FÜ˜6RóB6Ü˜w3≤É2¬ÉB'íFÜRñBFÜRvRvfRFÜV–¢ÜVG2Êf˜$V6ÇÇÜÇ∆íì”Á∂ñbÇÇÊñG«∆ÇÊFF6WBÁ'B”◊VÊFVfñÊVBó∂ÇÊñC“ÜÊ÷W«∆V¬ÊñBí≤r◊'B“r≤Üí≥ì∂ÇÊFF6WBÁ'C“rw◊“ì≤ÚÚ‚ñBvófV‚ÜW&Rfˆ∆∆˜w2FÜRfñWrˆÊ6RóBó2Ê÷V@¢6ˆÁ7Bg&÷VC◊66˜Sı≤‚‚Á66˜RÁVW'ï6V∆V7F˜$∆¬ávÜˆ∆SÚv÷ñ‚ñg&÷S¶Ê˜BÇÁVí◊fñWr÷g&÷Rís¢vñg&÷S¶Ê˜BÇÁVí◊fñWr÷g&÷Rírï“Êf∆D÷Üc”Á∂∆WBC÷ÁV∆√∑G'ó∂C÷bÊ6ˆÁFVÁDFˆ7V÷VÁG÷6F6á∑–¢&WGW&‚BbfbÊvWD6∆ñVÁE&V7G2ÇíÊ∆VÊwFÉı≤‚‚ÊBÁVW'ï6V∆V7F˜$∆¬ÇvÉ%∂ñE“∆É5∂ñE“∆ÉE∂ñE“rï“Êfñ«FW"ÜÉ”ÊÇÁFWáD6ˆÁFVÁBÁG&ñ“ÇíbfÇÊvWD6∆ñVÁE&V7G2ÇíÊ∆VÊwFÇíÊ÷ÜÉ”Â∂b∆Ö“ì•µ◊“ì•µ“¿¢∆√÷ÜVG2Ê÷ÜÉ”Â∂Ç∆Ö“íÊ6ˆÊ6BÜg&÷VBì∞¢ñbÜg&÷VBÊ∆VÊwFÇñ∆¬Á6˜'BÇÖ∂“≈∂%“ì”Ê””÷#Û¶Ê6ˆ◊&TFˆ7V÷VÁE˜6óFñˆ‚Ü"ícCÚ”£ì≤ÚÚ7F&∆S¢g&÷Rw2ÜVFñÊw27Fíñ‚FÜVó"˜&FW ¢6ˆÁ7B&˜w3’∑&˜rÜÊ÷SÚr2r∂Ê÷S¢r2r«FóF∆R¬	˘8“rí¬‚‚Ê∆¬Ê÷ÇÖ∂B∆Ö“ì”Á∂6ˆÁ7B∆ì◊&˜rÜC””÷ÉÚr2r∂ÇÊñC¶Ê÷SÚr2r∂Ê÷S¢r2r∆ÇÁFWáD6ˆÁFVÁBÁG&ñ“ÇíÁ6∆ñ6RÉ√Cíí∆÷∆íÁVW'ï6V∆V7F˜"Çvrì∞¢∆íÊFF6WBÊ∆WfV√÷ÇÁFtÊ÷U≥”∂Á6WDGG&ñ'WFRÇwG&Á6∆FRr¬vÊÚrì≤ÚÚ6V7Fñˆ‚&VG22óG2ÜVFñÊrFˆW2¬Ê˜B26F∆ˆwVRv˜&BóBÜVÁ2FÚ7V∆¿¢ñbÜC””÷ÇñÊFF6WBÊÜVC÷ÇÊñC∞¢V«6W∂ÊFF6WBÊg&÷TÜVC÷ÇÊñC∂∆íÁVW'ï6V∆V7F˜"ÇrÁVí◊v˜&∆B◊7F"ríÁ&V÷˜fRÇì∞¢ÊFDWfVÁD∆ó7FVÊW"Çv6∆ñ6≤r∆S”Á∂RÁ&WfVÁDFVfV«BÇì∂BÊ6ˆÁFVÁDFˆ7V÷VÁCÚÊvWDV∆V÷VÁD'îñBÜÇÊñBìÚÁ67&ˆ∆ƒñÁFıfñWrá∂&∆ˆ6≥¢w7F'Br∆&VÜfñ˜#¢vñÁ7FÁBw“ó“ó–¢&WGW&‚∆ó“ï”∞¢f˜"Ü6ˆÁ7B∆íˆb&˜w2ñ∆íÊFF6WBÊÜW&S“rs∑7˜G2Á&WVÊBÇ‚‚Á&˜w2ì∑&˜w5≥“ÁVW'ï6V∆V7F˜"ÇvríÁ6WDGG&ñ'WFRÇv&ñ÷7W'&VÁBr¬wvRró“¿¢ÚÚ	˘Ib3«fñWs‚◊'B‘‚g&ˆ“V«6WvÜW&Ré*Ÿ¬∆ñÊ≤ì¢FÜR67&VV‚∂Ê˜w23«fñWs‚¬6ÚFÜB˜VÁ2fó'7C≤FÜR6V7Fñˆ‚ó2FÜW&RˆÊ6RóG2fñWr6Ü˜w2‡¢'C÷Ê÷S”Á∂ñbáVÊBbfÊ÷RbgVÊBÁ7F'G5vóFÇÜÊ÷R≤r◊'B“ríó∂6ˆÁ7BC÷Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBáVÊBì∂ñbÜBó∂Üó7F˜'íÁ&W∆6U7FFRÜÁV∆¬¬rr¬r2r∑VÊBì∂BÁ67&ˆ∆ƒñÁFıfñWrÇó◊VÊC“rs∑&WGW&Á–¢∆WBvÁC“rs∑G'ó∑vÁC÷FV6ˆFUU$î6ˆ◊ˆÊVÁBÜ∆ˆ6Fñˆ‚ÊÜ6ÇÁ6∆ñ6RÉíó÷6F6á∑–¢6ˆÁ7B”“ı‚Ç‚≤í◊'B’∆B≤BÚÊWÜV2ávÁBí∆C÷“bfFˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBávÁBì∞¢ñbÜBñBÁ67&ˆ∆ƒñÁFıfñWrÇì∂V«6RñbÜ“bf’≥“”÷Ê÷Rbf’≥“”÷V¬ÊñBbfFˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÜ’≥“íó∑VÊC◊vÁC∂∆ˆ6Fñˆ‚Á&W∆6RÇr2r∂’≥“ó◊”∞¢∆6RÇì∞¢6ˆÁ7B7˜G4÷VÁS◊7˜G2Ê6∆˜6W7BÇvFWFñ«2rì∑7˜G4÷VÁSÚÁVW'ï6V∆V7F˜"Çw7V÷÷'írìÚÊFDWfVÁD∆ó7FVÊW"Çv6∆ñ6≤r¬Çì”Á∂ñbÇ7˜G4÷VÁRÊ˜V‚ó∑∆6RÇ‚‚Á6Ü˜v‚ì∑6Ü˜rÇó◊“ì≤ÚÚ&VB&Vf˜&RóB6Ü˜w0¢∆WBfc“Ñ'&íÊó4'&íÜ∂WBÊfbìˆ∂WBÊfc•µ“íÊfñ«FW"Üc”ÊbbgGóVˆbbÊ∆&V√””“w7G&ñÊrrbgGóVˆbbÊá&Vc””“w7G&ñÊrrbbı‚Ö¬ÚÉÚ¬Úó∆áGG3•¬ı¬ÚíÚÁFW7BÜbÊá&Vbíì∞¢6ˆÁ7B&V÷˜fVC÷ÊWr6WBÑ'&íÊó4'&íÜ∂WBÊfe&V÷˜fVBìˆ∂WBÊfe&V÷˜fVC•µ“ì∞¢ÚÚ∆WB6∆∆W'2FWFV7BFÜRWá∆ñ6óBff˜&óFR&V÷˜f¬WfVÁB‡¢V¬ÊFF6WBÊfe&V÷˜fS“rs∞¢6ˆÁ7BÊ˜Fñgï&V÷˜f√÷á&Vc”ÊFˆ7V÷VÁBÊFó7F6ÑWfVÁBÜÊWr7W7Fˆ‘WfVÁBÇwVí÷6á&ˆ÷R÷fb◊&V÷˜fRr«∂FWFñ√ß∂ñC¶V¬ÊñB∆á&Vg◊“íì∞¢6ˆÁ7Bv˜&G3÷”ÊÊ∆7D6Üñ∆BÁFWáD6ˆÁFVÁB«6Ü˜s“Çì”Á∂f˜"Ü6ˆÁ7Bˆb7˜G2ÁVW'ï6V∆V7F˜$∆¬Çvríó∂6ˆÁ7Bˆ„÷fbÁ6ˆ÷RÜc”ÊbÊá&Vc””÷∂WíÜíí∆#÷Á&VÁDV∆V÷VÁBÁVW'ï6V∆V7F˜"ÇrÁVí◊v˜&∆B◊7F"rì∂ñbÜ"ó∂"Á6WDGG&ñ'WFRÇv&ñ◊&W76VBr≈7G&ñÊrÜˆ‚íì∂"ÁFWáD6ˆÁFVÁC÷ˆ„Ú~)àRs¢~)àbw◊–¢6ˆÁ7Bñ„÷V¬ÁVW'ï6V∆V7F˜"Çu∂FF◊ñ‚◊vU“rí∆C◊7˜G2ÁVW'ï6V∆V7F˜"Çv∆ï∂FF÷ÜW&U“rì≤ÚÚ	˘8¬ñ‚(∫Úó2FÜR)àbˆbFÜRvRFÜB6Ü˜w0¢ñbáñ‚óñ‚Á6WDGG&ñ'WFRÇv&ñ◊&W76VBr≈7G&ñÊrÇBbffbÁ6ˆ÷RÜc”ÊbÊá&Vc””÷∂WíÜBíííì∞¢fg2Á&W∆6T6Üñ∆G&V‚Ç‚‚ÊfbÁ6∆ñ6RÇ”3"íÊ÷Üc”Á∂6ˆÁ7B∆ì◊&˜rÜbÊá&Vb∆bÊ∆&V¬Á6∆ñ6RÉ√Éí∆bÊá&Vc””÷ÜW&SÚ	˘8“s¢rrí∆#÷∆íÁVW'ï6V∆V7F˜"Çv'WGFˆ‚rì∂"Á6WDGG&ñ'WFRÇv&ñ◊&W76VBr¬wG'VRrì∂"ÁFWáD6ˆÁFVÁC“~)àRs∑&WGW&‚∆ó“íì∑6íÜV¬ó”∞¢V¬ÊFDWfVÁD∆ó7FVÊW"Çv6∆ñ6≤r∆S”Á∂6ˆÁ7B#÷RÁF&vWBÊ6∆˜6W7BÇrÁVí◊v˜&∆B◊7F"rí«3÷RÁF&vWBÊ6∆˜6W7BÇu∂FF◊67&ˆ∆≈“rì∞¢ñbÜRÁF&vWBÊ6∆˜6W7BÇu∂FF◊ñ‚◊vU“ríó7˜G2ÁVW'ï6V∆V7F˜"Çv∆ï∂FF÷ÜW&U“ÁVí◊v˜&∆B◊7F"rìÚÊ6∆ñ6≤Çì∞¢ñbÜ"ó∂6ˆÁ7B÷"Á&VÁDV∆V÷VÁBÁVW'ï6V∆V7F˜"Çvrí∆≥÷∂WíÜí∆óFV”÷fbÊfñÊBÜc”ÊbÊá&Vc””÷≤ì∞¢ñbÜóFV“ó∞¢fc÷fbÊfñ«FW"Üc”ÊbÊá&Vb”÷≤ì∞¢ñbÜóFV“Ê÷ÊvVBó∑&V÷˜fVBÊFBÜ≤ì∑6fRá∂fb∆fe&V÷˜fVC•≤‚‚Á&V÷˜fVE◊“ó÷V«6R6fRá∂fg“ì∞¢6Ü˜rÇì∂Ê˜Fñgï&V÷˜f¬Ü≤ì∞¢÷V«6W∂fc’≤‚‚Êfb«∂á&Vc¶≤∆∆&V√¶≥””÷ÜW&S˜FóF∆SßFóF∆R≤r(¢r∑v˜&G2Üó’”∑6fRá∂fg“ì∑6Ü˜rÇó–¢–¢ñbá2ó∑6áWBÇì∑67&ˆ∆≈FÚá∑F˜ß2ÊFF6WBÁ67&ˆ∆√””“wF˜sÛ¶Fˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÁ67&ˆ∆ƒÜVñváB∆&VÜfñ˜#¢w6÷ˆ˜FÇw“ó–¢6ˆÁ7B7C÷RÁF&vWBÊ6∆˜6W7BÇu∂FF÷6á&ˆ÷R÷7FñˆÂ“rì∞¢ñbÜ7Bó∂RÁ&WfVÁDFVfV«BÇì∞¢ñbÜ7BÊÜ4GG&ñ'WFRÇvFF÷6á&ˆ÷R÷ÊFófRríó6VÊBÜ7B«∂∂Wì¶7BÊFF6WBÊ6á&ˆ÷T7Fñˆ‚«FóF∆S¶Fˆ7V÷VÁBÁFóF∆R«6fVC¶ÊWrFFRÇíÁFÙï4ı7G&ñÊrÇó“ê¢V«6Rñbá6Ü˜v‰Ê˜rbf7BÊ6∆˜6W7BÇu∂FF÷÷VÁS“'6fR%“ríó∂6ˆÁ7B∂Wì÷7BÊFF6WBÊ6á&ˆ÷T7Fñˆ‚«&WVW7FVC◊fñWs∑6Ü˜v‰Ê˜rÇíÁFÜV‚á6Ü˜v„”Á∂ñbáfñWs””◊&WVW7FVBbf7BÊó46ˆÊÊV7FVBó6VÊBÜ7B«∂∂Wí¬‚‚Á6Ü˜vÁ“ó“¬Çì”Á∂ñbáfñWs””◊&WVW7FVBbf7BÊó46ˆÊÊV7FVBó6VÊBÜ7B«∂∂Wó“ó“ó–¢V«6R6VÊBÜ7B«∂∂Wì¶7BÊFF6WBÊ6á&ˆ÷T7FñˆÁ“ó–¢ñbÜRÁF&vWBÊ6∆˜6W7BÇrÁVí◊v˜&∆B◊&˜w2ró«∆7G«∆RÁF&vWBÊ6∆˜6W7BÇu∂FF◊6fU“ríó6áWBÇó“ì∞¢ÚÚ*ŸvR7F'2óG2˜v‚∆6W2FˆÚÜv˜&∆Bw27˜G2¬÷w2ñÁ2ì¢Ví÷6á&ˆ÷R÷fb∂á&Vb¬∆&V¬¬ˆÁ“FG2Üˆ‚G'VRí˜"G&˜2ˆÊR¿¢ÚÚ∂WB26V7Fñˆ‚w2ó2ÜFÇˆ‚FÜó26óFR˜"áGG3¢ÚÛ≤ÁóFÜñÊrV«6Ró2ñvÊ˜&VBí¬ÊB*Ÿ∆ó7G2óB‡¢Fˆ7V÷VÁBÊFDWfVÁD∆ó7FVÊW"ÇwVí÷6á&ˆ÷R÷fbr∆S”Á∂6ˆÁ7BC÷RÊFWFñ«««∑“∆÷Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇvrì∂ñbáGóVˆbBÊá&Vb”“w7G&ñÊrw««GóVˆbBÊ∆&V¬”“w7G&ñÊrró&WGW&„∞¢6ˆÁ7Bá&Vc÷BÊá&VbÁG&ñ“Çí∆WáFW&Ê√“ıÊáGG3•¬ı¬ÚˆíÁFW7BÜá&Vbì∂ñbÇWáFW&Ê¬bbı‚Ç7≈¬ÚÉÚ¬ÚííÚÁFW7BÜá&Vbíó&WGW&„∞¢Êá&Vc÷á&Vc∂ñbÇWáFW&Ê¬bfÊ˜&ñvñ‚”÷∆ˆ6Fñˆ‚Ê˜&ñvñ‚ó&WGW&„∞¢6ˆÁ7B≥÷∂WíÜì∂ñbÇı‚Ö¬ÚÉÚ¬Úó∆áGG3•¬ı¬ÚíÚÁFW7BÜ≤íó&WGW&„∞¢6ˆÁ7BóFV”÷fbÊfñÊBÜc”ÊbÊá&Vc””÷≤í∆÷ÊvVC÷BÊ÷ÊvVC””◊G'VR∆∆&V√÷BÊ∆&V¬Á6∆ñ6RÉ√Éì∞¢ñbÜBÊˆ‚ó∞¢ÚÚ&V÷˜f¬ˆ‚Ê˜FÜW"vRó2FV∆ófW&VBvÜV‚FÜR˜vÊW"ÊWáBV&∆ó6ÜW2FÜó2ff˜&óFR‡¢ñbÜ÷ÊvVBbg&V÷˜fVBÊÜ2Ü≤íó∂Ê˜Fñgï&V÷˜f¬Ü≤ì∑&WGW&Á–¢ñbÜóFV“ó∞¢ñbÇÜóFV“Ê÷ÊvVBbb÷ÊvVBó«¬ÇÜóFV“Ê÷ÊvVC””◊G'VRì””÷÷ÊvVBbfóFV“Ê∆&V√””÷∆&V¬íó&WGW&„∞¢ñbÜ÷ÊvVBñóFV“Ê÷ÊvVC◊G'VS∞¢óFV“Ê∆&V√÷∆&V√∞¢÷V«6Rfc’≤‚‚Êfb«∂á&Vc¶≤∆∆&V¬¬‚‚‚Ü÷ÊvVC˜∂÷ÊvVCßG'VW”ß∑“ó’”∞¢÷V«6W∞¢6ˆÁ7B6∂Ê˜v∆VFvVC÷÷ÊvVBbg&V÷˜fVBÊFV∆WFRÜ≤ì∞¢ñbÇóFV“bb6∂Ê˜v∆VFvVBó&WGW&„∞¢ñbÜóFV“ñfc÷fbÊfñ«FW"Üc”ÊbÊá&Vb”÷≤ì∞¢ñbÜ6∂Ê˜v∆VFvVBó∑6fRá∂fb∆fe&V÷˜fVC•≤‚‚Á&V÷˜fVE◊“ì∑6Ü˜rÇì∑&WGW&Á–¢–¢6fRá∂fg“ì∑6Ü˜rÇó“ì∞¢6Ü˜rÇì∑6WD∆ÊrÑ4Ö$Ù‘UÙƒ‰u2ÊñÊ6«VFW2Ü∂WBÊ∆Êrìˆ∂WBÊ∆Ês§4Ö$Ù‘UÙƒ‰u2ÊñÊ6«VFW2Ü∆Êrìˆ∆Ês¢v¶rì∑'BÇì∞¢Fˆ7V÷VÁBÊFDWfVÁD∆ó7FVÊW"ÇwVí÷6á&ˆ÷R◊fñWrr∆S”Á∑∆6RÜRÊFWFñ√ÚÊÊ÷R∆RÊFWFñ√ÚÁ&ˆ˜Bì∑6Ü˜rÇì∑'BÜRÊFWFñ√ÚÊÊ÷Ró“ì∞¢Fˆ7V÷VÁBÊFDWfVÁD∆ó7FVÊW"ÇwVí◊fñWr÷∆ˆFñÊrr∆S”Á∑∆6RÜRÊFWFñ√ÚÊÊ÷R∆RÊFWFñ√ÚÁ&ˆ˜Bì∑6Ü˜rÇó“ì∞¢Fˆ7V÷VÁBÊFó7F6ÑWfVÁBÜÊWr7W7Fˆ‘WfVÁBÇwVí÷6á&ˆ÷R◊&VGír«∂FWFñ√ß∂ñC¶V¬ÊñG◊“íì≤ÚÚ67&VV‚FÜB6Ü˜vVBóG2fñWr&Vf˜&RFÜó2&‚6ó2óBvñ‡¢6ˆÁ7BW6S÷V¬ÁVW'ï6V∆V7F˜"ÇrÁVí◊v˜&∆B◊W6Rrì∑W6SÚÊFDWfVÁD∆ó7FVÊW"Çv6∆ñ6≤r¬Çì”Á∂6ˆÁ7Bˆ„÷V¬ÁFˆvv∆TGG&ñ'WFRÇvFF÷÷˜Fñˆ‚◊W6VBrì∑W6RÁ6WDGG&ñ'WFRÇv&ñ◊&W76VBr≈7G&ñÊrÜˆ‚íì∑W6RÁFWáD6ˆÁFVÁC÷ˆ„˜W6RÊFF6WBÁ&W7V÷SßW6RÊFF6WBÁW6W“ì∞¢ÚÚ	˘*¬6ÜB÷ˆÊrFÜRV÷ˆ¶ì¢)…n˚àÚ˜"W66R6áWG2óBÜˆ‚ÜˆÊRF&W6ñFRóBFˆÛ≤g&ˆ“ìcÇóB7Fó2˜V‚vÜñ∆Rñ˜Rv˜&≤&W6ñFRóB¿¢ÚÚÊBóG2˜v‚V÷ˆ¶í˜"Ê˜FÜW"÷VÁR6áWG2óBí‚óB6ó2vÜV‚óB˜VÁ2˜"6áWG2áVí÷6á&ˆ÷R÷6ÜB∂˜V‚¬&˜á“í¬6ÚFÜRvRFÜBÁ7vW'0¢ÚÚ6‚7F'BvÜBóBÊVVG2FÜV‚‡¢6ˆÁ7BF∆≥÷V¬ÁVW'ï6V∆V7F˜"Çu∂FF÷÷VÁS÷6ÜE“rì∞¢ÚÚóBÜ2‚FG&W72¬óG2&˜Çw2ñBÇ7Fˆˆ«2÷6ÜBì¢∆ñÊ≤FÚóBˆ‚FÜó2vR˜VÁ2óBvÜW&Rñ˜R&R¬ÊBvR˜VÊVBBóB7F'G2vóFÇóB˜V‚‡¢ñbáF∆≤ó∂6ˆÁ7B&˜É◊F∆≤ÁVW'ï6V∆V7F˜"Çu∂FF◊Ví÷6ÜE“rí∆C“Çì”Á∂ñbÜ∆ˆ6Fñˆ‚ÊÜ6É””“r2r∂&˜ÇÊñBóF∆≤Ê˜V„◊G'VW”∞¢ÚÚóG2V÷ˆ¶ívV'2FÜRfó'7B6ñv‚ˆbFÜR6ÜBw27FGW2∆ñÊRè	˘*B(˚2)»R)™˚àÚì¢vÜBFÜR6ÜBó2FˆñÊr6Ü˜w2vÜñ∆RóBó26áWB¬FˆÚ‡¢6ˆÁ7B∆ñÊS÷&˜ÇÁVW'ï6V∆V7F˜"Çu∂FF÷6ÜB◊7FGW5“rí«6ñv„“Çì”Á∂6ˆÁ7BFWáC÷∆ñÊRÁFWáD6ˆÁFVÁBÁG&ñ“Çí¿¢fó'7C◊FWáBbbÑñÁF¬Â6Vv÷VÁFW#ı≤‚‚ÊÊWrñÁF¬Â6Vv÷VÁFW"ÇíÁ6Vv÷VÁBáFWáBï’≥“Á6Vv÷VÁC•≤‚‚ÁFWáE’≥“ì∞¢F∆≤Êfó'7DV∆V÷VÁD6Üñ∆BÊFF6WBÊ÷&≥“ı«¥WáFVÊFVEıñ7Fˆw&Üñ7“˜RÁFW7BÜfó'7Bìˆfó'7C¢rw”∞¢ÊWr◊WFFñˆ‰ˆ'6W'fW"á6ñv‚íÊˆ'6W'fRÜ∆ñÊR«∂6Üñ∆D∆ó7CßG'VR∆6Ü&7FW$FFßG'VR«7V'G&VSßG'VW“ì∑6ñv‚Çì∞¢ÚÚóB6óG2ñ‚FÜR6Ü&VB6ÜVWBá6ÜVWEˆáF÷¬w2Fñ∆ˆs≤6ÜVWBÊß2∂VW2F"ñ‚óBÊBÜV'2óG2&6∂G&˜ì¢÷ˆF¬6ÜVWBBFÜRvñÊF˜rw2fˆ˜Bˆ‚ÜˆÊR¿¢ÚÚÊBvñFW"FÜ‚ìcÇ6ˆ«V÷‚6Ü˜v‚&W6ñFRFÜRvRá6Ü˜rÇì¢FÜRvR7Fó2ñ˜W'2í‚FÜR∆FWFñ«3‚ó2vÜBó2˜V‚˜"6áWC¢FÜR6ÜVWBfˆ∆∆˜w2óB¬ÊBFV∆«2óB‡¢6ˆÁ7B6ÜVWC◊F∆≤ÁVW'ï6V∆V7F˜"ÇvFñ∆ˆrrí«vñFS÷÷F6Ñ÷VFñÇvÊ˜B∆¬ÊBÜ÷Ç◊vñGFÉ£ìcÇírí∆∆ì“Çì”Á∂ñbá6ÜVWBÊ˜V‚ó6ÜVWBÊ6∆˜6RÇì∂ñbÇF∆≤Ê˜V‚ó&WGW&„∞¢vñFRÊ÷F6ÜW3˜6ÜVWBÁ6Ü˜rÇìß6ÜVWBÁ6Ü˜t÷ˆF¬Çì∂ñbÜ÷F6Ñ÷VFñÇráˆñÁFW#¶fñÊRíríÊ÷F6ÜW2óF∆≤ÁVW'ï6V∆V7F˜"Çu∂FF÷6ÜB÷ñÁWE“ríÊfˆ7W2Çó”∞¢6ÜVWBÊFDWfVÁD∆ó7FVÊW"Çv6∆˜6Rr¬Çì”Á∂ñbÇ6ÜVWBÊ˜V‚óF∆≤Ê˜V„÷f«6W“ì∑vñFRÊFDWfVÁD∆ó7FVÊW"Çv6ÜÊvRr∆∆íì∞¢F∆≤ÊFDWfVÁD∆ó7FVÊW"ÇwFˆvv∆Rr¬Çì”Á∂ñbáF∆≤Ê˜V‚”◊6ÜVWBÊ˜V‚ñ∆íÇì∂Fˆ7V÷VÁBÊFó7F6ÑWfVÁBÜÊWr7W7Fˆ‘WfVÁBÇwVí÷6á&ˆ÷R÷6ÜBr«∂FWFñ√ß∂˜V„ßF∆≤Ê˜V‚∆&˜á◊“íó“ì∞¢F∆≤ÁVW'ï6V∆V7F˜"Çu∂FF÷6ÜB◊6áWE“ríÊFDWfVÁD∆ó7FVÊW"Çv6∆ñ6≤r¬Çì”Á∑F∆≤Ê˜V„÷f«6W“ì∞¢Fˆ7V÷VÁBÊFDWfVÁD∆ó7FVÊW"Çv6∆ñ6≤r∆S”Á∂6ˆÁ7B÷RÁF&vWBÊ6∆˜6W7CÚ‚Çv∂á&Ve“rì∞¢ñbÜbfÊÜ6É””“r2r∂&˜ÇÊñBbfÊ˜&ñvñ„””÷∆ˆ6Fñˆ‚Ê˜&ñvñ‚bgvRÜÁFÜÊ÷Rì””◊vRÜ∆ˆ6Fñˆ‚ÁFÜÊ÷Ríó∂RÁ&WfVÁDFVfV«BÇì∑F∆≤Ê˜V„◊G'VW◊“ì∞¢FDWfVÁD∆ó7FVÊW"ÇvÜ6Ü6ÜÊvRr∆Bì∂BÇó–¢V¬ÊFDWfVÁD∆ó7FVÊW"Çv∂WñF˜v‚r∆S”Á∂ñbÜRÊ∂Wì””“tW66RrbbRÊó46ˆ◊˜6ñÊró6áWBÇó“ì∞¢Fˆ7V÷VÁBÊFDWfVÁD∆ó7FVÊW"ÇwˆñÁFW&F˜v‚r∆S”Á∂ñbÇV¬Ê6ˆÁFñÁ2ÜRÁF&vWBíó6áWBáF∆≤ó“ì∞¢6ˆÁ7B&ˆ&C÷V¬ÁVW'ï6V∆V7F˜"ÇrÁVí÷&ˆ&Brì∂ñbÜ&ˆ&Bñ&ñÊD&ˆ&BÜ&ˆ&Bì∑&WGW&‚V«“ó–¢"""ê††•Ù•5≤&6ˆ˜&FñÊFW2Êß2%““""""Ú¢5t"6ˆ˜&FñÊFW3¢f∆ñFFRÊBf˜&÷BˆñÁB¬&VBóBg&ˆ“÷2U$¬¬g&÷RFˆ∆W&Ê6R&V¬fñÊBóG2Öï¢Fñ∆R‚óFÜˆ‚áó6óñÁvV&ˆÚÁ'6Uˆ6ˆ˜&FñÊFR¬Fˆ∆W&Ê6Uˆ&V¬‚‚‚íó2FÜR&VfW&VÊ6R‚¢¶6ˆÁ7B7G&ó◊3”Áï7G&óá2Á7F'G5vóFÇÇ%«VfVfb"ì˜2Á6∆ñ6RÉìß2ì∞¶6ˆÁ7BÂT‘$U#“ıÂ≤≤’”ÚÉÛ•≥”ï“µ¬„ı≥”ï“ß≈¬Â≥”ï“≤íÉÛ•∂TU’≤≤’”ı≥”ï“≤ìÚBÚ≈u3“%≤≈«E≈«%≈∆Â≈∆e≈«e“"ƒ„“"Ç”ı≥”ï“≤ÉÛ•≈¬Â≥”ï“≤ìÚí#∞¶6ˆÁ7BEDU$Â3’∂ÊWr&VtWáÇ%≥Úb5÷∆√“"¥‚µu2≤"¢¬"µu2≤"¢"¥‚¬&í"í∆ÊWr&VtWáÇ%≥Úb5“ÉÛßVW'ó«ì“"¥‚µu2≤"¢¬"µu2≤"¢"¥‚¬&í"í∆ÊWr&VtWáÇ"6B"¥‚≤"FB"¥‚í∆ÊWr&VtWáÇ$"¥‚µu2≤"¢¬"µu2≤"¢"¥‚≤"ÉÛ¢«¬˜«ß≈≈√˜¬7¬Bí"ï”∞¶Wá˜'B6ˆÁ7BfóÜVC“áb∆‚ì”ÁbÁFÙfóÜVBÜ‚ì∞¶Wá˜'BgVÊ7Fñˆ‚'6T6ˆ˜&FñÊFRÜ∆FóGVFR∆∆ˆÊvóGVFRó∂6ˆÁ7Bc’µ”∂f˜"Ü6ˆÁ7B&rˆe∂∆FóGVFR∆∆ˆÊvóGVFU“ó∂6ˆÁ7BC◊7G&óÜ66ñíÖ7G&ñÊrá&rííì∞¢ñbÖ≤$Ê‚"¬$ñÊfñÊóGí"¬"‘ñÊfñÊóGí"¬"¥ñÊfñÊóGí%“ÊñÊ6«VFW2áBíóFá&˜rÊWrW'&˜"Ç$∆FóGVFRÊB∆ˆÊvóGVFR◊W7B&RfñÊóFRÁV÷&W'2‚"ì∞¢ñbÇÂT‘$U"ÁFW7BáBíóFá&˜rÊWrW'&˜"Ç$∆FóGVFRÊB∆ˆÊvóGVFR◊W7B&RÁV÷&W'2‚"ì∑bÁW6ÇÑÁV÷&W"áBíó–¢6ˆÁ7E∂∆B∆∆ˆÂ”◊c∂ñbÇÁV÷&W"Êó4fñÊóFRÜ∆Bó«¬ÁV÷&W"Êó4fñÊóFRÜ∆ˆ‚íóFá&˜rÊWrW'&˜"Ç$∆FóGVFRÊB∆ˆÊvóGVFR◊W7B&RfñÊóFRÁV÷&W'2‚"ì∞¢ñbÇÜ∆C„“”ìbf∆C√”ìíóFá&˜rÊWrW'&˜"Ç$∆FóGVFR◊W7B&R&WGvVV‚”ìÊBì‚"ì∂ñbÇÜ∆ˆ„„“”Ébf∆ˆ„√”ÉíóFá&˜rÊWrW'&˜"Ç$∆ˆÊvóGVFR◊W7B&R&WGvVV‚”ÉÊBÉ‚"ì∑&WGW&Â∂∆B∆∆ˆÂ◊–¶6ˆÁ7BFV6ˆFS◊C”Á∑G'ó∑&WGW&‚FV6ˆFUU$î6ˆ◊ˆÊVÁBáBó÷6F6ÇÜRó∑Fá&˜rÊWrW'&˜"Ç&÷∆f˜&÷VBW&6VÁBW66R"ó◊”∞¶Wá˜'BgVÊ7Fñˆ‚G'ï'6T÷5W&¬áFWáBó∂6ˆÁ7B&s◊7G&óÜ66ñíáFWáBíì∂ñbÇ&ró&WGW&‚ÁV∆√∂6ˆÁ7B«W3◊&rÁ7∆óBÇ"≤"íÊ¶ˆñ‚Ç""í∆6ÊFñFFW3’∑«W5”∞¢G'ó∂6ÊFñFFW2ÁW6ÇÜFV6ˆFRá«W2íó÷6F6ÇÜRó∑–¢∆WBvñ„◊«W3∂f˜"Ü∆WBì”∂ì√É∂í≤≤ó∂∆WBÊWáC∑G'ó∂ÊWáC÷FV6ˆFRÜvñ‚ó÷6F6ÇÜRó∂'&V∑÷ñbÜÊWáC””÷vñ‚ñ'&V≥∂vñ„÷ÊWáG÷6ÊFñFFW2ÁW6ÇÜvñ‚ì∞¢f˜"Ü6ˆÁ7B2ˆb6ÊFñFFW2ñf˜"Ü6ˆÁ7BˆbEDU$Â2ó∂6ˆÁ7B”◊ÊWÜV2Ü2ì∂ñbÜ“ó∑G'ó∑&WGW&‚'6T6ˆ˜&FñÊFRÜ’≥“∆’≥%“ó÷6F6ÇÜRó∑◊◊◊&WGW&‚ÁV∆«–¶Wá˜'BgVÊ7Fñˆ‚FÙF◊2áf«VR∆ó4∆Bó∂6ˆÁ7B'3‘÷FÇÊ'2áf«VRì∂∆WBFVw&VW3‘÷FÇÊf∆ˆ˜"Ü'2ì∂6ˆÁ7B◊c“Ü'2÷FVw&VW2í£c∂∆WB÷ñÁWFW3‘÷FÇÊf∆ˆ˜"Ü◊bí«6V6ˆÊG3‘ÁV÷&W"ÇÇÜ◊b÷÷ñÁWFW2í£cíÁFÙfóÜVBÉ"íì∞¢ñbá6V6ˆÊG3„”có∑6V6ˆÊG3”∂÷ñÁWFW2≥”∂ñbÜ÷ñÁWFW3„”có∂÷ñÁWFW3”∂FVw&VW2≥”◊–¢6ˆÁ7BÉ÷ó4∆CÚáf«VS√Ú%2#¢$‚"ì¢áf«VS√Ú%r#¢$R"ì∑&WGW&‚FVw&VW2≤,+"µ7G&ñÊrÜ÷ñÁWFW2íÁE7F'BÉ"¬#"í≤.(""∑6V6ˆÊG2ÁFÙfóÜVBÉ"íÁE7F'BÉR¬#"í≤.(2"∂á–¶Wá˜'B6ˆÁ7B6ˆ˜&FñÊFUFWáC“Ü∆B∆∆ˆ‚ì”ÊfóÜVBÜ∆B√bí≤"¬"∂fóÜVBÜ∆ˆ‚√bí∆F◊5FWáC“Ü∆B∆∆ˆ‚ì”ÁFÙF◊2Ü∆B«G'VRí≤"¬"∑FÙF◊2Ü∆ˆ‚∆f«6Rì∞¶6ˆÁ7BÊ˜&‘∆ˆ„◊c”Á∑vÜñ∆Rác¬”Éób≥”3c∑vÜñ∆Rác„Éób””3c∑&WGW&‚g”∞¶Wá˜'BgVÊ7Fñˆ‚Fˆ∆W&Ê6T&VÜ∆B∆∆ˆ‚«&FóW2ó∂ñbÇÁV÷&W"Êó4fñÊóFRá&FóW2ó««&FóW3√”óFá&˜rÊWrW'&˜"Ç%Fˆ∆W&Ê6R&FóW2◊W7B&Rw&VFW"FÜ‚¶W&Ú‚"ì∞¢6ˆÁ7BÊwV∆#◊&FóW2Ûc3sÇ„Ç∆∆DFV«F÷ÊwV∆"£ÉÙ÷FÇÂí«6˜WFÉ‘÷FÇÊ÷ÇÇ”ì∆∆B÷∆DFV«Fí∆Ê˜'FÉ‘÷FÇÊ÷ñ‚Éì∆∆B∂∆DFV«Fí∆6˜6ñÊS‘÷FÇÊ'2Ñ÷FÇÊ6˜2Ü∆B§÷FÇÂíÛÉíì∞¢6ˆÁ7B∆ˆ‰FV«F◊6˜WFÉ√“”ì«∆Ê˜'FÉ„”ì«∆6˜6ñÊS√R”#ÛÉ§÷FÇÊ÷ñ‚ÉÉ∆ÊwV∆"ˆ6˜6ñÊR£ÉÙ÷FÇÂíí«&uvW7C÷∆ˆ‚÷∆ˆ‰FV«F«&tV7C÷∆ˆ‚∂∆ˆ‰FV«F∆gV∆√÷∆ˆ‰FV«F„”É∞¢6ˆÁ7BvW7C÷gV∆√Ú”É¶Ê˜&‘∆ˆ‚á&uvW7Bí∆V7C÷gV∆√ÛÉ¶Ê˜&‘∆ˆ‚á&tV7Bí«w&3“gV∆¬bbá&uvW7C¬”É««&tV7C„Éí«7„÷gV∆√Û3cßw&3ÚÉÉ◊vW7Bí≤ÜV7B≥Éì§÷FÇÊ'2ÜV7B◊vW7Bì∞¢&WGW&Á∂∆B∆∆ˆ‚«&FóW5ˆ”ß&FóW2«6˜WFÇ«vW7B∆Ê˜'FÇ∆V7B«w&2∆gV∆≈ˆ∆ˆÊvóGVFS¶gV∆¬∆∆U˜7„¢w&2bbgV∆¬∆∆E˜7„§÷FÇÊ'2ÜÊ˜'FÇ◊6˜WFÇí∆∆ˆÂ˜7„ß7Á◊–¶Wá˜'BgVÊ7Fñˆ‚¶ˆˆ‘f˜%&FóW2á&FóW2∆∆FóGVFS”ó∂ñbÇÁV÷&W"Êó4fñÊóFRá&FóW2ó««&FóW3√”ó&WGW&‚c∂6ˆÁ7B6˜6ñÊS‘÷FÇÊ÷ñ‚Ñ÷FÇÊ÷ÇÑ÷FÇÊ'2Ñ÷FÇÊ6˜2Ü∆FóGVFR§÷FÇÂíÛÉíí√R”bí√ì∞¢&WGW&‚÷FÇÊ÷ñ‚Ñ÷FÇÊ÷ÇÑ÷FÇÊf∆ˆ˜"Ñ÷FÇÊ∆ˆrÉCsSb„cÉb¶6˜6ñÊRÚá&FóW2£BííÙ÷FÇÊ∆ˆrÉ"íí√2í√#ó–¶Wá˜'BgVÊ7Fñˆ‚áó•Fñ∆RÜ∆B∆∆ˆ‚«¶ˆˆ“ó∂ñbÇÁV÷&W"Êó4ñÁFVvW"á¶ˆˆ“ó««¶ˆˆ”√««¶ˆˆ”„#"óFá&˜rÊWrW'&˜"Ç%Öï¢Fñ∆R¶ˆˆ“◊W7B&R&WGvVV‚ÊB#"‚"ì∂∆C‘÷FÇÊ÷ñ‚Ñ÷FÇÊ÷ÇÜ∆B¬”ÉR„S#ÉsÇí√ÉR„S#ÉsÇì∞¢6ˆÁ7B„”"¢ß¶ˆˆ“«É‘÷FÇÊ÷ñ‚Ñ÷FÇÊ÷ÇÑ÷FÇÊf∆ˆ˜"ÇÜ∆ˆ‚≥ÉíÛ3c¶‚í√í∆‚”í∆÷W&6F˜#‘÷FÇÊ∆ˆrÑ÷FÇÁF‚Ñ÷FÇÂíÛB∂∆B§÷FÇÂíÛÉÛ"íí«ì‘÷FÇÊ÷ñ‚Ñ÷FÇÊ÷ÇÑ÷FÇÊf∆ˆ˜"ÇÉ÷÷W&6F˜"Ù÷FÇÂííÛ"¶‚í√í∆‚”ì∞¢&WGW&Á∑¶ˆˆ“«Ç«í«FÉß¶ˆˆ“≤"Ú"∑Ç≤"Ú"∑ó◊–¶6ˆÁ7BVW'ì÷Û”ÊÊWrU$≈6V&6Ö&◊2ÜÚíÁFı7G&ñÊrÇì∞¶Wá˜'BgVÊ7Fñˆ‚÷5W&«2Ü∆B∆∆ˆ‚ó∂6ˆÁ7BˆñÁC÷6ˆ˜&FñÊFUFWáBÜ∆B∆∆ˆ‚íÁ7∆óBÇ""íÊ¶ˆñ‚Ç""ì∞¢&WGW&Á∂vˆˆv∆S¢&áGG3¢Ú˜wwrÊvˆˆv∆RÊ6ˆ“ˆ÷2˜6V&6ÇÛÚ"∑VW'íá∂ì¢#"«VW'ìßˆñÁG“í∆∆S¢&áGG3¢Úˆ÷2Ê∆RÊ6ˆ“ÛÚ"∑VW'íá∂∆√ßˆñÁB«¢$6ˆ˜&FñÊFW2'“í¿¢˜6’˜&WfñWs¢&áGG3¢Ú˜7FFñ6÷Ê˜VÁ7G&VWF÷ÊFR˜7FFñ6÷ÁáÚ"∑VW'íá∂6VÁFW#ßˆñÁB«¶ˆˆ”¢#b"«6ó¶S¢#cÉC"∆÷GóS¢&÷Êñ≤"∆÷&∂W'3ßˆñÁB≤"∆∆ñváF&«VS'“ó◊–¶6ˆÁ7B&FóW5FWáC◊c”‰ÁV÷&W"Êó4ñÁFVvW"ábìı7G&ñÊrábì¶fóÜVBáb√"ì∞¶Wá˜'BgVÊ7Fñˆ‚&VFWáG2Üó∂6ˆÁ7Bc◊c”ÊfóÜVBáb√bí∆∆C÷Ê∆B∆∆ˆ„÷Ê∆ˆ‚«&FóW3◊&FóW5FWáBÜÁ&FóW5ˆ“í«w&3÷Áw&3Ú'G'VR#¢&f«6R"«¶ˆˆ”◊¶ˆˆ‘f˜%&FóW2ÜÁ&FóW5ˆ“∆∆Bí∆∆S◊∂∆√¶bÜ∆Bí≤"¬"∂bÜ∆ˆ‚í«¢%Fˆ∆W&Ê6R&V'”∞¢ñbÜÊ∆U˜7‚bfÊ∆E˜7„„bfÊ∆ˆÂ˜7„„ñ∆RÁ7„÷bÜÊ∆E˜7‚í≤"¬"∂bÜÊ∆ˆÂ˜7‚ì∞¢&WGW&Á∂6VÁFW%˜&FóW3¢&6VÁFW#¢"∂bÜ∆Bí≤"¬"∂bÜ∆ˆ‚í≤%∆Á&FóW5ˆ”¢"∑&FóW2¿¢&˜VÊG3¢'6˜WFÉ¢"∂bÜÁ6˜WFÇí≤%∆ÁvW7C¢"∂bÜÁvW7Bí≤%∆ÊÊ˜'FÉ¢"∂bÜÊÊ˜'FÇí≤%∆ÊV7C¢"∂bÜÊV7Bí≤%∆Áw&5ˆÁFñ÷W&ñFñ„¢"∑w&2¿¢&&˜É¢%≤"∂bÜÁvW7Bí≤"¬"∂bÜÁ6˜WFÇí≤"¬"∂bÜÊV7Bí≤"¬"∂bÜÊÊ˜'FÇí≤%“"¿¢ß6ˆ„¢wµ∆‚&6VÁFW"#¢µ∆‚&∆FóGVFR#¢r∂bÜ∆Bí≤r≈∆‚&∆ˆÊvóGVFR#¢r∂bÜ∆ˆ‚í≤u∆‚“≈∆‚'&FóW5ˆ“#¢r∑&FóW2≤r≈∆‚&&˜VÊG2#¢µ∆‚'6˜WFÇ#¢r∂bÜÁ6˜WFÇí≤r≈∆‚'vW7B#¢r∂bÜÁvW7Bí≤r≈∆‚&Ê˜'FÇ#¢r∂bÜÊÊ˜'FÇí≤r≈∆‚&V7B#¢r∂bÜÊV7Bí≤r≈∆‚'w&5ˆÁFñ÷W&ñFñ‚#¢r∑w&2≤u∆‚’∆Á“r¿¢vˆˆv∆Uˆ6ó&6∆S¢&ÊWrvˆˆv∆RÊ÷2‰6ó&6∆Ráµ∆‚6VÁFW#¢µ∆‚∆C¢"∂bÜ∆Bí≤"≈∆‚∆Ês¢"∂bÜ∆ˆ‚í≤%∆‚“≈∆‚&FóW3¢"∑&FóW2≤%∆Á“ì≤"¿¢÷∂óEˆ6ó&6∆S¢$‘¥6ó&6∆RÖ∆‚6VÁFW#¢4ƒ∆ˆ6Fñˆ‰6ˆ˜&FñÊFS$BÖ∆‚∆FóGVFS¢"∂bÜ∆Bí≤"≈∆‚∆ˆÊvóGVFS¢"∂bÜ∆ˆ‚í≤%∆‚í≈∆‚&FóW3¢"∑&FóW2≤%∆‚í"¿¢vˆˆv∆U˜&V7FÊv∆S¢&ÊWrvˆˆv∆RÊ÷2Â&V7FÊv∆Ráµ∆‚&˜VÊG3¢µ∆‚6˜WFÉ¢"∂bÜÁ6˜WFÇí≤"≈∆‚vW7C¢"∂bÜÁvW7Bí≤"≈∆‚Ê˜'FÉ¢"∂bÜÊÊ˜'FÇí≤"≈∆‚V7C¢"∂bÜÊV7Bí≤%∆‚’∆Á“ì≤"¿¢÷∂óE˜&Vvñˆ„¢$‘¥6ˆ˜&FñÊFU&Vvñˆ‚Ö∆‚6VÁFW#¢4ƒ∆ˆ6Fñˆ‰6ˆ˜&FñÊFS$BÖ∆‚∆FóGVFS¢"∂bÜ∆Bí≤"≈∆‚∆ˆÊvóGVFS¢"∂bÜ∆ˆ‚í≤%∆‚í≈∆‚7„¢‘¥6ˆ˜&FñÊFU7‚Ö∆‚∆FóGVFTFV«F¢"∂bÜÊ∆E˜7‚í≤"≈∆‚∆ˆÊvóGVFTFV«F¢"∂bÜÊ∆ˆÂ˜7‚í≤%∆‚ï∆‚í"¿¢vˆˆv∆Uˆ&V˜W&√¢&áGG3¢Ú˜wwrÊvˆˆv∆RÊ6ˆ“ˆ÷2Ù"∂bÜ∆Bí≤"¬"∂bÜ∆ˆ‚í≤"¬"∑¶ˆˆ“≤'¢"∆∆Uˆ&V˜W&√¢&áGG3¢Úˆ÷2Ê∆RÊ6ˆ“ÛÚ"∑VW'íÜ∆Ró◊–¢ÚÚFÜRv˜&G2FÜRvRóG6V∆b6ó2ÜFF◊v˜&G2ˆ‚FÜRÊV¬6ó2FÜV“ñ‚Ê˜FÜW"∆ÊwVvS≤∂Á“ó2FÜRÁV÷&W"í‡¶6ˆÁ7Btı$E3◊∑f∆ñC¢%f∆ñB‚"∆&E˜W&√¢$6˜V∆BÊ˜BfñÊB∆FóGVFRˆ∆ˆÊvóGVFRñ‚FÜB÷2U$¬‚"∆FVs¢$FV6ñ÷¬FVw&VW2"∆F◊3¢$FVw&VW2¬÷ñÁWFW2¬6V6ˆÊG2"∆vˆˆv∆S¢$vˆˆv∆R÷2"∆∆S¢$∆R÷2"∆˜6”¢$˜VÂ7G&VWD÷7FFñ2&WfñWr"¿¢6VÁFW#¢%Fˆ∆W&Ê6S¢6VÁG&RÊB&FóW2"∆&˜VÊG3¢%Fˆ∆W&Ê6S¢&˜VÊG2"∆&&˜É¢%Fˆ∆W&Ê6S¢&&˜Ç∑vW7B¬6˜WFÇ¬V7B¬Ê˜'FÖ“"∆ß6ˆ„¢%Fˆ∆W&Ê6S¢•4Ù‚"∆uˆ6ó&6∆S¢$vˆˆv∆R÷26ó&6∆R"∆’ˆ6ó&6∆S¢$÷∂óB6ó&6∆R"∆u˜&V7C¢$vˆˆv∆R÷2&V7FÊv∆R"∆’˜&Vvñˆ„¢$÷∂óB&Vvñˆ‚"¿¢uˆ&V¢$vˆˆv∆R÷2&V∆ñÊ≤"∆ˆ&V¢$∆R÷2&V∆ñÊ≤"«Fˆ∆W&Ê6S¢%Fˆ∆W&Ê6R"«Fñ∆S¢%Öï¢Fñ∆R"«ñ„¢/	˘8¬ñ‚"«&Wñ„¢/	˘8¬WFFRFÜRñ‚"«VÁñ„¢%&V÷˜fR"∆Êı˜ñÁ3¢$ÊÚñÁ2ñWB‚"«6fVC¢%6fVBñ‚FÜó2'&˜w6W"‚"¿¢VÁ6fVC¢%FÜó2'&˜w6W"6ÊÊ˜B6fS¢FÜRñÁ2∆7BVÁFñ¬FÜRvR6∆˜6W2‚"«VÁ&VF&∆S¢%FÜR6fVBñÁ26˜V∆BÊ˜B&R&VB‚"∆gV∆√¢#ñÁ2B÷˜7C¢&V÷˜fRˆÊRfó'7B‚"«ñÊÊVC¢%ñÊÊVB‚"∆6˜ñVC¢$6˜ñVB‚"¿¢VÊ6˜ñVC¢$6˜V∆BÊ˜B6˜ì¢6V∆V7BFÜRFWáBÊB6˜íóB‚"«6Ü&VC¢%6Ü&VB‚"«ˆñÁEˆˆÊ«ì¢'ˆñÁBˆÊ«í"«&FóW3¢%&FóW3¢∂Á““"∆∆ñÊ≥¢$∆ñÊ≤FÚFÜó2ˆñÁB"«vóFÜñ„¢'∂Á“ñÁ6ñFRFÜR&FóW2á7G&ñváB∆ñÊRg&ˆ“FÜR6VÁG&Rí"∆÷WFW'3¢'∂Á““'”∞¶Wá˜'B6ˆÁ7BFó7FÊ6T÷WFW'3“Ü∆"ì”Á∂6ˆÁ7B&C◊c”Áb§÷FÇÂíÛÉ∆Gì◊&BÜ"Ê∆B÷Ê∆Bí∆GÉ◊&BÜ"Ê∆ˆ‚÷Ê∆ˆ‚í∆É‘÷FÇÁ6ñ‚ÜGíÛ"í¢£"¥÷FÇÊ6˜2á&BÜÊ∆Bíí§÷FÇÊ6˜2á&BÜ"Ê∆Bíí§÷FÇÁ6ñ‚ÜGÇÛ"í¢£#∞¢&WGW&‚"£c3sÇ„Ç§÷FÇÊ6ñ‚Ñ÷FÇÁ7'BÑ÷FÇÊ÷ñ‚Éƒ÷FÇÊ÷ÇÉ∆Çíííó”∞¢ÚÚˆÊRñ‚2∂WBñ‚FÜR'&˜w6W#¢f∆ñBˆñÁB¬Ê÷RˆbWFÚÉ6Ü&7FW'2¬&FóW2ˆbáFÜRˆñÁBˆÊ«íí˜"÷˜&R‚ÁóFÜñÊrV«6RFá&˜w2‡¶Wá˜'BgVÊ7Fñˆ‚6ÜV6∂VEñ‚áó∂ñbÇ««GóVˆb”“&ˆ&¶V7B'««GóVˆbÊ∆&V¬”“'7G&ñÊr'««GóVˆbÁ&FóW5ˆ“”“&ÁV÷&W"'«¬ÁV÷&W"Êó4fñÊóFRáÁ&FóW5ˆ“ó««Á&FóW5ˆ”√óFá&˜rÊWrW'&˜"Ç&Ê˜Bñ‚"ì∞¢6ˆÁ7E∂∆B∆∆ˆÂ”◊'6T6ˆ˜&FñÊFRÖ7G&ñÊráÊ∆Bí≈7G&ñÊráÊ∆ˆ‚íì∑&WGW&Á∂∆B∆∆ˆ‚∆∆&V√ßÊ∆&V¬Á6∆ñ6RÉ√Éí«&FóW5ˆ”ßÁ&FóW5ˆ◊◊–¢ÚÚFÜR∆ñÊ≤FÚˆñÁC¢FÜó2FG&W72vóFÇˆ∆C“f∆ˆ„“fÊ÷S“g&FóW5ˆ”“ÜÊBÊ˜FÜW"6g&v÷VÁBvÜV‚vófV‚í‡¶Wá˜'BgVÊ7Fñˆ‚ˆñÁD∆ñÊ≤á∆ÜW&R∆Ü6Çó∂6ˆÁ7BS÷ÊWrU$¬ÜÜW&Rì∑RÁ6V&6É÷ÊWrU$≈6V&6Ö&◊2á∂∆C¶fóÜVBáÊ∆B√bí∆∆ˆ„¶fóÜVBáÊ∆ˆ‚√bí∆Ê÷SßÊ∆&V¬«&FóW5ˆ”•7G&ñÊráÁ&FóW5ˆ“ó“ì∂ñbÜÜ6Ç”◊VÊFVfñÊVBóRÊÜ6É÷Ü6É∑&WGW&‚RÊá&Vg–¢ÚÚ&ñÊG2V6ÇFˆˆ¬ˆÊ6RÜFF÷ß2÷&∑2óBì¢vRFÜB6Ü˜w2óG2ÊV«2∆FW"6∆«2FÜó2vñ‚ÊBˆÊ«íFÜRÊWrˆÊW2&R&˜VÊB‡¶Wá˜'BgVÊ7Fñˆ‚&ñÊD6ˆ˜&FñÊFW2á&ˆ˜C÷Fˆ7V÷VÁBó∑&WGW&Â≤‚‚Á&ˆ˜BÁVW'ï6V∆V7F˜$∆¬Ç%∂FF◊Ví÷6ˆ˜&E”¶Ê˜BÖ∂FF÷ß5“í"ï“Ê÷Ü&˜É”Á∂&˜ÇÊFF6WBÊß3“"#∞¢6ˆÁ7BC◊3”Ê&˜ÇÁVW'ï6V∆V7F˜"á2í∆∆C“BÇ%∂FF÷∆E“"í∆∆ˆ„“BÇ%∂FF÷∆ˆÂ“"í«W&√“BÇ%∂FF◊W&≈“"í«7FGW3“BÇ%∂FF◊7FGW5“"í∆˜WC“BÇ%∂FF÷˜WE“"í«&FóW3“BÇ%∂FF◊&FóW5“"í«¶ˆˆ”“BÇ%∂FF◊¶ˆˆ’“"ì∞¢6ˆÁ7B&Fñ˜3’≤‚‚Ê&˜ÇÁVW'ï6V∆V7F˜$∆¬ÇvfñV∆G6WBñÁWE∑GóS“'&FñÚ%“rï“«&W6WC“Çì”Á&Fñ˜2ÊfñÊBá#”Á"Ê6ÜV6∂VBíÁf«VS∞¢6ˆÁ7B6ñC‘•4Ù‚Á'6RÜ&˜ÇÊFF6WBÁv˜&G7«¬'∑“"í«s“Ü≤∆‚ì”Â7G&ñÊrá6ñE∂µ”Ûıtı$E5∂µ“íÁ&W∆6RÇ'∂Á“"∆‚ì∞¢6ˆÁ7B∆6W3‘•4Ù‚Á'6RÜ&˜ÇÊFF6WBÁ∆6W7«¬%µ“"í∆∂Wì÷&˜ÇÊFF6WBÁñÁ2∆Ê÷S“BÇ%∂FF÷Ê÷U“"í«∆6S“BÇ%∂FF◊∆6U“"í∆Ê˜FS“BÇ%∂FF÷Ê˜FU“"í«6Ü&UFWáC“BÇ%∂FF◊6Ü&R◊FWáE“"í«7F˜&S“BÇ%∂FF◊ñ‚◊7F˜&vU“"í∆∆ó7C“BÇ%∂FF◊ñÁ2÷∆ó7E“"í∆ÊV#“BÇ%∂FF÷ÊV&'ï“"ì∞¢6ˆÁ7B6÷S“Ü∆"ì”ÊfóÜVBÜÊ∆B√bì””÷fóÜVBÜ"Ê∆B√bíbffóÜVBÜÊ∆ˆ‚√bì””÷fóÜVBÜ"Ê∆ˆ‚√bí∆∆&V√◊”ÁÊ∆&V««∆6ˆ˜&FñÊFUFWáBáÊ∆B«Ê∆ˆ‚ì∞¢6ˆÁ7B∆6T∆ñÊ≥“á«7˜Bì”‚7˜BÊá&VcˆÁV∆√ß7˜BÊá&VbÁ7F'G5vóFÇÇ"2"ì˜ˆñÁD∆ñÊ≤á∆∆ˆ6Fñˆ‚Êá&Vb«7˜BÊá&VbÁ6∆ñ6RÉíìß7˜BÊá&Vc∞¢∆WB7W'&VÁC÷ÁV∆¬«ñÁ3’µ”∞¢6ˆÁ7BFC“Ü∆&V¬«FWáBì”Á∂6ˆÁ7BGC÷Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇ&GB"í∆FC÷Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇ&FB"í«&S÷Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇ'&R"ì∂GBÁFWáD6ˆÁFVÁC÷∆&V√∑&RÁFWáD6ˆÁFVÁC◊FWáC∂FBÊVÊBá&Rì∂˜WBÊVÊBÜGB∆FBó”∞¢6ˆÁ7BFWáC◊”Á∂6ˆÁ7BS÷÷5W&«2áÊ∆B«Ê∆ˆ‚í«C’∂∆&V¬áí¬$vˆˆv∆R÷3¢"∑RÊvˆˆv∆R¬$∆R÷3¢"∑RÊ∆U”∞¢ñbáÁ&FóW5ˆ”„ó∂6ˆÁ7B÷&VFWáG2áFˆ∆W&Ê6T&VáÊ∆B«Ê∆ˆ‚«Á&FóW5ˆ“íì∑BÁW6ÇárÇ'&FóW2"«Á&FóW5ˆ“í«rÇ&uˆ&V"í≤#¢"∂Êvˆˆv∆Uˆ&V˜W&¬«rÇ&ˆ&V"í≤#¢"∂Ê∆Uˆ&V˜W&¬ó–¢BÁW6ÇárÇ&∆ñÊ≤"í≤#¢"∑ˆñÁD∆ñÊ≤á∆∆ˆ6Fñˆ‚Êá&Vbíì∑&WGW&‚BÊ¶ˆñ‚Ç%∆‚"ó”∞¢6ˆÁ7B&WfñWs“BÇ%∂FF◊ˆñÁB◊&WfñWu“"ì∞¢6ˆÁ7BWáG&3“Çì”Á∂ñbá&WfñWró&WfñWrÁFWáD6ˆÁFVÁC÷7W'&VÁCı∂7W'&VÁBÊ∆&V¬∆6ˆ˜&FñÊFUFWáBÜ7W'&VÁBÊ∆B∆7W'&VÁBÊ∆ˆ‚í∆7W'&VÁBÁ&FóW5ˆ”„˜rÇ'&FóW2"∆7W'&VÁBÁ&FóW5ˆ“ìßrÇ'ˆñÁEˆˆÊ«í"ï“Êfñ«FW"Ñ&ˆˆ∆V‚íÊ¶ˆñ‚Ç%∆‚"ì¢"#∂f˜"Ü6ˆÁ7Bˆb&˜ÇÁVW'ï6V∆V7F˜$∆¬Ç%∂FF÷˜VÂ“"íó∂Á&V÷˜fTGG&ñ'WFRÇ&á&Vb"ì∂ñbÜÊFF6WBÊ˜V„””“'∆6R"ñÊÜñFFV„◊G'VW–¢ñbÜÊV"ó∂ÊV"ÊÜñFFV„◊G'VS≤BÇ%∂FF÷ÊV&'í÷∆ó7E“"íÁ&W∆6T6Üñ∆G&V‚Çó÷ñbá6Ü&UFWáBó6Ü&UFWáBÁf«VS“"#∞¢f˜"Ü6ˆÁ7B"ˆb&˜ÇÁVW'ï6V∆V7F˜$∆¬Ç%∂FF◊ñÂ“≈∂FF÷6˜ï“≈∂FF◊6Ü&U“"íñ"ÊFó6&∆VC“7W'&VÁC∞¢ñbÇ7W'&VÁBó∂ñbá∆6Ró∆6RÁf«VS“"#∑&WGW&Á–¢6ˆÁ7BS÷÷5W&«2Ü7W'&VÁBÊ∆B∆7W'&VÁBÊ∆ˆ‚í«7˜C◊∆6W2ÊfñÊBá”Á6÷Rá∆7W'&VÁBíí∆˜V„“Ü≤∆á&Vb∆ÜW&Rì”Á∂6ˆÁ7B“BÇu∂FF÷˜V„“"r∂≤≤r%“rì∂ñbÜbfá&Vbó∂Êá&Vc÷á&Vc∂ÊÜñFFV„÷f«6S∂ñbÜÜW&RñÁ&V÷˜fTGG&ñ'WFRÇ'F&vWB"ì∂V«6RÁF&vWC“%ˆ&∆Ê≤'◊”∞¢ñbá∆6Ró∆6RÁf«VS◊7˜C˜7˜BÊñC¢"#∂˜V‚Ç&vˆˆv∆R"«RÊvˆˆv∆Rì∂˜V‚Ç&∆R"«RÊ∆Rì∂ñbá7˜Bñ˜V‚Ç'∆6R"«∆6T∆ñÊ≤Ü7W'&VÁB«7˜Bí¬á7˜BÊá&Vg«¬""íÁ7F'G5vóFÇÇ"2"íì≤ÚÚ∆6RˆbFÜó2vR˜VÁ2ÜW&P¢ñbÜÊV"bf7W'&VÁBÁ&FóW5ˆ”„ó∂6ˆÁ7BÜóG3◊∆6W2Ê÷á”‚á∑∆”¶Fó7FÊ6T÷WFW'2Ü7W'&VÁB«ó“ííÊfñ«FW"áÉ”ÁÇÊ”√÷7W'&VÁBÁ&FóW5ˆ“íÁ6˜'BÇÜ∆"ì”ÊÊ“÷"Ê“ì∂ÊV"ÊÜñFFV„“ÜóG2Ê∆VÊwFÉ≤BÇ%∂FF÷ÊV&'í÷6˜VÁE“"íÁFWáD6ˆÁFVÁC◊rÇ'vóFÜñ‚"∆ÜóG2Ê∆VÊwFÇì∞¢f˜"Ü6ˆÁ7G∑∆◊÷ˆbÜóG2ó∂6ˆÁ7B∆ì÷Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇ&∆í"í∆á&Vc◊∆6T∆ñÊ≤Ü7W'&VÁB«í∆V√÷Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÜá&VcÚ&#¢'7‚"ì∂ñbÜá&VbñV¬Êá&Vc÷á&Vc∂V¬ÁFWáD6ˆÁFVÁC◊Ê∆&V¬≤"Ç"∑rÇ&÷WFW'2"ƒ÷FÇÁ&˜VÊBÜ“íí≤"í#∂∆íÊVÊBÜV¬ì≤BÇ%∂FF÷ÊV&'í÷∆ó7E“"íÊVÊBÜ∆íó◊–¢ñbá6Ü&UFWáBó6Ü&UFWáBÁf«VS◊FWáBÜ7W'&VÁBì∂6ˆÁ7Bñ„“BÇ%∂FF◊ñÂ“"ì∂ñbáñ‚óñ‚ÁFWáD6ˆÁFVÁC◊ñÁ2Á6ˆ÷Rá”Á6÷Rá∆7W'&VÁBíì˜rÇ'&Wñ‚"ìßrÇ'ñ‚"ó”∞¢6ˆÁ7B6Ü˜s“Çì”Á∂˜WBÁ&W∆6T6Üñ∆G&V‚Çì∂7W'&VÁC÷ÁV∆√∂ñbÜÊ˜FRñÊ˜FRÁFWáD6ˆÁFVÁC“"#∑G'ó∂6ˆÁ7E∂∆∆∆ı”◊'6T6ˆ˜&FñÊFRÜ∆BÁf«VR∆∆ˆ‚Áf«VRì∑7FGW2ÁFWáD6ˆÁFVÁC◊rÇ'f∆ñB"ì∞¢FBárÇ&FVr"í∆6ˆ˜&FñÊFUFWáBÜ∆∆∆Úíì∂FBárÇ&F◊2"í∆F◊5FWáBÜ∆∆∆Úíì∂6ˆÁ7BS÷÷5W&«2Ü∆∆∆Úì∂FBárÇ&vˆˆv∆R"í«RÊvˆˆv∆Rì∂FBárÇ&∆R"í«RÊ∆Rì∂FBárÇ&˜6“"í«RÊ˜6’˜&WfñWrì∞¢6ˆÁ7B#◊&W6WBÇì””“&7W7Fˆ“#ÙÁV÷&W"á&FóW2Áf«VRì§ÁV÷&W"á&W6WBÇíì∂ñbÑÁV÷&W"Êó4fñÊóFRá"íbg#„”ñ7W'&VÁC◊∂∆C¶∆∆∆ˆ„¶∆Ú∆∆&V√¶Ê÷SˆÊ÷RÁf«VRÁG&ñ“ÇíÁ6∆ñ6RÉ√Éì¢""«&FóW5ˆ”ß'”∞¢ñbá&W6WBÇí”“#"óG'ó∂6ˆÁ7B&V◊Fˆ∆W&Ê6T&VÜ∆∆∆Ú«"í«C÷&VFWáG2Ü&Vì∞¢FBárÇ&6VÁFW""í«BÊ6VÁFW%˜&FóW2ì∂FBárÇ&&˜VÊG2"í«BÊ&˜VÊG2ì∂FBárÇ&&&˜Ç"í«BÊ&&˜Çì∂FBárÇ&ß6ˆ‚"í«BÊß6ˆ‚ì∞¢FBárÇ&uˆ6ó&6∆R"í«BÊvˆˆv∆Uˆ6ó&6∆Rì∂FBárÇ&’ˆ6ó&6∆R"í«BÊ÷∂óEˆ6ó&6∆Rì∂FBárÇ&u˜&V7B"í«BÊvˆˆv∆U˜&V7FÊv∆Rì∂FBárÇ&’˜&Vvñˆ‚"í«BÊ÷∂óE˜&Vvñˆ‚ì∂FBárÇ&uˆ&V"í«BÊvˆˆv∆Uˆ&V˜W&¬ì∂FBárÇ&ˆ&V"í«BÊ∆Uˆ&V˜W&¬ó–¢6F6ÇÜRó∂FBárÇ'Fˆ∆W&Ê6R"í∆RÊ÷W76vRì∂7W'&VÁC÷ÁV∆«–¢G'ó∂6ˆÁ7BFñ∆S◊áó•Fñ∆RÜ∆∆∆ÚƒÁV÷&W"á¶ˆˆ“Áf«VRíì∂FBárÇ'Fñ∆R"í«Fñ∆RÁFÇó÷6F6ÇÜRó∂FBárÇ'Fñ∆R"í∆RÊ÷W76vRó–¢÷6F6ÇÜRó∑7FGW2ÁFWáD6ˆÁFVÁC◊6ñBÊ&E˜ˆñÁCÛˆRÊ÷W76vW÷WáG&2Çó”∞¢6ˆÁ7B6WE&FóW3◊#”Á∂6ˆÁ7BÜóC◊&Fñ˜2ÊfñÊBáÉ”ÁÇÁf«VS””’7G&ñÊrá"íì≤ÜÜóG««&Fñ˜2ÊfñÊBáÉ”ÁÇÁf«VS””“&7W7Fˆ“"ííÊ6ÜV6∂VC◊G'VS∂ñbÇÜóBó&FóW2Áf«VS’7G&ñÊrá"ó”∞¢6ˆÁ7B6WEˆñÁC◊”Á∂∆BÁf«VS÷fóÜVBáÊ∆B√bì∂∆ˆ‚Áf«VS÷fóÜVBáÊ∆ˆ‚√bì∂ñbÜÊ÷RñÊ÷RÁf«VS◊Ê∆&V««¬"#∂ñbáÁ&FóW5ˆ“”◊VÊFVfñÊVBó6WE&FóW2áÁ&FóW5ˆ“ì∑6Ü˜rÇó”∞¢6ˆÁ7E∑&VB«w&óFU”÷∂VWW"Ü∂Wíí«6fS“Çì”Á∑7F˜&RÁFWáD6ˆÁFVÁC◊ráw&óFRÑ•4Ù‚Á7G&ñÊvñgíáñÁ2íìÚ'6fVB#¢'VÁ6fVB"ó”∞¢6ˆÁ7BG&uñÁ3“Çì”Á∂∆ó7BÁ&W∆6T6Üñ∆G&V‚Çì∂ñbÇñÁ2Ê∆VÊwFÇó∂6ˆÁ7B∆ì÷Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇ&∆í"ì∂∆íÁFWáD6ˆÁFVÁC◊rÇ&Êı˜ñÁ2"ì∂∆ó7BÊVÊBÜ∆íó–¢f˜"Ü6ˆÁ7BˆbñÁ2ó∂6ˆÁ7B∆ì÷Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇ&∆í"í∆˜V„÷Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇ&'WGFˆ‚"í«&ÊvS÷Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇ'7‚"í«&V÷˜fS÷Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇ&'WGFˆ‚"ì∂˜V‚ÁGóS◊&V÷˜fRÁGóS“&'WGFˆ‚#∂˜V‚Ê6∆74Ê÷S◊&V÷˜fRÊ6∆74Ê÷S“'Ví÷'WGFˆ‚#∞¢˜V‚ÁFWáD6ˆÁFVÁC÷∆&V¬áì∂˜V‚ÊFDWfVÁD∆ó7FVÊW"Ç&6∆ñ6≤"¬Çì”Á6WEˆñÁBáíì∑&ÊvRÁFWáD6ˆÁFVÁC◊Á&FóW5ˆ”„˜rÇ'&FóW2"«Á&FóW5ˆ“ìßrÇ'ˆñÁEˆˆÊ«í"ì∑&V÷˜fRÁFWáD6ˆÁFVÁC◊rÇ'VÁñ‚"ì∑&V÷˜fRÁ6WDGG&ñ'WFRÇ&&ñ÷∆&V¬"«rÇ'VÁñ‚"í≤#¢"∂∆&V¬áíì∞¢&V÷˜fRÊFDWfVÁD∆ó7FVÊW"Ç&6∆ñ6≤"¬Çì”Á∑ñÁ3◊ñÁ2Êfñ«FW"ác”‚6÷Ráb«íì∑6fRÇì∂G&uñÁ2Çì∑6Ü˜rÇó“ì∂∆íÊVÊBÜ˜V‚«&ÊvR«&V÷˜fRì∂∆ó7BÊVÊBÜ∆íó◊”∞¢ÚÚ6˜ì¢FÜR6∆ó&ˆ&B¬V«6RFÜRˆ∆BvíÜ6V∆V7FVBfñV∆BÊBWÜV46ˆ÷÷ÊBì≤vÜV‚ÊVóFÜW"v˜&∑2FÜRFWáBó2∆VgB6V∆V7FVBf˜"FÜR&VFW"FÚ6˜í‡¢6ˆÁ7B6˜ì÷7ñÊ2C”Á∑G'ó∂vóB6˜ïFWáBáBó÷6F6á∂ñbá6Ü&UFWáBó∂6ˆÁ7BC◊6Ü&UFWáBÊ6∆˜6W7BÇ&FWFñ«2"ì∂ñbÜBñBÊ˜V„◊G'VS∑6Ü&UFWáBÁf«VS◊C∑6Ü&UFWáBÊfˆ7W2Çì∑6Ü&UFWáBÁ6V∆V7BÇó÷Ê˜FRÁFWáD6ˆÁFVÁC◊rÇ'VÊ6˜ñVB"ì∑&WGW&Á÷Ê˜FRÁFWáD6ˆÁFVÁC◊rÇ&6˜ñVB"ó”≤ÚÚFÜR6Ü&RFWáB6óG2ñ‚FÜR6∆˜6VBFWFñ«3¢˜V‚FÜV“FÚ6V∆V7Bó@¢f˜"Ü6ˆÁ7BV¬ˆe∂∆B∆∆ˆ‚«&FóW2«¶ˆˆ“¬‚‚‚ÜÊ÷Sı∂Ê÷U”•µ“ï“ñV¬ÊFDWfVÁD∆ó7FVÊW"Ç&ñÁWB"«6Ü˜rì∂f˜"Ü6ˆÁ7B"ˆb&Fñ˜2ó"ÊFDWfVÁD∆ó7FVÊW"Ç&6ÜÊvR"«6Ü˜rì∞¢BÇ%∂FF◊W6R◊W&≈“"íÊFDWfVÁD∆ó7FVÊW"Ç&6∆ñ6≤"¬Çì”Á∂6ˆÁ7B◊G'ï'6T÷5W&¬áW&¬Áf«VRì∂ñbÇó∑7FGW2ÁFWáD6ˆÁFVÁC◊rÇ&&E˜W&¬"ì∑&WGW&Á◊6WEˆñÁBá∂∆Cß≥“∆∆ˆ„ß≥“∆∆&V√¢"'“ó“ì∞¢ñbá∆6Ró∆6RÊFDWfVÁD∆ó7FVÊW"Ç&6ÜÊvR"¬Çì”Á∂6ˆÁ7B◊∆6W2ÊfñÊBá”ÁÊñC””◊∆6RÁf«VRì∂ñbáó6WEˆñÁBá∂∆CßÊ∆B∆∆ˆ„ßÊ∆ˆ‚∆∆&V√ßÊ∆&V«“ó“ì∞¢ñbÜ∂Wíbf∆ó7Bó∑G'ó∂6ˆÁ7B6fVC‘•4Ù‚Á'6Rá&VBÇó«¬%µ“"ì∂ñbÇ'&íÊó4'&íá6fVBíóFá&˜rÊWrW'&˜"Ç'ñÁ2"ì∂f˜"Ü6ˆÁ7BóFV“ˆb6fVBÁ6∆ñ6RÉ√íó∑G'ó∂6ˆÁ7B÷6ÜV6∂VEñ‚ÜóFV“ì∂ñbÇñÁ2Á6ˆ÷Rác”Á6÷Ráb«ííóñÁ2ÁW6Çáó÷6F6á∑◊◊÷6F6á∑7F˜&RÁFWáD6ˆÁFVÁC◊rÇ'VÁ&VF&∆R"ó–¢BÇ%∂FF◊ñÂ“"íÊFDWfVÁD∆ó7FVÊW"Ç&6∆ñ6≤"¬Çì”Á∂ñbÇ7W'&VÁBó&WGW&„∂6ˆÁ7Bì◊ñÁ2ÊfñÊDñÊFWÇá”Á6÷Rá∆7W'&VÁBíì∂ñbÜì√ó∂ñbáñÁ2Ê∆VÊwFÉ„”ó∂Ê˜FRÁFWáD6ˆÁFVÁC◊rÇ&gV∆¬"ì∑&WGW&Á◊ñÁ2ÁW6Çá≤‚‚Ê7W'&VÁG“ó÷V«6RñÁ5∂ï”◊≤‚‚Ê7W'&VÁG”∑6fRÇì∂G&uñÁ2Çì∑6Ü˜rÇì∂Ê˜FRÁFWáD6ˆÁFVÁC◊rÇ'ñÊÊVB"ó“ó–¢f˜"Ü6ˆÁ7B"ˆb&˜ÇÁVW'ï6V∆V7F˜$∆¬Ç%∂FF÷6˜ï“"íñ"ÊFDWfVÁD∆ó7FVÊW"Ç&6∆ñ6≤"¬Çì”Á∂ñbÜ7W'&VÁBñ6˜íÜ"ÊFF6WBÊ6˜ì””“&∆ñÊ≤#˜ˆñÁD∆ñÊ≤Ü7W'&VÁB∆∆ˆ6Fñˆ‚Êá&Vbì¶÷5W&«2Ü7W'&VÁBÊ∆B∆7W'&VÁBÊ∆ˆ‚ï∂"ÊFF6WBÊ6˜ï“ó“ì∞¢6ˆÁ7B6Ü&S“BÇ%∂FF◊6Ü&U“"ì∂ñbá6Ü&Ró6Ü&RÊFDWfVÁD∆ó7FVÊW"Ç&6∆ñ6≤"∆7ñÊ2Çì”Á∂ñbÇ7W'&VÁBó&WGW&„∂6ˆÁ7BC◊FWáBÜ7W'&VÁBì∂ñbÇÊfñvF˜"Á6Ü&Ró&WGW&‚6˜íáBì∞¢G'ó∂vóBÊfñvF˜"Á6Ü&Rá∑FóF∆S¶∆&V¬Ü7W'&VÁBí«FWáCßB«W&√ßˆñÁD∆ñÊ≤Ü7W'&VÁB∆∆ˆ6Fñˆ‚Êá&Vbó“ì∂Ê˜FRÁFWáD6ˆÁFVÁC◊rÇ'6Ü&VB"ó÷6F6ÇÜRó∂ñbÜRÊÊ÷R”“$&˜'DW'&˜""ñvóB6˜íáBó◊“ì∞¢ñbÜ&˜ÇÊÜ4GG&ñ'WFRÇ&FF÷∆ñÊ≤"íó∂6ˆÁ7B÷ÊWrU$≈6V&6Ö&◊2Ü∆ˆ6Fñˆ‚Á6V&6Çì∂ñbáÊÜ2Ç&∆B"ó««ÊÜ2Ç&∆ˆ‚"íó∂∆BÁf«VS◊ÊvWBÇ&∆B"ó«¬"#∂∆ˆ‚Áf«VS◊ÊvWBÇ&∆ˆ‚"ó«¬"#∂ñbÜÊ÷RñÊ÷RÁf«VS“áÊvWBÇ&Ê÷R"ó«¬""íÁ6∆ñ6RÉ√Éì∞¢6ˆÁ7B#‘ÁV÷&W"áÊvWBÇ'&FóW5ˆ“"íì∂ñbáÊÜ2Ç'&FóW5ˆ“"íbgÊvWBÇ'&FóW5ˆ“"íÁG&ñ“Çí”“""bdÁV÷&W"Êó4fñÊóFRá"íbg#„”ó6WE&FóW2á"ó◊–¢ñbÜ∆ó7BñG&uñÁ2Çì∑6Ü˜rÇì∑&WGW&‚&˜á“ó–¶v∆ˆ&≈FÜó2Á7v$6ˆ˜&FñÊFW3◊∂fóÜVB«'6T6ˆ˜&FñÊFR«G'ï'6T÷5W&¬«FÙF◊2∆6ˆ˜&FñÊFUFWáB∆F◊5FWáB«Fˆ∆W&Ê6T&V«¶ˆˆ‘f˜%&FóW2«áó•Fñ∆R∆÷5W&«2∆&VFWáG2∆Fó7FÊ6T÷WFW'2∆6ÜV6∂VEñ‚«ˆñÁD∆ñÊ≤∆&ñÊD6ˆ˜&FñÊFW7”∞¶ñbáGóVˆbFˆ7V÷VÁB”“'VÊFVfñÊVB"ñ&ñÊD6ˆ˜&FñÊFW2Çì∞¢"" †•Ù•5≤'fñWw2Êß2%““""""Ú¢5t"fñWw3¢ˆÊRvRˆb÷Áí7fñWw2áfñWw5ˆáF÷¬í‚	¯˙6Üˆ÷R∆ó7G2FÜV”≤6Ê÷R6Ü˜w2ˆÊR¬76V7Fñˆ‚˜VÁ2FÜRfñWrFÜBÜˆ∆G2óB‡§fñWró2‚ñÊW'B«FV◊∆FS‚VÁFñ¬fó'7B˜VÊVB¬FÜV‚óG267&óG2'V‚ñ‚FÜRvRw2˜&FW#≤	˙´b«FV◊∆FRFF◊7&3‚ó2V◊GíVÁFñ¬FÜV„†¶óG2÷&∑Wó2fWF6ÜVBg&ˆ“FÜBFG&W72fó'7BáFÜR&Wfñ˜W2fñWr&W7G2¬∆ˆFñÊr7FGW2Ê÷W2FÜR&WVW7FVBfñWr¬FÜR&ˆ˜BV∆V÷VÁBw2FF◊Ví◊fñWr÷∆ˆFñÊrÊ÷W2FÜRˆÊRˆ‚óG2ví¿Æ(˚Ç7FÊG2ñ‚ñbóB6ÊÊ˜B&RÜBí‚fñWrÊ˜B6Ü˜v‚ó2ÜñFFV‚ÊBñÊW'B¬óG0ß7Gñ∆W2ˆfb¬óG2Fñ∆ˆw2ÊB˜˜fW'26∆˜6VBÊBóG2VFñÚÊBfñFVÚW6VC≤g&÷VBfñWrvˆW2&6≤FÚóG2«FV◊∆FS‚ÜóG2g&÷RVÊ∆ˆG2¬ÊB∆ˆG2vñ‚vÜV‚6Ü˜v‚ì∞Æ)õæ˚àÚ¶ˆñÊVBfñWr∆VfW2FÜRFˆ7V÷VÁBˆÊ6RóG267&óG2ÜfR'V‚ÜóG27Gñ∆W2¬67&óG2¬6Áf6W2¬ñ÷vW2ÊBñG2vóFÇóC≤óG2FF◊Ví◊fñWr◊&‚÷&∑0ßFÜBFÜWíÜfRíÊB6ˆ÷W2&6≤2óBv2∆VgB¬óG267&óG2Ê˜B'V‚vñ‚¬6Ú7vóF6ÜñÊr&6≤ÊBf˜'FÇFG2ÊÚ«7Gñ∆S‚¬«67&óC‚˜"∆ó7FVÊW"Ç3cÉíì∞¶¶ˆñÊVBfñWrÜˆ∆FñÊrÊW7FVBg&÷R7Fó2Ü˜WBˆbFÜRFˆ7V÷VÁBFÜRg&÷Rv˜V∆B&V∆ˆBí¬VÊ∆W72FÜRg&÷R6ó2óB'Vñ∆G2vñ‚vÜV‚ó@¶∆ˆG2É∆ñg&÷RFF◊Ví◊&V∆ˆG3‚¬óG2vRfñ∆«2óBˆ‚∆ˆBì¢FÜV‚FÜRfñWr∆VfW2FˆÚÊBFÜRg&÷R&V∆ˆG2vÜV‚FÜRfñWr6ˆ÷W2&6≤Ç3sc2ì∞¶∆ñ‚6V7Fñˆ‚è	¯˙FˆÚí∆VfW2BˆÊ6R¬6ÚFÜRvRÜˆ∆G2ˆÊR∆÷ñ„‚Ç3sC2í‚FÜRvRw2FóF∆Ró2FÜRfñWrw2¬	˘™¢ÜFˆ˜"w0ß6V∆V7BíˆñÁG2BóB¬	˘9ÚFÜR&ˆ&B6ó2vÜBóBó2¬ÊBFÜR6á&ˆ÷RÜV'2vÜñ6ÇfñWr6Ü˜w2áVí÷6á&ˆ÷R◊fñWrí‚g&÷VBfñWrw2g&÷RFV∆«0ßFÜRÜ˜7BvÜV‚óB∆ˆG2áVí◊fñWr÷g&÷R∂Ê÷R¬g&÷W“ì≤v∆ˆ&≈FÜó2ÁVïfñWw2∂÷˜VÁB¬6Ü˜r¬7W'&VÁG“∆WG2FÜRÜ˜7B÷˜fR&WGvVV‚fñWw2‡Ø	˘x.˚àÚ∆ñ‚6V7FñˆÁ27vóF6ÇFÜR6÷Rvì¢V6Ç«6V7Fñˆ‚ñC÷Ê÷RFF◊Ví◊fñWs‚¬FÜRfó'7BÜ˜"6Üˆ÷Rí'íFVfV«B¬fñWu˜F'2r∂FF◊Ví÷Êe–¶∆ñÊ∑2÷&∂VB&ñ÷7W'&VÁB‚∆ˆFñÊrFÜR÷ˆGV∆R&ñÊG2FÜRvRÜˆÊ6Rí‚¢¶Wá˜'BgVÊ7Fñˆ‚&ñÊEfñWw2Çó∞¢6ˆÁ7BfñWw3’≤‚‚ÊFˆ7V÷VÁBÁVW'ï6V∆V7F˜$∆¬Çu∂FF◊Ví◊fñWu“rï“∆Ê÷W3◊fñWw2Ê÷ác”ÁbÊñBí∆Üˆ÷S÷Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇvÜˆ÷Rró««fñWw5≥”∂∆WB7W'&VÁC“rr∆∆VC‘•4Ù‚Á'6RÜÜˆ÷SÚÊFF6WBÊ&˜WG«¬uµ“ríÊ∆VÊwFÇ∆˜v„÷ÁV∆√∞¢ñbÇfñWw2Ê∆VÊwFá«∆v∆ˆ&≈FÜó2ÁVïfñWw2ó&WGW&‚v∆ˆ&≈FÜó2ÁVïfñWw3∞¢6ˆÁ7Bg&÷VC“vñg&÷RÁVí◊fñWr÷g&÷Rs≤ÚÚ	˘k¬g&÷VBó2FÜRfñWrw2˜v‚g&÷S¢g&÷R¶ˆñÊVBfñWrÜˆ∆G2Ü&WfñWríó2FÜBfñWrw0¢6ˆÁ7B÷&≥“Çì”Á∂6ˆÁ7BFˆ˜#÷Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Çu∂FF÷Fˆ˜"◊6V∆V7E“rì∂ñbÇFˆ˜#ÚÊ˜FñˆÁ2Ê∆VÊwFÇó&WGW&„≤ÚÚ	˘™¢vÜW&Rñ˜R&S¢FÜR∆6RñÁ6ñFRFÜRfñWrÇ7Fˆ∑ñÚíñbóBÜ2&˜r¬V«6RFÜRfñWr¬V«6RFÜRvRFÜRFˆ˜"÷&∑22FÜó2ˆÊR¬V«6RóG2fó'7Bè	¯˙¢ÊÚ&˜rˆbóG2˜v‚ê¢6ˆÁ7BC÷Ê÷S”ÊÊ÷Rbe≤‚‚ÊFˆ˜"Ê˜FñˆÁ5“ÊfñÊBÜÛ”ÊÚÁf«VRÊVÊG5vóFÇÇr2r∂Ê÷Ríì∂∆WBÜW&S“rs∑G'ó∂ÜW&S÷FV6ˆFUU$î6ˆ◊ˆÊVÁBÜ∆ˆ6Fñˆ‚ÊÜ6ÇÁ6∆ñ6RÉíó÷6F6ÇÜRó∑÷Fˆ˜"Áf«VS“ÜBÜÜW&Ró«∆BÜ6∂VCÚÁfñWrÊñBó«∆BÜ7W'&VÁBó«∆BÜFˆ7V÷VÁBÁVW'ï6V∆V7F˜"Çu∂FF◊Ví◊fñWr÷w&˜W”¶Ê˜BÖ∂ÜñFFVÂ“írìÚÊFF6WBÁVïfñWtw&˜Wó«∆Fˆ˜"ÁVW'ï6V∆V7F˜"Çv˜Fñˆ„¶Fó6&∆VBró«∆Fˆ˜"Ê˜FñˆÁ5≥“íÁf«VW”∞¢6ˆÁ7BñÁ6ñFS“áfñWr«F&vWB∆g&v÷VÁBì”Á∂6ˆÁ7Bg&÷S◊fñWrÁVW'ï6V∆V7F˜"Üg&÷VBì∂ñbÇg&÷Ró&WGW&‚ÜFˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBáF&vWBó««fñWríÁ67&ˆ∆ƒñÁFıfñWrÇì∞¢6ˆÁ7BvÛ“Çì”Á∂ñbÜ∆ˆ6Fñˆ‚ÊÜ6É””÷g&v÷VÁBñg&÷RÊ6ˆÁFVÁEvñÊF˜rÊ∆ˆ6Fñˆ‚Á&W∆6RÇv&˜WCß7&6Fˆ2r∂g&v÷VÁBó”∞¢ñbÜg&÷RÊFF6WBÁ&VGíñvÚÇì∂V«6Rg&÷RÊFDWfVÁD∆ó7FVÊW"Çv∆ˆBr∆vÚ«∂ˆÊ6SßG'VW“ó”≤ÚÚ	˘kŒ˚àÚg&÷VBw2˜v‚76V7Fñˆ‡¢6ˆÁ7B'VÁ3◊GóS”Â≤rr¬wFWáBˆ¶f67&óBr¬v÷ˆGV∆Ru“ÊñÊ6«VFW2áGóRì∞¢6ˆÁ7B∆ì÷7ñÊ2÷&∑3”Á∂f˜"Ü6ˆÁ7E∂÷&≤∆ˆ∆E÷ˆb÷&∑2ó∂6ˆÁ7B3÷Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇw67&óBrì∂f˜"Ü6ˆÁ7Bˆbˆ∆BÊGG&ñ'WFW2ó2Á6WDGG&ñ'WFRÜÊÊ÷R∆Áf«VRì≤ÚÚ)kn˚àÚñ‚FÜRvRw2˜&FW ¢ñbÜˆ∆BÁ7&2ó∑2Ê7ñÊ3÷f«6S∂6ˆÁ7BFˆÊS÷ÊWr&ˆ÷ó6Rá#”Á∑2ÊˆÊ∆ˆC◊2ÊˆÊW'&˜#◊'“ì∂÷&≤Á&W∆6UvóFÇá2ì∂vóBFˆÊW–¢V«6Rñbá2ÁGóS””“v÷ˆGV∆Rró∂6ˆÁ7BñC“wVí◊fñWr◊&‚“r¥÷FÇÁ&ÊFˆ“ÇíÁFı7G&ñÊrÉ3bíÁ6∆ñ6RÉ"í«7F˜÷ÊWr&˜'D6ˆÁG&ˆ∆∆W"Çí∆Û◊∑6ñvÊ√ß7F˜Á6ñvÊ«”∂∆WBvóC≤ÚÚ	˙{íóG2∆ó7FVÊW'2ÊBFñ÷W"vÚˆÊ6RóB&‡¢6ˆÁ7BFˆÊS÷ÊWr&ˆ÷ó6Rá#”Á∂FDWfVÁD∆ó7FVÊW"ÜñB«"∆Úì∂FDWfVÁD∆ó7FVÊW"ÇvW'&˜"r«"∆Úì∑vóC◊6WEFñ÷V˜WBá"√ó“íÁFÜV‚ÇÇì”Á∑7F˜Ê&˜'BÇì∂6∆V%Fñ÷V˜WBávóBó“ì∞¢2ÁFWáD6ˆÁFVÁC÷ˆ∆BÁFWáD6ˆÁFVÁB≤u∆„∂Fó7F6ÑWfVÁBÜÊWrWfVÁBÇr¥•4Ù‚Á7G&ñÊvñgíÜñBí≤ríís∂÷&≤Á&W∆6UvóFÇá2ì∂vóBFˆÊW–¢V«6W∑2ÁFWáD6ˆÁFVÁC÷ˆ∆BÁFWáD6ˆÁFVÁC∂÷&≤Á&W∆6UvóFÇá2ó◊◊”∞¢6ˆÁ7B&∂VC÷ÊWrvV¥÷Çí∆ÜV∆C÷ÊWrvV¥÷Çí∆¶ˆñÊVC÷ÊWrvV¥÷Çì≤ÚÚ	˘k¬g&÷VBfñWrw2«FV◊∆FS‚¬f˜"vÜV‚óB∆VfW3≤)õæ˚àÚ¶ˆñÊVBfñWrw2˜v‚ÊˆFW2vÜñ∆RÊ˜FÜW"6Ü˜w2Ü¶ˆñÊVC¢VÁFñ¬óG267&óG2ÜfR'V‚ê¢6ˆÁ7B÷˜VÁC◊fñWs”Á∂ñbÜÜV∆BÊÜ2áfñWríó∑fñWrÁ&W∆6T6Üñ∆G&V‚ÜÜV∆BÊvWBáfñWríì∂ÜV∆BÊFV∆WFRáfñWrì∑&WGW&Á“ÚÚ)õæ˚àÚ&6≤2óBv2∆Vg@¢6ˆÁ7BñÊW'C◊fñWrÁVW'ï6V∆V7F˜"Çsß66˜SÁFV◊∆FRrì∂ñbÇñÊW'G«∆ñÊW'BÊFF6WBÁ7&2ó&WGW&„∂6ˆÁ7B'C÷Fˆ7V÷VÁBÊñ◊˜'DÊˆFRÜñÊW'BÊ6ˆÁFVÁB«G'VRì≤ÚÚ	˘*B∆ˆG2vÜV‚fó'7B˜VÊV@¢ñbá'BÁVW'ï6V∆V7F˜"Üg&÷VBíó&∂VBÁ6WBáfñWr∆ñÊW'Bì∞¢6ˆÁ7B÷&∑3’≤‚‚Á'BÁVW'ï6V∆V7F˜$∆¬Çw67&óBrï“Êfñ«FW"á3”Á'VÁ2á2ÁGóRííÊ÷á3”Á∂6ˆÁ7B÷&≥÷Fˆ7V÷VÁBÊ7&VFT6ˆ÷÷VÁBÇ~)kn˚àÚrì∑2Á&W∆6UvóFÇÜ÷&≤ì∑&WGW&Â∂÷&≤«5◊“ì∞¢FV∆WFRfñWrÊFF6WBÁVïfñWu&„∑fñWrÁ&W∆6T6Üñ∆G&V‚á'Bì∂6ˆÁ7B&„◊∆íÜ÷&∑2íÁFÜV‚ÇÇì”Á∑fñWrÊFF6WBÁVïfñWu&„“rw“ì∂ñbÇ&∂VBÊÜ2áfñWríñ¶ˆñÊVBÁ6WBáfñWr«&‚ì∞¢f˜"Ü6ˆÁ7Bg&÷RˆbfñWrÁVW'ï6V∆V7F˜$∆¬Üg&÷VBíñg&÷RÊFDWfVÁD∆ó7FVÊW"Çv∆ˆBr¬Çì”Á∂g&÷RÊFF6WBÁ&VGì“ss∞¢Fˆ7V÷VÁBÊFó7F6ÑWfVÁBÜÊWr7W7Fˆ‘WfVÁBÇwVí◊fñWr÷g&÷Rr«∂FWFñ√ß∂Ê÷SßfñWrÊñB∆g&÷W◊“íó“«∂ˆÊ6SßG'VW“ó”∞¢6ˆÁ7BFV∆√◊fñWs”Á∂6ˆÁ7B'V„÷Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"ÇrÁVí÷&ˆ&B◊'V‚rì∂ñbÇ'V‚ó&WGW&„≤ÚÚ	˘9ÚvÜBFÜR˜V‚fñWró2¬FÜV‚FÜR&W7BˆbFÜR&ˆ&@¢6ˆÁ7B&˜WC‘•4Ù‚Á'6RÇáfñWrÊFF6WBÊ&˜WC˜fñWs¶Üˆ÷RíÊFF6WBÊ&˜WG«¬uµ“rì∂˜v„ÛÛ’≤‚‚Á'V‚Ê6Üñ∆G&VÂ“Á6∆ñ6RÜ∆VB«'V‚Ê6Üñ∆G&V‚Ê∆VÊwFÇÛ"ì≤ÚÚFÜR&ˆ&Bw2˜v‚∆ñÊW2¬∂WBvÜˆ∆P¢6ˆÁ7Bfó'7C’≤‚‚Ê&˜WBÊ÷áFWáC”‰ˆ&¶V7BÊ76ñv‚ÜFˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇw7‚rí«∂6∆74Ê÷S¢wVí÷&ˆ&B÷óFV“r«FWáD6ˆÁFVÁCßFWáG“íí¬‚‚Ê˜vÂ“Á6∆ñ6RÉ√"ì≤ÚÚ&ˆ&BÜˆ∆G2"B÷˜7@¢'V‚Á&W∆6T6Üñ∆G&V‚Ç‚‚Êfó'7B¬‚‚Êfó'7BÊ÷Ü„”Á∂6ˆÁ7B3÷‚Ê6∆ˆÊTÊˆFRáG'VRì∂2Á6WDGG&ñ'WFRÇv&ñ÷ÜñFFV‚r¬wG'VRrì∑&WGW&‚7“íó”∞¢6ˆÁ7BÜ˜7C◊fñWs”Á∂6ˆÁ7Bg&÷S◊fñWrÁVW'ï6V∆V7F˜"Üg&÷VBí«6ì“Çì”ÊFˆ7V÷VÁBÊFó7F6ÑWfVÁBÜÊWr7W7Fˆ‘WfVÁBÇwVí÷6á&ˆ÷R◊fñWrr«∂FWFñ√ß∂Ê÷SßfñWrÊñB«&ˆ˜C¶g&÷Sˆg&÷RÊ6ˆÁFVÁDFˆ7V÷VÁCßfñWw◊“íì∞¢ñbÜg&÷Rbbg&÷RÊFF6WBÁ&VGíó∂Fˆ7V÷VÁBÊFó7F6ÑWfVÁBÜÊWr7W7Fˆ‘WfVÁBÇwVí◊fñWr÷∆ˆFñÊrr«∂FWFñ√ß∂Ê÷SßfñWrÊñB«&ˆ˜CßfñWw◊“íì≤ÚÚ	˘k¬VÁFñ¬óG2g&÷R∆ˆG2¬FÜR∆7BfñWrw2&˜w2∆VfRÜ◊ñˆ‚÷&ñˆñÊf˜&÷Fñ72ÊvóFáV"ÊñÚ3ÉÇê¢g&÷RÊFDWfVÁD∆ó7FVÊW"Çv∆ˆBr¬Çì”Á∂ñbÜ7W'&VÁC””◊fñWrÊñBó6íÇó“«∂ˆÊ6SßG'VW“ó÷V«6R6íÇó”≤ÚÚ)©û˚àÚ(∫ÚFÜRfñWrw2˜v‚&˜w0¢Fˆ7V÷VÁBÊFDWfVÁD∆ó7FVÊW"ÇwVí÷6á&ˆ÷R◊&VGír¬Çì”Á∂ñbÜ6∂VBó∂Fˆ7V÷VÁBÊFó7F6ÑWfVÁBÜÊWr7W7Fˆ‘WfVÁBÇwVí◊fñWr÷∆ˆFñÊrr«∂FWFñ√ß∂Ê÷S¶6∂VBÁfñWrÊñB«&ˆ˜C¶6∂VBÁfñWw◊“íì∑&WGW&Á÷6ˆÁ7BfñWs÷7W'&VÁBbfFˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÜ7W'&VÁBì∂ñbáfñWrñÜ˜7BáfñWró“ì≤ÚÚ6á&ˆ÷R&˜VÊBgFW"FÜRfó'7BfñWr6Ü˜vV@¢6ˆÁ7B&W7C◊c”Á∂ñbá&∂VBÊÜ2ábíó∑bÁ&W∆6T6Üñ∆G&V‚á&∂VBÊvWBábíì∑&∂VBÊFV∆WFRábì∑&WGW&Á“ÚÚ	˘*BfñWrÊ˜B6Ü˜v„¢g&÷RVÊ∆ˆG2¬FÜR&W7B7Fó2'WBFˆW2Ê˜FÜñÊp¢f˜"Ü6ˆÁ7B‚ˆbbÁVW'ï6V∆V7F˜$∆¬Çu∑˜˜fW%“ríóG'ó∂‚ÊÜñFU˜˜fW"Çó÷6F6á∑÷f˜"Ü6ˆÁ7BBˆbbÁVW'ï6V∆V7F˜$∆¬ÇvFñ∆ˆu∂˜VÂ“ríñBÊ6∆˜6RÇì∂f˜"Ü6ˆÁ7B“ˆbbÁVW'ï6V∆V7F˜$∆¬ÇvVFñÚ«fñFVÚríñ“ÁW6RÇì∞¢Ü¶ˆñÊVBÊvWBábìÛı&ˆ÷ó6RÁ&W6ˆ«fRÇííÁFÜV‚ÇÇì”Á∂ñbÇbÊÜñFFVÁ«∆ÜV∆BÊÜ2ábó««bÁVW'ï6V∆V7F˜"Çsß66˜SÁFV◊∆FR∆ñg&÷S¶Ê˜BÖ∂FF◊Ví◊&V∆ˆG5“í∆ˆ&¶V7B∆V÷&VBríó&WGW&„≤ÚÚ)õæ˚àÚ˜WBˆbFÜRFˆ7V÷VÁBˆÊ6RóG267&óG2&‚¬∆ñ‚6V7Fñˆ‚BˆÊ6RÜÊW7FVBg&÷Rv˜V∆B&V∆ˆC¢óB7Fó2¬VÊ∆W72óB6ó2FF◊Ví◊&V∆ˆG3≤ˆÊRÊWfW"˜VÊVBó2óG2«FV◊∆FS‚ê¢6ˆÁ7BÊˆFW3÷Fˆ7V÷VÁBÊ7&VFTFˆ7V÷VÁDg&v÷VÁBÇì∂ÊˆFW2ÊVÊBÇ‚‚ÁbÊ6Üñ∆DÊˆFW2ì∂ÜV∆BÁ6WBáb∆ÊˆFW2ó“ó”∞¢6ˆÁ7BfWF6ÜVC÷ÊWrvV¥÷Çì∂∆WB6∂VC÷ÁV∆√≤ÚÚ	˙´bFVfW'&VBfñWrw2÷&∑Wˆ‚óG2vì≤ˆÊ«íFÜR∆FW7B&WVW7BÜWfV‚FÚFÜR6÷RfñWrívñÁ0¢6ˆÁ7B7FófFS◊fñWs”Á∂f˜"Ü6ˆÁ7BbˆbfñWw2ó∂6ˆÁ7Bˆfc◊b”◊fñWs∂ñbÜˆfbbbÇbÊÜñFFVÁ«¬7W'&VÁBíó&W7Bábì∑bÊÜñFFV„◊bÊñÊW'C÷ˆfc∞¢f˜"Ü6ˆÁ7B2ˆbbÁVW'ï6V∆V7F˜$∆¬Çw7Gñ∆R∆∆ñÊµ∑&V«„◊7Gñ∆W6ÜVWE“ríó2ÊFó6&∆VC÷ˆfg“ÚÚ	¯ÍÇóG27Gñ∆W2ˆÊ«ívÜñ∆RóB6Ü˜w0¢f˜"Ü6ˆÁ7B‚ˆbFˆ7V÷VÁBÁVW'ï6V∆V7F˜$∆¬Çu∑˜˜fW%“ríññbÇfñWrÊ6ˆÁFñÁ2Ü‚íóG'ó∂‚ÊÜñFU˜˜fW"Çó÷6F6á∑“ÚÚ	˙z“˜˜fW"˜WG6ñFRFÜRfñWr6Ü˜v‚ÜÜVFW"w2¬fˆ˜Bw26&Bí6∆˜6W2ˆ‚&˜WFR6ÜÊvRFˆ¢ñbáfñWrÊFF6WBÁFóF∆RñFˆ7V÷VÁBÁFóF∆S◊fñWrÊFF6WBÁFóF∆S∑FV∆¬áfñWrì∞¢f˜"Ü6ˆÁ7B‚ˆbFˆ7V÷VÁBÁVW'ï6V∆V7F˜$∆¬Çu∂FF◊Ví÷Êe“ríññbÜ‚ÊFF6WBÁVîÊc””◊fñWrÊñBñ‚Á6WDGG&ñ'WFRÇv&ñ÷7W'&VÁBr¬wvRrì∂V«6R‚Á&V÷˜fTGG&ñ'WFRÇv&ñ÷7W'&VÁBrì∞¢f˜"Ü6ˆÁ7BF'2ˆbFˆ7V÷VÁBÁVW'ï6V∆V7F˜$∆¬Çu∂FF◊Ví◊fñWr÷w&˜W“ríóF'2ÊÜñFFV„“F'2ÁVW'ï6V∆V7F˜"Çu∂FF◊Ví÷Êe’∂&ñ÷7W'&VÁC◊vU“ró”∞¢6ˆÁ7B6Ü˜s“áfñWr«F&vWB∆g&v÷VÁBì”Á∂6ˆÁ7Bf#◊fñWrÁVW'ï6V∆V7F˜"Çsß66˜SÁFV◊∆FU∂FF◊7&5“rì∞¢ñbÜ6∂VBó∂6∂VBÁfñWrÁVW'ï6V∆V7F˜"Çsß66˜SÂ∂FF◊Ví◊fñWr◊vóE“rìÚÁ&V÷˜fRÇì∂6∂VBÁfñWrÁ&V÷˜fTGG&ñ'WFRÇv&ñ÷'W7írì∂6∂VC÷ÁV∆«–¢ñbÜf"ó∂6ˆÁ7B&WVW7C◊∑fñWw”∂6∂VC◊&WVW7C∂Fˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÊFF6WBÁVïfñWt∆ˆFñÊs◊fñWrÊñC∞¢6ˆÁ7BvóC÷Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇwrì∑vóBÊFF6WBÁVïfñWuvóC“rs∑vóBÊ6∆74Ê÷S“wVí◊vRs∑vóBÁ6WDGG&ñ'WFRÇw&ˆ∆Rr¬w7FGW2rì∞¢vóBÁFWáD6ˆÁFVÁC“ÜFˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÊ∆Ês””“v¶sÚ~(˚2ä™ﬁ8˛ãÎŒ8˛Kä”¢s¢~(˚2∆ˆFñÊs¢rí≤áfñWrÊFF6WBÁFóF∆W««fñWrÊñBì∞¢fñWrÊVÊBávóBì∑fñWrÁ6WDGG&ñ'WFRÇv&ñ÷'W7ír¬wG'VRrì∂7FófFRáfñWrì∑67&ˆ∆≈FÚÉ√ì∂÷&≤Çì∞¢Fˆ7V÷VÁBÊFó7F6ÑWfVÁBÜÊWr7W7Fˆ‘WfVÁBÇwVí◊fñWr÷∆ˆFñÊrr«∂FWFñ√ß∂Ê÷SßfñWrÊñB«&ˆ˜CßfñWw◊“íì∞¢ñbÇfWF6ÜVBÊÜ2áfñWríñfWF6ÜVBÁ6WBáfñWr∆fWF6ÇÜÊWrU$¬Üf"ÊFF6WBÁ7&2∆Fˆ7V÷VÁBÊ&6UU$íííÁFÜV‚á#”Á∂ñbÇ"Êˆ≤óFá&˜rW'&˜"á"Á7FGW2ì∑&WGW&‚"ÁFWáBÇó“ê¢Ê6F6ÇÇÇì”‚s∆÷ñ‚6∆73“'Ví◊vR#„«Ó(˚É¬˜„¬ˆ÷ñ„‚ríÁFÜV‚áFWáC”Á∂f"ÊñÊÊW$ÖD‘√◊FWáC∂f"Á&V÷˜fTGG&ñ'WFRÇvFF◊7&2ró“íì∞¢&WGW&‚fWF6ÜVBÊvWBáfñWríÁFÜV‚ÇÇì”Á∂ñbÜ6∂VC””◊&WVW7Bó6Ü˜ráfñWr«F&vWB∆g&v÷VÁBó“ó–¢FV∆WFRFˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÊFF6WBÁVïfñWt∆ˆFñÊs∂÷˜VÁBáfñWrì∂7FófFRáfñWrì∞¢ñbáF&vWBññÁ6ñFRáfñWr«F&vWB∆g&v÷VÁBì∂V«6RñbÜ7W'&VÁBbf7W'&VÁB”◊fñWrÊñBó67&ˆ∆≈FÚÉ√ì∂7W'&VÁC◊fñWrÊñC∂÷&≤Çì∂Ü˜7BáfñWró”∞¢6ˆÁ7B&˜WFS“Çì”Á∂6ˆÁ7Bg&v÷VÁC÷∆ˆ6Fñˆ‚ÊÜ6É∂∆WBÊ÷S“rs∞¢G'ó∂Ê÷S÷FV6ˆFUU$î6ˆ◊ˆÊVÁBÜg&v÷VÁBÁ6∆ñ6RÉíÁ7∆óBÇsÚr√ï≥“ó÷6F6á∑–¢ñbÜÊ÷W2ÊñÊ6«VFW2ÜÊ÷Ríó&WGW&‚6Ü˜rÜFˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÜÊ÷Ríì∞¢6ˆÁ7B˜vÊW#÷Ê÷RbgfñWw2ÊfñÊBác”‚ábÊFF6WBÁ&˜WFW7«¬rríÁ7∆óBÇrríÊñÊ6«VFW2ÜÊ÷Ró««bÁVW'ï6V∆V7F˜"Çsß66˜SÁFV◊∆FRrìÚÊ6ˆÁFVÁBÊvWDV∆V÷VÁD'îñBÜÊ÷Ró««bÊ6ˆÁFñÁ2ÜFˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÜÊ÷Ríó«∆ÜV∆BÊvWBábìÚÊvWDV∆V÷VÁD'îñBÜÊ÷Ríì∞¢ñbÜ˜vÊW"ó&WGW&‚6Ü˜rÜ˜vÊW"∆Ê÷R∆g&v÷VÁBì∂ñbÇÊ÷W«¬7W'&VÁBó6Ü˜rÜÜˆ÷Rì∂V«6RñbÜ6∂VBó6Ü˜rÜFˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÜ7W'&VÁBíó”∞¢FDWfVÁD∆ó7FVÊW"ÇvÜ6Ü6ÜÊvRr«&˜WFRì∂FDWfVÁD∆ó7FVÊW"ÇwvW6Ü˜rr¬Çì”Á6WEFñ÷V˜WBÜ÷&≤íì∞¢ñbÜFˆ7V÷VÁBÁ&VGï7FFS””“v∆ˆFñÊrrñFˆ7V÷VÁBÊFDWfVÁD∆ó7FVÊW"ÇtDÙ‘6ˆÁFVÁD∆ˆFVBr«&˜WFRì∂V«6R&˜WFRÇì∞¢&WGW&‚v∆ˆ&≈FÜó2ÁVïfñWw3◊∂÷˜VÁB«6Ü˜r∆vWB7W'&VÁBÇó∑&WGW&‚7W'&VÁG◊”∞ß–¶ñbáGóVˆbFˆ7V÷VÁC””“&ˆ&¶V7B"bfFˆ7V÷VÁBÁVW'ï6V∆V7F˜"Ç%∂FF◊Ví◊fñWu“"íñ&ñÊEfñWw2Çì∞¢"" ††•Ù•5≤&Fˆ˜"Êß2%““""""Ú¢5t"Fˆ˜#¢Fˆ˜"◊FÚ‘Fˆ˜"V∆¬÷F˜v‚¬V÷ˆ¶íG&Á6óFñˆÁ2Ç$(i"""¬$(iB""íÊB6VVFVBG&r‚óFÜˆ‚áó6óñÁvV&ˆÚÊFˆ˜%ˆ˜FñˆÁ2¬V÷ˆ¶ï˜FÇ¬Fˆ˜%ˆG&ríó2FÜR&VfW&VÊ6R‚¢¶Wá˜'BgVÊ7Fñˆ‚◊V∆&W''ì3"á6VVBó∂∆WB◊6VVC„„„∑&WGW&‚Çì”Á∂“Ü≥ÉdC$#sîcRì„„„∂∆WBC‘÷FÇÊñ◊V¬ÜÊ„„„R∆√ì∑C“ÇáB¥÷FÇÊñ◊V¬áEÁC„„„r«G√cíïÁBì„„„∑&WGW&‚ÇáEÁC„„„Bì„„„íÛC#ìCìcs#ìg◊–¶6ˆÁ7BE$ı“%≈«VfSU≈«VfSb≈«E≈∆Â≈«e≈∆e≈«%≈«É2’≈«Ée≈«ÉÉU≈«Ü≈«ScÉ≈«S#’≈«S#≈«S##Ö≈«S##ï≈«S#&e≈«S#Ve≈«S3#∞¶Wá˜'B6ˆÁ7BV÷ˆ¶î∂Wì÷S”ÊRÁ&W∆6RÜÊWr&VtWáÇ%≤"¥E$ı≤%“"¬&r"í¬""ì∞¶Wá˜'BgVÊ7Fñˆ‚V÷ˆ¶ïFÇÜÊ˜FFñˆ‚«vW2ó∞¢6ˆÁ7B'ì÷ÊWr÷Ö≤‚‚ÁvW5“Á&WfW'6RÇíÊ÷á”Â∂V÷ˆ¶î∂WíáÊV÷ˆ¶íí«Êá&Ve“íí«'G3÷V÷ˆ¶î∂WíÜÊ˜FFñˆ‚íÁ7∆óBÇÚÖæ(i.(iE“íÚí«FÉ’∑'G5≥’”≤ÚÚFÜRfó'7BvRFÜBÜ2FÜRV÷ˆ¶ê¢f˜"Ü∆WBì”∂í≥«'G2Ê∆VÊwFÉ∂í≥”"ó∂6ˆÁ7BFÜW&S◊'G5∂í≥”∂ñbá'G5∂ï”””“.(i""óFÇÁW6ÇáFÜW&Rì∂V«6RFÇÁW6ÇáFÜW&R«FÖ∑FÇÊ∆VÊwFÇ”“ó–¢&WGW&‚FÇÊ÷Ü≥”Á∂ñbÇ'íÊÜ2Ü≤íóFá&˜rÊWrW'&˜"Ç'VÊ∂Ê˜v‚vRV÷ˆ¶ì¢"¥•4Ù‚Á7G&ñÊvñgíÜ≤íì∑&WGW&‚'íÊvWBÜ≤ó“ó–¶Wá˜'BgVÊ7Fñˆ‚Fˆ˜$G&rá6VVB∆6˜VÁB∆≤ó∂ñbÇÜ≥„”bf≥√÷6˜VÁBíóFá&˜rÊWrW'&˜"Ç&≤◊W7B&Rg&ˆ“FÚ6˜VÁB"ì∂6ˆÁ7B&Ês÷◊V∆&W''ì3"á6VVBí∆˜&FW#‘'&íÊg&ˆ“á∂∆VÊwFÉ¶6˜VÁG“¬ÖÚ∆íì”Êíì∞¢f˜"Ü∆WBì”∂ì∆≥∂í≤≤ó∂6ˆÁ7B£÷í¥÷FÇÊf∆ˆ˜"á&ÊrÇí¢Ü6˜VÁB÷ííìµ∂˜&FW%∂ï“∆˜&FW%∂•’”’∂˜&FW%∂•“∆˜&FW%∂ï’◊◊&WGW&‚˜&FW"Á6∆ñ6RÉ∆≤ó–¶Wá˜'BgVÊ7Fñˆ‚Fˆ˜$˜FñˆÁ2ÜFˆ˜"«6VVC÷Fˆ˜"Á6VVBó∂6ˆÁ7B7F&∆S÷Fˆ˜"ÁvW2Êfñ«FW"á”ÁÊw&˜W””“'7F&∆R"í∆f˜VÊC÷Fˆ˜"ÁvW2Êfñ«FW"á”ÁÊw&˜W””“&Fó66˜fW""í∆G&v„÷Fˆ˜$G&rá6VVB∆f˜VÊBÊ∆VÊwFÇ∆Fˆ˜"Ê≤íÊ÷Üì”Êf˜VÊE∂ï“ì∞¢&WGW&Â∑7F&∆U≥“¬‚‚ÊG&v‚¬‚‚Á7F&∆RÁ6∆ñ6RÉï“Ê÷á”‚á≤‚‚Á∆7W'&VÁCßÊá&Vc””÷Fˆ˜"Ê7W'&VÁB∆G&v„¶G&v‚ÊñÊ6«VFW2áó“íó–¶6ˆÁ7B6fS÷á&Vc”Á∑G'ó∂6ˆÁ7BS÷ÊWrU$¬Üá&Vb∆∆ˆ6Fñˆ‚Êá&Vbì∑&WGW&‚RÁ&˜Fˆ6ˆ√””“&áGG¢'««RÁ&˜Fˆ6ˆ√””“&áGG3¢'÷6F6ÇÜRó∑&WGW&‚f«6W◊”∞¶Wá˜'BgVÊ7Fñˆ‚&ñÊDFˆ˜"á&ˆ˜C÷Fˆ7V÷VÁBó∑&WGW&Â≤‚‚Á&ˆ˜BÁVW'ï6V∆V7F˜$∆¬Ç%∂FF◊Ví÷Fˆ˜%“"ï“Ê÷Ü&˜É”Á∞¢6ˆÁ7BFˆ˜#‘•4Ù‚Á'6RÜ&˜ÇÊFF6WBÊFˆ˜"í¬C◊3”Ê&˜ÇÁVW'ï6V∆V7F˜"á2í«6V∆V7C“BÇ%∂FF÷Fˆ˜"◊6V∆V7E“"í«7FGW3“BÇ%∂FF÷Fˆ˜"◊7FGW5“"ìÛ˜∑”∂∆WB6VVC÷Fˆ˜"Á6VVC≤ÚÚ6ˆ◊7BFˆ˜"Ü2ÊÚ7FGW2∆ñÊP¢6ˆÁ7BÊ'&˜s÷÷F6Ñ÷VFñÇ"Ü÷Ç◊vñGFÉ£cÇí"í∆ñ6ˆ„÷É”Á∂6ˆÁ7B”÷ÇÁ7∆óBÇ""ï≥”∑&WGW&‚“”÷ÇbbıÂµÂ«¥«’«¥Á’“≤B˜RÁFW7BÜ“ìˆ”¶ÁV∆«”≤ÚÚ	˘;Ê'&˜rvñÊF˜s¢ÜVFñÊrFÜB∆VG2Ê÷Ró2óG2V÷ˆ¶íÇ/	˙©(¢	¯˙≤Z⁄nj
"í¬6ÚFÜR6∆˜6VB&˜r6Ü˜w2FÜRÊ÷P¢6ˆÁ7Bfñ∆√“Çì”Á∂6ˆÁ7B∆Ês÷&˜ÇÊFF6WBÊ∆Êr«v˜&G3÷&˜ÇÊFF6WBÁv˜&G3Ù•4Ù‚Á'6RÜ&˜ÇÊFF6WBÁv˜&G2ìß∑“«6ñC÷É”Á∂6ˆÁ7E∂“¬‚‚Áu”÷ÇÁ7∆óBÇ""ì∑&WGW&‚v˜&G5∑rÊ¶ˆñ‚Ç""ï”ˆ“≤""∑v˜&G5∑rÊ¶ˆñ‚Ç""ï”¶á”∂∆WBw&˜W÷ÁV∆¬∆C“"#≤ÚÚ	˙z“vRVÊFW"ÜVFñÊw3¢óG2fó'7Bó2FÜRw&˜W¬óG26V6ˆÊB∆VG2óG2Ê÷P¢6V∆V7BÁ&W∆6T6Üñ∆G&V‚Ç‚‚ÊFˆ˜$˜FñˆÁ2ÜFˆ˜"«6VVBíÊf∆D÷ÜÛ”Á∂6ˆÁ7E∂fó'7C“""¬‚‚Á6V6ˆÊE”÷ÚÁFÉÛıµ“∆˜÷Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇ&˜Fñˆ‚"í∆Ê÷S÷ÚÊV÷ˆ¶í≤""≤ÜÚÊ∆&V«3ÚÂ∂∆Êu◊««v˜&G5∂ÚÊ∆&V≈◊«∆ÚÊ∆&V¬í∆∆VC÷c”Á6V6ˆÊBÊ÷ÜÉ”ÊbÜÇí≤"(¢"íÊ¶ˆñ‚Ç""ì∂˜Áf«VS÷ÚÊá&Vc∂˜ÁFWáD6ˆÁFVÁC÷∆VBÜÉ”ÊÊ'&˜rÊ÷F6ÜW2bfñ6ˆ‚ÜÇó««6ñBÜÇíí∂Ê÷R≤ÜÚÊ7W'&VÁCˆ&˜ÇÊFF6WBÊÜW&SÛÚ"Ü7W'&VÁBí#¢""ì∂ñbÜÊ'&˜rÊ÷F6ÜW2bg6V6ˆÊBÁ6ˆ÷RÜñ6ˆ‚íñ˜Á6WDGG&ñ'WFRÇ&&ñ÷∆&V¬"∆∆VBá6ñBí∂Ê÷Rì∂ñbÜÚÊ7W'&VÁBó∂˜Á6V∆V7FVC◊G'VS∂˜ÊFó6&∆VC◊G'VW–¢ñbÇfó'7Bó∂w&˜W÷ÁV∆√∂C“"#∑&WGW&Â∂˜◊÷ñbÜfó'7C””÷Bó∂w&˜WÊVÊBÜ˜ì∑&WGW&Âµ◊÷C÷fó'7C∂w&˜W÷Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇ&˜Fw&˜W"ì∂w&˜WÊ∆&V√◊6ñBÜfó'7Bì∂w&˜WÊVÊBÜ˜ì∑&WGW&Â∂w&˜W◊“íó”∞¢6ˆÁ7Bvñ„“Çì”Á∂6ˆÁ7BC◊6V∆V7BÁf«VS∂fñ∆¬Çì∂ñbÜBó6V∆V7BÁf«VS÷G”≤ÚÚFÜR6÷R&˜w2ñ‚˜FÜW"v˜&G3¢FÜR&˜róB6Ü˜vVB7Fó2ÜfñWrw2∆6R¬6WB'ífñWw2Êß2ê¢&˜ÇÊFDWfVÁD∆ó7FVÊW"Ç'Ví÷∆Êr"∆vñ‚ì∂Ê'&˜rÊFDWfVÁD∆ó7FVÊW"Ç&6ÜÊvR"∆vñ‚ì≤ÚÚ	¯…6á&ˆ÷Rˆ‚FÜRvR6WBFF÷∆Êr¬FF÷ÜW&RÊBFF◊v˜&G2ÜóG26F∆ˆwVRFÜW&Rì≤	˘;FÜRvñÊF˜rv˜BÊ'&˜r˜"vñFP¢6V∆V7BÊFDWfVÁD∆ó7FVÊW"Ç&6ÜÊvR"¬Çì”Á∂6ˆÁ7Bá&Vc◊6V∆V7BÁf«VR«vS÷Fˆ˜"ÁvW2ÊfñÊBá”ÁÊá&Vc””÷á&Vbì∂ñbÇvW«∆á&Vc””÷Fˆ˜"Ê7W'&VÁBó&WGW&„∞¢6ˆÁ7B7Fì“&˜ÇÊFó7F6ÑWfVÁBÜÊWr7W7Fˆ‘WfVÁBÇ'Ví÷Fˆ˜"÷∆VfR"«∂6Ê6V∆&∆SßG'VR∆'V&&∆W3ßG'VR∆FWFñ√ß∂á&Vb∆V÷ˆ¶ìßvRÊV÷ˆ¶í∆∆&V√ßvRÊ∆&V«◊“íì∞¢ñbá7Fíó∂fñ∆¬Çì∑7FGW2ÁFWáD6ˆÁFVÁC“%7FññÊrÜW&R‚#∑&WGW&Á–¢ñbÇ6fRÜá&Vbíó∑7FGW2ÁFWáD6ˆÁFVÁC“%FÜBFW7FñÊFñˆ‚ó2Ê˜B∆∆˜vVB‚#∂fñ∆¬Çì∑&WGW&Á–¢7FGW2ÁFWáD6ˆÁFVÁC“$˜VÊñÊr"∑vRÊ∆&V¬≤.(
b#∂&˜ÇÊFó7F6ÑWfVÁBÜÊWr7W7Fˆ‘WfVÁBÇ'Ví÷Fˆ˜"÷vÚ"«∂'V&&∆W3ßG'VR∆FWFñ√ß∂á&Vg◊“íì∂ñbÇ&˜ÇÊÜ4GG&ñ'WFRÇ&FF÷Fˆ˜"÷G'í"íñ∆ˆ6Fñˆ‚Ê76ñv‚Üá&Vbó“ì∞¢BÇ%∂FF÷Fˆ˜"÷G&u“"ìÚÊFDWfVÁD∆ó7FVÊW"Ç&6∆ñ6≤"¬Çì”Á∑6VVC‘÷FÇÊf∆ˆ˜"Ñ÷FÇÁ&ÊFˆ“Çí£C#ìCìcs#ìbì∂fñ∆¬Çì∂&˜ÇÁ6WDGG&ñ'WFRÇ&FF÷Fˆ˜"÷G&w2"≈7G&ñÊrÑÁV÷&W"Ü&˜ÇÊvWDGG&ñ'WFRÇ&FF÷Fˆ˜"÷G&w2"ó«√í≥íì∑7FGW2ÁFWáD6ˆÁFVÁC“$G&WrÊWrVÁG&ñW2á6VVB"∑6VVB≤"í‚'“ì∞¢6ˆÁ7BñÁWC“BÇ%∂FF÷Fˆ˜"÷Ê˜FFñˆÂ“"í«FÉ“BÇ%∂FF÷Fˆ˜"◊FÖ“"í∆Ê˜FS“BÇ%∂FF÷Fˆ˜"÷Ê˜FU“"ì∞¢6ˆÁ7B6Ü˜s“Çì”Á∑G'ó∂6ˆÁ7Bá&Vg3÷V÷ˆ¶ïFÇÜñÁWBÁf«VR∆Fˆ˜"ÁvW2ì∑FÇÁ&W∆6T6Üñ∆G&V‚Ç‚‚Êá&Vg2Ê÷ÜÉ”Á∂6ˆÁ7B∆ì÷Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇ&∆í"í∆÷Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇ&"ì∂ÁFWáD6ˆÁFVÁC÷É∂ñbá6fRÜÇíñÊá&Vc÷É∂∆íÊVÊBÜì∑&WGW&‚∆ó“íì∂Ê˜FRÁFWáD6ˆÁFVÁC÷á&Vg2Ê∆VÊwFÇ≤"vRá2í‚'÷6F6ÇÜRó∑FÇÁ&W∆6T6Üñ∆G&V‚Çì∂Ê˜FRÁFWáD6ˆÁFVÁC÷RÊ÷W76vW◊”∞¢ñÁWCÚÊFDWfVÁD∆ó7FVÊW"Ç&ñÁWB"«6Ü˜rì∂fñ∆¬Çì∂ñbÜñÁWBó6Ü˜rÇì∞¢ÚÚFÜR'&˜w6W"w2˜v‚ví&6≤&W7F˜&W2FÜRvR2óBv2∆VgBáFÜRFW7FñÊFñˆ‚7Fñ∆¬6Ü˜6V‚ì¢6Ü˜rFÜR7W'&VÁBvRvñ‚¬˜"FÜR6÷RFˆ˜"v˜V∆BÊ˜B˜V‚Gvñ6R‡¢FDWfVÁD∆ó7FVÊW"Ç'vW6Ü˜r"∆fñ∆¬ì∂&˜ÇÊFF6WBÊFˆ˜%˜&VGì“"#∑&WGW&‚&˜á“ó–¶v∆ˆ&≈FÜó2Á7v$Fˆ˜#◊∂V÷ˆ¶î∂Wí∆V÷ˆ¶ïFÇ∆◊V∆&W''ì3"∆Fˆ˜$G&r∆Fˆ˜$˜FñˆÁ2∆&ñÊDFˆ˜'”∞¶ñbáGóVˆbFˆ7V÷VÁB”“'VÊFVfñÊVB"ñ&ñÊDFˆ˜"Çì∞¢"" †•Ù•5≤&7W&¬Êß2%““""""Ú¢5t"7W&√¢FÜRVFóF˜"w27W&¬7V'6WB¬&VBñ‚FÜRvRÊBÊWfW"'V‚˜"6VÁB‚óFÜˆ‚Ñ‘¥î‘Ù‰Úw2÷∂ñ÷ˆÊÚÁ'6Uˆ7W&¬¬fVÊF˜&VB2fVÊF˜"ˆ÷∂ñ÷ˆÊıˆ7W&¬Áíf˜"FÜRFW7G2íó2FÜR&VfW&VÊ6S≤FÜó2◊W7Bw&VRvóFÇóB‚¢¶6ˆÁ7B“&áGGG&gBÊ7W&¬‚"ƒ‘ÖÙ%ïDU3”cSS3bƒ‘ÖıDÙ¥TÂ3”Cìc∞¶6ˆÁ7Bfñ√÷„”Á∑Fá&˜rÊWrW'&˜"Ö≤&W'&˜"‚"∂‚ó”∞¶6ˆÁ7BıDîÙÂ3÷ÊWr÷Ñˆ&¶V7BÊVÁG&ñW2á≤"’Ç#¢&÷WFÜˆB"¬"“◊&WVW7B#¢&÷WFÜˆB"¬"“◊W&¬#¢'W&¬"¬"‘Ç#¢&ÜVFW""¬"“÷ÜVFW"#¢&ÜVFW""¬"÷B#¢&FF"¬"“÷FF#¢&FF"¬"“÷FF◊&r#¢&FF"¬"“÷FF÷&ñÊ'í#¢&FF"¬"“÷FF◊W&∆VÊ6ˆFR#¢'W&∆VÊ6ˆFR"¬"◊R#¢'W6W""¬"“◊W6W"#¢'W6W""¬"‘#¢&vVÁB"¬"“◊W6W"÷vVÁB#¢&vVÁB"¬"÷R#¢'&VfW&W""¬"“◊&VfW&W"#¢'&VfW&W"'“íì∞¶6ˆÁ7Bît‰ı$TC÷ÊWr6WBÖ≤"◊2"¬"’2"¬"÷í"¬"◊b"¬"÷≤"¬"“◊6ñ∆VÁB"¬"“◊6Ü˜r÷W'&˜""¬"“÷ñÊ6«VFR"¬"“◊fW&&˜6R"¬"“÷ñÁ6V7W&R%“íƒ‘UDÑÙE3÷ÊWr6WBÖ≤$tUB"¬%ı5B"¬%UB"¬%D4Ç"¬$DTƒUDR"¬$ÑTB"¬$ıDîÙÂ2%“ì∞¶6ˆÁ7B4T5$UEÙ‰‘U3÷ÊWr6WBÖ≤&WFÜ˜&ó¶Fñˆ‚"¬'&˜áí÷WFÜ˜&ó¶Fñˆ‚"¬&6ˆˆ∂ñR"¬'6WB÷6ˆˆ∂ñR"¬'Ç÷í÷∂Wí"¬&í÷∂Wí"¬'Ç÷WFÇ◊Fˆ∂V‚"¬&∂Wí"¬'6ñr"¬'62%“ì∞¶6ˆÁ7B4T5$UEı%E3’≤&í÷∂Wí"¬&ïˆ∂Wí"¬'Fˆ∂V‚"¬'6V7&WB"¬'77v˜&B"¬'6ñvÊGW&R"¬&7&VFVÁFñ¬"¬&66W75ˆ∂Wí"¬&66W72÷∂Wí"¬'6Ü&VF66W776ñvÊGW&R%”∞¶6ˆÁ7B7G&ó◊ï7G&ó∆«7G&ó◊3”Á2Á&W∆6RÜÊWr&VtWáÇ%Â≤"µ54R≤%“≤"í¬""ì∞¶Wá˜'BgVÊ7Fñˆ‚7W&≈Fˆ∂VÊó¶Rá&ró∞¢ñbáGóVˆb&r”“'7G&ñÊr"ñfñ¬Ç&ñÁWEGóR"ì∞¢ñbÇ&rÊó5vV∆ƒf˜&÷VBÇíñfñ¬Ç&VÊ6ˆFñÊr"ì∞¢ñbÜÊWrFWáDVÊ6ˆFW"ÇíÊVÊ6ˆFRá&ríÊ∆VÊwFÉ‰‘ÖÙ%ïDU2ñfñ¬Ç&ñÁWEFˆÙ∆&vR"ì∞¢ñbá&rÊñÊ6«VFW2Ç%√"íñfñ¬Ç&ÁV¬"ì∞¢∆WBFWáC◊7G&óÜ66ñíá&ríì∂ñbÇFWáBñfñ¬Ç&V◊Gí"ì∞¢FWáC◊FWáBÁ&W∆6RÇı≈≈«#ı∆‚ˆr¬""ì∞¢6ˆÁ7BFˆ∂VÁ3’µ”∂∆WB'Vc“""«V˜FS“""«7F'FVC÷f«6S∞¢6ˆÁ7Bf«W6É“Çì”Á∂ñbá7F'FVBó∑Fˆ∂VÁ2ÁW6ÇÜ'Vbì∂ñbáFˆ∂VÁ2Ê∆VÊwFÉ‰‘ÖıDÙ¥TÂ2ñfñ¬Ç'FˆÙ÷ÁïFˆ∂VÁ2"ì∂'Vc“"#∑7F'FVC÷f«6W◊”∞¢f˜"Ü∆WBì”∂ì«FWáBÊ∆VÊwFÉ∂í≤≤ó∂6ˆÁ7B3◊FWáE∂ï”∞¢ñbáV˜FRó∂ñbÜ3””◊V˜FRóV˜FS“"#∂V«6RñbáV˜FS””“r"rbf3””“%≈¬"bfí≥«FWáBÊ∆VÊwFÇó∂í≤≥∂6ˆÁ7Bc◊FWáE∂ï”∂ñbÇrF%≈≈∆‚rÊñÊ6«VFW2Übíñ'Vb≥“%≈¬#∂'Vb≥÷g÷V«6R'Vb≥÷7–¢V«6RñbÜ3””“"r'«∆3””“r"ró∑V˜FS÷3∑7F'FVC◊G'VW–¢V«6RñbÇ&G√≥√‚"ÊñÊ6«VFW2Ü2íñfñ¬Ç'6ÜV∆ƒ÷WF"ì∞¢V«6RñbÇ"«E«%∆‚"ÊñÊ6«VFW2Ü2íñf«W6ÇÇì∞¢V«6W∑7F'FVC◊G'VS∂'Vb≥÷7◊–¢ñbáV˜FRñfñ¬Ç'VÊ&∆Ê6VEV˜FW2"ì∞¢f«W6ÇÇì∑&WGW&‚Fˆ∂VÁ7–¶6ˆÁ7BfñV∆C“ÜÊ÷R«f«VR«6VÁ6óFófS÷f«6Rì”‚á∂Ê÷R«f«VR«6VÁ6óFófW“ì∞¶6ˆÁ7Bó56VÁ6óFófS÷Ê÷S”Á∂Ê÷S◊7G&óÜ66ñíÜÊ÷RííÁFÙ∆˜vW$66RÇì∑&WGW&‚4T5$UEÙ‰‘U2ÊÜ2ÜÊ÷Ró«∆Ê÷RÊVÊG5vóFÇÇ%ˆ∂Wí"ó«∆Ê÷RÊVÊG5vóFÇÇ"÷∂Wí"ó«≈4T5$UEı%E2Á6ˆ÷Rá”ÊÊ÷RÊñÊ6«VFW2áíó”∞¶6ˆÁ7Bó'3◊&s”Á∂ñbÇÚRÉÚ≥”ñ÷d‘e◊≥'“íÚÁFW7Bá&ríñfñ¬Ç'VW'îVÊ6ˆFñÊr"ì∂6ˆÁ7B˜WC’µ”∞¢f˜"Ü6ˆÁ7B'Bˆb&rÁ7∆óBÇ"b"íó∂ñbÇ'Bñ6ˆÁFñÁVS∂6ˆÁ7Bì◊'BÊñÊFWÑˆbÇ#“"í∆„÷ì√˜'Cß'BÁ6∆ñ6RÉ∆íí«c÷ì√Ú"#ß'BÁ6∆ñ6RÜí≥ì∞¢G'ó∂˜WBÁW6ÇÜfñV∆BÜFV6ˆFUU$î6ˆ◊ˆÊVÁBÜ‚Á&W∆6RÇı¬≤ˆr¬""íí∆FV6ˆFUU$î6ˆ◊ˆÊVÁBábÁ&W∆6RÇı¬≤ˆr¬""íííó÷6F6ÇÜRó∂fñ¬Ç'VW'îVÊ6ˆFñÊr"ó◊–¢&WGW&‚˜WG”∞¶6ˆÁ7B&6ScC◊FWáC”Á∂∆WB#“"#∂f˜"Ü6ˆÁ7BÇˆbÊWrFWáDVÊ6ˆFW"ÇíÊVÊ6ˆFRáFWáBíñ"≥’7G&ñÊrÊg&ˆ‘6Ü$6ˆFRáÇì∑&WGW&‚'FˆÜ"ó”∞¶Wá˜'BgVÊ7Fñˆ‚'6T7W&¬á&ró∞¢6ˆÁ7BW'&˜'3’µ“«v&ÊñÊw3’µ”∞¢G'ó∞¢6ˆÁ7BFˆ∂VÁ3÷7W&≈Fˆ∂VÊó¶Rá&rì∂ñbÇFˆ∂VÁ2Ê∆VÊwFá««Fˆ∂VÁ5≥“ÁFÙ∆˜vW$66RÇí”“&7W&¬"ñfñ¬Ç&Ê˜D7W&¬"ì∞¢∆WB÷WFÜˆC“$tUB"∆Wá∆ñ6óC÷f«6R«W&√÷ÁV∆¬«W6TvWC÷f«6R∆ñÊFWÉ”∂6ˆÁ7BÜVFW'3’µ“∆6áVÊ∑3’µ“∆VÊ6ˆFVC’µ”∞¢vÜñ∆RÜñÊFWÉ«Fˆ∂VÁ2Ê∆VÊwFÇó∂6ˆÁ7BFˆ∂V„◊Fˆ∂VÁ5∂ñÊFWÇ≤µ”∞¢∆WBf∆s◊Fˆ∂V‚«6W÷f«6R∆ñÊ∆ñÊS“"#∂ñbáFˆ∂V‚Á7F'G5vóFÇÇ"““"íó∂6ˆÁ7Bì◊Fˆ∂V‚ÊñÊFWÑˆbÇ#“"ì∂ñbÜì„”ó∂f∆s◊Fˆ∂V‚Á6∆ñ6RÉ∆íì∑6W◊G'VS∂ñÊ∆ñÊS◊Fˆ∂V‚Á6∆ñ6RÜí≥ó◊–¢6ˆÁ7B∂ñÊC‘ıDîÙÂ2ÊvWBÜf∆rì∞¢ñbÜ∂ñÊBó∂∆WBf«VS∞¢ñbá6Wóf«VS÷ñÊ∆ñÊS∂V«6RñbÜñÊFWÉ«Fˆ∂VÁ2Ê∆VÊwFÇóf«VS◊Fˆ∂VÁ5∂ñÊFWÇ≤µ”∂V«6W∂W'&˜'2ÁW6ÇÖ≤&W'&˜"Ê÷ó76ñÊt&r"ì∂'&V∑–¢ñbÜ∂ñÊC””“&÷WFÜˆB"ó∂6ˆÁ7B”◊7G&óáf«VRíÁFıWW$66RÇì∂ñbÇ‘UDÑÙE2ÊÜ2Ü“íñW'&˜'2ÁW6ÇÖ≤&W'&˜"Ê&D÷WFÜˆB"ì∂V«6W∂÷WFÜˆC÷”∂Wá∆ñ6óC◊G'VW◊–¢V«6RñbÜ∂ñÊC””“'W&¬"óW&√◊f«VS∞¢V«6RñbÜ∂ñÊC””“&ÜVFW""ó∂6ˆÁ7Bc◊7G&óáf«VRí∆ì◊bÊñÊFWÑˆbÇ#¢"í∆Ê÷S◊7G&óÜì√˜cßbÁ6∆ñ6RÉ∆ííí∆6ˆÁFVÁC◊7G&óÜì√Ú"#ßbÁ6∆ñ6RÜí≥íì∞¢ñbÜì√«¬Ê÷W«¬ıµ«%∆Â“ÚÁFW7BÜÊ÷R∂6ˆÁFVÁBíñW'&˜'2ÁW6ÇÖ≤&W'&˜"Ê&DÜVFW""ì∂V«6RÜVFW'2ÁW6ÇÜfñV∆BÜÊ÷R∆6ˆÁFVÁB∆ó56VÁ6óFófRÜÊ÷Ró«∆6ˆÁFVÁBÊñÊ6«VFW2Ç"¢¢¢"ííó–¢V«6RñbÜ∂ñÊC””“&FF'«∆∂ñÊC””“'W&∆VÊ6ˆFR"ó∂6ˆÁ7BC◊f«VRÊñÊFWÑˆbÇ$"í∆W◊f«VRÊñÊFWÑˆbÇ#“"ì∞¢ñbáf«VRÁ7F'G5vóFÇÇ$"ó«¬Ü∂ñÊC””“'W&∆VÊ6ˆFR"bfC„”bbÜW√«∆C∆WííñW'&˜'2ÁW6ÇÖ≤&W'&˜"Êfñ∆T&ˆGí"ì∞¢V«6RñbÜ∂ñÊC””“&FF"ñ6áVÊ∑2ÁW6Çáf«VRì∞¢V«6W∂6ˆÁ7Bì◊f«VRÊñÊFWÑˆbÇ#“"ì∂VÊ6ˆFVBÁW6ÇÜfñV∆BÜì√˜f«VSßf«VRÁ6∆ñ6RÉ∆íí∆ì√Ú"#ßf«VRÁ6∆ñ6RÜí≥ííó◊–¢V«6RñbÜ∂ñÊC””“'W6W""ó∂ÜVFW'2ÁW6ÇÜfñV∆BÇ$WFÜ˜&ó¶Fñˆ‚"¬$&6ñ2"∂&6ScBáf«VRí«G'VRíì∑v&ÊñÊw2ÁW6ÇÖ≤'v&‚Ê&6ñ4WFÑ÷VB"ó–¢V«6RÜVFW'2ÁW6ÇÜfñV∆BÜ∂ñÊC””“&vVÁB#Ú%W6W"‘vVÁB#¢%&VfW&W""«f«VRíó–¢V«6RñbÜf∆s””“"‘r'«∆f∆s””“"“÷vWB"óW6TvWC◊G'VS∞¢V«6RñbÜf∆s””“"‘í'«∆f∆s””“"“÷ÜVB"ó∂÷WFÜˆC“$ÑTB#∂Wá∆ñ6óC◊G'VW–¢V«6RñbÜf∆s””“"‘¬'«∆f∆s””“"“÷∆ˆ6Fñˆ‚"óv&ÊñÊw2ÁW6ÇÖ≤'v&‚ÊñvÊ˜&VE&VFó&V7B"ì∞¢V«6RñbÑît‰ı$TBÊÜ2Üf∆ríóv&ÊñÊw2ÁW6ÇÖ≤'v&‚ÊñvÊ˜&VDf∆r"ì∞¢V«6RñbáFˆ∂V‚Á7F'G5vóFÇÇ"“"íbgFˆ∂V‚Ê∆VÊwFÉ„ñW'&˜'2ÁW6ÇÖ≤&W'&˜"ÁVÁ7W˜'FVDf∆r"ì∞¢V«6RñbáW&¬”÷ÁV∆¬ñW'&˜'2ÁW6ÇÖ≤&W'&˜"ÊWáG&˜6óFñˆÊ¬"ì∞¢V«6RW&√◊Fˆ∂VÁ–¢ñbÜW'&˜'2Ê∆VÊwFÇó&WGW&Á∂ˆ≥¶f«6R∆G&gC¶ÁV∆¬∆W'&˜'2«v&ÊñÊw7”∞¢ñbáW&√””÷ÁV∆««¬7G&óáW&¬íñfñ¬Ç'W&≈&WVó&VB"ì∞¢∆WB÷ˆFS“&ÊˆÊR"«&t&ˆGì“""«VW'ì’µ“∆f˜&”’µ”∞¢ñbÜVÊ6ˆFVBÊ∆VÊwFÇó∂ñbáW6TvWBóVW'ì÷VÊ6ˆFVC∂V«6W∂÷ˆFS“&f˜&’W&ƒVÊ6ˆFVB#∂f˜&”÷VÊ6ˆFVC∂ñbÇWá∆ñ6óBñ÷WFÜˆC“%ı5B'◊–¢V«6RñbÜ6áVÊ∑2Ê∆VÊwFÇó∂6ˆÁ7B¶ˆñÊVC÷6áVÊ∑2Ê¶ˆñ‚Ç"b"ì∞¢ñbáW6TvWBóVW'ì◊ó'2Ü¶ˆñÊVBì∞¢V«6W∂ñbÇWá∆ñ6óBñ÷WFÜˆC“%ı5B#∂6ˆÁ7BÉ÷ÜVFW'2ÊfñÊBÜÉ”ÊÇÊÊ÷RÁFÙ∆˜vW$66RÇì””“&6ˆÁFVÁB◊GóR"í«GóS÷ÉˆÇÁf«VRÁFÙ∆˜vW$66RÇì¢"#∞¢ñbáGóRÊñÊ6«VFW2Ç&∆ñ6Fñˆ‚ˆß6ˆ‚"íó∂÷ˆFS“&ß6ˆ‚#∑&t&ˆGì÷¶ˆñÊVG–¢V«6RñbáGóRÊñÊ6«VFW2Ç&∆ñ6Fñˆ‚˜Ç◊wwr÷f˜&“◊W&∆VÊ6ˆFVB"íó∂÷ˆFS“&f˜&’W&ƒVÊ6ˆFVB#∂f˜&”◊ó'2Ü¶ˆñÊVBó–¢V«6RñbÇıÂ∑µ≈µ“ÚÁFW7BÜ«7G&óÜ¶ˆñÊVBííó∂÷ˆFS“&ß6ˆ‚#∑&t&ˆGì÷¶ˆñÊVG–¢V«6RñbÜ¶ˆñÊVBÊñÊ6«VFW2Ç#“"íó∂÷ˆFS“&f˜&’W&ƒVÊ6ˆFVB#∂f˜&”◊ó'2Ü¶ˆñÊVBó–¢V«6W∂÷ˆFS“'&r#∑&t&ˆGì÷¶ˆñÊVG◊◊–¢6ˆÁ7B&˜w3÷óFV◊3”ÊóFV◊2Êfñ«FW"Üì”ÊíÊÊ÷W«∆íÁf«VRì∞¢&WGW&Á∂ˆ≥ßG'VR∆G&gCß∂÷WFÜˆB«W&√ß7G&óáW&¬í∆ÜVFW'3ß&˜w2ÜÜVFW'2í«VW'ìß&˜w2áVW'íí∆&ˆGî÷ˆFS¶÷ˆFR«&t&ˆGí∆f˜&‘fñV∆G3ß&˜w2Üf˜&“ó“∆W'&˜'3•µ“«v&ÊñÊw7–¢÷6F6ÇÜRó∂ñbÜRñÁ7FÊ6VˆbW'&˜"bfRÊ÷W76vRÁ7F'G5vóFÇÖ≤&W'&˜"‚"íó&WGW&Á∂ˆ≥¶f«6R∆G&gC¶ÁV∆¬∆W'&˜'3•∂RÊ÷W76vU“«v&ÊñÊw7”∑Fá&˜rW◊–¶Wá˜'BgVÊ7Fñˆ‚÷6¥7W&¬á&W7V«Bó∂6ˆÁ7B˜WC‘•4Ù‚Á'6RÑ•4Ù‚Á7G&ñÊvñgíá&W7V«Bíì∂f˜"Ü6ˆÁ7Brˆe≤&ÜVFW'2"¬'VW'í"¬&f˜&‘fñV∆G2%“ñf˜"Ü6ˆÁ7BbˆbÜ˜WBÊG&gG««∑“ï∂u◊«≈µ“ññbÜbÁ6VÁ6óFófRñbÁf«VS“"¢¢¢#∑&WGW&‚˜WG–¶Wá˜'BgVÊ7Fñˆ‚&ñÊD7W&¬á&ˆ˜C÷Fˆ7V÷VÁBó∑&WGW&Â≤‚‚Á&ˆ˜BÁVW'ï6V∆V7F˜$∆¬Ç%∂FF◊Ví÷7W&≈“"ï“Ê÷Ü&˜É”Á∞¢6ˆÁ7BñÁWC÷&˜ÇÁVW'ï6V∆V7F˜"Ç%∂FF÷7W&¬÷ñÁWE“"í∆˜WGWC÷&˜ÇÁVW'ï6V∆V7F˜"Ç%∂FF÷7W&¬÷˜WGWE“"í«'V„“Çì”Á∂˜WGWBÁFWáD6ˆÁFVÁC‘•4Ù‚Á7G&ñÊvñgíÜ÷6¥7W&¬á'6T7W&¬ÜñÁWBÁf«VRíí∆ÁV∆¬√"ó”∞¢&˜ÇÁVW'ï6V∆V7F˜"Ç%∂FF÷7W&¬◊'VÂ“"íÊFDWfVÁD∆ó7FVÊW"Ç&6∆ñ6≤"«'V‚ì∂ñÁWBÊFDWfVÁD∆ó7FVÊW"Ç&ñÁWB"«'V‚ì∑'V‚Çì∑&WGW&‚&˜á“ó–¶v∆ˆ&≈FÜó2Á7v$7W&√◊∂7W&≈Fˆ∂VÊó¶R«'6T7W&¬∆÷6¥7W&¬∆&ñÊD7W&«”∞¶ñbáGóVˆbFˆ7V÷VÁB”“'VÊFVfñÊVB"ñ&ñÊD7W&¬Çì∞¢"" §5U$≈ı4’ƒR“Çv7W&¬’Çı5BáGG3¢ÚˆíÊWÜ◊∆RÊ6ˆ“ˆóFV◊2‘Ç$WFÜ˜&ó¶Fñˆ„¢&V&W"&2"‘Ç$6ˆÁFVÁB’GóS¢∆ñ6Fñˆ‚ˆß6ˆ‚"p¢r÷B¬w≤&Ê÷R#¢&FV÷Ú'’¬rrê††¶FVb7W&≈˜ÊV≈ˆáF÷¬á6◊∆S¢7G"“5U$≈ı4’ƒR¬¢¬ÜVFñÊuˆ∆WfV√¢ñÁB“"í”‚7G#†¢""%FÜR&WVW7B÷G&gBÊV¬7W&¬Êß6&ñÊG3¢7W&¬6ˆ÷÷ÊBó2&VBñ‚FÜRvRÜÊWfW"'V‚˜"6VÁBíÊB6Ü˜v‚2•4Ù‚¬7&VFVÁFñ«22¢¢¶‚"" ¢ñbÊ˜Bó6ñÁ7FÊ6Rá6◊∆R¬7G"í˜"∆V‚á6◊∆Rí‚#†¢&ó6Rf«VTW'&˜"Ç'FÜR6◊∆Ró27W&¬6ˆ÷÷ÊBˆbB÷˜7B#6Ü&7FW'2"ê¢∆WfV¬“ÜVFñÊuˆ∆WfV¬ñbGóRÜÜVFñÊuˆ∆WfV¬íó2ñÁBÊB√“ÜVFñÊuˆ∆WfV¬√“bV«6R ¢&WGW&‚Übs«6V7Fñˆ‚6∆73“'Ví◊ÊV¬"ñC“&7W&¬"FF◊Ví÷7W&√„∆á∂∆WfV«”Á∂W66RÑ4Ù’Ù‰TÂE5≤&7W&¬%’≤'FóF∆R%“ó”¬ˆá∂∆WfV«”„«6∆73“'Ví÷◊WFVB#Â7FR7W&¬6ˆ÷÷ÊC¢óBó2&VBñ‚FÜó2p¢wvRÊBÊWfW"'V‚˜"6VÁB‚7&VFVÁFñ«26Ü˜r2∆6ˆFS‚¢¢£¬ˆ6ˆFS„≤FÜR&ˆGíó26Ü˜v‚2w&óGFV‚¬6ÚFÚÊ˜B7FR&V¬6V7&WG2‚p¢uóFÜˆ‚&VG2óBFÜR6÷RvíÑ‘¥î‘Ù‰Ú∆6ˆFSÊ÷∂ñ÷ˆÊÚÁ'6Uˆ7W&√¬ˆ6ˆFS‚í„¬˜‚p¢bs«FWáF&V6∆73“'Ví÷ñÁWB"FF÷7W&¬÷ñÁWB&˜w3“#B"&ñ÷∆&V√“&7W&¬6ˆ÷÷ÊB#Á∂W66Rá6◊∆Ró”¬˜FWáF&V‚p¢s∆'WGFˆ‚6∆73“'Ví÷'WGFˆ‚"GóS“&'WGFˆ‚"FF÷7W&¬◊'V„Â'6S¬ˆ'WGFˆ„„«&R6∆73“'Ví÷˜WGWB"FF÷7W&¬÷˜WGWB&ñ÷∆ófS“'ˆ∆óFR#„¬˜&S„¬˜6V7Fñˆ„‚rê††¢2“““6˜W&6RÊV√¢Ê÷RÜˆÊRtUBí˜"7FVB•4Ù‚¬&VBFá&˜VvÇFV6∆&FófR7V2ñÁFÚF&∆W2““““““““““““““““““““““““““““““““““–•4ıU$4UÙƒî‘ïB“"¢#B¢#@•ı4ıU$4Uıƒ4TÑÙƒDU"“&RÊ6ˆ◊ñ∆Rá"%«≤Ö∂◊£”ïÚÂ“≤ï«“"ê††¶FVb6˜W&6U˜7V2á7V3¢Áíí”‚Fñ7E∑7G"¬Áï”†¢""$6ÜV6≤6˜W&6R◊ÊV¬7V2Ü6ˆÁ7V÷W"w2•4Ù‚íÊB&WGW&‚óB‚FÜR6ˆÁ7V÷W"∂VW2FÜR&˜Fˆ6ˆ√¢ˆÊ«íFÜR6ÜRó26ÜV6∂VBÜW&R‡†¢ñFáÊV¬ñBí¬∆&V∆¬Ê÷Vá&VvWÇG&ñ÷÷VB∆˜vW"÷66VBÊ÷R◊W7B÷F6Çí¬W&∆ÜáGG2¬ˆÊR∂Ê÷W÷í¬FóF∆VÜ∂∂Wó÷F∂W2¢F˜÷∆WfV¬f«VRí¬F&∆W6¢V6Ç∂ÜVFW'2¬&˜w3¢µ∂6V∆¬‚‚Â’◊÷ÜˆÊR&˜rí˜"∂ÜVFW'2¬V6É¢FÇ¬6˜'CÚ¬6V∆«3¢∂6V∆¬‚‚Â◊÷ÜˆÊR&˜rW ¢∆ó7BóFV“í‚6V∆¬ó2∂∂Wì¢Fá÷ÜF˜BFÇ¬ˆ&¶V7G2ˆÊ«íí«W2B÷˜7BˆÊRˆbñ6∂ˆ6˜'Fˆ6WÜ∆ó7C¢6˜'B'íÁV÷&W"¬ñ6≤FÇ¿¢¶ˆñ‚vóFÇ6W¬FVfV«B"¬&í¬FófÜÁV÷&W"FófñFVC≤ˆÊRFV6ñ÷¬vÜV‚vÜˆ∆Rí˜"ñW6Ü&ˆˆ∆V‚6Ü˜v‚2FÜó2FWáB¬V«6RV◊Gíí‚"" ¢ñbÊ˜Bó6ñÁ7FÊ6Rá7V2¬Fñ7Bì†¢&ó6Rf«VTW'&˜"Ç&6˜W&6R7V2ó2‚ˆ&¶V7B"ê¢∂Ê˜v‚“≤&ñB"¬&∆&V¬"¬&ÜVFñÊr"¬&Ê˜FR"¬'∆6VÜˆ∆FW""¬&Ê÷R"¬'W&¬"¬'FóF∆R"¬'F&∆W2"¬&∆ñ÷óB"¬&W'&˜""¬&÷ó76ñÊr'–¢ñb6WBá7V2í“∂Ê˜v‚˜"Ê˜B≤&ñB"¬&∆&V¬"¬&Ê÷R"¬'W&¬"¬'FóF∆R"¬'F&∆W2'“√“6WBá7V2ì†¢&ó6Rf«VTW'&˜"Ç&6˜W&6R7V2Ü2ñB¬∆&V¬¬Ê÷R¬W&¬¬FóF∆RÊBF&∆W2ÜÊBÜVFñÊr¬Ê˜FR¬∆6VÜˆ∆FW"¬∆ñ÷óB¬W'&˜"¬÷ó76ñÊrí"ê¢FVbFWáBÜ∂Wì¢7G"¬6ó¶S¢ñÁBí”‚&ˆˆ√†¢&WGW&‚ó6ñÁ7FÊ6Rá7V2ÊvWBÜ∂Wí¬""í¬7G"íÊB∆V‚á7V2ÊvWBÜ∂Wí¬""íí√“6ó¶P¢ñbÊ˜BÜó6ñÁ7FÊ6Rá7V5≤&ñB%“¬7G"íÊB&RÊgV∆∆÷F6Çá"%∂◊•’∂◊£”í’◊≥√3“"¬7V5≤&ñB%“íì†¢&ó6Rf«VTW'&˜"Ç&ñBó2∆˜vW"÷66RFˆ∂V‚"ê¢ñbÊ˜B∆¬áFWáBÜ≤¬Cíf˜"≤ñ‚Ç&∆&V¬"¬&ÜVFñÊr"¬&Ê˜FR"¬'∆6VÜˆ∆FW""¬'FóF∆R"¬&W'&˜""¬&÷ó76ñÊr"íì†¢&ó6Rf«VTW'&˜"Ç'6˜W&6R7V2FWáG2&RB÷˜7BC6Ü&7FW'2"ê¢GFW&‚“7V5≤&Ê÷R%–¢ñbÊ˜BÜó6ñÁ7FÊ6RáGFW&‚¬7G"íÊB¬∆V‚áGFW&‚í√“#ÊBGFW&‚Êó666ñíÇíÊBGFW&‚Êó7&ñÁF&∆RÇíÊB"ÉÚ"Ê˜Bñ‚GFW&‚ì†¢&ó6Rf«VTW'&˜"Ç&Ê÷Ró2∆ñ‚44îíGFW&‚ˆbB÷˜7B#6Ü&7FW'2¬vóFÜ˜WBw&˜W2FÜB7F'BvóFÇÉÚ"ê¢G'ì†¢&RÊ6ˆ◊ñ∆RáGFW&‚¬&R‰44îíê¢WÜ6WB&RÊW'&˜#†¢&ó6Rf«VTW'&˜"Ç&Ê÷Ró2Ê˜Bf∆ñBGFW&‚"íg&ˆ“ÊˆÊP¢W&¬“7V5≤'W&¬%–¢ñbÊ˜BÜó6ñÁ7FÊ6RáW&¬¬7G"íÊBW&¬Á7F'G7vóFÇÇ&áGG3¢ÚÚ"íÊBW&¬Ê6˜VÁBÇ'∂Ê÷W“"í”“ÊBÊ˜B&RÁ6V&6Çá"%µ«5≈≈“"¬W&¬ê¢ÊB$"Ê˜Bñ‚W&¬Á7∆óBÇ"Ú"¬2ï≥%“ì†¢&ó6Rf«VTW'&˜"Ç'W&¬ó2‚áGG2FG&W72vóFÇˆÊR∂Ê÷W“ÊBÊÚ7&VFVÁFñ«2"ê¢∆ñ÷óB“7V2ÊvWBÇ&∆ñ÷óB"¬4ıU$4UÙƒî‘ïBê¢ñbGóRÜ∆ñ÷óBíó2Ê˜BñÁB˜"Ê˜B√“∆ñ÷óB√“4ıU$4UÙƒî‘ïC†¢&ó6Rf«VTW'&˜"Ç&∆ñ÷óBó2'óFRFÚ"÷î""ê¢F&∆W2“7V5≤'F&∆W2%–¢ñbÊ˜BÜó6ñÁ7FÊ6RáF&∆W2¬∆ó7BíÊB√“∆V‚áF&∆W2í√“Çì†¢&ó6Rf«VTW'&˜"Ç'F&∆W2&RˆÊRFÚVñváB"ê¢f˜"F&∆Rñ‚F&∆W3†¢ñbÊ˜Bó6ñÁ7FÊ6RáF&∆R¬Fñ7Bí˜"Ê˜BÜó6ñÁ7FÊ6RáF&∆RÊvWBÇ&ÜVFW'2"í¬∆ó7BíÊB√“∆V‚áF&∆U≤&ÜVFW'2%“í√“ ¢ÊB∆¬Üó6ñÁ7FÊ6RÜÇ¬7G"íf˜"Çñ‚F&∆U≤&ÜVFW'2%“íì†¢&ó6Rf«VTW'&˜"Ç&F&∆RÜ2ˆÊRFÚGvV«fRFWáBÜVFW'2"ê¢V6Ç“&V6Ç"ñ‚F&∆P¢ñbV6Ç”“Ç'&˜w2"ñ‚F&∆Rí˜"6WBáF&∆Rí“á≤&ÜVFW'2"¬&V6Ç"¬'6˜'B"¬&6V∆«2'“ñbV6ÇV«6R≤&ÜVFW'2"¬'&˜w2'“ì†¢&ó6Rf«VTW'&˜"Ç&F&∆Ró2∂ÜVFW'2¬&˜w7“˜"∂ÜVFW'2¬V6Ç¬6˜'CÚ¬6V∆«7“"ê¢ñbV6ÇÊBÊ˜BÜó6ñÁ7FÊ6RáF&∆U≤&V6Ç%“¬7G"íÊBF&∆U≤&V6Ç%“ÊBó6ñÁ7FÊ6RáF&∆U≤&6V∆«2%“¬∆ó7Bíì†¢&ó6Rf«VTW'&˜"Ç&V6Çó2FÇÊB6V∆«2∆ó7B"ê¢&˜w2“∑F&∆U≤&6V∆«2%’“ñbV6ÇV«6RF&∆U≤'&˜w2%–¢ñbÊ˜BÜó6ñÁ7FÊ6Rá&˜w2¬∆ó7BíÊB∆V‚á&˜w2í√“cBÊB∆¬Üó6ñÁ7FÊ6Rá"¬∆ó7BíÊB∆V‚á"í”“∆V‚áF&∆U≤&ÜVFW'2%“íf˜""ñ‚&˜w2íì†¢&ó6Rf«VTW'&˜"Ç&WfW'í&˜rÜ2ˆÊR6V∆¬W"ÜVFW""ê¢f˜"&˜rñ‚&˜w3†¢f˜"6V∆¬ñ‚&˜s†¢ñbÊ˜BÜó6ñÁ7FÊ6RÜ6V∆¬¬Fñ7BíÊBó6ñÁ7FÊ6RÜ6V∆¬ÊvWBÇ&∂Wí"í¬7G"íÊB6V∆≈≤&∂Wí%“ÊB6WBÜ6V∆¬í√“≤&∂Wí"¬'ñ6≤"¬'6˜'B"¬'6W"¬&Fób"¬'ñW2'“ì†¢&ó6Rf«VTW'&˜"Ç&6V∆¬ó2∂∂Wí¬ñ6≥Ú¬6˜'CÚ¬6WÚ¬FócÚ¬ñW3˜“"ê¢ñb&Fób"ñ‚6V∆¬ÊBáGóRÜ6V∆≈≤&Fób%“íÊ˜Bñ‚ÜñÁB¬f∆ˆBí˜"6V∆≈≤&Fób%“”“ì†¢&ó6Rf«VTW'&˜"Ç&Fóbó2ÊˆÁ¶W&ÚÁV÷&W""ê¢&WGW&‚7V0††¶FVb6˜W&6UˆÊ÷Rá7V3¢Áí¬FWáC¢Áíí”‚7G#†¢""%FÜRÊ÷RFÚ6≤f˜#¢44îí÷&∆Ê≤◊G&ñ÷÷VB¬∆˜vW"÷66VB¬ÊBFÜRvÜˆ∆RˆbóB◊W7B÷F6Ç7V5≤&Ê÷R%÷ÜGFW&‚&˜FÇóFÜˆ‚ÊB¶f67&óB&VBFÜR6÷Rì≤V«6RV◊Gí‚"" ¢f«VR“7G"áFWáBñbFWáBó2Ê˜BÊˆÊRV«6R""íÁ7G&óÇ"«E∆Â«%∆e«b"íÊ∆˜vW"Çí244îí&∆Ê∑2ˆÊ«ì¢¶f67&óBw2G&ñ“Çív˜V∆BFñffW ¢&WGW&‚f«VRñb&RÊgV∆∆÷F6Çá6˜W&6U˜7V2á7V2ï≤&Ê÷R%“¬f«VR¬&R‰44îííV«6R" ††¶FVb6˜W&6U˜W&¬á7V3¢Áí¬Ê÷S¢Áíí”‚7G#†¢""%FÜRˆÊRFG&W72Ê÷Ró2&VBg&ˆ“¬FÜRÊ÷RW&6VÁB÷VÊ6ˆFVB2VÊ6ˆFUU$î6ˆ◊ˆÊVÁBFˆW2ÜV◊Gíf˜"‚ñÁf∆ñBÊ÷Rí‚"" ¢6∆V‚“6˜W&6UˆÊ÷Rá7V2¬Ê÷Rê¢&WGW&‚6˜W&6U˜7V2á7V2ï≤'W&¬%“Á&W∆6RÇ'∂Ê÷W“"¬V˜FRÜ6∆V‚¬6fS“"rÇí¢"ííñb6∆V‚V«6R""22VÊ6ˆFUU$î6ˆ◊ˆÊVÁ@††¶FVb˜6˜W&6UˆvWBÜFF¢Áí¬FÉ¢7G"í”‚Áì†¢f˜"'Bñ‚FÇÁ7∆óBÇ"‚"ì†¢ñbÊ˜BÜó6ñÁ7FÊ6RÜFF¬Fñ7BíÊB'Bñ‚FFì†¢&ó6Rf«VTW'&˜"Ç&÷ó76ñÊr"≤FÇê¢FF“FF∑'E–¢&WGW&‚FF††¶FVb˜6˜W&6U˜66∆"áf«VS¢Áíí”‚7G#†¢ñbó6ñÁ7FÊ6Ráf«VR¬7G"ì†¢&WGW&‚f«VP¢ñbó6ñÁ7FÊ6Ráf«VR¬&ˆˆ¬ì†¢&WGW&‚'G'VR"ñbf«VRV«6R&f«6R ¢ñbf«VRó2ÊˆÊS†¢&WGW&‚" ¢ñbó6ñÁ7FÊ6Ráf«VR¬ñÁBì†¢&WGW&‚7G"áf«VRê¢ñbó6ñÁ7FÊ6Ráf«VR¬f∆ˆBì¢2vÜˆ∆R„&VG22FÜRñÁFVvW"¬2¶f67&óB&VG2ó@¢&WGW&‚7G"ÜñÁBáf«VRííñbf«VRÊó5ˆñÁFVvW"ÇíV«6R7G"áf«VRê¢&ó6Rf«VTW'&˜"Ç&Ê˜B66∆""ê††¶FVb˜6˜W&6UˆÁV÷&W"áf«VS¢Áíí”‚f∆ˆC†¢ñbó6ñÁ7FÊ6Ráf«VR¬&ˆˆ¬í˜"Ê˜Bó6ñÁ7FÊ6Ráf«VR¬ÜñÁB¬f∆ˆBíì†¢&ó6Rf«VTW'&˜"Ç&Ê˜BÁV÷&W""ê¢&WGW&‚f«VP††¶FVb˜6˜W&6Uˆ6V∆¬Ü6V∆√¢Fñ7E∑7G"¬Áï“¬6ˆÁFWáC¢Áíí”‚7G#†¢f«VR“˜6˜W&6UˆvWBÜ6ˆÁFWáB¬6V∆≈≤&∂Wí%“ê¢ñbó6ñÁ7FÊ6Ráf«VR¬∆ó7Bì†¢ñb'6˜'B"ñ‚6V∆√†¢f«VR“6˜'FVBáf«VR¬∂Wì÷∆÷&F&˜s¢˜6˜W&6UˆÁV÷&W"Ö˜6˜W&6UˆvWBá&˜r¬6V∆≈≤'6˜'B%“ííê¢&WGW&‚6V∆¬ÊvWBÇ'6W"¬"¬"íÊ¶ˆñ‚Ö˜6˜W&6U˜66∆"Ö˜6˜W&6UˆvWBá&˜r¬6V∆≈≤'ñ6≤%“íñb'ñ6≤"ñ‚6V∆¬V«6R&˜ríf˜"&˜rñ‚f«VRê¢ñb'ñW2"ñ‚6V∆√†¢ñbÊ˜Bó6ñÁ7FÊ6Ráf«VR¬&ˆˆ¬ì†¢&ó6Rf«VTW'&˜"Ç&Ê˜B&ˆˆ∆V‚"ê¢&WGW&‚6V∆≈≤'ñW2%“ñbf«VRV«6R" ¢ñb&Fób"ñ‚6V∆√†¢&W7V«B“˜6˜W&6UˆÁV÷&W"áf«VRíÚ6V∆≈≤&Fób%–¢&WGW&‚b'∑&W7V«C¢„g“"ñb&W7V«B”“ñÁBá&W7V«BíV«6R7G"á&W7V«Bê¢&WGW&‚˜6˜W&6U˜66∆"áf«VRê††¶FVb6˜W&6UˆWáG&7Bá7V3¢Áí¬6˜W&6S¢Áíí”‚Fñ7E∑7G"¬Áï”†¢""&∑FóF∆R¬F&∆W3¢∑∂ÜVFW'2¬&˜w7’◊÷g&ˆ“•4Ù‚FWáBÜ˜"‚ˆ&¶V7BíFá&˜VvÇ7V6≤f«VTW'&˜"6ó2vÜBv2w&ˆÊr‚"" ¢7V2“6˜W&6U˜7V2á7V2ê¢FF“6˜W&6P¢ñbó6ñÁ7FÊ6Rá6˜W&6R¬7G"ì†¢∆ñ÷óB“7V2ÊvWBÇ&∆ñ÷óB"¬4ıU$4UÙƒî‘ïBê¢ñb∆V‚á6˜W&6RÊVÊ6ˆFRÇ'WFb”Ç"íí‚∆ñ÷óC†¢&ó6Rf«VTW'&˜"Üb'6˜W&6RWÜ6VVG2∂∆ñ÷óG“'óFW2"ê¢G'ì†¢FF“ß6ˆ‚Ê∆ˆG2á6˜W&6Rê¢WÜ6WBÖf«VTW'&˜"¬&V7W'6ñˆ‰W'&˜"ì¢2FÜˆ∆ˆvñ6∆«íFVWFˆ7V÷VÁBó2&VgW6VB∆ñ∂RÁíÊˆ‚‘•4Ù‡¢&ó6Rf«VTW'&˜"Ç'6˜W&6Ró2Ê˜B•4Ù‚"íg&ˆ“ÊˆÊP¢G'ì†¢FóF∆R“ı4ıU$4Uıƒ4TÑÙƒDU"Á7V"Ü∆÷&F”¢˜6˜W&6U˜66∆"Ö˜6˜W&6UˆvWBÜFF¬“Êw&˜WÉííí¬7V5≤'FóF∆R%“ê¢F&∆W2“µ–¢f˜"F&∆Rñ‚7V5≤'F&∆W2%”†¢ñb&V6Ç"ñ‚F&∆S†¢óFV◊2“˜6˜W&6UˆvWBÜFF¬F&∆U≤&V6Ç%“ê¢ñbÊ˜Bó6ñÁ7FÊ6RÜóFV◊2¬∆ó7Bì†¢&ó6Rf«VTW'&˜"Ç&Ê˜B∆ó7B"ê¢ñb'6˜'B"ñ‚F&∆S†¢óFV◊2“6˜'FVBÜóFV◊2¬∂Wì÷∆÷&F&˜s¢˜6˜W&6UˆÁV÷&W"Ö˜6˜W&6UˆvWBá&˜r¬F&∆U≤'6˜'B%“ííê¢&˜w2“µµ˜6˜W&6Uˆ6V∆¬Ü6V∆¬¬óFV“íf˜"6V∆¬ñ‚F&∆U≤&6V∆«2%’“f˜"óFV“ñ‚óFV◊5–¢V«6S†¢&˜w2“µµ˜6˜W&6Uˆ6V∆¬Ü6V∆¬¬FFíf˜"6V∆¬ñ‚&˜u“f˜"&˜rñ‚F&∆U≤'&˜w2%’–¢F&∆W2ÊVÊBá≤&ÜVFW'2#¢∆ó7BáF&∆U≤&ÜVFW'2%“í¬'&˜w2#¢&˜w7“ê¢WÜ6WBÖf«VTW'&˜"¬GóTW'&˜"¬&V7W'6ñˆ‰W'&˜"ì†¢&ó6Rf«VTW'&˜"á7V2ÊvWBÇ&W'&˜""í˜"&Ê˜BFÜRWáV7FVB&W7ˆÁ6R"íg&ˆ“ÊˆÊP¢&WGW&‚≤'FóF∆R#¢FóF∆R¬'F&∆W2#¢F&∆W7–††¶FVb6˜W&6U˜ÊV≈ˆáF÷¬á7V3¢Áí¬¢¬ÜVFñÊuˆ∆WfV√¢ñÁB“"í”‚7G#†¢""%FÜRÊV¬6˜W&6RÊß6&ñÊG3¢fWF6Ç6∑2ˆÊRFG&W72ˆÊ6R¬˜V‚6Ü˜w2óB¬ÊB7FVB•4Ù‚ó2&VBvóFÇÊÚÊWGv˜&≤‚FÜR7V2&ñFW2ñ‚‚GG&ñ'WFR‚"" ¢7V2“6˜W&6U˜7V2á7V2ê¢∆WfV¬“ÜVFñÊuˆ∆WfV¬ñbGóRÜÜVFñÊuˆ∆WfV¬íó2ñÁBÊB√“ÜVFñÊuˆ∆WfV¬√“bV«6R ¢ñB“7V5≤&ñB%–¢FF“ˆGG%ˆß6ˆ‚á7V2ê¢&WGW&‚Übs«6V7Fñˆ‚6∆73“'Ví◊ÊV¬Ví◊6˜W&6R"ñC“'6˜W&6R◊∑ñG“"FF◊Ví◊6˜W&6RFF◊6˜W&6R◊7V3“'∂FF“#‚p¢bs∆á∂∆WfV«”Á∂W66Rá7V2ÊvWBÇ&ÜVFñÊr"í˜"7V5≤&∆&V¬%“ó”¬ˆá∂∆WfV«”‚p¢≤Übs«6∆73“'Ví÷◊WFVB#Á∂W66Rá7V5≤&Ê˜FR%“ó”¬˜‚rñb7V2ÊvWBÇ&Ê˜FR"íV«6R""ê¢≤bs∆∆&V¬f˜#“'∑ñG“÷Ê÷R#Á∂W66Rá7V5≤&∆&V¬%“ó”¬ˆ∆&V√„∆Fób6∆73“'Ví◊6˜W&6R◊&˜r#‚p¢bs∆ñÁWB6∆73“'Ví÷ñÁWB"ñC“'∑ñG“÷Ê÷R"FF◊6˜W&6R÷Ê÷R∆6VÜˆ∆FW#“'∂W66Rá7V2ÊvWBÇ'∆6VÜˆ∆FW""¬""í¬V˜FS’G'VRó“"WFˆ6ˆ◊∆WFS“&ˆfb#‚p¢s∆'WGFˆ‚6∆73“'Ví÷'WGFˆ‚"GóS“&'WGFˆ‚"FF◊6˜W&6R÷fWF6É‰fWF6É¬ˆ'WGFˆ„‚p¢s∆'WGFˆ‚6∆73“'Ví÷'WGFˆ‚"GóS“&'WGFˆ‚"FF◊6˜W&6R÷˜V„‰˜V‚•4Ù„¬ˆ'WGFˆ„„¬ˆFóc‚p¢bs∆∆&V¬f˜#“'∑ñG“◊FWáB#Â7FVB•4Ù„¬ˆ∆&V√„«FWáF&V6∆73“'Ví÷ñÁWB"ñC“'∑ñG“◊FWáB"FF◊6˜W&6R◊FWáB&˜w3“#Ç#„¬˜FWáF&V‚p¢s∆'WGFˆ‚6∆73“'Ví÷'WGFˆ‚"GóS“&'WGFˆ‚"FF◊6˜W&6R÷WáG&7C‰WáG&7C¬ˆ'WGFˆ„‚p¢s«6∆73“'Ví÷◊WFVB"&ˆ∆S“'7FGW2"&ñ÷∆ófS“'ˆ∆óFR"FF◊6˜W&6R◊7FGW3„¬˜‚p¢s«6∆73“'Ví◊6˜W&6R÷W'&˜""&ˆ∆S“&∆W'B"FF◊6˜W&6R÷W'&˜"ÜñFFV„„¬˜„«&R6∆73“'Ví÷˜WGWB"FF◊6˜W&6R÷˜WGWBÜñFFV„„¬˜&S„¬˜6V7Fñˆ„‚rê††•Ù555≤'6˜W&6RÊ772%““Ç$∆ñW"6ˆ◊ˆÊVÁG7≤ÁVí◊6˜W&6R∆&V«∂Fó7∆ì¶&∆ˆ6≥∂÷&vñ„£áÇGá“ÁVí◊6˜W&6R◊&˜w∂Fó7∆ì¶f∆WÉ∂f∆WÇ◊w&ßw&∂∆ñv‚÷óFV◊3¶6VÁFW#∂v£áá“ ¢"ÁVí◊6˜W&6R◊&˜rÁVí÷ñÁWG∂f∆WÉ£ì'É∂÷ñ‚◊vñGFÉ£“ÁVí◊6˜W&6SÁFWáF&VÁVí÷ñÁWG∑vñGFÉ£S∂&˜Ç◊6ó¶ñÊs¶&˜&FW"÷&˜É∂÷&vñ‚÷&˜GFˆ”£áá“ ¢"ÁVí◊6˜W&6R÷W'&˜'∂÷&vñ„£áÇ∂6ˆ∆˜#ßf"Ç“◊Ví÷FÊvW"ì∂fˆÁB◊vVñváC£c∂˜fW&f∆˜r◊w&¶ÁóvÜW&W“ÁVí◊6˜W&6R÷W'&˜%∂ÜñFFVÂ“¬ÁVí◊6˜W&6RÁVí÷˜WGWE∂ÜñFFVÂ◊∂Fó7∆ì¶ÊˆÊW◊“"ê†•Ù•5≤'6˜W&6RÊß2%““""""Ú¢¢5t"6˜W&6S¢&VBÊ÷RÜˆÊRtUBW"&W72¬ÊWfW"&WG&ñVBí˜"•4Ù‚ñ˜R7FVB¬Fá&˜VvÇ6ˆÁ7V÷W"w2FV6∆&FófR7V2¬ñ‚FÜRvR‚Ê˜FÜñÊró27F˜&VB‚óFÜˆ‚áó6óñÁvV&ˆÚÁ6˜W&6UÚ¢íWáG&7G3≤÷&∂F˜v‚F&∆W2&R÷&∂F˜v‚ÁF&∆Rw2¬ÊBFÜó2◊W7Bw&VR‚¢¢ÜgVÊ7Fñˆ‚á&ˆ˜B∆f7F˜'íó∞¢6ˆÁ7Bì÷f7F˜'íÇì∞¢ñbáGóVˆb÷ˆGV∆S””“vˆ&¶V7Brbb÷ˆGV∆RÊWá˜'G2í÷ˆGV∆RÊWá˜'G3÷ì∞¢V«6R∑&ˆ˜BÁ7v%6˜W&6S÷ì≤ñbá&ˆ˜BÊFˆ7V÷VÁBó∂6ˆÁ7B7F'C“Çì”ÊíÊ&ñÊE6˜W&6W2á&ˆ˜Bì∂ñbá&ˆ˜BÊFˆ7V÷VÁBÁ&VGï7FFS””“v∆ˆFñÊrró&ˆ˜BÊFˆ7V÷VÁBÊFDWfVÁD∆ó7FVÊW"ÇtDÙ‘6ˆÁFVÁD∆ˆFVBr«7F'B«∂ˆÊ6SßG'VW“ì∂V«6R7F'BÇì∑◊–ß“íáGóVˆbv∆ˆ&≈FÜó3””“wVÊFVfñÊVBs˜FÜó3¶v∆ˆ&≈FÜó2∆gVÊ7Fñˆ‚Çó∞¢wW6R7G&ñ7Bs∞¢6ˆÁ7Bƒî‘ïC”"£#B£#B∆fñ√÷””Á∑Fá&˜rW'&˜"Ü“ì∑”∞¢6ˆÁ7B'óFW3◊C”ÁGóVˆbFWáDVÊ6ˆFW#””“vgVÊ7Fñˆ‚sˆÊWrFWáDVÊ6ˆFW"ÇíÊVÊ6ˆFRáBíÊ∆VÊwFÉßBÊ∆VÊwFÉ∞¢gVÊ7Fñˆ‚6˜W&6TÊ÷Rá7V2«FWáBó∂6ˆÁ7BC’7G&ñÊráFWáCÛÚrríÁ&W∆6RÇıÂ≤«E∆Â«%∆e«e“∑≈≤«E∆Â«%∆e«e“≤Bˆr¬rríÁFÙ∆˜vW$66RÇì∑&WGW&‚ÊWr&VtWáÇu‚ÉÛ¢r∑7V2ÊÊ÷R≤ríBríÁFW7BáBì˜C¢rs∑–¢gVÊ7Fñˆ‚6˜W&6UW&¬á7V2∆Ê÷Ró∂6ˆÁ7B„◊6˜W&6TÊ÷Rá7V2∆Ê÷Rì∑&WGW&‚„˜7V2ÁW&¬Á&W∆6RÇw∂Ê÷W“r¬Çì”ÊVÊ6ˆFUU$î6ˆ◊ˆÊVÁBÜ‚íì¢rs∑–¢6ˆÁ7BvWC“ÜFF«FÇì”Á∂f˜"Ü6ˆÁ7B'BˆbFÇÁ7∆óBÇr‚ríó∂ñbÜFF”÷ÁV∆¬bgGóVˆbFF””“vˆ&¶V7Brbb'&íÊó4'&íÜFFíbdˆ&¶V7BÁ&˜F˜GóRÊÜ4˜vÂ&˜W'GíÊ6∆¬ÜFF«'BíñFF÷FF∑'E”∂V«6Rfñ¬Çv÷ó76ñÊrr∑FÇì∑◊&WGW&‚FF∑”∞¢6ˆÁ7B66∆#◊c”Á∂ñbáGóVˆbc””“w7G&ñÊrró&WGW&‚c∂ñbáGóVˆbc””“v&ˆˆ∆V‚ró&WGW&‚cÚwG'VRs¢vf«6Rs∂ñbác””÷ÁV∆¬ó&WGW&‚rs∂ñbáGóVˆbc””“vÁV÷&W"ró&WGW&‚7G&ñÊrábì∑&WGW&‚fñ¬ÇvÊ˜B66∆"rì∑”∞¢6ˆÁ7BÁV÷&W#◊c”ÁGóVˆbc””“vÁV÷&W"s˜c¶fñ¬ÇvÊ˜BÁV÷&W"rì∞¢gVÊ7Fñˆ‚6V∆¬Ü2∆7GÇó∞¢∆WBc÷vWBÜ7GÇ∆2Ê∂Wíì∞¢ñbÑ'&íÊó4'&íábíó∂ñbÇw6˜'Brñ‚2óc◊bÁ6∆ñ6RÇíÁ6˜'BÇÜ∆"ì”ÊÁV÷&W"ÜvWBÜ∆2Á6˜'Bíí÷ÁV÷&W"ÜvWBÜ"∆2Á6˜'Bííì∑&WGW&‚bÊ÷á#”Á66∆"Çwñ6≤rñ‚3ˆvWBá"∆2Áñ6≤ìß"ííÊ¶ˆñ‚Çw6Wrñ‚3ˆ2Á6W¢r¬rì∑–¢ñbÇwñW2rñ‚2ó∂ñbáGóVˆbb”“v&ˆˆ∆V‚rñfñ¬ÇvÊ˜B&ˆˆ∆V‚rì∑&WGW&‚cˆ2ÁñW3¢rs∑–¢ñbÇvFóbrñ‚2ó∂6ˆÁ7B#÷ÁV÷&W"ábíˆ2ÊFóc∑&WGW&‚ÁV÷&W"Êó4ñÁFVvW"á"ì˜"ÁFÙfóÜVBÉì•7G&ñÊrá"ì∑–¢&WGW&‚66∆"ábì∞¢–¢gVÊ7Fñˆ‚6˜W&6TWáG&7Bá7V2∆ñÁWBó∞¢∆WBFF÷ñÁWC∂6ˆÁ7B∆ñ÷óC◊7V2Ê∆ñ÷óG«ƒƒî‘ïC∞¢ñbáGóVˆbñÁWC””“w7G&ñÊrró∞¢ñbÜ'óFW2ÜñÁWBìÊ∆ñ÷óBñfñ¬Çw6˜W&6RWÜ6VVG2r∂∆ñ÷óB≤r'óFW2rì∞¢G'ó∂FF‘•4Ù‚Á'6RÜñÁWBì∑÷6F6á∂fñ¬Çw6˜W&6Ró2Ê˜B•4Ù‚rì∑–¢–¢G'ó∞¢6ˆÁ7BFóF∆S◊7V2ÁFóF∆RÁ&W∆6RÇı«≤Ö∂◊£”ïÚÂ“≤ï«“ˆr¬Ü“∆≤ì”Á66∆"ÜvWBÜFF∆≤ííì∞¢6ˆÁ7BF&∆W3◊7V2ÁF&∆W2Ê÷áC”Á∞¢∆WB&˜w3∞¢ñbáBÊV6Çó∂∆WBóFV◊3÷vWBÜFF«BÊV6Çì∂ñbÇ'&íÊó4'&íÜóFV◊2íñfñ¬ÇvÊ˜B∆ó7Brì∂ñbÇw6˜'Brñ‚BñóFV◊3÷óFV◊2Á6∆ñ6RÇíÁ6˜'BÇÜ∆"ì”ÊÁV÷&W"ÜvWBÜ«BÁ6˜'Bíí÷ÁV÷&W"ÜvWBÜ"«BÁ6˜'Bííì∑&˜w3÷óFV◊2Ê÷Üì”ÁBÊ6V∆«2Ê÷Ü3”Ê6V∆¬Ü2∆íííì∑–¢V«6R&˜w3◊BÁ&˜w2Ê÷á#”Á"Ê÷Ü3”Ê6V∆¬Ü2∆FFííì∞¢&WGW&‚∂ÜVFW'3ßBÊÜVFW'2Á6∆ñ6RÇí«&˜w7”∞¢“ì∞¢&WGW&‚∑FóF∆R«F&∆W7”∞¢÷6F6á∂fñ¬á7V2ÊW'&˜'«¬vÊ˜BFÜRWáV7FVB&W7ˆÁ6Rrì∑–¢–¢6ˆÁ7BW63◊3”Â7G&ñÊrá2íÁ&W∆6RÇı≈¬ˆr¬u≈≈≈¬ríÁ&W∆6RÇı«¬ˆr¬u≈«¬ríÁ&W∆6RÇı∆‚ˆr¬s∆'#‚rì≤ÚÚ÷&∂F˜v‚ÁF&∆Rw26V∆¬W66P¢gVÊ7Fñˆ‚6˜W&6T÷&∂F˜v‚áÇó∞¢&WGW&‚r2rµ7G&ñÊráÇÁFóF∆RíÁ&W∆6RÇıµ«%∆Â“ˆr¬rrí≤u∆Â∆‚r∑ÇÁF&∆W2Ê÷áC”‚w¬r∑BÊÜVFW'2Ê÷ÜW62íÊ¶ˆñ‚Çr¬rí≤r≈∆Á¬r∑BÊÜVFW'2Ê÷ÇÇì”‚r“““ríÊ¶ˆñ‚Çr¬rí≤r≈∆‚r∑BÁ&˜w2Ê÷á#”‚w¬r∑"Ê÷ÜW62íÊ¶ˆñ‚Çr¬rí≤r≈∆‚ríÊ¶ˆñ‚ÇrrííÊ¶ˆñ‚Çu∆‚rì∞¢–¢gVÊ7Fñˆ‚∆ˆE6˜W&6Rá7V2∆Ê÷R∆fWF6Ññ◊¬ó∞¢6ˆÁ7BW&√◊6˜W&6UW&¬á7V2∆Ê÷Rì∞¢ñbÇW&¬ó&WGW&‚&ˆ÷ó6RÁ&W6ˆ«fRá∂ˆ≥¶f«6R∆W'&˜#ß7V2Ê÷ó76ñÊw«¬tVÁFW"f∆ñBÊ÷R‚w“ì∞¢&WGW&‚&ˆ÷ó6RÁ&W6ˆ«fRÇíÁFÜV‚ÇÇì”ÊfWF6Ññ◊¬áW&¬«∂ÜVFW'3ß¥66WC¢v∆ñ6Fñˆ‚ˆß6ˆ‚w“«&VFó&V7C¢vW'&˜"r∆7&VFVÁFñ«3¢vˆ÷óBr«&VfW'&W%ˆ∆ñ7ì¢vÊÚ◊&VfW'&W"w“ííÁFÜV‚á#”Á∞¢ñbá"Á7FGW3”””CBó&WGW&‚∂ˆ≥¶f«6R∆W'&˜#¢vÊ˜Bf˜VÊC¢r∑6˜W&6TÊ÷Rá7V2∆Ê÷Ró”∞¢ñbÇ"Êˆ≤ó&WGW&‚∂ˆ≥¶f«6R∆W'&˜#¢tÖEEr∑"Á7FGW7”∞¢&WGW&‚"ÁFWáBÇíÁFÜV‚áC”Á∑G'ó∑&WGW&‚∂ˆ≥ßG'VR∆WáG&7Cß6˜W&6TWáG&7Bá7V2«Bó”∑÷6F6ÇÜRó∑&WGW&‚∂ˆ≥¶f«6R∆W'&˜#¶RÊ÷W76vW”∑◊“ì∞¢“íÊ6F6ÇÜS”‚á∂ˆ≥¶f«6R∆W'&˜#¢v6˜V∆BÊ˜BfWF6ÇÇr≤ÇÜRbfRÊ÷W76vRó«¬vÊWGv˜&≤W'&˜"rí≤rí‚˜V‚FÜR•4Ù‚¬6˜íóBÊB7FRóB&V∆˜rñÁ7FVB‚w“íì∞¢–¢6ˆÁ7BÜÊF∆W3÷ÊWrvV¥÷Çì∞¢gVÊ7Fñˆ‚&ñÊE6˜W&6RáÊV¬«∑vñÊF˜sßvñ„÷v∆ˆ&≈FÜó2ÁvñÊF˜r∆fWF6É¶fWF6Ññ◊«”◊∑“ó∞¢ñbÜÜÊF∆W2ÊÜ2áÊV¬íó&WGW&‚ÜÊF∆W2ÊvWBáÊV¬ì∞¢6ˆÁ7B7V3‘•4Ù‚Á'6RáÊV¬ÊvWDGG&ñ'WFRÇvFF◊6˜W&6R◊7V2ríì∞¢6ˆÁ7B÷„”ÁÊV¬ÁVW'ï6V∆V7F˜"Çu∂FF◊6˜W&6R“r∂‚≤u“rì∞¢6ˆÁ7BV«3◊∂Ê÷SßÇvÊ÷Rrí∆fWF6ÉßÇvfWF6Çrí∆˜V„ßÇv˜V‚rí«FWáCßÇwFWáBrí∆WáG&7CßÇvWáG&7Brí«7FGW3ßÇw7FGW2rí∆W'&˜#ßÇvW'&˜"rí∆˜WGWCßÇv˜WGWBró”∞¢6ˆÁ7B6VÊC÷fWF6Ññ◊««¬ávñ‚bgGóVˆbvñ‚ÊfWF6É””“vgVÊ7Fñˆ‚s˜vñ‚ÊfWF6ÇÊ&ñÊBávñ‚ì¶ÁV∆¬ì∞¢6ˆÁ7B6Ü˜s“á&W7V«B∆˜&ñvñ‚ì”Á∞¢V«2ÊW'&˜"ÊÜñFFV„◊&W7V«BÊˆ≥∂V«2Ê˜WGWBÊÜñFFV„“&W7V«BÊˆ≥∞¢V«2ÊW'&˜"ÁFWáD6ˆÁFVÁC◊&W7V«BÊˆ≥Úrsß&W7V«BÊW'&˜#∞¢V«2Ê˜WGWBÁFWáD6ˆÁFVÁC◊&W7V«BÊˆ≥˜6˜W&6T÷&∂F˜v‚á&W7V«BÊWáG&7Bì¢rs∞¢V«2Á7FGW2ÁFWáD6ˆÁFVÁC◊&W7V«BÊˆ≥˜&W7V«BÊWáG&7BÁFóF∆R≤r(	Br∂˜&ñvñ„¢rs∞¢&WGW&‚&W7V«C∞¢”∞¢V«2Ê˜V‚ÊFDWfVÁD∆ó7FVÊW"Çv6∆ñ6≤r¬Çì”Á∞¢6ˆÁ7BW&√◊6˜W&6UW&¬á7V2∆V«2ÊÊ÷RÁf«VRì∞¢ñbÇW&¬ó&WGW&‚6Ü˜rá∂ˆ≥¶f«6R∆W'&˜#ß7V2Ê÷ó76ñÊw«¬tVÁFW"f∆ñBÊ÷R‚w“ì∞¢vñ‚Ê˜V‚áW&¬¬uˆ&∆Ê≤r¬vÊˆ˜VÊW"∆Ê˜&VfW'&W"rì∂V«2Á7FGW2ÁFWáD6ˆÁFVÁC“t˜VÊVBr∑W&¬≤r(	B6˜íóG2•4Ù‚ÊB7FRóB&V∆˜r‚s∑&WGW&‚ÁV∆√∞¢“ì∞¢V«2ÊfWF6ÇÊFDWfVÁD∆ó7FVÊW"Çv6∆ñ6≤r¬Çì”Á∞¢ñbÇ6VÊBó&WGW&‚6Ü˜rá∂ˆ≥¶f«6R∆W'&˜#¢vfWF6Çó2Ê˜Bfñ∆&∆S≤7FRFÜR•4Ù‚ñÁ7FVBw“ì∞¢ñbÜV«2ÊfWF6ÇÊFó6&∆VBó&WGW&‚ÁV∆√∞¢V«2ÊfWF6ÇÊFó6&∆VC◊G'VS∂V«2Á7FGW2ÁFWáD6ˆÁFVÁC“tfWF6ÜñÊu«S##bs∞¢&WGW&‚∆ˆE6˜W&6Rá7V2∆V«2ÊÊ÷RÁf«VR«6VÊBíÁFÜV‚á#”Á∂V«2ÊfWF6ÇÊFó6&∆VC÷f«6S∑&WGW&‚6Ü˜rá"¬vfWF6ÜVBrì∑“ì∞¢“ì∞¢V«2ÊWáG&7BÊFDWfVÁD∆ó7FVÊW"Çv6∆ñ6≤r¬Çì”Á∞¢6ˆÁ7BFWáC’7G&ñÊrÜV«2ÁFWáBÁf«VW«¬rríÁG&ñ“Çì∞¢∆WB&W7V«C∞¢ñbÇFWáBó&W7V«C◊∂ˆ≥¶f«6R∆W'&˜#¢u7FRFÜR•4Ù‚fó'7B‚w”∞¢V«6RG'ó∑&W7V«C◊∂ˆ≥ßG'VR∆WáG&7Cß6˜W&6TWáG&7Bá7V2«FWáBó”∑÷6F6ÇÜRó∑&W7V«C◊∂ˆ≥¶f«6R∆W'&˜#¶RÊ÷W76vW”∑–¢&WGW&‚6Ü˜rá&W7V«B¬vg&ˆ“7FVB•4Ù‚rì∞¢“ì∞¢6ˆÁ7BÜÊF∆S◊∑7V2«6Ü˜w”∂ÜÊF∆W2Á6WBáÊV¬∆ÜÊF∆Rì∑&WGW&‚ÜÊF∆S∞¢–¢gVÊ7Fñˆ‚&ñÊE6˜W&6W2ávñ‚ó∑&WGW&‚≤‚‚Ávñ‚ÊFˆ7V÷VÁBÁVW'ï6V∆V7F˜$∆¬Çu∂FF◊Ví◊6˜W&6U“rï“Ê÷á”Ê&ñÊE6˜W&6Rá«∑vñÊF˜sßvñÁ“íì∑–¢&WGW&‚∑6˜W&6TÊ÷R«6˜W&6UW&¬«6˜W&6TWáG&7B«6˜W&6T÷&∂F˜v‚∆∆ˆE6˜W&6R∆&ñÊE6˜W&6R∆&ñÊE6˜W&6W7”∞ß“ì∞¢"" ††††††††††††††††††††¢26÷∆¬7FÊF∆ˆÊR'&˜w6W"÷ˆGV∆Rf˜"ÜVF÷6ˆÁ7V÷W'2FÜBFÚÊ˜BÊVVBFÜRVFóF˜"‡•Ù•5≤&ÜVF÷÷6ˆ∆˜"Êß2%““&6ˆÁ7BÜVF÷FVfV«E∆WGFS’ıı5ETDîııƒUEDUıÛµ∆‚"≤"""&Wá˜'BgVÊ7Fñˆ‚ÜVF÷6ˆ∆˜"áb∆∆Ú∆Üí∆∆WfV«3”«∆WGFS÷ÜVF÷FVfV«E∆WGFRó∞¢ñbÇ'&íÊó4'&íá∆WGFRó««∆WGFRÊ∆VÊwFÉ√'««∆WGFRÊ∆VÊwFÉ„#Sg«¿¢≤‚‚Á∆WGFU“Á6ˆ÷Rá7F˜”ÁGóVˆb7F˜”“'7G&ñÊr'««7F˜Ê∆VÊwFÇ””w«¬ı‚5≥”ñ÷e◊≥g“BˆíÁFW7Bá7F˜ííóFá&˜rÊWrGóTW'&˜"Ç.òXﬁàõ.8æ8Û.8	√#SnXæ8‚5%$tt$"8Œ[¯^äh8~8í"ì∞¢ñbác””÷ÁV∆¬ó&WGW&‚&ÊˆÊR#∞¢ñbÇ∑b∆∆Ú∆Üï“ÊWfW'íÑÁV÷&W"Êó4fñÊóFRó«∆∆ÛÊÜó«¬ÁV÷&W"Êó4ñÁFVvW"Ü∆WfV«2ó«¬Ü∆WfV«2””bbÜ∆WfV«3√'«∆∆WfV«3„#SbííóFá&˜rÊWrGóTW'&˜"Ç.àõ.8Óz¯NYª.8Ó8˛8˛jÎ^ô®Ói[8ŒKàﬁj⁄>8~8í"ì∞¢∆WBC÷Üì””÷∆ÛÛ„S§÷FÇÊ÷ÇÉƒ÷FÇÊ÷ñ‚É¬áb÷∆ÚíÚÜÜí÷∆Úííì∂ñbÜ∆WfV«2óC‘÷FÇÁ&˜VÊBáB¢Ü∆WfV«2”ííÚÜ∆WfV«2”ì∞¢6ˆÁ7B◊B¢á∆WGFRÊ∆VÊwFÇ”í∆ì‘÷FÇÊ÷ñ‚á∆WGFRÊ∆VÊwFÇ”"ƒ÷FÇÊf∆ˆ˜"áíí∆◊∆WGFU∂ï“Ê÷F6ÇÇı«u«rˆríÊ÷áÉ”Á'6TñÁBáÇ√bíí∆#◊∆WGFU∂í≥“Ê÷F6ÇÇı«u«rˆríÊ÷áÉ”Á'6TñÁBáÇ√bíì∞¢&WGW&‚"2"∂Ê÷ÇáÇ∆¢ì”‰÷FÇÁ&˜VÊBáÇ≤Ü%∂•“◊Çí¢á÷íííÁFı7G&ñÊrÉbíÁE7F'BÉ"¬#"ííÊ¶ˆñ‚Ç""íÁFıWW$66RÇó–¢"" ††¢2	˘˙bFÜRóÜV¬w&ñBf˜"vRÑó&ˆÊ÷FRw2'&˜w6W"Fˆˆ«2ì¢FÜRgVÊ7FñˆÁ2ˆbóÜV≈ˆw&ñEÚ¢ÊB&6ScEˆ∆VÊwFÇ¬FÜR6÷Rf«VW2‡•Ù•5≤'óÜV¬÷w&ñBÊß2%““"Ú¢5t"óÜV¬÷w&ñC¢F˜B÷'Bw&ñB6ÜV6∂VB¬&W6ó¶VB¬G&v‚25drÊBFW67&ñ&VBf˜"‰s≤&6ScB∆VÊwFÉ≤‰r6áVÊ∑2‚ó6óñÁvV&ˆÚÁíáóÜV≈ˆw&ñEÚ¢¬&6ScEˆ∆VÊwFÇíó2FÜR&VfW&VÊ6S≤FÜó2◊W7Bw&VR‚¢ı∆‚"≤&Wá˜'B6ˆÁ7BïÑT≈Ùu$îEı44ÑT‘’ııïÑT≈Ùu$îEı44ÑT‘ıÛµ∆‚"≤"""&Wá˜'BgVÊ7Fñˆ‚óÜVƒw&ñEf∆ñFFRáf«VRó∞¢6ˆÁ7Bs‘•4Ù‚Á'6RÑ•4Ù‚Á7G&ñÊvñgíáf«VRíì∞¢ñbÇw««GóVˆbr”“&ˆ&¶V7B'«ƒ'&íÊó4'&íÜró«∆rÁ66ÜV÷”’ïÑT≈Ùu$îEı44ÑT‘«¬∂rÁvñGFÇ∆rÊÜVñváE“ÊWfW'íÜ„”‰ÁV÷&W"Êó4ñÁFVvW"Ü‚íbf„„”bf„√”#SbíóFá&˜rÊWrW'&˜"Ç.8+8:Æ88>88û8Û8	√#Sn8+æ8:æ˚»˛ãÎÆ8~8û8""ì∞¢ñbÇ'&íÊó4'&íÜrÊ6ˆ∆˜'2ó«¬rÊ6ˆ∆˜'2Ê∆VÊwFá«∆rÊ6ˆ∆˜'2Ê∆VÊwFÉ„cSS3g«∆rÊ6ˆ∆˜'2Á6ˆ÷RÜ3”ÁGóVˆb2”“'7G&ñÊr'«¬ı‚5≥”ñ÷e◊≥á“BˆíÁFW7BÜ2ííóFá&˜rÊWrW'&˜"Ç.àõ.äé8Ú5%$tt$$8~h»~ZÈÆ8~8n8˛88^8N8""ì∞¢ñbÇ'&íÊó4'&íÜrÁóÜV«2ó«∆rÁóÜV«2Ê∆VÊwFÇ”÷rÊÜVñváG«∆rÁóÜV«2Á6ˆ÷Rá#”‚'&íÊó4'&íá"ó««"Ê∆VÊwFÇ”÷rÁvñGFá««"Á6ˆ÷RÜì”‚ÁV÷&W"Êó4ñÁFVvW"Üíó«∆ì√«∆ì„÷rÊ6ˆ∆˜'2Ê∆VÊwFÇííóFá&˜rÊWrW'&˜"Ç.àõ.yZÆX˚~8Ó8˛8˛äŒXâ~8ÓZ˚ék9^8ŒKàﬁj⁄>8~8û8""ì∞¢&WGW&‚w–¶Wá˜'BgVÊ7Fñˆ‚óÜVƒw&ñE&W6ó¶Ráf«VR«vñGFÇ∆ÜVñváBó∞¢6ˆÁ7Bs◊óÜVƒw&ñEf∆ñFFRáf«VRì∞¢ñbÇ∑vñGFÇ∆ÜVñváE“ÊWfW'íÜ„”‰ÁV÷&W"Êó4ñÁFVvW"Ü‚íbf„„”bf„√”#SbíóFá&˜rÊWrW'&˜"Ç.[ò^8;æöπé8^8Û8	√#Sn8Ói[Ni[8~8û8""ì∞¢6ˆÁ7BóÜV«3‘'&íÊg&ˆ“á∂∆VÊwFÉ¶ÜVñváG“¬ÖÚ«íì”‰'&íÊg&ˆ“á∂∆VÊwFÉßvñGFá“¬ÖÚ«Çì”ÊrÁóÜV«5¥÷FÇÊ÷ñ‚ÜrÊÜVñváB”ƒ÷FÇÊf∆ˆ˜"ÇÇáí≥„Rí¶rÊÜVñváBíˆÜVñváBíï’¥÷FÇÊ÷ñ‚ÜrÁvñGFÇ”ƒ÷FÇÊf∆ˆ˜"ÇÇáÇ≥„Rí¶rÁvñGFÇí˜vñGFÇíï“íì∞¢&WGW&Á≤‚‚Êr«vñGFÇ∆ÜVñváB«óÜV«2«&W6◊∆ñÊs¢&ÊV&W7B'◊–¶Wá˜'BgVÊ7Fñˆ‚óÜVƒw&ñE7fráf«VR«66∆S”ó∞¢6ˆÁ7Bs◊óÜVƒw&ñEf∆ñFFRáf«VRì∞¢ñbÇÁV÷&W"Êó4ñÁFVvW"á66∆Ró««66∆S√««66∆S„bóFá&˜rÊWrW'&˜"Ç.XﬁxË~8Û8	√n8~8û8""ì∞¢6ˆÁ7B6V∆«3’µ”∞¢rÁóÜV«2Êf˜$V6ÇÇá&˜r«íì”Á&˜rÊf˜$V6ÇÇÜí«Çì”Á∂6ˆÁ7B3÷rÊ6ˆ∆˜'5∂ï“∆◊'6TñÁBÜ2Á6∆ñ6RÉrí√bíÛ#SS∂ñbÜñ6V∆«2ÁW6ÇÜ«&V7BÉ“"G∑á“"ì“"G∑ó“"vñGFÉ“#"ÜVñváC“#"fñ∆√“"G∂2Á6∆ñ6RÉ√ró“"fñ∆¬÷˜6óGì“"G∂“"ÛÊó“íì∞¢&WGW&Ê«7frÜ÷∆Á3“&áGG¢Ú˜wwrÁs2Ê˜&rÛ#˜7fr"vñGFÉ“"G∂rÁvñGFÇß66∆W“"ÜVñváC“"G∂rÊÜVñváBß66∆W“"fñWt&˜É“#G∂rÁvñGFá“G∂rÊÜVñváG“"6ÜR◊&VÊFW&ñÊs“&7&ó7VFvW2#‚G∂6V∆«2Ê¶ˆñ‚Ç""ó”¬˜7fsÊ–¶Wá˜'BgVÊ7Fñˆ‚óÜVƒw&ñE$t$áf«VR«66∆S”«66Ê∆ñÊW3÷f«6Ró∞¢6ˆÁ7Bs◊óÜVƒw&ñEf∆ñFFRáf«VRì∞¢ñbÇÁV÷&W"Êó4ñÁFVvW"á66∆Ró««66∆S√««66∆S„bóFá&˜rÊWrW'&˜"Ç.XﬁxË~8Û8	√n8~8û8""ì∞¢ñbáGóVˆb66Ê∆ñÊW2”“&&ˆˆ∆V‚"óFá&˜rÊWrW'&˜"Ç'66Ê∆ñÊW2◊W7B&R&ˆˆ∆V‚"ì∞¢6ˆÁ7BF&∆S÷rÊ6ˆ∆˜'2Ê÷Ü3”ÂVñÁCÑ'&íÊg&ˆ“Ö≥√2√R√u“∆ì”Á'6TñÁBÜ2Á6∆ñ6RÜí∆í≥"í√bííì∞¢6ˆÁ7BvñGFÉ÷rÁvñGFÇß66∆R∆ÜVñváC÷rÊÜVñváBß66∆R«7G&ñFS◊vñGFÇ£B¥ÁV÷&W"á66Ê∆ñÊW2ì∞¢6ˆÁ7B˜WC÷ÊWrVñÁCÑ'&íÜÜVñváBß7G&ñFRì∞¢∆WBì”∞¢f˜"Ü6ˆÁ7BñÊFñ6W2ˆbrÁóÜV«2ó∞¢6ˆÁ7B&˜s÷ÊWrVñÁCÑ'&íá7G&ñFRì∂∆WBC‘ÁV÷&W"á66Ê∆ñÊW2ì∞¢f˜"Ü6ˆÁ7BíˆbñÊFñ6W2ñf˜"Ü∆WB≥”∂≥«66∆S∂≤≤≤∆B≥”Bó&˜rÁ6WBáF&∆U∂ï“∆Bì∞¢f˜"Ü∆WB≥”∂≥«66∆S∂≤≤≤«í≤≤ñ˜WBÁ6WBá&˜r«íß7G&ñFRê¢–¢&WGW&‚˜WG–¶Wá˜'BgVÊ7Fñˆ‚óÜVƒw&ñDÜVFW"áf«VRó∞¢6ˆÁ7Bs◊óÜVƒw&ñEf∆ñFFRáf«VRí∆«vó3’≤'66ÜV÷"¬'vñGFÇ"¬&ÜVñváB"¬&6ˆ∆˜'2%”∞¢&WGW&‚ˆ&¶V7BÊg&ˆ‘VÁG&ñW2Ö≤‚‚Ê«vó2¬&÷6≤"¬'∆WGFR"¬&VffV7B"¬'&W6◊∆ñÊr%“Êfñ«FW"Ü≥”‰ˆ&¶V7BÊÜ4˜v‚Ür∆≤íbbÜ«vó2ÊñÊ6«VFW2Ü≤ó«∆u∂µ”””÷ÁV∆««¬áGóVˆbu∂µ”””“'7G&ñÊr"bbıÂ¥’¶◊£”ïÚ‚Ú’◊≥√cG“BÚÁFW7BÜu∂µ“ííííÊ÷Ü≥”Â∂≤∆u∂µ’“íó–¶Wá˜'BgVÊ7Fñˆ‚&6ScD∆VÊwFÇÜ'óFW2∆FFW&ì÷f«6Ró∞¢ñbÇÁV÷&W"Êó56fTñÁFVvW"Ü'óFW2ó«∆'óFW3√«∆'óFW3‰ÁV÷&W"‰‘Öı4dUÙîÂDTtU"Û"óFá&˜rÊWrW'&˜"Ç.89^8*8*N8:æ8+^8*N8+Æ8ŒZJ~8ﬁ8û8Ó8Ó8û8""ì∞¢&WGW&‚B§÷FÇÊ6Vñ¬Ü'óFW2Û2í≤ÜFFW&ìÛ##£ó–¶Wá˜'BgVÊ7Fñˆ‚7&33"Ü'óFW2ó∂∆WB3”Üfffffffc∂f˜"Ü6ˆÁ7B"ˆb'óFW2ó∂5„÷#∂f˜"Ü∆WB≥”∂≥√É∂≤≤≤ñ3“Ü3„„„ï‚Ü2cÛÜVF#ÉÉ3#£ó◊&WGW&‚Ü5„Üfffffffbì„„„–¶Wá˜'BgVÊ7Fñˆ‚Êt6áVÊ≤áGóR∆&ˆGíó∞¢6ˆÁ7B˜WC÷ÊWrVñÁCÑ'&íÜ&ˆGíÊ∆VÊwFÇ≥"í«fñWs÷ÊWrFFfñWrÜ˜WBÊ'VffW"ì∞¢fñWrÁ6WEVñÁC3"É∆&ˆGíÊ∆VÊwFÇì∂˜WBÁ6WBÜÊWrFWáDVÊ6ˆFW"ÇíÊVÊ6ˆFRáGóRí√Bì∂˜WBÁ6WBÜ&ˆGí√Çì∑fñWrÁ6WEVñÁC3"Ü˜WBÊ∆VÊwFÇ”B∆7&33"Ü˜WBÁ7V&'&íÉB∆˜WBÊ∆VÊwFÇ”Bííì∞¢&WGW&‚˜WG–¢"" ††•Ù•5≤'óÜV¬÷VFóF˜"Êß2%““"""&Wá˜'BgVÊ7Fñˆ‚&ñÊEóÜVƒVFóF˜"á≤&ˆ˜B¬6F∆ˆr¬w&ñEFˆˆ«3¢2¬6fR¬Êuñ∆ˆB¬7FGW2“í∞¢ÚÚ∆WGFR6∆˜G2&Rˆ&¶V7B'G2á7v∆ñ"Êˆ&¶V7E˜'Eˆ6ˆ∆˜'2Êw&ñE˜6∆˜EÚ¢ì≤6ñÊ≤6V∆V7G2FÜR'B‡¢6ˆÁ7BB“ñB”‚&ˆ˜BÁVW'ï6V∆V7F˜"Ç"2"≤ñBì∞¢∆WBw&ñB¬&Wfñ˜W2“ÁV∆¬¬&6V∆ñÊT6ˆ∆˜'2“ÁV∆¬¬ñ◊˜'FVB“f«6S∞¢∆WBVÊFñÊtñ◊˜'B“ÁV∆¬¬&VÊFW&VD6ˆ∆˜'2“ÁV∆√∞¢6ˆÁ7B6∆˜DñG2“≤&ñÊ≤"¬'&Vvñˆ‚÷g&ˆ“"¬'&Vvñˆ‚◊FÚ%”∞¢6ˆÁ7BñÊ¥6ˆ∆˜$ñÁWEf«VR“ÜWÉÇ”‚ÜWÉÇÁ6∆ñ6RÉ¬rì∞¢6ˆÁ7B÷W&vTñÊ¥6ˆ∆˜"“ÜÜWÉb¬WÜó7FñÊrí”‚G∂ÜWÉg“G≤ÜWÜó7FñÊrÊ∆VÊwFÇ””“íÚWÜó7FñÊrÁ6∆ñ6RÉrí¢&fb"ó÷∞¢6ˆÁ7B7Fñˆ‚“ÜñB¬f‚í”‚BÜñBíÊFDWfVÁD∆ó7FVÊW"Ç&6∆ñ6≤"¬Çí”‡¢&ˆ÷ó6RÁ&W6ˆ«fRÇíÁFÜV‚Üf‚íÊ6F6ÇÜW'&˜"”‚7FGW2ÜW'&˜"Ê÷W76vR¬G'VRíê¢ì∞¢6ˆÁ7B6Üˆ˜6R“ÜñB¬óFV◊2í”‚∞¢BÜñBíÁ&W∆6T6Üñ∆G&V‚Ä¢‚‚ÊóFV◊2Ê÷ÇÖ∑f«VR¬FWáE“í”‚ÊWr˜Fñˆ‚áFWáB¬f«VRíí¿¢ì∞¢”∞¢6Üˆ˜6RÄ¢&÷6≤"¿¢6F∆ˆrÊ÷6∑2Ê÷ÇáÇí”‚∞¢Ç¿¢∞¢G&ñÊv∆S¢.Kàûäy""¿¢Fñ÷ˆÊC¢.8.8~[⁄""¿¢6∆˜VC¢.ôª""¿¢6ó&6∆S¢.KãÇ"¿¢&ˆ6≥¢.[*í"¿¢’∑Ö“¿¢“í¿¢ì∞¢BÇ&÷6≤"íÁf«VR“&6∆˜VB#∞¢6Üˆ˜6RÄ¢'6ó¶R"¿¢6F∆ˆrÁ6ó¶W2Ê÷ÇáÇí”‚∑Ç¬G∑á“9rG∑á÷“í¿¢ì∞¢BÇ'6ó¶R"íÁf«VR“3#∞¢6Üˆ˜6RÄ¢&VffV7B"¿¢6F∆ˆrÊVffV7G2Ê÷ÇáÇí”‚∞¢Ç¿¢∞¢Ê˜&÷√¢.ò	Æ[ãÇ"¿¢6ÜF˜s¢.[€"¿¢ÜñvÜ∆ñváC¢.88˛8*N8:û8*N88Ç"¿¢˜WF∆ñÊS¢.ã Æò:“"¿¢’∑Ö“¿¢“í¿¢ì∞¢6Üˆ˜6RÄ¢'∆WGFR"¿¢ˆ&¶V7BÊ∂Wó2Ü6F∆ˆrÁ∆WGFW2íÊ÷ÇáÇí”‚∞¢Ç¿¢G∑á“ÚG∂6F∆ˆrÊ∆&V«5∑Ö◊÷¿¢“í¿¢ì∞¢gVÊ7Fñˆ‚G&rÇí∞¢6ˆÁ7B6Áf2“BÇ&w&ñB"ì∞¢6Áf2ÁvñGFÇ“w&ñBÁvñGFÉ∞¢6Áf2ÊÜVñváB“w&ñBÊÜVñváC∞¢6ˆÁ7B7GÇ“6Áf2ÊvWD6ˆÁFWáBÇ#&B"í¿¢FF“7GÇÊ7&VFTñ÷vTFFÜw&ñBÁvñGFÇ¬w&ñBÊÜVñváBì∞¢FFÊFFÁ6WBÑ2Á&v&Üw&ñBíì∞¢7GÇÁWDñ÷vTFFÜFF¬¬ì∞¢ÚÚ55266∆W2FÜR6Áf3≤FÜR&6∂ñÊróÜV«2&V÷ñ‚FÜR˜&ñvñÊ¬w&ñB‡¢BÇ'vñGFÇ"íÁf«VR“w&ñBÁvñGFÉ∞¢BÇ&ÜVñváB"íÁf«VR“w&ñBÊÜVñváC∞¢BÇ&w&ñB÷ñÊfÚ"íÁFWáD6ˆÁFVÁB–¢G∂w&ñBÁvñGFá“9rG∂w&ñBÊÜVñváG“6V∆«2+rG∂w&ñBÊ6ˆ∆˜'2Ê∆VÊwFá“6ˆ∆˜'6∞¢ñbÇ&VÊFW&VD6ˆ∆˜'2«¬&VÊFW&VD6ˆ∆˜'2Ê∆VÊwFÇ”“w&ñBÊ6ˆ∆˜'2Ê∆VÊwFÇ«¿¢w&ñBÊ6ˆ∆˜'2Á6ˆ÷RÇÜ6ˆ∆˜"¬íí”‚6ˆ∆˜"”“&VÊFW&VD6ˆ∆˜'5∂ï“íí∞¢6ˆÁ7B˜FñˆÁ2“w&ñBÊ6ˆ∆˜'2Ê÷ÇÜ6ˆ∆˜"¬íí”‚∂í¬G∂ó“ÚG∂6ˆ∆˜'÷“ì∞¢f˜"Ü6ˆÁ7BñBˆb6∆˜DñG2í∞¢6ˆÁ7B6V∆V7FVB“BÜñBíÁf«VS∞¢6Üˆ˜6RÜñB¬˜FñˆÁ2ì∞¢6ˆÁ7BñÊFWÇ“6V∆V7FVB””“""Ú”¢ÁV÷&W"á6V∆V7FVBì∞¢BÜñBíÁf«VR“ÁV÷&W"Êó4ñÁFVvW"ÜñÊFWÇíbbñÊFWÇ„“bbñÊFWÇ¬w&ñBÊ6ˆ∆˜'2Ê∆VÊwFÄ¢ÚñÊFWÇ¢ñB””“&ñÊ≤"Ú÷FÇÊ÷ñ‚É¬w&ñBÊ6ˆ∆˜'2Ê∆VÊwFÇ“í¢∞¢–¢&VÊFW&VD6ˆ∆˜'2“w&ñBÊ6ˆ∆˜'3∞¢–¢ñbÇBÇ&ñÊ≤÷6ˆ∆˜""ííBÇ&ñÊ≤÷6ˆ∆˜""íÁf«VR“ñÊ¥6ˆ∆˜$ñÁWEf«VRÜw&ñBÊ6ˆ∆˜'5¥ÁV÷&W"ÇBÇ&ñÊ≤"íÁf«VRï“ì∞¢BÇ&&6ScB÷˜WGWB"íÁf«VR“"#∞¢f˜"Ü6ˆÁ7BñBˆb≤'&Vvñˆ‚◊É"¬'&Vvñˆ‚◊É"%“íBÜñBíÊ÷Ç“w&ñBÁvñGFÉ∞¢f˜"Ü6ˆÁ7BñBˆb≤'&Vvñˆ‚◊ì"¬'&Vvñˆ‚◊ì"%“íBÜñBíÊ÷Ç“w&ñBÊÜVñváC∞¢–¢gVÊ7Fñˆ‚WFFRáf«VR¬≤&6V∆ñÊR“f«6R¬g&ˆ‘ñ◊˜'B“f«6R““∑“í∞¢6ˆÁ7BÊWáB“2Ê6ÊˆÊñ6¬áf«VRì∞¢VÊFñÊtñ◊˜'B“ÁV∆√∞¢ñbÜw&ñBí&Wfñ˜W2“≤w&ñB¬&6V∆ñÊT6ˆ∆˜'2¬ñ◊˜'FVB”∞¢w&ñB“ÊWáC∞¢ñbÜ&6V∆ñÊR«¬&6V∆ñÊT6ˆ∆˜'2””“ÁV∆¬í∞¢&6V∆ñÊT6ˆ∆˜'2“ÊWáBÊ6ˆ∆˜'2Á6∆ñ6RÇì∞¢ñ◊˜'FVB“g&ˆ‘ñ◊˜'C≤ÚÚVFóF˜"&˜fVÊÊ6R¬Ê˜B6W&ñ∆ó¶VBñÁFW'ˆ∆Fñˆ‚÷WFFF¢–¢G&rÇì∞¢–¢gVÊ7Fñˆ‚vVÊW&FRÇí∞¢6ˆÁ7B÷6≤“BÇ&÷6≤"íÁf«VR¿¢VffV7B“BÇ&VffV7B"íÁf«VR¿¢6ó¶R“ÁV÷&W"ÇBÇ'6ó¶R"íÁf«VRí¿¢∆WGFR“BÇ'∆WGFR"íÁf«VS∞¢6ˆÁ7B&˜w2“6F∆ˆrÊw&ñG5∂G∂÷6∑“ÚG∂VffV7G“ÚG∑6ó¶W÷”∞¢ÚÚ	˘9FÜR6F∆ˆrÜ2ˆÊ«ívÜBïÑT≈Ùu$îEÙ‘4µÙ$ıT‰E2∆WG2V6Ç6ÜR&RG&v‚BÜ6∆˜VBÊVVG2b˜"÷˜&Rê¢ñbÇ&˜w2í&WGW&‚7FGW2Ü)™˚àÚ8>8Ó[⁄.8ÚG∑6ó¶W“9rG∑6ó¶W“8~8˛h¯˛88Ó8æ8)>8.ZJ~8ﬁ8^8).KàÆ8.8n8˛88^8N8&ì∞¢WFFRá∞¢66ÜV÷¢&ó&ˆÊ÷FR◊óÜV¬÷w&ñBÛ"¿¢÷6≤¿¢VffV7B¿¢∆WGFR¿¢vñGFÉ¢6ó¶R¿¢ÜVñváC¢6ó¶R¿¢6ˆ∆˜'3¢6F∆ˆrÁ∆WGFW5∑∆WGFU“¿¢óÜV«3¢&˜w2Ê÷Çá"í”‚'&íÊg&ˆ“á"¬ÁV÷&W"íí¿¢&W6◊∆ñÊs¢'&ˆ6VGW&≈ˆ÷6≤"¿¢“¬≤&6V∆ñÊS¢G'VR“ì∞¢7FGW2Ä¢%óFÜˆÓxòé8Ó89~8:Æ8+æ88>88é8æ8(ûyI˛hâ8~8Ó8~8˛8.8*˛8:Æ88>8*˛8~àõ.yZÆX˚~8).{zéô∏n8~8ﬁ8Ó8û8""¿¢ì∞¢–¢7ñÊ2gVÊ7Fñˆ‚ÊrÇí∞¢6ˆÁ7B66∆R“ÁV÷&W"ÇBÇ'66∆R"íÁf«VRí¿¢r“2Ê6ÊˆÊñ6¬Üw&ñBí¿¢vñGFÇ“rÁvñGFÇ¢66∆R¿¢ÜVñváB“rÊÜVñváB¢66∆S∞¢ÚÚFó&V7B$t$VÊ6ˆFñÊr&W6W'fW2ÜñFFV‚$t"ñ‚G&Á7&VÁB6V∆«2¬VÊ∆ñ∂R6Áf2Wá˜'G2‡¢ñbÇv∆ˆ&≈FÜó2‰6ˆ◊&W76ñˆÂ7G&V“ê¢Fá&˜rW'&˜"Ä¢%‰~X{ÆX©æ8æ8Ù6ˆ◊&W76ñˆÂ7G&VﬁZ˚Ó[˘Œ89n8:û8*n8+n8Œ[¯^äh8~8û8$•4Ù‚Ú5d~K˘ﬁZŸé8).XäûyJé8~8ﬁ8Ó8û8""¿¢ì∞¢6ˆÁ7B'óFW2“2Á&v&Ür¬66∆R¬G'VRì∞¢6ˆÁ7B6ˆ◊&W76VB“vóBÊWr&W7ˆÁ6RÄ¢ÊWr&∆ˆ"Ö∂'óFW5“íÁ7G&V“ÇíÁóUFá&˜VvÇÜÊWr6ˆ◊&W76ñˆÂ7G&V“Ç&FVf∆FR"íí¿¢íÊ'&î'VffW"Çì∞¢6ˆÁ7BñÜG"“ÊWrVñÁCÑ'&íÉ2í¿¢fñWr“ÊWrFFfñWrÜñÜG"Ê'VffW"ì∞¢fñWrÁ6WEVñÁC3"É¬vñGFÇì∞¢fñWrÁ6WEVñÁC3"ÉB¬ÜVñváBì∞¢ñÜG%≥Ö““É∞¢ñÜG%≥ï““c∞¢6ˆÁ7B÷WFFF–¢&ó&ˆÊ÷FU√"∞¢•4Ù‚Á7G&ñÊvñgíÑ2ÁÊtÜVFW"ÜrííÁ&W∆6RÄ¢ıµ«Svb’«Vfffe“ˆr¿¢Ü2í”‚%≈«R"≤2Ê6Ü$6ˆFTBÉíÁFı7G&ñÊrÉbíÁE7F'BÉB¬#"í¿¢ì∞¢&WGW&‚ÊWr&∆ˆ"Ä¢∞¢ÊWrVñÁCÑ'&íÖ≥3r¬É¬sÇ¬s¬2¬¬#b¬“í¿¢2ÁÊt6áVÊ≤Ç$îÑE""¬ñÜG"í¿¢2ÁÊt6áVÊ≤Ç'DUáB"¬ÊWrFWáDVÊ6ˆFW"ÇíÊVÊ6ˆFRÜ÷WFFFíí¿¢2ÁÊt6áVÊ≤Ç$îDB"¬ÊWrVñÁCÑ'&íÜ6ˆ◊&W76VBíí¿¢2ÁÊt6áVÊ≤Ç$îT‰B"¬ÊWrVñÁCÑ'&íÇíí¿¢“¿¢≤GóS¢&ñ÷vR˜Êr"“¿¢ì∞¢–¢7Fñˆ‚Ç&vVÊW&FR"¬vVÊW&FRì∞¢7Fñˆ‚Ç'&W6ó¶R"¬Çí”‚∞¢WFFRÑ2Á&W6ó¶RÜw&ñB¬ÁV÷&W"ÇBÇ'vñGFÇ"íÁf«VRí¬ÁV÷&W"ÇBÇ&ÜVñváB"íÁf«VRííì∞¢7FGW2Ç.i»ã˘X(ﬁ8~8+^8*N8+ÆZHûiªN8~8Ó8~8˛8.{äÓ[˛8˛KàﬁX˙˛òn8~8û8""ì∞¢“ì∞¢7Fñˆ‚Ç'&V6ˆ∆˜""¬Çí”‚∞¢ñbÜw&ñBÊ6ˆ∆˜'2Ê∆VÊwFÇ‚Rê¢Fá&˜rW'&˜"Ç.òXﬁàõ$îN8Ó{⁄Óh˘æ8Û^[€ûXõ.8Ó8~8Ó8+8:Æ88>88û8æZ˚Ó[˘Œ8~8Ó8û8""ì∞¢WFFRá∞¢‚‚Êw&ñB¿¢∆WGFS¢BÇ'∆WGFR"íÁf«VR¿¢6ˆ∆˜'3¢6F∆ˆrÁ∆WGFW5≤BÇ'∆WGFR"íÁf«VU“¿¢“ì∞¢7FGW2Ç.àõ.yZÆX˚~8).K˘ﬁh»8~8nòXﬁàõ.8).ZHûiªN8~8Ó8~8˛8""ì∞¢“ì∞¢7Fñˆ‚Ç'&W6WB÷ñÊ≤÷6ˆ∆˜""¬Çí”‚∞¢ñbÇ&6V∆ñÊT6ˆ∆˜'2í&WGW&„∞¢6ˆÁ7Bí“ÁV÷&W"ÇBÇ&ñÊ≤"íÁf«VRì∞¢6ˆÁ7B6ˆ∆˜'2“w&ñBÊ6ˆ∆˜'2Á6∆ñ6RÇì∞¢ñbÜí„“&6V∆ñÊT6ˆ∆˜'2Ê∆VÊwFÇí&WGW&‚7FGW2Ç.8>8Óàõ.yZÆX˚~8æXX>8Óàõ.8˛8.8(Æ8Ó8æ8)>8""ì∞¢6ˆ∆˜'5∂ï““&6V∆ñÊT6ˆ∆˜'5∂ï”∞¢WFFRá≤‚‚Êw&ñB¬6ˆ∆˜'2“ì∞¢7FGW2Ç.òéh©Ó8~8˛àõ.yZÆX˚~8).XX>8Óàõ.8æhãæ8~8Ó8~8˛8""ì∞¢“ì∞¢7Fñˆ‚Ç'&W6WB÷∆¬÷6ˆ∆˜'2"¬Çí”‚∞¢ñbÇ&6V∆ñÊT6ˆ∆˜'2í&WGW&„∞¢WFFRá≤‚‚Êw&ñB¬6ˆ∆˜'3¢&6V∆ñÊT6ˆ∆˜'2Ê÷Ü2”‚2í“ì∞¢7FGW2Ç.àõ.äé8).ôhæ8N8˛8é8ﬁ˚»˛yI˛hâiò.8Óàõ.8æhãæ8~8Ó8~8˛8""ì∞¢“ì∞¢6ˆÁ7B&VvñˆÂ6∆˜B“ñB”‚∞¢6ˆÁ7B&r“BÜñBíÁf«VR¬ñÊFWÇ“ÁV÷&W"á&rì∞¢ñbá&r””“""«¬ÁV÷&W"Êó4ñÁFVvW"ÜñÊFWÇí«¬ñÊFWÇ¬«¬ñÊFWÇ„“w&ñBÊ6ˆ∆˜'2Ê∆VÊwFÇê¢Fá&˜rW'&˜"Ç.àõ.yZÆX˚~8).òé8)>8~8˛88^8N8""ì∞¢&WGW&‚ñÊFWÉ∞¢”∞¢7Fñˆ‚Ç'&Vvñˆ‚÷ÊV&W7B"¬Çí”‚∞¢6ˆÁ7Bg&ˆ““&VvñˆÂ6∆˜BÇ'&Vvñˆ‚÷g&ˆ“"ì∞¢6ˆÁ7B6ˆ∆˜"“w&ñBÊ6ˆ∆˜'5∂g&ˆ’“ÁFÙ∆˜vW$66RÇì∞¢6ˆÁ7B6ÜÊÊV«2“f«VR”‚≥¬2¬U“Ê÷á˜2”‚'6TñÁBáf«VRÁ6∆ñ6Rá˜2¬˜2≤"í¬bíì∞¢6ˆÁ7B&Vb“6ÜÊÊV«2Ü6ˆ∆˜"ì∞¢∆WB&W7B“”¬&W7E66˜&R“ñÊfñÊóGì∞¢f˜"Ü6ˆÁ7B∂ñÊFWÇ¬f«VU“ˆbw&ñBÊ6ˆ∆˜'2ÊVÁG&ñW2Çíí∞¢ñbÜñÊFWÇ””“g&ˆ“«¬f«VRÁFÙ∆˜vW$66RÇíÁ6∆ñ6RÉrí”“6ˆ∆˜"Á6∆ñ6RÉríí6ˆÁFñÁVS∞¢6ˆÁ7B66˜&R“6ÜÊÊV«2áf«VRíÁ&VGV6RÇá7V“¬'óFR¬‚í”‚7V“≤Ü'óFR“&Ve∂Â“í¢¢"¬ì∞¢ñbá66˜&R¬&W7E66˜&Rí≤&W7E66˜&R“66˜&S≤&W7B“ñÊFWÉ≤–¢–¢ñbÜ&W7B””“”í&WGW&‚7FGW2Ç.YŒ8éò˛iàÓ[™n8ÓXä^8Óàõ.yZÆX˚~8Œ8.8(Æ8Ó8æ8)>8""ì∞¢BÇ'&Vvñˆ‚◊FÚ"íÁf«VR“7G&ñÊrÜ&W7Bì∞¢7FGW2Ç.ã˘8Nàõ.yZÆX˚~8).X	ûä9Œ8æ8~8Ó8~8˛8.8Ó8ZHûiªN8~8n8N8Ó8æ8)>8""ì∞¢“ì∞¢7Fñˆ‚Ç'&Vvñˆ‚◊&V6ˆ∆˜""¬Çí”‚∞¢6ˆÁ7Bg&ˆ““&VvñˆÂ6∆˜BÇ'&Vvñˆ‚÷g&ˆ“"í¬FÚ“&VvñˆÂ6∆˜BÇ'&Vvñˆ‚◊FÚ"ì∞¢6ˆÁ7B6ˆ˜&FñÊFR“ÜñB¬∆ñ÷óBí”‚∞¢6ˆÁ7B&r“BÜñBíÁf«VR¬‚“ÁV÷&W"á&rì∞¢ñbá&r””“""«¬ÁV÷&W"Êó4ñÁFVvW"Ü‚í«¬‚¬«¬‚‚∆ñ÷óBê¢Fá&˜rW'&˜"Ç.z¯NYª.8˛yKæX8˛Xh^8Ói[Ni[8~h»~ZÈÆ8~8n8˛88^8N8""ì∞¢&WGW&‚‚“∞¢”∞¢6ˆÁ7BÉ“6ˆ˜&FñÊFRÇ'&Vvñˆ‚◊É"¬w&ñBÁvñGFÇí¬É"“6ˆ˜&FñÊFRÇ'&Vvñˆ‚◊É""¬w&ñBÁvñGFÇì∞¢6ˆÁ7Bì“6ˆ˜&FñÊFRÇ'&Vvñˆ‚◊ì"¬w&ñBÊÜVñváBí¬ì"“6ˆ˜&FñÊFRÇ'&Vvñˆ‚◊ì""¬w&ñBÊÜVñváBì∞¢ñbáÉ‚É"«¬ì‚ì"íFá&˜rW'&˜"Ç.z¯NYª.8˛[znKàÆ8æ8(ûX˚>Kàæ8Óön8~h»~ZÈÆ8~8n8˛88^8N8""ì∞¢ñbÜg&ˆ“””“FÚí&WGW&‚7FGW2Ç.YŒ8éàõ.yZÆX˚~8Ó8˛8(8ZHûiªN8~8n8N8Ó8æ8)>8""ì∞¢∆WBÊWáB“ÁV∆¬¬6ÜÊvVB“∞¢f˜"Ü∆WBí“ì≤í√“ì#≤í≤≤íf˜"Ü∆WBÇ“É≤Ç√“É#≤Ç≤≤í∞¢ñbÜw&ñBÁóÜV«5∑ï’∑Ö“”“g&ˆ“í6ˆÁFñÁVS∞¢ÊWáBÛÛ“2Ê6ÊˆÊñ6¬Üw&ñBì∞¢ÊWáBÁóÜV«5∑ï’∑Ö““FÛ∞¢6ÜÊvVB≤≥∞¢–¢ñbÇÊWáBí&WGW&‚7FGW2Ç.8>8Óz¯NYª.8æh»~ZÈÆ8~8˛àõ.yZÆX˚~8˛8.8(Æ8Ó8æ8)>8""ì∞¢ÊWáBÁ&W6◊∆ñÊr“&VFóFVB#∞¢WFFRÜÊWáBì∞¢7FGW2ÜG∂6ÜÊvVGﬁ89Ó8+û8).ZHûiªN8~8Ó8~8˛8.8Œ8.8é8Nhãæ8û8ﬁ8~XX>8æhãæ8æ8Ó8û8&ì∞¢“ì∞¢7Fñˆ‚Ç'VÊFÚ÷w&ñB"¬Çí”‚∞¢ñbá&Wfñ˜W2í∞¢VÊFñÊtñ◊˜'B“ÁV∆√∞¢6ˆÁ7B7W'&VÁB“≤w&ñB¬&6V∆ñÊT6ˆ∆˜'2¬ñ◊˜'FVB”∞¢á≤w&ñB¬&6V∆ñÊT6ˆ∆˜'2¬ñ◊˜'FVB““&Wfñ˜W2ì∞¢&Wfñ˜W2“7W'&VÁC∞¢G&rÇì∞¢7FGW2Ç.8.8é8NXòﬁ8Óx´nhXæ8æhãæ8~8Ó8~8˛8""ì∞¢–¢“ì∞¢7Fñˆ‚Ç&w&ñB÷ß6ˆ‚"¬Çí”‡¢6fRÇ&ó&ˆÊ÷FR÷w&ñBÊß6ˆ‚"¬•4Ù‚Á7G&ñÊvñgíÜw&ñB¬ÁV∆¬¬"í¬&∆ñ6Fñˆ‚ˆß6ˆ‚"í¿¢ì∞¢7Fñˆ‚Ç&w&ñB◊7fr"¬Çí”‡¢6fRÇ&ó&ˆÊ÷FR÷w&ñBÁ7fr"¬2Á7frÜw&ñB¬ÁV÷&W"ÇBÇ'66∆R"íÁf«VRíí¬&ñ÷vR˜7fr∑Ü÷¬"í¿¢ì∞¢7Fñˆ‚Ç&w&ñB◊Êr"¬7ñÊ2Çí”‡¢6fRÇ&ó&ˆÊ÷FR÷w&ñBÁÊr"¬vóBÊrÇí¬&ñ÷vR˜Êr"í¿¢ì∞¢7Fñˆ‚Ç&w&ñB÷&6ScB"¬7ñÊ2Çí”‚∞¢6ˆÁ7B&∆ˆ"“vóBÊrÇí¿¢'óFW2“ÊWrVñÁCÑ'&íÜvóB&∆ˆ"Ê'&î'VffW"Çíì∞¢BÇ&&6ScB÷˜WGWB"íÁf«VR“Êuñ∆ˆBÜ'óFW2íÊFFW&ì∞¢7FGW2Ä¢‰rG∂&∆ˆ"Á6ó¶RÁFÙ∆ˆ6∆U7G&ñÊrÇó“'óFW2ÚFFU$íG¥2Ê&6ScD∆VÊwFÇÜ&∆ˆ"Á6ó¶R¬G'VRíÁFÙ∆ˆ6∆U7G&ñÊrÇóﬁih~ZŸ~8.òéh©Ó8~8n8+>89N8;Œ8~8ﬁ8Ó8û8&¿¢ì∞¢“ì∞¢BÇ&w&ñB"íÊFDWfVÁD∆ó7FVÊW"Ç&6∆ñ6≤"¬ÜRí”‚∞¢6ˆÁ7B&˜VÊG2“RÊ7W'&VÁEF&vWBÊvWD&˜VÊFñÊt6∆ñVÁE&V7BÇí¿¢Ç“÷FÇÊ÷ñ‚Ä¢w&ñBÁvñGFÇ“¿¢÷FÇÊf∆ˆ˜"ÇÇÜRÊ6∆ñVÁEÇ“&˜VÊG2Ê∆VgBí¢w&ñBÁvñGFÇíÚ&˜VÊG2ÁvñGFÇí¿¢í¿¢í“÷FÇÊ÷ñ‚Ä¢w&ñBÊÜVñváB“¿¢÷FÇÊf∆ˆ˜"ÇÇÜRÊ6∆ñVÁEí“&˜VÊG2ÁF˜í¢w&ñBÊÜVñváBíÚ&˜VÊG2ÊÜVñváBí¿¢í¿¢ñÊ≤“BÇ&ñÊ≤"íÁf«VS∞¢6ˆÁ7BÊWáB“2Ê6ÊˆÊñ6¬Üw&ñBì∞¢ÊWáBÁóÜV«5∑ï’∑Ö““ÁV÷&W"ÜñÊ≤ì∞¢ÊWáBÁ&W6◊∆ñÊr“&VFóFVB#∞¢WFFRÜÊWáBì∞¢7FGW2Ç.8+æ8:æ8).{zéô∏n8~8Ó8~8˛8""ì∞¢“ì∞¢BÇ&ñÊ≤"íÊFDWfVÁD∆ó7FVÊW"Ç&6ÜÊvR"¬Çí”‚∞¢ñbÇBÇ&ñÊ≤÷6ˆ∆˜""ííBÇ&ñÊ≤÷6ˆ∆˜""íÁf«VR“ñÊ¥6ˆ∆˜$ñÁWEf«VRÜw&ñBÊ6ˆ∆˜'5¥ÁV÷&W"ÇBÇ&ñÊ≤"íÁf«VRï“ì∞¢“ì∞¢ñbÇBÇ&ñÊ≤÷6ˆ∆˜""íí∞¢BÇ&ñÊ≤÷6ˆ∆˜""íÊFDWfVÁD∆ó7FVÊW"Ç&ñÁWB"¬Çí”‚∞¢6ˆÁ7Bí“ÁV÷&W"ÇBÇ&ñÊ≤"íÁf«VRì∞¢6ˆÁ7B6ˆ∆˜'2“w&ñBÊ6ˆ∆˜'2Á6∆ñ6RÇì∞¢6ˆ∆˜'5∂ï““÷W&vTñÊ¥6ˆ∆˜"ÇBÇ&ñÊ≤÷6ˆ∆˜""íÁf«VR¬w&ñBÊ6ˆ∆˜'5∂ï“ì∞¢WFFRá≤‚‚Êw&ñB¬6ˆ∆˜'2¬&W6◊∆ñÊs¢w&ñBÁ&W6◊∆ñÊr«¬&VFóFVB"“ì∞¢7FGW2Ç.àõ.yZÆX˚~8Óàõ.8).ZHûiªN8~8Ó8~8˛˚»é89N8*˛8+æ8:æyZÆX˚~8˛8ﬁ8Ó8Ó8Ó˚»û8""ì∞¢“ì∞¢–¢BÇ&w&ñB÷fñ∆R"íÊFDWfVÁD∆ó7FVÊW"Ç&6ÜÊvR"¬7ñÊ2ÜRí”‚∞¢6ˆÁ7Bfñ∆R“RÁF&vWBÊfñ∆W5≥”∞¢RÁF&vWBÁf«VR“"#∞¢ñbÇfñ∆Rí&WGW&„∞¢6ˆÁ7B&WVW7B“∑”∞¢VÊFñÊtñ◊˜'B“&WVW7C∞¢G'í∞¢ñbÜfñ∆RÁ6ó¶R‚B¢#B¢#BíFá&˜rW'&˜"Ç$•4ÙÓ8ÛD÷î.K∫^Kàæ8~8û8""ì∞¢6ˆÁ7B6ˆÁFVÁG2“vóBfñ∆RÁFWáBÇì∞¢ñbáVÊFñÊtñ◊˜'B”“&WVW7Bí&WGW&„∞¢WFFRÑ•4Ù‚Á'6RÜ6ˆÁFVÁG2í¬≤&6V∆ñÊS¢G'VR¬g&ˆ‘ñ◊˜'C¢G'VR“ì∞¢7FGW2Ç.8+8:Æ88>88î•4ÙÓ8).ä™ﬁ8˛ãÎŒ8˛8Ó8~8˛8""ì∞¢“6F6ÇÜW'"í∞¢ñbáVÊFñÊtñ◊˜'B””“&WVW7Bí7FGW2ÜW'"Ê÷W76vR¬G'VRì∞¢“fñÊ∆«í∞¢ñbáVÊFñÊtñ◊˜'B””“&WVW7BíVÊFñÊtñ◊˜'B“ÁV∆√∞¢–¢“ì∞¢vVÊW&FRÇì∞¢ÚÚ)»˛˚àÚVFóFVC¢6V∆«2ñÁFVB¬6ˆ∆˜W'26ÜÊvVB˜"ñ7GW&Rñ◊˜'FVB6ñÊ6RFÜR∆7B&W6WB¬6Ú	˘9¢6∑2&Vf˜&RG&vñÊr˜fW"ó@¢&WGW&‚≤vWBw&ñBÇí≤&WGW&‚2Ê6ÊˆÊñ6¬Üw&ñBì≤“¬Êr¿¢vWBVFóFVBÇí≤&WGW&‚w&ñBbbÜñ◊˜'FVB«¬w&ñBÁ&W6◊∆ñÊr”“'&ˆ6VGW&≈ˆ÷6≤"«¬w&ñBÊ6ˆ∆˜'2Á6ˆ÷RÇÜ2¬íí”‚2”“&6V∆ñÊT6ˆ∆˜'5∂ï“íì≤“”∞ß–¢"" ††¢2	˘;ﬁ˚àÚFÜR6∆ñFRFV6≤f˜"vRÑó&ˆÊ÷FRw2ˆÊR6∆ñFRVFóF˜"ì¢FÜRgVÊ7FñˆÁ2ˆb6∆ñFUˆFV6µÚ¢¬FÜR6÷Rf«VW2‡¢2)».˚àÚ	¯ æ˚àÚ‚ñ÷vR∆ñW"w27&˜ÊB&«W"á7v∆ñ"Á7GVFñÛ¢7GVFñıˆñ÷vUˆVffV7G2¬7GVFñıˆñ÷vU˜7fr¬7GVFñıˆ7&˜˜&V7B¬7GVFñıˆ7&˜ˆ∆ñW"í¬ˆÊ6Rf˜ ¢2ñ÷vW7GVFñÚÊß2Ü¶ˆñÊVBñ‚&V∆˜r¬∆ñ∂RÜVF÷÷6ˆ∆˜"Êß2íÊBf˜"FÜRv˜&∂&VÊ6Çw2ñÁ7V7F˜"Üñ÷vT7&˜VC≤FÜR6∆ñFW2r6˜&R¬ó&ˆÊ÷FRw27GVFñÙ6˜&R¬6ÜV6∑2ÊBG&w27&˜ÊB&«W"óG6V∆bí‡•Ù•5≤&ñ÷vR÷VffV7G2Êß2%““"""&Wá˜'BgVÊ7Fñˆ‚ñ÷vTVffV7G2Ü¬ó∞¢6ˆÁ7B3÷¬Ê7&˜∆#÷¬Ê&«W"∆„“áb∆∆Ú∆Üíì”ÁGóVˆbc””“&ÁV÷&W""bdÁV÷&W"Êó4fñÊóFRábíbgc„÷∆Úbgc√÷Üì∞¢ñbÜ2”◊VÊFVfñÊVBbbÜ3””÷ÁV∆«««GóVˆb2”“&ˆ&¶V7B'«ƒ'&íÊó4'&íÜ2ó«¬≤'Ç"¬'í"¬'r"¬&Ç%“ÊWfW'íÜ≥”Ê‚Ü5∂µ“√√íó«¬Ü2Ás„ó«¬Ü2ÊÉ„ó«∆2ÁÇ∂2Ás„≥R”ó«∆2Áí∂2ÊÉ„≥R”ííóFá&˜rÊWrGóTW'&˜"Ç.Xà~8(Æh©Œ8ﬁ8Óh»~ZÈÆ8ŒKàﬁj⁄>8~8í"ì∞¢ñbÜ"”◊VÊFVfñÊVBbb‚Ü"√√cBíóFá&˜rÊWrGóTW'&˜"Ç.8Œ8æ8~8Óh»~ZÈÆ8ŒKàﬁj⁄>8~8í"ì∞¢&WGW&Á∂7&˜¶3””◊VÊFVfñÊVG«¬Ü2ÁÉ”””bf2Áì”””bf2Ás”””bf2ÊÉ”””ìˆÁV∆√¶2∆&«W#¶#””◊VÊFVfñÊVCÛ¶'◊–¶Wá˜'BgVÊ7Fñˆ‚ñ÷vU5drÜ¬∆á&Vb∆ñBó∞¢6ˆÁ7G∂7&˜∆&«W'”÷ñ÷vTVffV7G2Ü¬í«&VÊFW&ñÊs÷¬Á6◊∆ñÊs””“'6÷ˆ˜FÇ#Ú&WFÚ#¢'óÜV∆FVB#∞¢∆WB&ˆGì÷7&˜ˆ«7frvñGFÉ“"G∂¬Áw“"ÜVñváC“"G∂¬Êá“"fñWt&˜É“"G∂7&˜Áá“G∂7&˜Áó“G∂7&˜Áw“G∂7&˜Êá“"&W6W'fT7V7E&FñÛ“&ÊˆÊR#„∆ñ÷vRá&Vc“"G∂á&Vg“"vñGFÉ“#"ÜVñváC“#"&W6W'fT7V7E&FñÛ“&ÊˆÊR"ñ÷vR◊&VÊFW&ñÊs“"G∑&VÊFW&ñÊw“"Û„¬˜7fsÊ ¢¶∆ñ÷vRá&Vc“"G∂á&Vg“"vñGFÉ“"G∂¬Áw“"ÜVñváC“"G∂¬Êá“"&W6W'fT7V7E&FñÛ“&ÊˆÊR"ñ÷vR◊&VÊFW&ñÊs“"G∑&VÊFW&ñÊw“"ÛÊ∞¢ñbÜ&«W"ñ&ˆGì÷∆FVg3„∆6∆óFÇñC“&&˜Ç“G∂ñG“#„«&V7BvñGFÉ“"G∂¬Áw“"ÜVñváC“"G∂¬Êá“"Û„¬ˆ6∆óFÉ„∆fñ«FW"ñC“&&«W"“G∂ñG“"fñ«FW%VÊóG3“'W6W%76TˆÂW6R"É“"G≤”2¶&«W'“"ì“"G≤”2¶&«W'“"vñGFÉ“"G∂¬Ár≥b¶&«W'“"ÜVñváC“"G∂¬ÊÇ≥b¶&«W'“"6ˆ∆˜"÷ñÁFW'ˆ∆Fñˆ‚÷fñ«FW'3“'5$t"#„∆fTvW76ñ‰&«W"7FDFWfñFñˆ„“"G∂&«W'“"Û„¬ˆfñ«FW#„¬ˆFVg3„∆r6∆ó◊FÉ“'W&¬Ç6&˜Ç“G∂ñG“í#„∆rfñ«FW#“'W&¬Ç6&«W"“G∂ñG“í#‚G∂&ˆGó”¬ˆs„¬ˆsÊ∞¢&WGW&‚&ˆGó–¶Wá˜'BgVÊ7Fñˆ‚ñ÷vT7&˜&V7BÜ¬«vñGFÇ∆ÜVñváBó∞¢6ˆÁ7G∂7&˜”÷ñ÷vTVffV7G2Ü¬ì∂ñbÇ7&˜ó&WGW&Â≥√«vñGFÇ∆ÜVñváE”∞¢6ˆÁ7BÉ‘÷FÇÊ÷ñ‚ávñGFÇ”ƒ÷FÇÊf∆ˆ˜"Ü7&˜ÁÇßvñGFÇíí«ì‘÷FÇÊ÷ñ‚ÜÜVñváB”ƒ÷FÇÊf∆ˆ˜"Ü7&˜Áí¶ÜVñváBíì∞¢&WGW&Â∑Ç«íƒ÷FÇÊ÷ÇÉƒ÷FÇÊ÷ñ‚ávñGFÇƒ÷FÇÊ6Vñ¬ÇÜ7&˜ÁÇ∂7&˜ÁríßvñGFÇíí◊Çíƒ÷FÇÊ÷ÇÉƒ÷FÇÊ÷ñ‚ÜÜVñváBƒ÷FÇÊ6Vñ¬ÇÜ7&˜Áí∂7&˜ÊÇí¶ÜVñváBíí◊íï◊–¶Wá˜'BgVÊ7Fñˆ‚ñ÷vT7&˜VBÜ¬∆7&˜∆6˜3‘÷FÇÊ6˜2«6ñ„‘÷FÇÁ6ñ‚ó∞¢6ˆÁ7BvÜˆ∆S◊∑É£«ì£«s£∆É£“∆ˆ∆C÷ñ÷vTVffV7G2Ü¬íÊ7&˜««vÜˆ∆R∆ÊWáC◊≤‚‚Ê¬∆7&˜¶7&˜””÷ÁV∆√˜vÜˆ∆S¶7&˜“∆6∆◊“áb∆∆Ú∆Üíì”‰÷FÇÊ÷ÇÜ∆Úƒ÷FÇÊ÷ñ‚ÜÜí«bíì∞¢∆WBÊ˜s÷ñ÷vTVffV7G2ÜÊWáBíÊ7&˜∂ñbÇÊ˜ró∂FV∆WFRÊWáBÊ7&˜∂Ê˜s◊vÜˆ∆W–¢6ˆÁ7Bgs÷¬Árˆˆ∆BÁr∆fÉ÷¬ÊÇˆˆ∆BÊÇ«s÷6∆◊Ügr¶Ê˜rÁr√√Éì"í∆É÷6∆◊ÜfÇ¶Ê˜rÊÇ√√Éì"í∆÷¬Á&˜FFñˆ‚§÷FÇÂíÛÉ∆3÷6˜2Üí«3◊6ñ‚Üì∞¢6ˆÁ7BGÉ“ÜÊ˜rÁÇ÷ˆ∆BÁÇí¶gr≤ár÷¬ÁríÛ"∆Gì“ÜÊ˜rÁí÷ˆ∆BÁíí¶fÇ≤ÜÇ÷¬ÊÇíÛ#∞¢&WGW&Á≤‚‚ÊÊWáB«É¶6∆◊Ü¬ÁÇ∂¬ÁrÛ"∂2¶GÇ◊2¶Gí◊rÛ"¬”Éì"√Éì"í«ì¶6∆◊Ü¬Áí∂¬ÊÇÛ"∑2¶GÇ∂2¶Gí÷ÇÛ"¬”Éì"√Éì"í«r∆á◊–¢"" •Ù•5≤&ñ÷vW7GVFñÚÊß2%““""2fñ∆∆VBñÊFWVÊFVÁF«íˆ‚FV÷Ê@†¢2	˘Ir∆ñÊW26WfW&¬÷ˆGV∆W26Ü&R¬w&óGFV‚ˆÊ6R‚V6Ç÷ˆGV∆R'VÁ2∆ˆÊRˆ‚óG2vR¬6ÚóB6'&ñW2óG2˜v‚6˜í&ñváBgFW"óG2fó'7@¢26ˆ÷÷VÁB¬ñ‚FÜR˜&FW"óG2&˜rÊ÷W2FÜV“Ü'BFÜBÊVVG2Ê˜FÜW"6ˆ÷W2gFW"óBì¢FÜRóFÜˆ‚7G"Á7G&óvÜóFW76RÊBï7G&ó¿¢2ÊBgV∆¬◊vñGFÇ44îífˆ∆FñÊr‡•Ù•5Ùƒî‰U2“≤'76R#¢"""&6ˆÁ7B54S“%≈«E≈∆Â≈«e≈∆e≈«%≈«É2’≈«Éb≈«ÉÉU≈«Ü≈«ScÉ≈«S#’≈«S#≈«S##Ö≈«S##ï≈«S#&e≈«S#Ve≈«S3#∞¢"""¿¢'ï7G&ó#¢"""&Wá˜'B6ˆÁ7Bï7G&ó◊3”Á2Á&W∆6RÜÊWr&VtWáÇ%Â≤"µ54R≤%“∑≈≤"µ54R≤%“≤B"¬&r"í¬""ì∞¢"""¿¢&66ñí#¢"""&6ˆÁ7B66ñì◊3”Á∂∆WBÛ“"#∂f˜"Ü6ˆÁ7B2ˆb2ó∂6ˆÁ7B„÷2Ê6ˆFUˆñÁDBÉì∂Ú≥÷„„”Ñdcbf„√”ÑdcTSı7G&ñÊrÊg&ˆ‘6ˆFUˆñÁBÜ‚”ÑdTSì¶„”””É3Ú"#¶„”””É###Ú"“#¶7◊&WGW&‚˜”∞¢""'–•Ùî‘tUı5ETDîıı$T‘$ƒR“µ“2∂VWÜV«W"76V÷&«í˜&FW"¬vóFÜ˜WB'Vñ∆FñÊrFÜR7GVFñÚ&ˆw&“f˜"˜&FñÊ'íTê¶f˜"ˆ÷ˆGV∆R¬˜'G2ñ‚≤&6ˆ˜&FñÊFW2Êß2#¢Ç'76R"¬'ï7G&ó"¬&66ñí"í¬&7W&¬Êß2#¢Ç'76R"¬'ï7G&ó"¬&66ñí"í¿¢&ñ÷vW7GVFñÚÊß2#¢Ç'76R"¬'ï7G&ó"ó“ÊóFV◊2Çì†¢ˆ6ˆFR“""Ê¶ˆñ‚ÖÙ•5Ùƒî‰U5µ˜'E“f˜"˜'Bñ‚˜'G2ê¢ñbˆ÷ˆGV∆R”“&ñ÷vW7GVFñÚÊß2#†¢Ùî‘tUı5ETDîıı$T‘$ƒRÊVÊBÖˆ6ˆFRê¢V«6S†¢Ù•5µˆ÷ˆGV∆U““ˆß5ˆgFW%ˆÜVFW"ÖÙ•5µˆ÷ˆGV∆U“¬ˆ6ˆFRê†¢2	˘IrˆÊRvíFÚ6˜íÊBˆÊRvíFÚ6≥¢VíÊß2w26˜ïFWáBávóFÇóG2f∆∆&6≤f˜"∆ñ‚áGGÊBˆ∆BvV%fñWw2íñ‚WfW'í÷ˆGV∆RFÜB6˜ñW2¿¢2ÊB6ˆÊfó&“Êß2w26¥6ˆÊfó&“áFÜR6Ü&VB6ÜVWBívÜW&RF6≤6∑2&Vf˜&RóB&W∆6W2ñ˜W"v˜&≤‚V6Ç÷ˆGV∆R7Fñ∆¬'VÁ2∆ˆÊRˆ‚óG2vR‡¶f˜"Öˆg&ˆ“¬ˆÊ÷Rí¬ˆñÁFÚñ‚≤Ç'VíÊß2"¬&6˜ïFWáB"ì¢Ç&6ÜBÊß2"¬&6ˆ˜&FñÊFW2Êß2"¬&ñ÷vW7GVFñÚÊß2"í¿¢Ç'VíÊß2"¬&∂VWW""ì¢Ç'FÜV÷RÊß2"¬'&V6˜&G2Êß2"¬&¶˜W&Ê¬Êß2"¬&6ˆ˜&FñÊFW2Êß2"¬&6ÜBÊß2"í¿¢Ç'&V6˜&G2Êß2"¬&F˜vÊ∆ˆEFWáB"ì¢Ç&6ÜBÊß2"¬í¿¢Ç'VíÊß2"¬&ˆÊ6R"ì¢Ç'&V6˜&G2Êß2"¬&¶˜W&Ê¬Êß2"¬&6&˜W6V¬Êß2"¬'&˜w2Êß2"¬'6ÜVWBÊß2"¬&6ˆÊfó&“Êß2"¬&6ˆ6Ü÷&≤Êß2"¬&6ˆ◊&RÊß2"¬&6ˆÁG&ˆ«2Êß2"¬&fñ∆R÷66óGíÊß2"¿¢'67&ˆ∆¬Êß2"¬'7vóF6ÇÊß2"í¿¢Ç&6ˆÊfó&“Êß2"¬&6¥6ˆÊfó&“"ì¢Ç&ñ÷vW7GVFñÚÊß2"¬ó“ÊóFV◊2Çì†¢f˜"ˆ÷ˆGV∆Rñ‚ˆñÁFÛ†¢ˆ6ˆFR“ˆß5˜F∂RÖˆg&ˆ“¬ˆÊ÷Rê¢ñbˆ÷ˆGV∆R”“&ñ÷vW7GVFñÚÊß2#†¢Ùî‘tUı5ETDîıı$T‘$ƒRÊVÊBÖˆ6ˆFRê¢V«6S†¢Ù•5µˆ÷ˆGV∆U““ˆß5ˆgFW%ˆÜVFW"ÖÙ•5µˆ÷ˆGV∆U“¬ˆ6ˆFRê¢2	˘8≤FÜR6á&ˆ÷R∂VW2óG26˜ñW2'íFÜRFV◊˜&'í6∆ó&ˆ&Bw2'V∆W2á6W76ñˆÂˆ6∆ó˜6fRì¢FÜR6÷RgVÊ7Fñˆ‚¬óG2∆ñ÷óG2g&ˆ“óFÜˆ‡•Ù•5≤&6á&ˆ÷RÊß2%““á6ÜV∆≈ˆß2Çí≤b&6ˆÁ7B4U54îÙÂÙ4ƒïÙ‘ÖÙTÂE$îU3◊µ4U54îÙÂÙ4ƒïÙ‘ÖÙTÂE$îU7“≈4U54îÙÂÙ4ƒïÙ‘ÖÙ4Ñ%3◊µ4U54îÙÂÙ4ƒïÙ‘ÖÙ4Ñ%7”µ∆‚ ¢≤"""&gVÊ7Fñˆ‚6W76ñˆ‰6∆ó6fRÜVÁG&ñW2«FWáBó∂ñbÇFWáBó&WGW&Âµ≤‚‚ÊVÁG&ñW5“¬&ÊıFWáB%”∂ñbáFWáBÊ∆VÊwFÉÂ4U54îÙÂÙ4ƒïÙ‘ÖÙ4Ñ%2ó&WGW&Âµ≤‚‚ÊVÁG&ñW5“¬'FˆÙ∆&vR%”∑&WGW&Âµ∑FWáB¬‚‚ÊVÁG&ñW2Êfñ«FW"ÜS”ÊR”◊FWáBï“Á6∆ñ6RÉ≈4U54îÙÂÙ4ƒïÙ‘ÖÙTÂE$îU2í¬'6fVB%◊–¢"""≤Ù•5≤&6á&ˆ÷RÊß2%“Á&V÷˜fW&VfóÇá6ÜV∆≈ˆß2Çííí2gFW"FÜR6ÜV∆¬óB6Ü&W2vóFÇv˜&∆@††¢27V66W76˜"Fˆˆ«3¢˜'F&∆R¬fW'6ñˆÊVB&W∆íFF≤ÊÚ7F˜&vR˜"ÊWGv˜&≤ñ‚FÜR÷ˆFV«2‡•ƒïı44ÑT‘“'7v"◊∆íÛ §t$DTÂÙt≈ïÖ2“Ç/	¯À"¬/	¯Àr"¬/	¯À2"¬/	¯ÿB"¬/	¯À≤"¬/	˙™Ç"ê§t$DTÂı$Ut$E2“Ç.*Ÿ"¬/	¯ÎR"¬/	¯ÍÇ"¬/	¯¯b"¬/	¯»Ç"¬/	˘(‚"¬/	˘®"¬/	˘"ê§ï$ÙÂïÙ4$E2“Ä¢Ç.K…Æä€8).kâæ8(û8ûK…Æä€8).ôhæ8N8˛8""¬.K…Æä€8ŒKà8NZ)~8é8Ú"¬.ä€K®æòÀ.8Œy˙ﬁ8˛8Æ8>8Ú"¬.iò.äàé8).ähæ8Ú"¬.y∫Óy®N8éhòæjÎ^8Œòn8æ8Æ8>8n8N8Ó8û8""í¿¢Ç.àzÆXπ^X…n8Óò.hŸ~ZYÆ8).j¯Óiz^hòæXZ^X©æ8û8(æ8""¬.àzÆXπ^X…n8ÓzÍyn8ŒhòæKŸŒjZ“"¬.XZ^X©æj»N8ŒôŸ.8B"¬.ZYÆ8Œi…ﬁ8æ8.8(≤"¬.àzÆXπ^X…n8éhòæKŸŒjZﬁ8ÓZ˚Ój˘N8~8û8""í¿¢Ç.ô∏nKäﬁiò.ôi>8).ZËé8(æ8˛8(8K©NXàn8Æ8ﬁ8æz+Æä®ﬁ8û8(æ8""¬.z+Æä®ﬁ8Œô∏nKäﬁ8).Z8Æ8í"¬.K©NXàn8˛KàûyõÓzy""¬.z+Æä®ﬁ8˛ã:ÆYX˛8~8.8(≤"¬.ZËé8(ﬁ8n8é8û8(æäŒXπ^8Œy∫Óy®N8).Zjé8.8n8N8Ó8û8""í¿¢Ç.{
XŸé8ÆyK>ä∏æ8Ó8˛8(8æ8ä™ŒiàÓiªé8ŒKàûXhÆ8.8(æ8""¬.{
XŸé8^8æäH~ôπ8Æk©nX)û8Œäh8(≤"¬.i Œ8æ89Æ8;Œ8+é8Œ8.8(≤"¬.yK>ä∏æ8æ8˛YﬁXòﬁ8).iªé8Ú"¬.{
XŸé8é8N8nä™ŒiàÓ8éZÈ˛ô©æ8Óã*h∏^8Œö9˛8Nò^8N8Ó8û8""í¿¢Ç.z¯{HN8ÓhâiÈŒ8).zYﬁ8>8n8K®ézÈ~8).K€˛8NXà~8>8˛8""¬.8ÆzYﬁ8N8Œz¯{HN8).[ã>khé8~8æ8û8(≤"¬.K®ézÈ~8˛i[ZŸ~8~äé8í"¬.8ÆzYﬁ8N8~h∏ﬁhòæ8û8(≤"¬.hâiÈŒ8).zYﬁ8nhòæjÎ^8ŒhâiÈŒ8).khé8~8n8N8Ó8û8""í¿¢Ç.àzÆyK8ÆyõÆh;>8Óh˘X{Æ[⁄.[»˛8˛XÎ>Z¯n8æKàzäÓöÓ8""¬.àzÆyK8).k.8(8Æ8Œ8(û[⁄.8).{âæ8(≤"¬.[⁄.[»˛8æ8˛YﬁXòﬁ8Œ8.8(≤"¬.h˘X{Æ8æ8˛{zXà~8Œ8.8(≤"¬.àzÆyK8éXãn{HN8ÓZ˚Ój˘N8~8û8""í¿¢ê††¶FVb∆ï˜&ÊFˆ“á7FFS¢ñÁBí”‚ñÁC†¢""'Ü˜'6ÜñgC3"v˜&B¬ñFVÁFñ6¬ñ‚óFÜˆ‚ÊB•3≤¶W&Úó2÷VBFÚfóÜVBÊˆÁ¶W&Ú7FFR‚"" ¢Ç“7FFR˜"ÉdC$#sîcP¢Ç„“áÇ√¬2íbÑddddddd`¢Ç„“Ç„‚p¢Ç„“áÇ√¬RíbÑddddddd`¢&WGW&‚ÇbÑddddddd`††¶FVb6˜VÁFW%ˆv&FV‚á6VVC¢ñÁB¬7FñˆÁ3¢∆ó7E∂ñÁE“í”‚Fñ7E∑7G"¬Áï”†¢""$V6Ç66WFVB≤Ú”ÛRÛ6ÜÊvW2FÜR6˜VÁFW"ÊB∆ÁG2ˆÊR&W&ˆGV6ñ&∆R6V∆¬‡†¢6GW&Fñˆ‚ó2ÊÚ÷˜‚&Wv&G2FWVÊBˆ‚VÊóVRˆ67WñVB6V∆«2ÜÊ˜B6˜VÁFW ¢f&÷ñÊrì≤FÜR&W7V«FñÊr&óB÷6≤ÊB7V6ñ÷VÁ26‚&R&WW6VB2FW7BñÁWG2‡¢VÊFÚó2&W∆ívóFÇFÜR∆7B7Fñˆ‚&V÷˜fVB¬&W6WBó2&W∆ívóFÇÊÚ7FñˆÁ2‡¢"" ¢ˆ&˜VÊFVEˆñÁBá6VVB¬'6VVB"¬¬Ñdddddddbê¢ñbÊ˜Bó6ñÁ7FÊ6RÜ7FñˆÁ2¬∆ó7Bí˜"∆V‚Ü7FñˆÁ2í‚Cìc†¢&ó6Rf«VTW'&˜"Ç&7FñˆÁ2◊W7B&R∆ó7BˆbB÷˜7BCìb7FW2"ê¢7FFR¬f«VR¬6V∆«2¬Üó7F˜'í“6VVB¬¬∑“¬≥–¢f˜"FV«Fñ‚7FñˆÁ3†¢ñbGóRÜFV«Fíó2Ê˜BñÁB˜"FV«FÊ˜Bñ‚Ç”¬”R¬”¬¬R¬ì†¢&ó6Rf«VTW'&˜"Ç&7FWó2≤Ú”¬≤Ú”R˜"≤Ú”"ê¢ÊWáE˜f«VR“÷ÇÇ”¬÷ñ‚É¬f«VR≤FV«Fíê¢ñbÊWáE˜f«VR”“f«VS†¢6ˆÁFñÁVP¢f«VR“ÊWáE˜f«VP¢Üó7F˜'í“Ö∑f«VU“≤Üó7F˜'íï≥£Ö–¢7FFR“∆ï˜&ÊFˆ“á7FFRê¢6V∆¬“7FFRRc@¢7FFR“∆ï˜&ÊFˆ“á7FFRê¢6V∆«5∂6V∆≈““t$DTÂÙt≈ïÖ5∑7FFRR∆V‚Ñt$DTÂÙt≈ïÖ2ï–¢÷6≤“7V“É√¬6V∆¬f˜"6V∆¬ñ‚6V∆«2ê¢&WGW&‚≤'66ÜV÷#¢ƒïı44ÑT‘¬'6VVB#¢6VVB¬'f«VR#¢f«VR¬&Üó7F˜'í#¢Üó7F˜'í¿¢&6V∆«2#¢µ∂6V∆¬¬6V∆«5∂6V∆≈’“f˜"6V∆¬ñ‚6˜'FVBÜ6V∆«2ï“¬&÷6≤#¢b'∂÷6≥£gá“"¿¢'&Wv&G2#¢∆ó7BÑt$DTÂı$Ut$E5≥¶∆V‚Ü6V∆«2íÚÚÖ“í¬&7FñˆÁ2#¢∆ó7BÜ7FñˆÁ2ó–††¶FVbó&ˆÁï˜&˜VÊBá6VVC¢ñÁB¬&˜VÊEˆñÊFWÉ¢ñÁBí”‚Fñ7E∑7G"¬Áï”†¢""$6áVff∆VB6óÇ÷6&BFV6≤¬Fá&VR6áVff∆VB6Üˆñ6W2¬ÊÚF¶6VÁB&WVFVB6&G27&˜72FV6∑2‚"" ¢ˆ&˜VÊFVEˆñÁBá6VVB¬'6VVB"¬¬Ñdddddddbê¢ˆ&˜VÊFVEˆñÁBá&˜VÊEˆñÊFWÇ¬'&˜VÊB"¬¬CìRê¢7FFR¬&Wfñ˜W2¬˜&FW"“6VVB¬ÊˆÊR¬µ–¢f˜"Úñ‚&ÊvRá&˜VÊEˆñÊFWÇÚÚ∆V‚Ñï$ÙÂïÙ4$E2í≤ì†¢˜&FW"“∆ó7Bá&ÊvRÜ∆V‚Ñï$ÙÂïÙ4$E2ííê¢f˜"íñ‚&ÊvRÜ∆V‚Ü˜&FW"í“¬¬”ì†¢7FFR“∆ï˜&ÊFˆ“á7FFRê¢¢“7FFRRÜí≤ê¢˜&FW%∂ï“¬˜&FW%∂•““˜&FW%∂•“¬˜&FW%∂ï–¢ñb&Wfñ˜W2”“˜&FW%≥”†¢˜&FW%≥“¬˜&FW%≥““˜&FW%≥“¬˜&FW%≥–¢&Wfñ˜W2“˜&FW%≤”–¢ñÊFWÇ“˜&FW%∑&˜VÊEˆñÊFWÇR∆V‚Ü˜&FW"ï–¢&ˆ◊B¬Á7vW"¬w&ˆÊs¬w&ˆÊs"¬Wá∆ÊFñˆ‚“ï$ÙÂïÙ4$E5∂ñÊFWÖ–¢7FFR“∆ï˜&ÊFˆ“á7FFR‚&˜VÊEˆñÊFWÇê¢6˜'&V7B“7FFRR0¢6Üˆñ6W2“∑w&ˆÊs¬w&ˆÊs%–¢6Üˆñ6W2ÊñÁ6W'BÜ6˜'&V7B¬Á7vW"ê¢&WGW&‚≤&6&B#¢ñÊFWÇ¬'&ˆ◊B#¢&ˆ◊B¬&6Üˆñ6W2#¢6Üˆñ6W2¬&6˜'&V7B#¢6˜'&V7B¬&Wá∆ÊFñˆ‚#¢Wá∆ÊFñˆÁ–††¶FVbFñ÷V∆ñÊUˆWfVÁG2ÜVÁG&ñW3¢∆ó7E∂Fñ7E∑7G"¬Áï’“í”‚∆ó7E∂Fñ7E∑7G"¬Áï’”†¢""$Wá∆ñ6óBUD2ñÁ7FÁG2¬6Ü˜v‚ñ‚V6ÇÊ÷VBî‰¶ˆÊS≤7F&∆RUD2˜&FW&ñÊr‡†¢FˆW2Ê˜Bñ◊∆V÷VÁB&ˆˆ∂ñÊr¬Ê˜Fñfñ6FñˆÁ2¬&V7W'&ñÊr66ÜVGV∆W2¬˜"W'6ó7FVÊ6R‡¢"" ¢ñ◊˜'BFFWFñ÷R2G@¢g&ˆ“¶ˆÊVñÊfÚñ◊˜'B¶ˆÊTñÊfÚ¬¶ˆÊTñÊfÙÊ˜Df˜VÊDW'&˜ ¢ñbÊ˜Bó6ñÁ7FÊ6RÜVÁG&ñW2¬∆ó7Bí˜"∆V‚ÜVÁG&ñW2í‚#Sc†¢&ó6Rf«VTW'&˜"Ç'&˜fñFRB÷˜7B#SbWfVÁG2"ê¢&W7V«B¬ñG2“µ“¬6WBÇê¢f˜"&˜rñ‚VÁG&ñW3†¢ñbÊ˜Bó6ñÁ7FÊ6Rá&˜r¬Fñ7Bí˜"6WBá&˜rí“≤&ñB"¬'FóF∆R"¬'¶ˆÊR"¬'WF5ˆ◊2'”†¢&ó6Rf«VTW'&˜"Ç&‚WfVÁBÜ2ñB¬FóF∆R¬¶ˆÊRÊBWF5ˆ◊2"ê¢ñFVÁFñfñW"“ˆñEˆfñV∆Bá&˜u≤&ñB%“¬&WfVÁBñB"¬ñG2ê¢FóF∆R“˜FWáEˆfñV∆Bá&˜u≤'FóF∆R%“¬'FóF∆R"¬#ê¢¶ˆÊR“&˜u≤'¶ˆÊR%–¢ñbÊ˜Bó6ñÁ7FÊ6Rá¶ˆÊR¬7G"í˜"Ê˜B&RÊgV∆∆÷F6Çá"%¥’¶◊£”ïÚ≤’“≤ÉÛ¢ı¥’¶◊£”ïÚ≤’“≤í¢"¬¶ˆÊRì†¢&ó6Rf«VTW'&˜"Ç'¶ˆÊR◊W7B&R‚î‰Ê÷R"ê¢÷ñ∆∆ó2“ˆ&˜VÊFVEˆñÁBá&˜u≤'WF5ˆ◊2%“¬'WF5ˆ◊2"¬SssÉ3cÉ¬##ÉìÉÉsììììíê¢G'ì†¢∆ˆ6¬“GBÊFFWFñ÷RÊg&ˆ◊Fñ÷W7F◊Ü÷ñ∆∆ó2Ú¬GBÁFñ÷W¶ˆÊRÁWF2íÊ7Fñ÷W¶ˆÊRÖ¶ˆÊTñÊfÚá¶ˆÊRíê¢WÜ6WB¶ˆÊTñÊfÙÊ˜Df˜VÊDW'&˜"2WÜ3†¢&ó6Rf«VTW'&˜"Ç'VÊ∂Ê˜v‚¶ˆÊR˜"÷ó76ñÊr7ó7FV“G¶FF"íg&ˆ“WÜ0¢&W7V«BÊVÊBá≤¢ß&˜r¬&ñB#¢ñFVÁFñfñW"¬'FóF∆R#¢FóF∆R¬&∆ˆ6¬#¢∆ˆ6¬Êó6ˆf˜&÷BáFñ÷W7V3“&÷ñ∆∆ó6V6ˆÊG2"ó“ê¢&WGW&‚6˜'FVBá&W7V«B¬∂Wì÷∆÷&F&˜s¢&˜u≤'WF5ˆ◊2%“ê††¶FVbFñ÷V∆ñÊU˜v∆≈˜Fı˜WF2áv∆√¢7G"¬¶ˆÊS¢7G"¬¢¬fˆ∆C¢ñÁB¬ÊˆÊR“ÊˆÊRí”‚ñÁC†¢""$6ˆÁfW'B∆ˆ6¬ˆñÁF÷VÁBFÚUD2‚&V¶V7B÷ó76ñÊrFñ÷W3≤&WVó&Rfˆ∆Bf˜"÷&ñwV˜W2Fñ÷W2‚"" ¢ñ◊˜'BFFWFñ÷R2G@¢g&ˆ“¶ˆÊVñÊfÚñ◊˜'B¶ˆÊTñÊfÚ¬¶ˆÊTñÊfÙÊ˜Df˜VÊDW'&˜ ¢ñbÊ˜Bó6ñÁ7FÊ6Ráv∆¬¬7G"í˜"Ê˜B&RÊgV∆∆÷F6Çá"%∆G≥G“’∆G≥'“’∆G≥'’E∆G≥'”•∆G≥'“"¬v∆¬ì†¢&ó6Rf«VTW'&˜"Ç&∆ˆ6¬Fñ÷R◊W7B&Rïïïí‘‘“‘DEDÑÉ§‘“"ê¢ñbfˆ∆Bó2Ê˜BÊˆÊRÊBáGóRÜfˆ∆Bíó2Ê˜BñÁB˜"fˆ∆BÊ˜Bñ‚É¬íì†¢&ó6Rf«VTW'&˜"Ç&fˆ∆B◊W7B&R˜""ê¢2&WW6RFÜRV&∆ñ2WfVÁBf∆ñFF˜"w2¶ˆÊRˆ∆ñ7íÊB7W˜'FVBvñÊF˜r‡¢Fñ÷V∆ñÊUˆWfVÁG2Ö∑≤&ñB#¢&6ÜV6≤"¬'FóF∆R#¢&6ÜV6≤"¬'¶ˆÊR#¢¶ˆÊR¬'WF5ˆ◊2#¢SssÉ3cÉ’“ê¢∆ˆ6¬¬G¢“GBÊFFWFñ÷RÊg&ˆ÷ó6ˆf˜&÷Báv∆¬í¬¶ˆÊTñÊfÚá¶ˆÊRê¢6ÊFñFFW2“µ–¢f˜"bñ‚É¬ì†¢ñÁ7FÁB“∆ˆ6¬Á&W∆6RáG¶ñÊfÛ◊G¢¬fˆ∆C÷bíÊ7Fñ÷W¶ˆÊRÜGBÁFñ÷W¶ˆÊRÁWF2ê¢ñbñÁ7FÁBÊ7Fñ÷W¶ˆÊRáG¢íÁ&W∆6RáG¶ñÊfÛ‘ÊˆÊRí”“∆ˆ6√†¢6ÊFñFFW2ÊVÊBÇÜñÁ7FÁB“GBÊFFWFñ÷RÉìs¬¬¬G¶ñÊfÛ÷GBÁFñ÷W¶ˆÊRÁWF2ííÚÚGBÁFñ÷VFV«FÜ÷ñ∆∆ó6V6ˆÊG3”íê¢6ÊFñFFW2“6˜'FVBá6WBÜ6ÊFñFFW2íê¢ñbÊ˜B6ÊFñFFW3†¢&ó6Rf«VTW'&˜"Ç'FÜó2∆ˆ6¬Fñ÷RFˆW2Ê˜BWÜó7Bñ‚FÜB¶ˆÊR"ê¢ñb∆V‚Ü6ÊFñFFW2í”“"ÊBfˆ∆Bó2ÊˆÊS†¢&ó6Rf«VTW'&˜"Ç'FÜó2∆ˆ6¬Fñ÷Rˆ67W'2Gvñ6S≤6Üˆ˜6Rfˆ∆C”˜"fˆ∆C”"ê¢÷ñ∆∆ó2“6ÊFñFFW5∂fˆ∆B˜"“ñb∆V‚Ü6ÊFñFFW2í”“"V«6R6ÊFñFFW5≥–¢ˆ&˜VÊFVEˆñÁBÜ÷ñ∆∆ó2¬'WF5ˆ◊2"¬SssÉ3cÉ¬##ÉìÉÉsììììíê¢&WGW&‚÷ñ∆∆ó0††¶FVb∆ïˆFˆ7V÷VÁBÇí”‚7G#†¢&ˆGí“Çs∆÷ñ‚6∆73“'Ví◊vR"FF◊∆ì„∆ÉÂ∆í7GVFñÛ¬ˆÉ‚p¢s«Óh´Œ8~8n[™ﬁ8).à+.8n88+û8+˛8;>89~8).ô∏n8(8(æ8.{YiÈŒ8˛8+~8;Œ88û8éi8ﬁKŸŒ8æ8(ûXhﬁx˚Ó8~8ﬁ8Ó8û8.K˘ﬁZŸé8;æòK˙8˛8~8Ó8æ8)>8#¬˜‚p¢s∆∆&V√Â6VVB∆ñÁWB6∆73“'Ví÷ñÁWB"FF◊6VVBGóS“&ÁV÷&W""÷ñ„“#"÷É“#C#ìCìcs#ìR"f«VS“#C"#„¬ˆ∆&V√‚p¢s«6V7Fñˆ‚6∆73“'Ví◊ÊV¬#„∆É#‰6˜VÁFW"v&FV„¬ˆÉ#„«FF◊f«VR&ˆ∆S“'7FGW2#„¬˜‚p¢s∆Fób6∆73“'Ví◊7GVFñÚ◊&˜r#„∆∆&V√Â7FW«6V∆V7BFF◊7FW„∆˜Fñˆ„„¬ˆ˜Fñˆ„„∆˜Fñˆ„„S¬ˆ˜Fñˆ„„∆˜Fñˆ„„¬ˆ˜Fñˆ„„¬˜6V∆V7C„¬ˆ∆&V√‚p¢s∆'WGFˆ‚6∆73“'Ví÷'WGFˆ‚"FF÷FV«F“##‚≤7FW¬ˆ'WGFˆ„„∆'WGFˆ‚6∆73“'Ví÷'WGFˆ‚"FF÷FV«F“"”#Ó(â"7FW¬ˆ'WGFˆ„‚p¢s∆'WGFˆ‚6∆73“'Ví÷'WGFˆ‚"FF◊VÊFÛÂVÊFÛ¬ˆ'WGFˆ„„∆'WGFˆ‚6∆73“'Ví÷'WGFˆ‚"FF◊&W6WCÂ&W6WC¬ˆ'WGFˆ„„¬ˆFóc‚p¢s∆FóbFF÷v&FV‚7Gñ∆S“&Fó7∆ì¶w&ñC∂w&ñB◊FV◊∆FR÷6ˆ«V÷Á3ß&WVBÉÇ∆÷ñÊ÷ÇÉ√g"íì∂v£GÇ"&ñ÷∆&V√“$vVÊW&FVBv&FV‚#„¬ˆFóc‚p¢s«FF◊&Wv&G3„¬˜„∆FWFñ«3„«7V÷÷'ìÂ&W∆íÊBvVÊW&FVBFF¬˜7V÷÷'ì„∆'WGFˆ‚6∆73“'Ví÷'WGFˆ‚"FF÷vVÊW&FVB÷Wá˜'C‰Wá˜'BvVÊW&FVBFW7BñÁWC¬ˆ'WGFˆ„‚p¢s«&R6∆73“'Ví÷˜WGWB"FF÷vVÊW&FVB7Gñ∆S“'vÜóFR◊76Sß&R◊w&∂˜fW&f∆˜r◊w&¶ÁóvÜW&R#„¬˜&S„∆∆&V√Â&W∆í•4Ù„«FWáF&V6∆73“'Ví÷ñÁWB"FF◊&W∆í&˜w3“#B"7Gñ∆S“'vñGFÉ£S∂&˜Ç◊6ó¶ñÊs¶&˜&FW"÷&˜Ç#„¬˜FWáF&V„¬ˆ∆&V√‚p¢s∆'WGFˆ‚6∆73“'Ví÷'WGFˆ‚"FF÷Wá˜'C‰Wá˜'BFÚFWáC¬ˆ'WGFˆ„‚∆'WGFˆ‚6∆73“'Ví÷'WGFˆ‚"FF÷ñ◊˜'CÂ&W∆íg&ˆ“FWáC¬ˆ'WGFˆ„‚p¢s«FF◊∆í◊7FGW2&ˆ∆S“'7FGW2#„¬˜„¬ˆFWFñ«3„¬˜6V7Fñˆ„‚p¢s«6V7Fñˆ‚6∆73“'Ví◊ÊV¬#„∆É#‰ó&ˆÁíVW7C¬ˆÉ#„«Óy˘æyªÓ8~8n8N8(æx+û8).òé8n8Éx+û8#nYX˛8~KàYé8~8Ó8û8#¬˜„«FF÷ó&ˆÁì„¬˜‚p¢s∆FóbFF÷6Üˆñ6W26∆73“'Ví◊7GVFñÚ◊&˜r#„¬ˆFóc„«FF◊66˜&S„¬˜„«FF÷Wá∆ÊFñˆ‚&ˆ∆S“'7FGW2#„¬˜‚p¢s∆'WGFˆ‚6∆73“'Ví÷'WGFˆ‚"FF÷ÊWáC‰ÊWáB6&C¬ˆ'WGFˆ„„¬˜6V7Fñˆ„„¬ˆ÷ñ„‚rê¢&WGW&‚&VÊFW%ˆFˆ7V÷VÁBáG'W7FVEˆáF÷√÷&ˆGí≤÷ˆGV∆U˜67&óBÖÙ•5≤'∆íÊß2%“í¬FóF∆S“%∆í7GVFñÚ"¬773÷'VÊF∆VEˆ772Çíê††¶FVbFñ÷V∆ñÊUˆFˆ7V÷VÁBÜVÁG&ñW3¢∆ó7E∂Fñ7E∑7G"¬Áï’“¬ÊˆÊR“ÊˆÊRí”‚7G#†¢&˜w2“Fñ÷V∆ñÊUˆWfVÁG2Öµ“ñbVÁG&ñW2ó2ÊˆÊRV«6RVÁG&ñW2ê¢FF“67&óEˆß6ˆ‚Ö∑∂≥¢&˜u∂µ“f˜"≤ñ‚Ç&ñB"¬'FóF∆R"¬'¶ˆÊR"¬'WF5ˆ◊2"ó“f˜"&˜rñ‚&˜w5“ê¢&ˆGí“Çs∆÷ñ‚6∆73“'Ví◊vR"FF◊Fñ÷V∆ñÊS„∆ÉÂ¶ˆÊVBFñ÷V∆ñÊS¬ˆÉ„«ÂUD>8Óiò.x+û8~Kän8û8YNK®éZÈÆ8Ó8+˛8*N8:8+Ó8;Œ8;>8).iàÓzKÆ8~8Ó8û8.K®é{HNòK˙8;æò	Æy˙^8;æK˘ﬁZŸé8˛äŒ8N8Ó8æ8)>8#¬˜‚p¢s∆f˜&“FF÷FB÷WfVÁB6∆73“'Ví◊ÊV¬"7Gñ∆S“&Fó7∆ì¶w&ñC∂v£'Ç#„∆∆&V¬7Gñ∆S“&Fó7∆ì¶w&ñC∂v£GÇ#ÂFóF∆R∆ñÁWB6∆73“'Ví÷ñÁWB"Ê÷S“'FóF∆R"&WVó&VB÷Ü∆VÊwFÉ“###„¬ˆ∆&V√‚p¢s∆∆&V¬7Gñ∆S“&Fó7∆ì¶w&ñC∂v£GÇ#‰∆ˆ6¬FFRÊBFñ÷R∆ñÁWB6∆73“'Ví÷ñÁWB"Ê÷S“'v∆¬"GóS“&FFWFñ÷R÷∆ˆ6¬"&WVó&VB÷ñ„“###””C£"÷É“##3í”"”3C#3£Sí#„¬ˆ∆&V√‚p¢s∆∆&V¬7Gñ∆S“&Fó7∆ì¶w&ñC∂v£GÇ#‰î‰¶ˆÊR∆ñÁWB6∆73“'Ví÷ñÁWB"Ê÷S“'¶ˆÊR"&WVó&VBf«VS“$6ñıFˆ∑ñÚ#„¬ˆ∆&V√‚p¢s∆∆&V¬7Gñ∆S“&Fó7∆ì¶w&ñC∂v£GÇ#Â&WVFVB∆ˆ6¬Fñ÷R«6V∆V7BÊ÷S“&fˆ∆B#„∆˜Fñˆ‚f«VS“"#‰6≤ñb÷&ñwV˜W3¬ˆ˜Fñˆ„„∆˜Fñˆ‚f«VS“##‰V&∆ñW#¬ˆ˜Fñˆ„„∆˜Fñˆ‚f«VS“##‰∆FW#¬ˆ˜Fñˆ„„¬˜6V∆V7C„¬ˆ∆&V√‚p¢s∆'WGFˆ‚6∆73“'Ví÷'WGFˆ‚"GóS“'7V&÷óB#‰FBWfVÁC¬ˆ'WGFˆ„„¬ˆf˜&”„∆FWFñ«3„«7V÷÷'ì‰ñ◊˜'BÚWá˜'BWfVÁG3¬˜7V÷÷'ì‚p¢s∆∆&V¬7Gñ∆S“&Fó7∆ì¶w&ñC∂v£GÇ#‰WfVÁG2•4Ù„«FWáF&V6∆73“'Ví÷ñÁWB"FF÷WfVÁG2&˜w3“#Ç"7Gñ∆S“'vñGFÉ£S∂&˜Ç◊6ó¶ñÊs¶&˜&FW"÷&˜Ç#‚r≤W66RÜFFí≤s¬˜FWáF&V„¬ˆ∆&V√‚p¢s∆'WGFˆ‚6∆73“'Ví÷'WGFˆ‚"FF◊&VÊFW"÷WfVÁG3Â6Ü˜rFñ÷V∆ñÊS¬ˆ'WGFˆ„„¬ˆFWFñ«3„«&ˆ∆S“'7FGW2"FF÷WfVÁG2◊7FGW3„¬˜„∆ˆ¬FF÷WfVÁB÷∆ó7C„¬ˆˆ√„¬ˆ÷ñ„‚rê¢&WGW&‚&VÊFW%ˆFˆ7V÷VÁBáG'W7FVEˆáF÷√÷&ˆGí≤÷ˆGV∆U˜67&óBÖÙ•5≤'Fñ÷V∆ñÊRÊß2%“í¬FóF∆S“%¶ˆÊVBFñ÷V∆ñÊR"¬773÷'VÊF∆VEˆ772Çíê††•Ù•5≤'∆íÊß2%““""" ¶Wá˜'B6ˆÁ7B44ÑT‘“'7v"◊∆íÛ"ƒt≈ïÖ3’≤/	¯À"¬/	¯Àr"¬/	¯À2"¬/	¯ÿB"¬/	¯À≤"¬/	˙™Ç%“≈$Ut$E3’≤.*Ÿ"¬/	¯ÎR"¬/	¯ÍÇ"¬/	¯¯b"¬/	¯»Ç"¬/	˘(‚"¬/	˘®"¬/	˘%”∞¶Wá˜'BgVÊ7Fñˆ‚ñÁFVvW"áb∆∆&V¬∆∆Ú∆Üíó∂ñbÇÁV÷&W"Êó4ñÁFVvW"ábó««c∆∆˜««cÊÜíóFá&˜rÊWrW'&˜"Ü∆&V¬≤"˜WBˆb&ÊvR"ì∑&WGW&‚g–¶Wá˜'BgVÊ7Fñˆ‚&ÊFˆ’v˜&Bá2ó∂∆WBÉ◊7«√ÉfC&#sñcS∑Ö„◊É√√3∑Ö„◊É„„„s∑Ö„◊É√√S∑&WGW&‚É„„„–¶Wá˜'BgVÊ7Fñˆ‚6˜VÁFW$v&FV‚á6VVB∆7FñˆÁ2ó∂ñÁFVvW"á6VVB¬'6VVB"√√Üfffffffbì∂ñbÇ'&íÊó4'&íÜ7FñˆÁ2ó«∆7FñˆÁ2Ê∆VÊwFÉ„CìbóFá&˜rÊWrW'&˜"Ç&7FñˆÁ2∆ñ÷óB"ì∂∆WB7FFS◊6VVB«f«VS”∆Üó7F˜'ì’≥”∂6ˆÁ7B6V∆«3÷ÊWr÷Çì∂f˜"Ü6ˆÁ7BBˆb7FñˆÁ2ó∂ñbÇ≤”¬”R¬”√√R√“ÊñÊ6«VFW2ÜBíóFá&˜rÊWrW'&˜"Ç&ñÁf∆ñB7FW"ì∂6ˆÁ7B„‘÷FÇÊ÷ÇÇ”ƒ÷FÇÊ÷ñ‚É«f«VR∂Bíì∂ñbÜ„””◊f«VRñ6ˆÁFñÁVS∑f«VS÷„∂Üó7F˜'ì’∑f«VR¬‚‚ÊÜó7F˜'ï“Á6∆ñ6RÉ√Çì∑7FFS◊&ÊFˆ’v˜&Bá7FFRì∂6ˆÁ7B6V∆√◊7FFRScC∑7FFS◊&ÊFˆ’v˜&Bá7FFRì∂6V∆«2Á6WBÜ6V∆¬ƒt≈ïÖ5∑7FFRTt≈ïÖ2Ê∆VÊwFÖ“ó÷∆WB÷6≥”„∂f˜"Ü6ˆÁ7B2ˆb6V∆«2Ê∂Wó2Çíñ÷6∑√”„√ƒ&ñtñÁBÜ2ì∑&WGW&Á∑66ÜV÷•44ÑT‘«6VVB«f«VR∆Üó7F˜'í∆6V∆«3•≤‚‚Ê6V∆«5“Á6˜'BÇÜ∆"ì”Ê≥“÷%≥“í∆÷6≥¶÷6≤ÁFı7G&ñÊrÉbíÁE7F'BÉb¬#"í«&Wv&G3•$Ut$E2Á6∆ñ6RÉƒ÷FÇÊf∆ˆ˜"Ü6V∆«2Á6ó¶RÛÇíí∆7FñˆÁ3•≤‚‚Ê7FñˆÁ5◊◊–¶Wá˜'BgVÊ7Fñˆ‚ó&ˆÁï&˜VÊBá6VVB∆ñÊFWÇó∂ñÁFVvW"á6VVB¬'6VVB"√√Üfffffffbì∂ñÁFVvW"ÜñÊFWÇ¬'&˜VÊB"√√CìRì∂∆WB7FFS◊6VVB«&Wfñ˜W3÷ÁV∆¬∆˜&FW#’µ”∂f˜"Ü∆WBFV6≥”∂FV6≥√‘÷FÇÊf∆ˆ˜"ÜñÊFWÇÙ4$E2Ê∆VÊwFÇì∂FV6≤≤≤ó∂˜&FW#‘4$E2Ê÷ÇÖÚ∆íì”Êíì∂f˜"Ü∆WBì÷˜&FW"Ê∆VÊwFÇ”∂ì„∂í““ó∑7FFS◊&ÊFˆ’v˜&Bá7FFRì∂6ˆÁ7B£◊7FFRRÜí≥ìµ∂˜&FW%∂ï“∆˜&FW%∂•’”’∂˜&FW%∂•“∆˜&FW%∂ï’◊÷ñbá&Wfñ˜W3””÷˜&FW%≥“ï∂˜&FW%≥“∆˜&FW%≥’”’∂˜&FW%≥“∆˜&FW%≥’”∑&Wfñ˜W3÷˜&FW"ÊBÇ”ó÷6ˆÁ7B6&C÷˜&FW%∂ñÊFWÇV˜&FW"Ê∆VÊwFÖ“≈∑&ˆ◊B∆Á7vW"«s«s"∆Wá∆ÊFñˆÂ”‘4$E5∂6&E”∑7FFS◊&ÊFˆ’v˜&Bá7FFUÊñÊFWÇì∂6ˆÁ7B6˜'&V7C◊7FFRS2∆6Üˆñ6W3’∑s«s%”∂6Üˆñ6W2Á7∆ñ6RÜ6˜'&V7B√∆Á7vW"ì∑&WGW&Á∂6&B«&ˆ◊B∆6Üˆñ6W2∆6˜'&V7B∆Wá∆ÊFñˆÁ◊–¶Wá˜'BgVÊ7Fñˆ‚f∆ñFFU&W∆íá&ró∂ñbÇ&w««&rÁ66ÜV÷”’44ÑT‘«ƒˆ&¶V7BÊ∂Wó2á&ríÁ6ˆ÷RÜ≥”‚≤'66ÜV÷"¬'6VVB"¬&7FñˆÁ2"¬&Á7vW'2%“ÊñÊ6«VFW2Ü≤ííóFá&˜rÊWrW'&˜"Ç&ñÁf∆ñB&W∆í66ÜV÷"ì∂6˜VÁFW$v&FV‚á&rÁ6VVB«&rÊ7FñˆÁ2ì∂ñbÇ'&íÊó4'&íá&rÊÁ7vW'2ó««&rÊÁ7vW'2Ê∆VÊwFÉ„CìW««&rÊÁ7vW'2Á6ˆ÷RÜ”‚ÁV÷&W"Êó4ñÁFVvW"Üó«∆√«∆„"íóFá&˜rÊWrW'&˜"Ç&ñÁf∆ñBÁ7vW'2"ì∑&WGW&Á∑66ÜV÷•44ÑT‘«6VVCß&rÁ6VVB∆7FñˆÁ3•≤‚‚Á&rÊ7FñˆÁ5“∆Á7vW'3•≤‚‚Á&rÊÁ7vW'5◊◊–¶Wá˜'BgVÊ7Fñˆ‚&ñÊE∆íá&ˆ˜C÷Fˆ7V÷VÁBó∂f˜"Ü6ˆÁ7B&˜Çˆb&ˆ˜BÁVW'ï6V∆V7F˜$∆¬Ç%∂FF◊∆ï“"íó∂6ˆÁ7BC◊3”Ê&˜ÇÁVW'ï6V∆V7F˜"á2ì∂∆WB6VVC”C"∆7FñˆÁ3’µ“∆Á7vW'3’µ“∆Á7vW&VC÷f«6S∂6ˆÁ7B6&G3÷ÊWr÷Çí∆6&DC÷ì”Á∂6ˆÁ7B∂Wì◊6VVB≤#¢"∂ì∂ñbÇ6&G2ÊÜ2Ü∂Wííñ6&G2Á6WBÜ∂Wí∆ó&ˆÁï&˜VÊBá6VVB∆ííì∑&WGW&‚6&G2ÊvWBÜ∂Wíó”∂6ˆÁ7B7FGW3◊C”‚BÇ%∂FF◊∆í◊7FGW5“"íÁFWáD6ˆÁFVÁC◊C∞¶6ˆÁ7BVW7C“Çì”Á∂ñbÜÁ7vW'2Ê∆VÊwFÉ„”CìRñÁ7vW&VC◊G'VS∂6ˆÁ7BñÊFWÉ÷Á7vW'2Ê∆VÊwFÇ“ÜÁ7vW&VCÛ£í∆6&C÷6&DBÜñÊFWÇì≤BÇ%∂FF÷ó&ˆÁï“"íÁFWáD6ˆÁFVÁC÷6&BÁ&ˆ◊C≤BÇ%∂FF÷6Üˆñ6W5“"íÁ&W∆6T6Üñ∆G&V‚Ç‚‚Ê6&BÊ6Üˆñ6W2Ê÷ÇÜ2∆íì”Á∂6ˆÁ7B#÷Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇ&'WGFˆ‚"ì∂"Ê6∆74Ê÷S“'Ví÷'WGFˆ‚#∂"ÁFWáD6ˆÁFVÁC÷3∂"ÊFó6&∆VC÷Á7vW&VC∂"ÊˆÊ6∆ñ6≥“Çì”Á∂ñbÜÁ7vW&VBó&WGW&„∂Á7vW'2ÁW6ÇÜíì∂Á7vW&VC◊G'VS≤BÇ%∂FF÷Wá∆ÊFñˆÂ“"íÁFWáD6ˆÁFVÁC“Üì””÷6&BÊ6˜'&V7CÚ.j⁄>äz>8"#¢.zŸN8É¢"∂6&BÊ6Üˆñ6W5∂6&BÊ6˜'&V7E“≤.8""í∂6&BÊWá∆ÊFñˆ„≤BÇ%∂FF÷6Üˆñ6W5“"íÁVW'ï6V∆V7F˜$∆¬Ç&'WGFˆ‚"íÊf˜$V6ÇÜ#”Ê"ÊFó6&∆VC◊G'VRì∑66˜&RÇì≤BÇ%∂FF÷ÊWáE“"íÊFó6&∆VC÷Á7vW'2Ê∆VÊwFÉ„”CìW”∑&WGW&‚'“íì≤BÇ%∂FF÷ÊWáE“"íÊFó6&∆VC“Á7vW&VG«∆Á7vW'2Ê∆VÊwFÉ„”CìS∑66˜&RÇó”∞¶6ˆÁ7B66˜&S“Çì”Á≤BÇ%∂FF◊66˜&U“"íÁFWáD6ˆÁFVÁC÷Á7vW'2Á&VGV6RÇÜ‚∆∆íì”Ê‚¥ÁV÷&W"Ü””÷6&DBÜííÊ6˜'&V7Bí√í≤"Ú"∂Á7vW'2Ê∆VÊwFá”∞¶6ˆÁ7B&VÊFW#“Çì”Á∂6ˆÁ7B#÷6˜VÁFW$v&FV‚á6VVB∆7FñˆÁ2í∆6V∆«3÷ÊWr÷á"Ê6V∆«2ì≤BÇ%∂FF◊f«VU“"íÁFWáD6ˆÁFVÁC“$6˜VÁC¢"∑"Áf«VR≤"+rVÊóVR6V∆«3¢"∑"Ê6V∆«2Ê∆VÊwFÉ≤BÇ%∂FF÷v&FVÂ“"íÁ&W∆6T6Üñ∆G&V‚Ç‚‚‰'&íÊg&ˆ“á∂∆VÊwFÉ£cG“¬ÖÚ∆íì”Á∂6ˆÁ7B3÷Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇ'7‚"ì∂2ÁFWáD6ˆÁFVÁC÷6V∆«2ÊvWBÜíó«¬,+r#∂2Á6WDGG&ñ'WFRÇ&&ñ÷∆&V¬"¬$6V∆¬"∂í≤#¢"∂2ÁFWáD6ˆÁFVÁBì∂2Á7Gñ∆RÊ775FWáC“'FWáB÷∆ñv„¶6VÁFW#∂fˆÁB◊6ó¶S£#GÉ∂÷ñ‚÷ÜVñváC£3'Ç#∑&WGW&‚7“íì≤BÇ%∂FF◊&Wv&G5“"íÁFWáD6ˆÁFVÁC“%&Wv&G3¢"≤á"Á&Wv&G2Ê¶ˆñ‚Ç""ó«¬#é8+æ8:æ8~i»Xâﬁ8Ó8+û8+˛8;>89r"ì≤BÇ%∂FF÷vVÊW&FVE“"íÁFWáD6ˆÁFVÁC“"#≤BÇ%∂FF◊VÊFı“"íÊFó6&∆VC“7FñˆÁ2Ê∆VÊwFÉ∑VW7BÇó”∞¢BÇ%∂FF◊6VVE“"íÊˆÊ6ÜÊvS“Çì”Á∑G'ó∑6VVC÷ñÁFVvW"ÑÁV÷&W"ÇBÇ%∂FF◊6VVE“"íÁf«VRí¬'6VVB"√√Üfffffffbì∂7FñˆÁ3’µ”∂Á7vW'3’µ”∂Á7vW&VC÷f«6S∂6&G2Ê6∆V"Çì≤BÇ%∂FF÷Wá∆ÊFñˆÂ“"íÁFWáD6ˆÁFVÁC“"#∑&VÊFW"Çì∑7FGW2Ç""ó÷6F6ÇÜRó∑7FGW2ÜRÊ÷W76vRó◊”∞¶f˜"Ü6ˆÁ7B"ˆb&˜ÇÁVW'ï6V∆V7F˜$∆¬Ç%∂FF÷FV«F“"íñ"ÊˆÊ6∆ñ6≥“Çì”Á∑G'ó∂ñbÜ7FñˆÁ2Ê∆VÊwFÉ„”CìbóFá&˜rÊWrW'&˜"Ç#Cìb7FñˆÁ2÷Üñ◊V“"ì∂7FñˆÁ2ÁW6ÇÑÁV÷&W"Ü"ÊFF6WBÊFV«Fí§ÁV÷&W"ÇBÇ%∂FF◊7FW“"íÁf«VRíì∑&VÊFW"Çó÷6F6ÇÜRó∑7FGW2ÜRÊ÷W76vRó◊”∞¢BÇ%∂FF◊VÊFı“"íÊˆÊ6∆ñ6≥“Çì”Á∂7FñˆÁ2Á˜Çì∑&VÊFW"Çó”≤BÇ%∂FF◊&W6WE“"íÊˆÊ6∆ñ6≥“Çì”Á∂7FñˆÁ3’µ”∑&VÊFW"Çó”∞¢BÇ%∂FF÷ÊWáE“"íÊˆÊ6∆ñ6≥“Çì”Á∂ñbÇÁ7vW&VG«∆Á7vW'2Ê∆VÊwFÉ„”CìRó&WGW&„∂Á7vW&VC÷f«6S≤BÇ%∂FF÷Wá∆ÊFñˆÂ“"íÁFWáD6ˆÁFVÁC“"#∑VW7BÇó”∞¢BÇ%∂FF÷vVÊW&FVB÷Wá˜'E“"íÊˆÊ6∆ñ6≥“Çì”Á≤BÇ%∂FF÷vVÊW&FVE“"íÁFWáD6ˆÁFVÁC‘•4Ù‚Á7G&ñÊvñgíá∑66ÜV÷¢'7v"÷vVÊW&FVB÷ñÁWBÛ"«&W∆ìß∑66ÜV÷•44ÑT‘«6VVB∆7FñˆÁ2∆Á7vW'7“«7V6ñ÷V„¶6˜VÁFW$v&FV‚á6VVB∆7FñˆÁ2ó“∆ÁV∆¬√"ó”∞¢BÇ%∂FF÷Wá˜'E“"íÊˆÊ6∆ñ6≥“Çì”Á≤BÇ%∂FF◊&W∆ï“"íÁf«VS‘•4Ù‚Á7G&ñÊvñgíá∑66ÜV÷•44ÑT‘«6VVB∆7FñˆÁ2∆Á7vW'7“ì∑7FGW2Ç%&W∆í&VGí"ó”∞¢BÇ%∂FF÷ñ◊˜'E“"íÊˆÊ6∆ñ6≥“Çì”Á∑G'ó∂6ˆÁ7BFWáC“BÇ%∂FF◊&W∆ï“"íÁf«VS∂ñbáFWáBÊ∆VÊwFÉ„óFá&˜rÊWrW'&˜"Ç'&W∆íFˆÚ∆&vR"ì∂6ˆÁ7B#◊f∆ñFFU&W∆íÑ•4Ù‚Á'6RáFWáBíì∑6VVC◊"Á6VVC∂7FñˆÁ3◊"Ê7FñˆÁ3∂Á7vW'3◊"ÊÁ7vW'3∂Á7vW&VC÷f«6S∂6&G2Ê6∆V"Çì≤BÇ%∂FF◊6VVE“"íÁf«VS◊6VVC≤BÇ%∂FF÷Wá∆ÊFñˆÂ“"íÁFWáD6ˆÁFVÁC“"#∑&VÊFW"Çì∑7FGW2Ç%&W∆ñVB"ó÷6F6ÇÜRó∑7FGW2Ç$ñÁf∆ñB&W∆ì¢"∂RÊ÷W76vRó◊”∑&VÊFW"Çó◊–¶ñbáGóVˆbFˆ7V÷VÁB”“'VÊFVfñÊVB"ñ&ñÊE∆íÇì∞¢"" •Ù•5≤'∆íÊß2%““&6ˆÁ7B4$E3“"≤ß6ˆ‚ÊGV◊2Ñï$ÙÂïÙ4$E2¬VÁ7W&Uˆ66ñì‘f«6Rí≤#µ∆‚"≤Ù•5≤'∆íÊß2%–†•Ù•5≤'Fñ÷V∆ñÊRÊß2%““""" ¶Wá˜'BgVÊ7Fñˆ‚Fñ÷V∆ñÊTWfVÁG2ÜVÁG&ñW2ó∂ñbÇ'&íÊó4'&íÜVÁG&ñW2ó«∆VÁG&ñW2Ê∆VÊwFÉ„#SbóFá&˜rÊWrW'&˜"Ç'&˜fñFRB÷˜7B#SbWfVÁG2"ì∂6ˆÁ7BñG3÷ÊWr6WBÇì∑&WGW&‚VÁG&ñW2Ê÷ÜS”Á∂ñbÇW«ƒˆ&¶V7BÊ∂Wó2ÜRíÁ6˜'BÇíÊ¶ˆñ‚Ç"¬"í”“&ñB«FóF∆R«WF5ˆ◊2«¶ˆÊR'««GóVˆbRÊñB”“'7G&ñÊr'«¬ıÂ∂◊£”ï’∂◊£”í’◊≥√3“BÚÁFW7BÜRÊñBó«∆ñG2ÊÜ2ÜRÊñBíóFá&˜rÊWrW'&˜"Ç&ñÁf∆ñBWfVÁBñB˜"fñV∆G2"ì∂ñG2ÊFBÜRÊñBì∂ñbáGóVˆbRÁFóF∆R”“'7G&ñÊr'«¬RÁFóF∆RÁG&ñ“Çó«≈≤‚‚ÊRÁFóF∆U“Ê∆VÊwFÉ„#««GóVˆbRÁ¶ˆÊR”“'7G&ñÊr'«¬ıÂ≤‘’¶◊£”ïÚµ“≤ÉÛ•¬ı≤‘’¶◊£”ïÚµ“≤í¢BÚÁFW7BÜRÁ¶ˆÊRó«¬ÁV÷&W"Êó4ñÁFVvW"ÜRÁWF5ˆ◊2ó«∆RÁWF5ˆ◊3√SssÉ3cÉ«∆RÁWF5ˆ◊3„##ÉìÉÉsììììíóFá&˜rÊWrW'&˜"Ç&ñÁf∆ñBWfVÁB"ì∂ÊWrñÁF¬‰FFUFñ÷Tf˜&÷BÇ&V‚"«∑Fñ÷U¶ˆÊS¶RÁ¶ˆÊW“ì∑&WGW&Á≤‚‚ÊW◊“íÁ6˜'BÇÜ∆"ì”ÊÁWF5ˆ◊2÷"ÁWF5ˆ◊2ó–¶Wá˜'BgVÊ7Fñˆ‚v∆≈FıWF2áv∆¬«¶ˆÊR∆fˆ∆C÷ÁV∆¬ó∂ñbáGóVˆbv∆¬”“'7G&ñÊr'«¬ıÂ∆G≥G“’∆G≥'“’∆G≥'’E∆G≥'”•∆G≥'“BÚÁFW7Báv∆¬ó«¬∂ÁV∆¬√√“ÊñÊ6«VFW2Üfˆ∆BíóFá&˜rÊWrW'&˜"Ç&ñÁf∆ñB∆ˆ6¬Fñ÷R˜"fˆ∆B"ì∂6ˆÁ7BC÷v∆ˆ&≈FÜó2ÂFV◊˜&√∂ñbÖCÚÂ∆ñ‰FFUFñ÷Ró∂∆WBGC∑G'ó∑GC’BÂ∆ñ‰FFUFñ÷RÊg&ˆ“áv∆¬«∂˜fW&f∆˜s¢'&V¶V7B'“ó÷6F6á∑Fá&˜rÊWrW'&˜"Ç&ñÁf∆ñBFFR"ó÷6ˆÁ7B¶ˆÊVC÷C”ÁGBÁFı¶ˆÊVDFFUFñ÷Rá¶ˆÊR«∂Fó6÷&ñwVFñˆ„¶G“ì∂∆WBC∑G'ó∑C◊¶ˆÊVBÇ'&V¶V7B"íÊWˆ6Ñ÷ñ∆∆ó6V6ˆÊG7÷6F6á∂6ˆÁ7BV&∆ñW#◊¶ˆÊVBÇ&V&∆ñW""í∆∆FW#◊¶ˆÊVBÇ&∆FW""ì∂ñbÇV&∆ñW"ÁFı∆ñ‰FFUFñ÷RÇíÊWV«2áGBó«¬∆FW"ÁFı∆ñ‰FFUFñ÷RÇíÊWV«2áGBíóFá&˜rÊWrW'&˜"Ç'FÜó2∆ˆ6¬Fñ÷RFˆW2Ê˜BWÜó7Bñ‚FÜB¶ˆÊR"ì∂ñbÜfˆ∆C””÷ÁV∆¬óFá&˜rÊWrW'&˜"Ç'FÜó2∆ˆ6¬Fñ÷Rˆ67W'2Gvñ6S≤6Üˆ˜6RV&∆ñW"˜"∆FW""ì∑C“Üfˆ∆Cˆ∆FW#¶V&∆ñW"íÊWˆ6Ñ÷ñ∆∆ó6V6ˆÊG7◊Fñ÷V∆ñÊTWfVÁG2Ö∑∂ñC¢&6ÜV6≤"«FóF∆S¢&6ÜV6≤"«¶ˆÊR«WF5ˆ◊3ßG’“ì∑&WGW&‚G÷6ˆÁ7B∑í∆“∆B∆Ç∆÷ñÂ”◊v∆¬Ê÷F6ÇÇı∆B≤ˆríÊ÷ÑÁV÷&W"í∆Êˆ÷ñÊ√‘FFRÂUD2áí∆“”∆B∆Ç∆÷ñ‚ì∂ñbÜÊWrFFRÜÊˆ÷ñÊ¬íÁFÙï4ı7G&ñÊrÇíÁ6∆ñ6RÉ√bí”◊v∆¬óFá&˜rÊWrW'&˜"Ç&ñÁf∆ñBFFR"ì∂6ˆÁ7Bf◊C÷ÊWrñÁF¬‰FFUFñ÷Tf˜&÷BÇ&V‚‘t""«∑Fñ÷U¶ˆÊSß¶ˆÊR«ñV#¢&ÁV÷W&ñ2"∆÷ˆÁFÉ¢#"÷FñvóB"∆Fì¢#"÷FñvóB"∆Ü˜W#¢#"÷FñvóB"∆÷ñÁWFS¢#"÷FñvóB"«6V6ˆÊC¢#"÷FñvóB"∆Ü˜W$7ñ6∆S¢&É#2'“í«'G3◊C”‰ˆ&¶V7BÊg&ˆ‘VÁG&ñW2Üf◊BÊf˜&÷EFı'G2áBíÊfñ«FW"á”ÁÁGóR”“&∆óFW&¬"íÊ÷á”Â∑ÁGóRƒÁV÷&W"áÁf«VRï“íí∆∆ˆ6√◊C”Á∂6ˆÁ7B◊'G2áBì∑&WGW&‚FFRÂUD2áÁñV"«Ê÷ˆÁFÇ”«ÊFí«ÊÜ˜W"«Ê÷ñÁWFR«Á6V6ˆÊBó“∆ˆfg6WG3÷ÊWr6WBÇì∂f˜"Ü∆WBÉ“”3c∂É√”3c∂Ç≥”bó∂6ˆÁ7BC÷Êˆ÷ñÊ¬∂Ç£3c∂ˆfg6WG2ÊFBÜ∆ˆ6¬áBí◊Bó÷6ˆÁ7B6ÊFñFFW3’≤‚‚Êˆfg6WG5“Ê÷ÜÛ”ÊÊˆ÷ñÊ¬÷ÚíÊfñ«FW"áC”Ê∆ˆ6¬áBì””÷Êˆ÷ñÊ¬íÁ6˜'BÇÜ∆"ì”Ê÷"ì∂ñbÇ6ÊFñFFW2Ê∆VÊwFÇóFá&˜rÊWrW'&˜"Ç'FÜó2∆ˆ6¬Fñ÷RFˆW2Ê˜BWÜó7Bñ‚FÜB¶ˆÊR"ì∂ñbÜ6ÊFñFFW2Ê∆VÊwFÉ„bffˆ∆C””÷ÁV∆¬óFá&˜rÊWrW'&˜"Ç'FÜó2∆ˆ6¬Fñ÷Rˆ67W'2Gvñ6S≤6Üˆ˜6RV&∆ñW"˜"∆FW""ì∂6ˆÁ7BC÷6ÊFñFFW5∂6ÊFñFFW2Ê∆VÊwFÉ„ÚÜfˆ∆G«√ì£”∑Fñ÷V∆ñÊTWfVÁG2Ö∑∂ñC¢&6ÜV6≤"«FóF∆S¢&6ÜV6≤"«¶ˆÊR«WF5ˆ◊3ßG’“ì∑&WGW&‚G–¶Wá˜'BgVÊ7Fñˆ‚&ñÊEFñ÷V∆ñÊRá&ˆ˜C÷Fˆ7V÷VÁBó∂f˜"Ü6ˆÁ7B&˜Çˆb&ˆ˜BÁVW'ï6V∆V7F˜$∆¬Ç%∂FF◊Fñ÷V∆ñÊU“"íó∂6ˆÁ7B&VÊFW#“Çì”Á∑G'ó∂6ˆÁ7BFWáC÷&˜ÇÁVW'ï6V∆V7F˜"Ç%∂FF÷WfVÁG5“"íÁf«VS∂ñbáFWáBÊ∆VÊwFÉ„óFá&˜rÊWrW'&˜"Ç&WfVÁG2FˆÚ∆&vR"ì∂6ˆÁ7B&˜w3◊Fñ÷V∆ñÊTWfVÁG2Ñ•4Ù‚Á'6RáFWáBíì∂&˜ÇÁVW'ï6V∆V7F˜"Ç%∂FF÷WfVÁB÷∆ó7E“"íÁ&W∆6T6Üñ∆G&V‚Ç‚‚Á&˜w2Ê÷ÜS”Á∂6ˆÁ7B∆ì÷Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇ&∆í"í«C÷Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇ'Fñ÷R"ì∑BÊFFUFñ÷S÷ÊWrFFRÜRÁWF5ˆ◊2íÁFÙï4ı7G&ñÊrÇì∑BÁFWáD6ˆÁFVÁC÷ÊWrñÁF¬‰FFUFñ÷Tf˜&÷BÇ&¶‘•"«∑Fñ÷U¶ˆÊS¶RÁ¶ˆÊR∆FFU7Gñ∆S¢&÷VFóV“"«Fñ÷U7Gñ∆S¢&∆ˆÊr"∆Ü˜W##¶f«6W“íÊf˜&÷BÜRÁWF5ˆ◊2ì∂∆íÊVÊBÜFˆ7V÷VÁBÊ7&VFUFWáDÊˆFRÜRÁFóF∆R≤"+r"∂RÁ¶ˆÊR≤"+r"í«Bì∑&WGW&‚∆ó“íì∂&˜ÇÁVW'ï6V∆V7F˜"Ç%∂FF÷WfVÁG2◊7FGW5“"íÁFWáD6ˆÁFVÁC◊&˜w2Ê∆VÊwFÇ≤"WfVÁG2ñ‚UD2˜&FW"'÷6F6ÇÜRó∂&˜ÇÁVW'ï6V∆V7F˜"Ç%∂FF÷WfVÁG2◊7FGW5“"íÁFWáD6ˆÁFVÁC“$ñÁf∆ñBWfVÁG3¢"∂RÊ÷W76vW◊”∂&˜ÇÁVW'ï6V∆V7F˜"Ç%∂FF◊&VÊFW"÷WfVÁG5“"íÊˆÊ6∆ñ6≥◊&VÊFW#∂6ˆÁ7Bf˜&”÷&˜ÇÁVW'ï6V∆V7F˜"Ç%∂FF÷FB÷WfVÁE“"ì∂f˜&“ÊˆÁ7V&÷óC÷S”Á∂RÁ&WfVÁDFVfV«BÇì∑G'ó∂6ˆÁ7BVÁG&ñW3‘•4Ù‚Á'6RÜ&˜ÇÁVW'ï6V∆V7F˜"Ç%∂FF÷WfVÁG5“"íÁf«VRí«v∆√÷f˜&“ÊV∆V÷VÁG2Áv∆¬Áf«VR«¶ˆÊS÷f˜&“ÊV∆V÷VÁG2Á¶ˆÊRÁf«VR∆fˆ∆C÷f˜&“ÊV∆V÷VÁG2Êfˆ∆BÁf«VR«WF5ˆ◊3◊v∆≈FıWF2áv∆¬«¶ˆÊR∆fˆ∆C””“"#ˆÁV∆√§ÁV÷&W"Üfˆ∆Bíì∂∆WB„”∑vÜñ∆RÜVÁG&ñW2Á6ˆ÷RÜS”ÊRÊñC””“&WfVÁB“"∂‚íñ‚≤≥∂6ˆÁ7B&˜s◊∂ñC¢&WfVÁB“"∂‚«FóF∆S¶f˜&“ÊV∆V÷VÁG2ÁFóF∆RÁf«VR«¶ˆÊR«WF5ˆ◊7”∑Fñ÷V∆ñÊTWfVÁG2Ö≤‚‚ÊVÁG&ñW2«&˜u“ì∂&˜ÇÁVW'ï6V∆V7F˜"Ç%∂FF÷WfVÁG5“"íÁf«VS‘•4Ù‚Á7G&ñÊvñgíÖ≤‚‚ÊVÁG&ñW2«&˜u“∆ÁV∆¬√"ì∑&VÊFW"Çó÷6F6ÇÜRó∂&˜ÇÁVW'ï6V∆V7F˜"Ç%∂FF÷WfVÁG2◊7FGW5“"íÁFWáD6ˆÁFVÁC÷RÊ÷W76vW◊”∑&VÊFW"Çó◊–¶ñbáGóVˆbFˆ7V÷VÁB”“'VÊFVfñÊVB"ñ&ñÊEFñ÷V∆ñÊRÇì∞¢"" †•Ù•5≤'7GVFñÚ÷VFñÚÊß2%““""" ¶Wá˜'BgVÊ7Fñˆ‚7&VFTVFñı∆ñW"Ü∆ˆB«&W&S“Çì”Á∑“«7F'EFñ÷V˜WC”C«vF6É◊∑“«∂vFU&FñÛ”„ÉR∆˜66ñ∆∆F˜#“'6ñÊR"«fˆ«V÷TF#“”á”◊∑“ó∂ñbÇÁV÷&W"Êó4fñÊóFRÜvFU&FñÚó«∆vFU&FñÛ√”«∆vFU&FñÛ„óFá&˜rÊWr&ÊvTW'&˜"Ç&vFU&FñÚ◊W7B&RfñÊóFRÁV÷&W"ñ‚É¬“"ì∂ñbÇ≤'6ñÊR"¬'G&ñÊv∆R"¬'7V&R"¬'6wFˆ˜FÇ%“ÊñÊ6«VFW2Ü˜66ñ∆∆F˜"ó«¬ÁV÷&W"Êó4fñÊóFRáfˆ«V÷TF"ó««fˆ«V÷TF#¬”c««fˆ«V÷TF#„óFá&˜rÊWr&ÊvTW'&˜"Ç&ñÁf∆ñB7ñÁFÇ˜FñˆÁ2"ì∂∆WB7ñÁFá3’µ“«Fˆ∂V„”∆g&÷S”«vF6ÜñÊs÷f«6R∆6Ê6V√“Çì”Á∑”∂6ˆÁ7B7F˜“Çì”Á∑Fˆ∂V‚≤≥∂6Ê6V¬Çì∂6Ê6V√“Çì”Á∑”∂ñbávF6ÜñÊró∑vF6ÜñÊs÷f«6S∂6Ê6VƒÊñ÷Fñˆ‰g&÷RÜg&÷Rì∑vF6ÇÁ˜6óFñˆ„Ú‚ÜÁV∆¬ó÷f˜"Ü6ˆÁ7B7ñÁFÇˆb7ñÁFá2ó7ñÁFÇÊFó7˜6RÇì∑7ñÁFá3’µ◊”∂6ˆÁ7Bfˆñ6VC“áFˆÊR«fˆñ6Rì”Á∂6ˆÁ7B&W6WC‘ˆ&¶V7BÊÜ4˜v‚áFˆÊRÁfˆñ6W3Û˜∑“«fˆñ6Rì˜FˆÊRÁfˆñ6W5∑fˆñ6U”¶ÁV∆¬ƒ÷∂S◊&W6WBbgFˆÊU∑&W6WBÊñÁ7G'V÷VÁE”∂ñbáGóVˆb÷∂R”“&gVÊ7Fñˆ‚"óFá&˜rÊWr&ÊvTW'&˜"Ç'VÊ∂Ê˜v‚fˆñ6S¢"∑fˆñ6Rì∑&WGW&‚ÊWr÷∂Rá≤‚‚Á&W6WBÊ˜FñˆÁ2«fˆ«V÷Sßfˆ«V÷TF'“ó”∑&WGW&Á∑7F˜∆7ñÊ2∆íá∆‚«fˆñ6Ró∑7F˜Çì∂6ˆÁ7B÷ñÊS◊Fˆ∂V‚∆6Ê6V∆∆VC÷ÊWr&ˆ÷ó6Rá&W6ˆ«fS”Á∂6Ê6V√“Çì”Á&W6ˆ«fRÜÁV∆¬ó“ì∑&W&RÇì∂6ˆÁ7B˜W&Fñˆ„“Ü7ñÊ2Çì”Á∂6ˆÁ7BFˆÊS÷vóB∆ˆBÇì∂ñbÜ÷ñÊR”◊Fˆ∂V‚ó&WGW&‚ÁV∆√∂∆WBFñ÷W#∑G'ó∂vóB&ˆ÷ó6RÁ&6RÖ∑FˆÊRÁ7F'BÇí∆6Ê6V∆∆VB∆ÊWr&ˆ÷ó6RÇÖÚ«&V¶V7Bì”Á∑Fñ÷W#◊6WEFñ÷V˜WBÇÇì”Á&V¶V7BÜÊWrW'&˜"Ç&VFñÚ7F'BFñ÷V˜WB"íí«7F'EFñ÷V˜WBó“ï“ó÷fñÊ∆«ó∂6∆V%Fñ÷V˜WBáFñ÷W"ó÷ñbÜ÷ñÊR”◊Fˆ∂V‚ó&WGW&‚ÁV∆√∂6ˆÁ7B÷FS÷ÊWr÷Çí∆˜v„÷S”‰•4Ù‚Á7G&ñÊvñgíÖ∂RÁG&6≥ÛˆÁV∆¬∆RÁfˆñ6SÛ˜fˆñ6SÛˆÁV∆≈“ì∂f˜"Ü6ˆÁ7BRˆb∆‚ó∂6ˆÁ7BÊ÷S÷RÁfˆñ6SÛ˜fˆñ6S∂ñbÜRÊÊ˜FS”÷ÁV∆««∆÷FRÊÜ2Ü˜v‚ÜRííñ6ˆÁFñÁVS∂6ˆÁ7B7ñÁFÉ“ÜÊ÷S”÷ÁV∆√ˆÊWrFˆÊRÂ7ñÁFÇá∑fˆ«V÷Sßfˆ«V÷TF"∆˜66ñ∆∆F˜#ß∑GóS¶˜66ñ∆∆F˜'◊“ìßfˆñ6VBáFˆÊR∆Ê÷RííÁFÙFW7FñÊFñˆ‚Çì∂÷FRÁ6WBÜ˜v‚ÜRí«7ñÁFÇì∑7ñÁFá2ÁW6Çá7ñÁFÇó÷ñbáFˆÊRÊ∆ˆFVBó∑G'ó∂vóB&ˆ÷ó6RÁ&6RÖ∑FˆÊRÊ∆ˆFVBÇí∆6Ê6V∆∆VB∆ÊWr&ˆ÷ó6RÇÖÚ«&V¶V7Bì”Á∑Fñ÷W#◊6WEFñ÷V˜WBÇÇì”Á&V¶V7BÜÊWrW'&˜"Ç&VFñÚ∆ˆBFñ÷V˜WB"íí«7F'EFñ÷V˜WBó“ï“ó÷fñÊ∆«ó∂6∆V%Fñ÷V˜WBáFñ÷W"ó÷ñbÜ÷ñÊR”◊Fˆ∂V‚ó&WGW&‚ÁV∆«÷6ˆÁ7BÊ˜s◊FˆÊRÊÊ˜rÇí≥„S∂f˜"Ü6ˆÁ7BRˆb∆‚ññbÜRÊÊ˜FR÷ÁV∆¬ñ÷FRÊvWBÜ˜v‚ÜRííÁG&ñvvW$GF6µ&V∆V6RÜRÊÊ˜FR∆RÊGW&FñˆÂ˜W2ÛSb¶vFU&FñÚ∆Ê˜r∂RÁ7F'E˜W2ÛSbì∂ñbávF6ÇÁ˜6óFñˆÁ««vF6ÇÊVÊBó∂6ˆÁ7B6∆ˆ6≥◊FˆÊRÊvWD6ˆÁFWáBÇíÁ&t6ˆÁFWáB∆VÊC‘÷FÇÊ÷ÇÉ¬‚‚Á∆‚Ê÷ÜS”‚ÜRÁ7F'E˜W2∂RÊGW&FñˆÂ˜W2íÛSbíí«Fñ6≥“Çì”Á∂ñbÜ÷ñÊR”◊Fˆ∂V‚ó&WGW&„∂6ˆÁ7BV∆6VC÷6∆ˆ6≤Ê7W'&VÁEFñ÷R÷Ê˜s∂ñbÜV∆6VC„÷VÊBó∑7F˜Çì∑vF6ÇÊVÊCÚ‚Çì∑&WGW&Á÷ñbÜV∆6VC„”óvF6ÇÁ˜6óFñˆ„Ú‚ÜV∆6VBì∂g&÷S◊&WVW7DÊñ÷Fñˆ‰g&÷RáFñ6≤ó”∑vF6ÜñÊs◊G'VS∂g&÷S◊&WVW7DÊñ÷Fñˆ‰g&÷RáFñ6≤ó◊&WGW&‚÷FRÁ6ó¶S˜∆‚Êfñ«FW"ÜS”ÊRÊÊ˜FR÷ÁV∆¬íÊ∆VÊwFÉ£“íÇì∑&WGW&‚&ˆ÷ó6RÁ&6RÖ∂˜W&Fñˆ‚∆6Ê6V∆∆VE“ó◊◊–¢"" †•Ù•5≤'6gÇÊß2%““""" ¢ÚÚ&ˆ6VGW&¬6˜VÊB÷VffV7B&ñ÷óFófW3¢vW7GW&R◊6fRvV$VFñÚ∆ñfV7ñ6∆RÜîı0¢ÚÚ&W7V÷RˆñÁFW''WFVB&V6˜fW'í¬7GV6≤÷6∆ˆ6≤&V'Vñ∆Bí¬ñF∆RÊ¬fˆñ6R'VFvWB¿¢ÚÚvVÊW&FVB&WfW&"¬FˆÊRˆÊˆó6Rˆ6∆ñÊ≤fˆñ6W2¬ÊB&R◊&VÊFW&VBv∆72'&V≤‡¢ÚÚWáG&7FVBg&ˆ“&∆VÊˆ7'VÊ6Ç÷6ˆFRB6S&cV3CV33c&666#s6Ccv#ñcÜC&Ü&ScÄ¢ÚÚávV"ˆß2ˆVFñÚÊß26gÇ6˜&R≤vV"ˆß2˜V«Fñ÷FRˆv∆72◊6˜VÊBÊß2ì≤v÷R◊7V6ñfñ0¢ÚÚ6˜VÊG2¬÷˜FñbF&∆W2ÊBFÜRW7G&V“v÷R6˜W∆ñÊw2&RÊ˜BñÊ6«VFVB‡¢ÚÚ6˜ó&ñváBÜ2í##b&∆VÊ‚‘ïB∆ñ6VÁ6Rá6VRfVÊF˜"ˆ7'VÊ6Ç÷6ˆFR‘ƒî4TÂ4Rí‡¶6ˆÁ7B$4R“#c„c3≤ÚÚ3@¶6ˆÁ7Bá¢“á6V÷íí”‚$4R¢÷FÇÁ˜rÉ"¬6V÷íÚ"ì∞¶6ˆÁ7B‰ÙeDU"“∞¶6ˆÁ7B¶óGFW"“Ü◊B“„bí”‚≤Ñ÷FÇÁ&ÊFˆ“Çí“„Rí¢"¢◊C∞†¶Wá˜'B6∆726gÇ∞¢6ˆÁ7G'V7F˜"Çí∞¢FÜó2Ê7GÇ“ÁV∆√∞¢FÜó2Áfˆ«V÷R“„s∞¢FÜó2Ê◊WFVB“f«6S∞¢FÜó2Ê∆7B“ÊWr÷Çì∞¢FÜó2ÊÊ“vv∂Rs≤ÚÚvv∂Rr¬v6∆VWrá7W7VÊFVB'íÊ6ÜV6≤í¬wv∂ñÊrrá&W7V÷RÇí6∂VBf˜"ê¢FÜó2Ê∆7E6˜VÊDB“∞¢FÜó2ÊÊˆ≤“Çí”‚G'VS∞¢FÜó2ÊÊFñ÷W"“∞¢FÜó2Á&W7V÷T6∂VDB“≤ÚÚvÜV‚Ffó'7B6∂VB7W7VÊFVB6ˆÁFWáBFÚ&W7V÷RÜñÊóBì≤ˆÊ6RóB'VÁ0¢–†¢ÚÚWfW'í"3¢7W7VÊBFÜR6ˆÁFWáBvÜV‚Ê˜FÜñÊrÜ26˜VÊFVBf˜"‰ÙeDU"6V6ˆÊG2á6VR‰ÙeDU"ê¢Ê6ÜV6≤Çí∞¢6ˆÁ7B7GÇ“FÜó2Ê7GÉ∞¢ñbÜ7GÇbbFÜó2ÊÊ””“v6∆VWrbb7GÇÁ7FFR””“w'VÊÊñÊrríFÜó2ÊÊ“vv∂Rs≤ÚÚ&W7V÷VB'íFÜñÊóBí˜"FÜR6˜VÊBFW7@¢ñbÇ7GÇ«¬FÜó2ÊÊ”“vv∂Rr«¬7GÇÁ7FFR”“w'VÊÊñÊrr«¬GóVˆb7GÇÁ7W7VÊB”“vgVÊ7Fñˆ‚rí&WGW&„∞¢ñbáFÜó2ÊÜV∆Bí&WGW&„≤ÚÚÜV∆B6˜VÊBÜ6∆∆W"◊6WBí∂VW2FÜR6ˆÁFWáBv∂P¢ñbáW&f˜&÷Ê6RÊÊ˜rÇí“FÜó2Ê∆7E6˜VÊDB¬‰ÙeDU"¢«¬FÜó2ÊÊˆ≤Çíí&WGW&„∞¢FÜó2ÊÊ“v6∆VWs∞¢FÜó2Á&W7V÷T6∂VDB“∞¢FÜó2Ê6∆ˆ6¥÷&≤“ÁV∆√≤ÚÚFÜR6∆ˆ6≤7F˜2ˆ‚W'˜6S¢Ê˜B7GV6≤6∆ˆ6≤Ü6∆ˆ6µ7GV6≤ê¢7GÇÁ7W7VÊBÇíÊ6F6ÇÇÇí”‚áFÜó2ÊÊ“vv∂Rríì∞¢–†¢ÚÚ6˜VÊBó2&VñÊr÷FRvÜñ∆RFÜR6ˆÁFWáBÊ3¢&W7V÷RóBáFÜR6˜VÊBvóG2ˆ‚FÜR7F˜VB6∆ˆ6≤ê¢v∂RÇí∞¢6ˆÁ7B7GÇ“FÜó2Ê7GÉ∞¢FÜó2ÊÊ“wv∂ñÊrs∞¢7GÄ¢Á&W7V÷RÇê¢ÁFÜV‚ÇÇí”‚∞¢FÜó2ÊÊ“vv∂Rs∞¢FÜó2Ê6∆ˆ6¥÷&≤“≤v∆√¢W&f˜&÷Ê6RÊÊ˜rÇí¬VFñÛ¢7GÇÊ7W'&VÁEFñ÷R”∞¢“ê¢Ê6F6ÇÇÇí”‚áFÜó2ÊÊ“vv∂Rríì∞¢–†¢ÚÚ6∆∆VBˆ‚WfW'íFÚ∂Wí‚ïÜˆÊRÖ6f&íÚÜˆ÷R◊67&VV‚íÊVVG2Fá&VRFÜñÊw3†¢ÚÚ“&W7V÷RÇíg&ˆ“vW7GW&Rîı26˜VÁG2áF˜V6ÜVÊBÚ6∆ñ6≤¬Ê˜BF˜V6á7F'BÚˆñÁFW&F˜v„¢÷ñ‚Êß2∆ó7FVÁ2FÚ&˜FÇê¢ÚÚ“WfW'í7FFR˜FÜW"FÜ‚''VÊÊñÊr"&W7V÷VC¢îı2∆VfW26ˆÁFWáB&ñÁFW''WFVB"ÜÊ˜B'7W7VÊFVB"ígFW"FÜP¢ÚÚv2ñ‚FÜR&6∂w&˜VÊB¬6∆¬˜"Ê˜FÜW"w26˜VÊB¬ÊBFÜRˆ∆B6ÜV6≤ÊWfW"&W7V÷VBFÜBˆÊP¢ÚÚ“6ˆÁFWáBFÜB6ó2''VÊÊñÊr"'WBvÜ˜6R6∆ˆ6≤7F˜VBá6VV‚ˆ‚îı2gFW"‚VFñÚ&˜WFR6ÜÊvRíó0¢ÚÚ6∆˜6VBÊB'Vñ«Bvñ‡¢ÚÚˆÊR◊6◊∆R6ñ∆VÁB6˜VÊBó2∆ñVBñ‚FÜRvW7GW&RFˆÚ¬FÜRW7V¬víFÚ˜V‚îı2VFñÚ‡¢ñÊóBÇí∞¢FÜó2Ê∆7E6˜VÊDB“W&f˜&÷Ê6RÊÊ˜rÇì≤ÚÚF˜"∂Wì¢6ˆ÷WFÜñÊr÷í6˜VÊBÊ˜r¬ÊÚÊ&ñváBgFW"ó@¢ñbáFÜó2Ê7GÇí∞¢6ˆÁ7B7B“FÜó2Ê7GÇÁ7FFS∞¢ñbá7B””“v6∆˜6VBrí∞¢FÜó2Á&V'Vñ∆BÇì∞¢&WGW&„∞¢–¢ñbá7B”“w'VÊÊñÊrrí∞¢ÚÚ7Fñ∆¬'7W7VÊFVB"÷˜&RFÜ‚"2gFW"‚V&∆ñW"F6∂VBf˜"&W7V÷RÇì¢FÜB6ˆÁFWáBFˆW2Ê˜B&W7V÷Rá6VV‚ñ‡¢ÚÚÜVF∆W726á&ˆ÷Rˆ‚vñÊF˜w2'VÊÊW"gFW"&V∆ˆBí‚ÊWrˆÊR¬ñÁ6ñFRFÜó2F‚Ç&ñÁFW''WFVB"vóG3¢îı0¢ÚÚvófW2óB&6≤gFW"6∆¬‚ê¢6ˆÁ7B6∂VB“FÜó2Á&W7V÷T6∂VDC∞¢ñbá7B””“w7W7VÊFVBrbb6∂VBbbW&f˜&÷Ê6RÊÊ˜rÇí“6∂VB‚#í∞¢FÜó2Á&V'Vñ∆BÇì∞¢&WGW&„∞¢–¢ñbÇ6∂VBíFÜó2Á&W7V÷T6∂VDB“W&f˜&÷Ê6RÊÊ˜rÇì∞¢ñbáFÜó2ÊÊ””“v6∆VWríFÜó2Áv∂RÇì∞¢V«6RFÜó2Ê7GÇÁ&W7V÷RÇíÊ6F6ÇÇÇí”‚∑“ì∞¢FÜó2ÁVÊ∆ˆ6µFñ6≤Çì∞¢“V«6RñbáFÜó2Ê6∆ˆ6µ7GV6≤ÇííFÜó2Á&V'Vñ∆BÇì∞¢V«6RFÜó2Ê6∆ˆ6¥÷&≤“≤v∆√¢W&f˜&÷Ê6RÊÊ˜rÇí¬VFñÛ¢FÜó2Ê7GÇÊ7W'&VÁEFñ÷R”∞¢&WGW&„∞¢–¢6ˆÁ7B2“vñÊF˜r‰VFñÙ6ˆÁFWáB«¬vñÊF˜rÁvV&∂óDVFñÙ6ˆÁFWáC∞¢ñbÇ2í&WGW&„∞¢6ˆÁ7B7GÇ“áFÜó2Ê7GÇ“ÊWr2Çíì∞¢FÜó2ÊÊ“vv∂Rs∞¢FÜó2Á&W7V÷T6∂VDB“∞¢ÚÚ'VÊÊñÊrvñ„¢FÜRÊWáB7W7VÊFVB7FFRÜÊ¬FÜR&6∂w&˜VÊBí7F'G2ÊWr6˜VÁBf˜"ñÊóBÇê¢7GÇÊFDWfVÁD∆ó7FVÊW#Ú‚Çw7FFV6ÜÊvRr¬Çí”‚∞¢ñbÜ7GÇÁ7FFR””“w'VÊÊñÊrrbbFÜó2Ê7GÇ””“7GÇíFÜó2Á&W7V÷T6∂VDB“∞¢“ì∞¢ñbÇFÜó2ÊÊFñ÷W"bbGóVˆbFˆ7V÷VÁB”“wVÊFVfñÊVBríFÜó2ÊÊFñ÷W"“6WDñÁFW'f¬ÇÇí”‚FÜó2ÊÊ6ÜV6≤Çí¬#ì∞¢FÜó2Âˆ'Vñ∆BÇì∞¢ñbÜ7GÇÁ7FFR”“w'VÊÊñÊrrí7GÇÁ&W7V÷RÇíÊ6F6ÇÇÇí”‚∑“ì∞¢FÜó2ÁVÊ∆ˆ6µFñ6≤Çì∞¢–†¢ÚÚFÜR6ñvÊ¬6Üñ‚ˆ‚FÜó2Ê7GÇÜ∆ófR6ˆÁFWáBg&ˆ“ñÊóB¬˜"&VÊFW%6gÇw2ˆff∆ñÊRˆÊRê¢ˆ'Vñ∆BÇí∞¢ÚÚ6ñvÊ¬6Üñ‚'Vñ«Bf˜"vVñváC†¢ÚÚ'W2)H)JŒ)HG'í)H)H)H)H)H)H)H)H)H)H)H)H)H)H)H)H)H)H)H)H)H)H)H)H)H)H)H)H)H)H)H)H)I ¢ÚÚ)IN)H÷ñG2Ü&ÊG72í(i"FÊÇ6GW&Fñˆ‚)H)H)KN(i"÷7FW"(i"∆˜r6ÜV∆bÜ&ˆGíí(i"&W6VÊ6P¢ÚÚ(i"v«VR6ˆ◊&W76˜"(i"∆ñ÷óFW"(i"˜W@¢ÚÚ&∆∆V¬6GW&Fñˆ‚FG2Ü&÷ˆÊñ72FÚFÜñ‚6˜VÊG2vóFÜ˜WB◊VFGññÊrFÜR∆˜rVÊC∞¢ÚÚFÜR∆˜r6ÜV∆b≤7V"∆ñW'2vófRÜóG2FÜVó"vVñváC≤FÜR∆ñ÷óFW"∂VW2&ñrvñÁ26∆V‚‡¢6ˆÁ7B7GÇ“FÜó2Ê7GÉ∞¢FÜó2Ê'W2“7GÇÊ7&VFTvñ‚Çì∞¢FÜó2Ê÷7FW"“7GÇÊ7&VFTvñ‚Çì∞¢FÜó2Ê÷7FW"Êvñ‚Áf«VR“FÜó2Ê◊WFVBÚ¢FÜó2Áfˆ«V÷S∞¢FÜó2Ê'W2Ê6ˆÊÊV7BáFÜó2Ê÷7FW"ì∞¢6ˆÁ7B6Dñ‚“7GÇÊ7&VFT&óVDfñ«FW"Çì∞¢6Dñ‚ÁGóR“v&ÊG72s∞¢6Dñ‚Êg&WVVÊ7íÁf«VR“cS∞¢6Dñ‚ÂÁf«VR“„SS∞¢6ˆÁ7B6ÜW"“7GÇÊ7&VFUvfU6ÜW"Çì∞¢6ÜW"Ê7W'fR“FÜó2Â˜6D7W'fRÉ2„"ì∞¢6ÜW"Ê˜fW'6◊∆R“s'Çs∞¢6ˆÁ7B6D˜WB“7GÇÊ7&VFTvñ‚Çì∞¢6D˜WBÊvñ‚Áf«VR“„#C∞¢FÜó2Ê'W2Ê6ˆÊÊV7Bá6Dñ‚íÊ6ˆÊÊV7Bá6ÜW"íÊ6ˆÊÊV7Bá6D˜WBíÊ6ˆÊÊV7BáFÜó2Ê÷7FW"ì∞¢6ˆÁ7B&ˆGí“7GÇÊ7&VFT&óVDfñ«FW"Çì∞¢&ˆGíÁGóR“v∆˜w6ÜV∆bs∞¢&ˆGíÊg&WVVÊ7íÁf«VR“3∞¢&ˆGíÊvñ‚Áf«VR“S∞¢6ˆÁ7B&W6VÊ6R“7GÇÊ7&VFT&óVDfñ«FW"Çì∞¢&W6VÊ6RÁGóR“wV∂ñÊrs∞¢&W6VÊ6RÊg&WVVÊ7íÁf«VR“3#∞¢&W6VÊ6RÂÁf«VR“„É∞¢&W6VÊ6RÊvñ‚Áf«VR“„S∞¢6ˆÁ7Bv«VR“7GÇÊ7&VFTGñÊ÷ñ746ˆ◊&W76˜"Çì∞¢v«VRÁFá&W6Üˆ∆BÁf«VR“”É∞¢v«VRÊ∂ÊVRÁf«VR“É∞¢v«VRÁ&FñÚÁf«VR“3∞¢v«VRÊGF6≤Áf«VR“„c∞¢v«VRÁ&V∆V6RÁf«VR“„É∞¢6ˆÁ7B∆ñ÷óB“7GÇÊ7&VFTGñÊ÷ñ746ˆ◊&W76˜"Çì∞¢∆ñ÷óBÁFá&W6Üˆ∆BÁf«VR“”"„S∞¢∆ñ÷óBÊ∂ÊVRÁf«VR“∞¢∆ñ÷óBÁ&FñÚÁf«VR“#∞¢∆ñ÷óBÊGF6≤Áf«VR“„∞¢∆ñ÷óBÁ&V∆V6RÁf«VR“„É∞¢FÜó2Ê÷7FW"Ê6ˆÊÊV7BÜ&ˆGííÊ6ˆÊÊV7Bá&W6VÊ6RíÊ6ˆÊÊV7BÜv«VRíÊ6ˆÊÊV7BÜ∆ñ÷óBíÊ6ˆÊÊV7BÜ7GÇÊFW7FñÊFñˆ‚ì∞¢ÚÚF&∂W"¬∆ˆÊvW"&ˆˆ“6Ú&ñr÷ˆ÷VÁG2ÜfRFñ¿¢FÜó2ÁfW&"“7GÇÊ7&VFT6ˆÁfˆ«fW"Çì∞¢FÜó2ÁfW&"Ê'VffW"“FÜó2Âˆñ◊V«6RÉ"„Ç¬"„Çì∞¢6ˆÁ7BfW&%FˆÊR“7GÇÊ7&VFT&óVDfñ«FW"Çì∞¢fW&%FˆÊRÁGóR“v∆˜w72s∞¢fW&%FˆÊRÊg&WVVÊ7íÁf«VR“S#∞¢6ˆÁ7BfW&$˜WB“7GÇÊ7&VFTvñ‚Çì∞¢fW&$˜WBÊvñ‚Áf«VR“„3C∞¢FÜó2ÁfW&"Ê6ˆÊÊV7BáfW&%FˆÊRíÊ6ˆÊÊV7BáfW&$˜WBíÊ6ˆÊÊV7BáFÜó2Ê÷7FW"ì∞¢FÜó2ÊÊˆó6T'Vb“FÜó2ÂˆÊˆó6T'VffW"É"ì∞¢–†¢ÚÚ6ñ∆VÁBˆÊR◊6◊∆R6˜VÊB¬∆ñVBñÁ6ñFRFÜRvW7GW&RÜ˜VÁ2VFñÚˆ‚îı2ì≤«6ÚÊ˜FW2FÜR6∆ˆ6∞¢VÊ∆ˆ6µFñ6≤Çí∞¢6ˆÁ7B7GÇ“FÜó2Ê7GÉ∞¢ñbÇ7GÇí&WGW&„∞¢G'í∞¢6ˆÁ7B7&2“7GÇÊ7&VFT'VffW%6˜W&6RÇì∞¢7&2Ê'VffW"“7GÇÊ7&VFT'VffW"É¬¬7GÇÁ6◊∆U&FRì∞¢7&2Ê6ˆÊÊV7BÜ7GÇÊFW7FñÊFñˆ‚ì∞¢7&2Á7F'BÉì∞¢“6F6Ç∞¢Ú¢Ê˜BÊ˜r¢¢–¢FÜó2Ê6∆ˆ6¥÷&≤“≤v∆√¢W&f˜&÷Ê6RÊÊ˜rÇí¬VFñÛ¢7GÇÊ7W'&VÁEFñ÷R”∞¢–†¢ÚÚ''VÊÊñÊr"'WBFÜRVFñÚ6∆ˆ6≤Ü2Ê˜B÷˜fVBf˜"÷˜&RFÜ‚6V6ˆÊBˆbv∆¬Fñ÷P¢6∆ˆ6µ7GV6≤Çí∞¢6ˆÁ7B““FÜó2Ê6∆ˆ6¥÷&≥∞¢ñbÇ“«¬FÜó2Ê7GÇí&WGW&‚f«6S∞¢6ˆÁ7Bv∆¬“áW&f˜&÷Ê6RÊÊ˜rÇí““Áv∆¬íÚ∞¢&WGW&‚v∆¬‚„"bbFÜó2Ê7GÇÊ7W'&VÁEFñ÷R““ÊVFñÚ¬„S∞¢–†¢ÚÚÊWr6ˆÁFWáBÊB6ñvÊ¬6Üñ‚áFÜRˆ∆BˆÊR6∆˜6VB˜"7GV6≤ê¢&V'Vñ∆BÇí∞¢6ˆÁ7Bˆ∆B“FÜó2Ê7GÉ∞¢FÜó2Ê7GÇ“ÁV∆√∞¢ñbÜˆ∆Bbbˆ∆BÁ7FFR”“v6∆˜6VBrbbGóVˆbˆ∆BÊ6∆˜6R””“vgVÊ7Fñˆ‚rí&ˆ÷ó6RÁ&W6ˆ«fRÜˆ∆BÊ6∆˜6RÇííÊ6F6ÇÇÇí”‚∑“ì∞¢FÜó2ÊñÊóBÇì∞¢–†¢ÚÚıDîÙÂ2(i"4ıT‰C¢vÜBFÜR6˜VÊBó2FˆñÊrÊ˜r¬&VBvóFÜ˜WB7F'FñÊrÁóFÜñÊr‡¢ÚÚ7FFS¢vÊˆÊRrÜÊÚFñWBí¬w'VÊÊñÊrr¬w7W7VÊFVBr¬vñÁFW''WFVBrÜîı2í¬v6∆˜6VBp¢6˜VÊE7FFRÇí∞¢ÚÚÊÑ‰ÙeDU"íó2FÜó2vRw2˜v‚W6R¬Ê˜BFÜR'&˜w6W"w3¢FÜRÊWáB6˜VÊB∆ó2¬6ÚóB&VG22'VÊÊñÊp¢6ˆÁ7B7FFR“FÜó2Ê7GÇÚáFÜó2ÊÊ”“vv∂RrÚw'VÊÊñÊrr¢FÜó2Ê7GÇÁ7FFRí¢vÊˆÊRs∞¢&WGW&‚≤7FFR¬◊WFVC¢FÜó2Ê◊WFVB¬fˆ«V÷S¢FÜó2Áfˆ«V÷R”∞¢–†¢ÚÚñÁ6ñFRF¢˜VÁ2FÜR6˜VÊBÜñÊóBí¬vóG2WFÚ„Ç2f˜"FÜR6ˆÁFWáBFÚ'V‚(i"vÜWFÜW"6˜VÊB÷FRÊ˜r∆ó2Ü∆ófRí‡¢ÚÚf«6RvóFÇÊÚ7GÉ¢FÜó2'&˜w6W"Ü2ÊÚvV"VFñÚ‚FÜRˆÊRvívR˜WG6ñFR6gÇ6∑2f˜"6˜VÊBÇ3c"í‡¢7ñÊ2&VGíÇí∞¢FÜó2ÊñÊóBÇì∞¢6ˆÁ7B7GÇ“FÜó2Ê7GÉ∞¢ñbÇ7GÇí&WGW&‚f«6S∞¢ñbÜ7GÇÁ7FFR”“w'VÊÊñÊrrívóB&ˆ÷ó6RÁ&6RÖ∂7GÇÁ&W7V÷RÇíÊ6F6ÇÇÇí”‚∑“í¬ÊWr&ˆ÷ó6RÇá"í”‚6WEFñ÷V˜WBá"¬Éíï“ì∞¢&WGW&‚FÜó2Ê∆ófS∞¢–†¢ÚÚıDîÙÂ2(i"4ıT‰B%∆íFW7B6˜VÊB#¢˜VÁ2FÜR6˜VÊBñÁ6ñFRFÜRFÜñÊóBí¬vóG2WFÚ„Ç2f˜"FÜP¢ÚÚ6ˆÁFWáBFÚ'V‚¬FÜV‚∆ó2GvÚ6Ü˜'BÊ˜FW2BFÜR÷7FW"fˆ«V÷R(i"6˜VÊE7FFRÇígFW"ó@¢7ñÊ2FW7E6˜VÊBÇí∞¢ñbÇÜvóBFÜó2Á&VGíÇííbbFÜó2Áfˆ«V÷R‚í∞¢FÜó2ÁFˆÊRá≤c¢á¢É"í¬GóS¢wG&ñÊv∆Rr¬GW#¢„#"¬fˆ√¢„B¬vWC¢„R“ì∞¢FÜó2ÁFˆÊRá≤C¢„"¬c¢á¢Éíí¬GóS¢wG&ñÊv∆Rr¬GW#¢„3R¬fˆ√¢„B¬vWC¢„#R“ì∞¢–¢&WGW&‚FÜó2Á6˜VÊE7FFRÇì∞¢–†¢ÚÚˆÊ«í66ÜVGV∆RvÜñ∆RFÜR6ˆÁFWáBó27GV∆«í'VÊÊñÊs≤˜FÜW'vó6R6˜VÊG0¢ÚÚVWVVBGW&ñÊr‚WF˜∆í&∆ˆ6≤v˜V∆B∆¬fó&RBˆÊ6Rˆ‚&W7V÷R‡¢ÚÚ6ˆÁFWáBFÜBÊ2Ñ‰ÙeDU"í6˜VÁG22'VÊÊñÊs¢6˜VÊB÷FRFÜV‚v∂W2óBÖ˜&˜WFRíÊB∆ó2g&ˆ“óG27F'B‡¢vWB∆ófRÇí∞¢&WGW&‚FÜó2Ê7GÇbbFÜó2Ê◊WFVBbbáFÜó2Êˆff∆ñÊR«¬FÜó2Ê7GÇÁ7FFR””“w'VÊÊñÊrr«¬FÜó2ÊÊ”“vv∂Rrì∞¢–†¢6WEfˆ«V÷Rábí∞¢FÜó2Áfˆ«V÷R“c∞¢ñbáFÜó2Ê÷7FW"íFÜó2Ê÷7FW"Êvñ‚Á6WEF&vWDEFñ÷RáFÜó2Ê◊WFVBÚ¢b¬FÜó2Ê7GÇÊ7W'&VÁEFñ÷R¬„2ì∞¢–†¢6WD◊WFVBÜ“í∞¢FÜó2Ê◊WFVB“”∞¢ñbáFÜó2Ê÷7FW"íFÜó2Ê÷7FW"Êvñ‚Á6WEF&vWDEFñ÷RÜ“Ú¢FÜó2Áfˆ«V÷R¬FÜó2Ê7GÇÊ7W'&VÁEFñ÷R¬„2ì∞¢–†¢ÚÚfˆñ6R'VFvWC¢&ñr÷ˆ÷VÁG26‚66ÜVGV∆RFÜ˜W6ÊG2ˆbÊˆFW2‚7B6ˆgB6¬VñWB∆ñW'0¢ÚÚáFWáGW&R¬Fñ6∑2í&R6∂óVBfó'7C≤7BFÜRÜ&B6ˆÊ«í∆˜VB¬ñ◊˜'FÁB6˜VÊG2∆í‡¢G&6≤ÜÊˆFRí∞¢FÜó2Ê7FófR“áFÜó2Ê7FófR«¬í≤∞¢ÊˆFRÊˆÊVÊFVB“Çí”‚∞¢FÜó2Ê7FófR“”∞¢”∞¢–†¢˜fW$'VFvWBáfˆ¬í∞¢6ˆÁ7B‚“FÜó2Ê7FófR«¬∞¢&WGW&‚Ü‚‚#Ébbfˆ¬¬„bí«¬Ü‚‚C#bbfˆ¬¬„Rí«¬‚‚c∞¢–†¢ÚÚ&FR∆ñ÷óFW"6Ú7G&V◊2ˆbWfVÁG27Fí∆V6Á@¢vFRÜ∂Wí¬◊2í∞¢6ˆÁ7BÊ˜r“W&f˜&÷Ê6RÊÊ˜rÇì∞¢ñbÜÊ˜r“áFÜó2Ê∆7BÊvWBÜ∂Wíí«¬í¬◊2í&WGW&‚f«6S∞¢FÜó2Ê∆7BÁ6WBÜ∂Wí¬Ê˜rì∞¢&WGW&‚G'VS∞¢–†¢ˆñ◊V«6Rá6V6ˆÊG2¬FV6íí∞¢6ˆÁ7B7GÇ“FÜó2Ê7GÉ∞¢6ˆÁ7B∆V‚“÷FÇÊf∆ˆ˜"Ü7GÇÁ6◊∆U&FR¢6V6ˆÊG2ì∞¢6ˆÁ7B'Vb“7GÇÊ7&VFT'VffW"É"¬∆V‚¬7GÇÁ6◊∆U&FRì∞¢f˜"Ü∆WB2“≤2¬#≤2≤≤í∞¢6ˆÁ7BB“'VbÊvWD6ÜÊÊVƒFFÜ2ì∞¢f˜"Ü∆WBí“≤í¬∆V„≤í≤≤íE∂ï““Ñ÷FÇÁ&ÊFˆ“Çí¢"“í¢÷FÇÁ˜rÉ“íÚ∆V‚¬FV6íì∞¢–¢&WGW&‚'Vc∞¢–†¢˜6D7W'fRÜ≤í∞¢6ˆÁ7B‚“#C∞¢6ˆÁ7B7W'fR“ÊWrf∆ˆC3$'&íÜ‚ì∞¢6ˆÁ7BÊ˜&““÷FÇÁFÊÇÜ≤ì∞¢f˜"Ü∆WBí“≤í¬„≤í≤≤í∞¢6ˆÁ7BÇ“ÜíÚÜ‚“íí¢"“∞¢7W'fU∂ï““÷FÇÁFÊÇÜ≤¢ÇíÚÊ˜&”∞¢–¢&WGW&‚7W'fS∞¢–†¢ˆÊˆó6T'VffW"á6V6ˆÊG2í∞¢6ˆÁ7B7GÇ“FÜó2Ê7GÉ∞¢6ˆÁ7B∆V‚“÷FÇÊf∆ˆ˜"Ü7GÇÁ6◊∆U&FR¢6V6ˆÊG2ì∞¢6ˆÁ7B'Vb“7GÇÊ7&VFT'VffW"É¬∆V‚¬7GÇÁ6◊∆U&FRì∞¢6ˆÁ7BB“'VbÊvWD6ÜÊÊVƒFFÉì∞¢f˜"Ü∆WBí“≤í¬∆V„≤í≤≤íE∂ï““÷FÇÁ&ÊFˆ“Çí¢"“∞¢&WGW&‚'Vc∞¢–†¢˜&˜WFRÜÊˆFR¬vWB¬‚í∞¢6ˆÁ7B7GÇ“FÜó2Ê7GÉ∞¢ÚÚWfW'í6˜VÊB76W2ÜW&S¢óB6˜VÁG226˜VÊBÊ˜rÑ‰ÙeDU"í¬ÊBv∂W2ÊñÊr6ˆÁFWá@¢FÜó2Ê∆7E6˜VÊDB“W&f˜&÷Ê6RÊÊ˜rÇì∞¢ñbáFÜó2ÊÊ””“v6∆VWríFÜó2Áv∂RÇì∞¢∆WB˜WB“ÊˆFS∞¢ñbá‚bb7GÇÊ7&VFU7FW&VıÊÊW"í∞¢6ˆÁ7B“7GÇÊ7&VFU7FW&VıÊÊW"Çì∞¢Á‚Áf«VR“÷FÇÊ÷ÇÇ”¬÷FÇÊ÷ñ‚É¬‚íì∞¢ÊˆFRÊ6ˆÊÊV7Báì∞¢˜WB“∞¢–¢˜WBÊ6ˆÊÊV7BáFÜó2Ê'W2ì∞¢ñbávWB‚í∞¢6ˆÁ7B2“7GÇÊ7&VFTvñ‚Çì∞¢2Êvñ‚Áf«VR“vWC∞¢˜WBÊ6ˆÊÊV7Bá2íÊ6ˆÊÊV7BáFÜó2ÁfW&"ì∞¢–¢–†¢FˆÊRá≤b“CC¬c"“¬GóR“w6ñÊRr¬B“¬GW"“„R¬fˆ¬“„"¬“„B¬vWB“„R¬‚““í∞¢ñbÇFÜó2Ê∆ófR«¬FÜó2Ê˜fW$'VFvWBáfˆ¬íí&WGW&„∞¢6ˆÁ7B7GÇ“FÜó2Ê7GÉ∞¢6ˆÁ7BC“7GÇÊ7W'&VÁEFñ÷R≤C∞¢6ˆÁ7BÚ“7GÇÊ7&VFT˜66ñ∆∆F˜"Çì∞¢ÚÁGóR“GóS∞¢ÚÊg&WVVÊ7íÁ6WEf«VTEFñ÷RÜb¬Cì∞¢ñbÜc"íÚÊg&WVVÊ7íÊWáˆÊVÁFñ≈&◊Fıf«VTEFñ÷RÑ÷FÇÊ÷ÇÉ#¬c"í¬C≤GW"ì∞¢6ˆÁ7Br“7GÇÊ7&VFTvñ‚Çì∞¢rÊvñ‚Á6WEf«VTEFñ÷RÉ„¬Cì∞¢rÊvñ‚ÊWáˆÊVÁFñ≈&◊Fıf«VTEFñ÷RÑ÷FÇÊ÷ÇÉ„"¬fˆ¬í¬C≤ì∞¢rÊvñ‚ÊWáˆÊVÁFñ≈&◊Fıf«VTEFñ÷RÉ„¬C≤GW"ì∞¢ÚÊ6ˆÊÊV7BÜrì∞¢FÜó2Â˜&˜WFRÜr¬vWB¬‚ì∞¢ÚÁ7F'BáCì∞¢ÚÁ7F˜áC≤GW"≤„Rì∞¢FÜó2ÁG&6≤ÜÚì∞¢–†¢Êˆó6Rá≤B“¬GW"“„R¬fˆ¬“„"¬GóR“v&ÊG72r¬b“#¬c"“¬“¬“„"¬vWB“„¬‚““í∞¢ñbÇFÜó2Ê∆ófR«¬FÜó2Ê˜fW$'VFvWBáfˆ¬íí&WGW&„∞¢6ˆÁ7B7GÇ“FÜó2Ê7GÉ∞¢6ˆÁ7BC“7GÇÊ7W'&VÁEFñ÷R≤C∞¢6ˆÁ7B7&2“7GÇÊ7&VFT'VffW%6˜W&6RÇì∞¢7&2Ê'VffW"“FÜó2ÊÊˆó6T'Vc∞¢6ˆÁ7Bf«B“7GÇÊ7&VFT&óVDfñ«FW"Çì∞¢f«BÁGóR“GóS∞¢f«BÊg&WVVÊ7íÁ6WEf«VTEFñ÷RÜb¬Cì∞¢ñbÜc"íf«BÊg&WVVÊ7íÊWáˆÊVÁFñ≈&◊Fıf«VTEFñ÷RÑ÷FÇÊ÷ÇÉ#¬c"í¬C≤GW"ì∞¢f«BÂÁf«VR“∞¢6ˆÁ7Br“7GÇÊ7&VFTvñ‚Çì∞¢rÊvñ‚Á6WEf«VTEFñ÷RÉ„¬Cì∞¢rÊvñ‚ÊWáˆÊVÁFñ≈&◊Fıf«VTEFñ÷RÑ÷FÇÊ÷ÇÉ„"¬fˆ¬í¬C≤ì∞¢rÊvñ‚ÊWáˆÊVÁFñ≈&◊Fıf«VTEFñ÷RÉ„¬C≤GW"ì∞¢7&2Ê6ˆÊÊV7BÜf«BíÊ6ˆÊÊV7BÜrì∞¢FÜó2Â˜&˜WFRÜr¬vWB¬‚ì∞¢7&2Á7F'BáC¬÷FÇÁ&ÊFˆ“Çí¢„Rì∞¢FÜó2ÁG&6≤á7&2ì∞¢7&2Á7F˜áC≤GW"≤„Rì∞¢–†¢ˆ6∆ñÊ≤á≤B“¬&6R“#c¬fˆ¬“„R¬FV6í“„#"¬‚“¬'Fñ«2“R¬vWB“„Ç“í∞¢6ˆÁ7B"“≥¬„s¬"„Cí¬"„cÇ¬B„E”∞¢6ˆÁ7B“≥¬„sR¬„R¬„3R¬„%”∞¢6ˆÁ7BB“≥¬„ÉR¬„R¬„CR¬„#Ö”∞¢f˜"Ü∆WBí“≤í¬'Fñ«3≤í≤≤í∞¢FÜó2ÁFˆÊRá≤B¬c¢&6R¢%∂ï“¢¶óGFW"É„bí¬GW#¢FV6í¢E∂ï“¬fˆ√¢fˆ¬¢∂ï“¬¢„R¬vWB¬‚“ì∞¢–¢FÜó2ÊÊˆó6Rá≤B¬GW#¢„í¬fˆ√¢fˆ¬¢„B¬GóS¢v&ÊG72r¬c¢÷FÇÊ÷ñ‚Éì¬&6R¢„2í¬¢"¬vWC¢„2¬‚“ì∞¢–†¢ÚÚóF6Ç∆FFW"FÜB6∆ñ÷'2vÜñ∆Rñ6∑W2∂VW6ˆ÷ñÊrÖVvv∆RÚ&∆G&Ú7Gñ∆Rê†¢ÚÚ7F˜ÊB&V∆V6S¢6∆V"FÜRÊFñ÷W"ÊB6∆˜6RFÜR6ˆÁFWáC≤ñÊóBÇí6‚7F'Bvñ‡¢Fó7˜6RÇí∞¢ñbáFÜó2ÊÊFñ÷W"í≤6∆V$ñÁFW'f¬áFÜó2ÊÊFñ÷W"ì≤FÜó2ÊÊFñ÷W"“≤–¢6ˆÁ7B7GÇ“FÜó2Ê7GÉ∞¢FÜó2Ê7GÇ“ÁV∆√∞¢FÜó2ÊÊ“vv∂Rs∞¢FÜó2Ê7FófR“∞¢ñbÜ7GÇbb7GÇÁ7FFR”“v6∆˜6VBrbbGóVˆb7GÇÊ6∆˜6R””“vgVÊ7Fñˆ‚rê¢&WGW&‚&ˆ÷ó6RÁ&W6ˆ«fRÜ7GÇÊ6∆˜6RÇííÊ6F6ÇÇÇí”‚∑“ì∞¢&WGW&‚&ˆ÷ó6RÁ&W6ˆ«fRÇì∞¢–ß–†¢ÚÚ&∂RFÜRg&7GW&RÊB∆¬FÜR&V&˜VÊG2ñÁFÚˆÊR7FW&VÚfˆñ6R&Vf˜&R∆í‡¢ÚÚW6R&ófFR6VVB6Ú&W&ñÊrFÜR6˜VÊBÊWfW"GfÊ6W2FÜRv÷Rw2$‰r‡¶6ˆÁ7B&FS”3#¬∆VÊwFÉ‘÷FÇÊ6Vñ¬á&FR¢„cÇì∞¶∆WB7&6É∞†¢ÚÚF◊VB˜66ñ∆∆F˜"ˆÊ«íÊVVG2GvÚ&Wfñ˜W26◊∆W2‡¶gVÊ7Fñˆ‚&ñÊrÜ∆VgB«&ñváB«7F'B∆á¢∆∆ñfR∆¬«"í∞¢6ˆÁ7Bs”"§÷FÇÂí¶á¢˜&FR¬F◊‘÷FÇÊWáÇ”ˆ∆ñfRì∞¢6ˆÁ7B”"¶F◊§÷FÇÊ6˜2árí¬#÷F◊¶F◊∞¢∆WB∆7C”¬c‘÷FÇÁ6ñ‚árì∞¢6ˆÁ7BVÊC‘÷FÇÊ÷ñ‚Ü∆VÊwFÇ«7F'B¥÷FÇÊ6Vñ¬Éb¶∆ñfRíì∞¢f˜"Ü∆WBì◊7F'C∂ì∆VÊC∂í≤≤í∞¢∆VgE∂ï“≥÷¬ßc∞¢&ñváE∂ï“≥◊"ßc∞¢6ˆÁ7BÊWáC÷ßb÷"¶∆7C∞¢∆7C◊c∞¢c÷ÊWáC∞¢–ß–†¶gVÊ7Fñˆ‚&VÊFW"Ü'VffW"í∞¢6ˆÁ7B∆VgC÷'VffW"ÊvWD6ÜÊÊVƒFFÉí¬&ñváC÷'VffW"ÊvWD6ÜÊÊVƒFFÉì∞¢∆WB6VVC”s3ì∞¢6ˆÁ7B&ÊFˆ”“Çì”‚Çá6VVC‘÷FÇÊñ◊V¬á6VVB√ccCS#Rí≥3ìC##3„„„íÛC#ìCìcs#ìbì∞†¢ÚÚV6Ç6ˆÁF7BWÜ6óFW26WfW&¬F◊VB¬Êˆ‚÷Ü&÷ˆÊñ2÷ˆFW2‚FÜR6÷P¢ÚÚg&v÷VÁB∂VW2óG2&W6ˆÊÊ6W22óB6∂ó27&˜72FÜRÜ&B7W&f6R‡¢gVÊ7Fñˆ‚6ˆÁF7BáFñ÷R∆á¢∆∆WfV¬∆FV6í«‚í∞¢6ˆÁ7B7F'C‘÷FÇÊf∆ˆ˜"áFñ÷Rß&FRì∞¢6ˆÁ7B√÷∆WfV¬§÷FÇÁ7'BÉ◊‚í¬#÷∆WfV¬§÷FÇÁ7'BÉ∑‚ì∞¢6ˆÁ7BFWGVÊS”≤á&ÊFˆ“Çí“„Rí¢„CÉ∞¢f˜"Ü6ˆÁ7B&FñÚˆb≥√„3í√"„#r√2„se“í∞¢6ˆÁ7Bc÷á¢ß&FñÚ¶FWGVÊS∞¢ñbÜc„#í'&V≥∞¢&ñÊrÜ∆VgB«&ñváB«7F'B∆b«&FR¶FV6íÙ÷FÇÁ7'Bá&FñÚí∆¬˜&FñÚ«"˜&FñÚì∞¢–¢ÚÚ6Ü˜'B¬&˜VvÇVFvW2&WGvVV‚FÜR&ñÊvñÊrg&v÷VÁG2‡¢6ˆÁ7B„‘÷FÇÊ÷ñ‚Ü∆VÊwFÇ◊7F'Bƒ÷FÇÊf∆ˆ˜"á&FR¢Ç„∑&ÊFˆ“Çí¢„Bííì∞¢∆WB&Wc”∞¢f˜"Ü∆WB£”∂£∆„∂¢≤≤í∞¢6ˆÁ7BÊˆó6S◊&ÊFˆ“Çí£"”∞¢6ˆÁ7Bc“ÜÊˆó6R◊&Wb¢„cRí¢É÷¢ˆ‚ì∞¢∆VgE∑7F'B∂•“≥÷¬ßc∞¢&ñváE∑7F'B∂•“≥◊"ßc∞¢&Wc÷Êˆó6S∞¢–¢–†¢6ˆÁF7BÉ√É3b√¬„í√ì∞¢6ˆÁF7BÇ„√Ss2¬„s"¬„b¬“„ì∞¢ÚÚFVÁ6R7&6∑2G&fV¬Fá&˜VvÇFÜR&˜v¬&Vf˜&RFÜRñV6W26W&FR‡¢f˜"Ü∆WBì”∂ì√cC∂í≤≤í∞¢6ˆÁ7BC◊&ÊFˆ“Çí¢£#∞¢6ˆÁF7BÇ„"≤„ÉbßB√∑&ÊFˆ“Çí£S¬„C¢É“„s"ßBí¬„"∑&ÊFˆ“Çí¢„b¬á&ÊFˆ“Çí“„Rí¢„SÇì∞¢–¢f˜"Ü∆WBì”∂ì√3#∂í≤≤í∞¢6ˆÁ7B6ó¶S◊&ÊFˆ“Çí¬á£”#s≥SC¢É◊6ó¶Rí¢£#∞¢6ˆÁ7B6ñFS◊&ÊFˆ“Çí£„R“„sS∞¢∆WBC“„3R≤„Çß&ÊFˆ“Çí¢£„Ç¬v“„3í≤„Rß&ÊFˆ“Çì∞¢∆WB˜vW#“Ç„cR≤„#"ß6ó¶Rí¢Ç„b≤„bß&ÊFˆ“Çíì∞¢f˜"Ü∆WBÜóC”∂ÜóC√BbbC¬„SC∂ÜóB≤≤í∞¢6ˆÁF7BáB∆á¢«˜vW"¬„r≤„bß6ó¶R«6ñFR¢Ç„cR≤„¶ÜóBíì∞¢B≥÷v∞¢v£“„CÇ≤„#Bß&ÊFˆ“Çì∞¢˜vW"£“„3í≤„#Bß&ÊFˆ“Çì∞¢–¢–¢∆WBV≥”∞¢f˜"Ü∆WBì”∂ì∆∆VÊwFÉ∂í≤≤íV≥‘÷FÇÊ÷ÇáV≤ƒ÷FÇÊ'2Ü∆VgE∂ï“íƒ÷FÇÊ'2á&ñváE∂ï“íì∞¢f˜"Ü∆WBì”∂ì∆∆VÊwFÉ∂í≤≤í∞¢∆VgE∂ï“Û◊V≥∞¢&ñváE∂ï“Û◊V≥∞¢–ß–†¶Wá˜'BgVÊ7Fñˆ‚&W&Tv∆72Çí∞¢ñbÜ7&6Ç«¬GóVˆbVFñÙ'VffW#””“wVÊFVfñÊVBrí&WGW&„∞¢7&6É÷ÊWrVFñÙ'VffW"á∂ÁV÷&W$ˆd6ÜÊÊV«3£"∆∆VÊwFÇ«6◊∆U&FSß&FW“ì∞¢&VÊFW"Ü7&6Çì∞ß–†¶Wá˜'BgVÊ7Fñˆ‚'&V¥v∆72á6gÇ∆vñ‚«‚í∞¢6ˆÁ7Bfˆ«V÷S“„cR¶vñ„∞¢ñbÇ7&6Ç«¬6gÇÊ˜fW$'VFvWBáfˆ«V÷Ríí&WGW&„∞¢6ˆÁ7B6˜W&6S◊6gÇÊ7GÇÊ7&VFT'VffW%6˜W&6RÇí¬÷óÉ◊6gÇÊ7GÇÊ7&VFTvñ‚Çì∞¢6˜W&6RÊ'VffW#÷7&6É∞¢6˜W&6RÁ∆ñ&6µ&FRÁf«VS“„ìSB¥÷FÇÁ&ÊFˆ“Çí¢„ì#∞¢÷óÇÊvñ‚Áf«VS◊fˆ«V÷S∞¢6˜W&6RÊ6ˆÊÊV7BÜ÷óÇì∞¢6gÇÂ˜&˜WFRÜ÷óÇ¬„#2«‚ì∞¢6gÇÁG&6≤á6˜W&6Rì∞¢6˜W&6RÁ7F'BÇì∞ß–†¢ÚÚ&VÊFW"ˆÊR6˜VÊBˆff∆ñÊRÜÊÚ7V∂W'2¬ÊÚvW7GW&RÊVVFVBì¢FÜR6÷R6Üñ‚ÊB&ñ÷óFófW2ˆ‚‚ˆff∆ñÊTVFñÙ6ˆÁFWáB‡¢ÚÚ∆íá6gÇí66ÜVGV∆W2FÜR6˜VÊB2f˜"∆ófR6gÉ≤&W6ˆ«fW2FÚFÜR&VÊFW&VB7FW&VÚVFñÙ'VffW"áFñ¬ñÊ6«VFVBí‡¶Wá˜'B7ñÊ2gVÊ7Fñˆ‚&VÊFW%6gÇá∆í«∑6V6ˆÊG3”2«6◊∆U&FS”CC«fˆ«V÷S“„w”◊∑“í∞¢6ˆÁ7B6gÉ÷ÊWr6gÇÇì∞¢6gÇÊˆff∆ñÊS◊G'VS∞¢6gÇÁfˆ«V÷S◊fˆ«V÷S∞¢6gÇÊ7GÉ÷ÊWrˆff∆ñÊTVFñÙ6ˆÁFWáBÉ"ƒ÷FÇÊ6Vñ¬á6V6ˆÊG2ß6◊∆U&FRí«6◊∆U&FRì∞¢6gÇÂˆ'Vñ∆BÇì∞¢&W&Tv∆72Çì∞¢∆íá6gÇì∞¢&WGW&‚6gÇÊ7GÇÁ7F'E&VÊFW&ñÊrÇì∞ß–†¢ÚÚ‚VFñÙ'VffW"2b÷&óB4“tb¬ñÁFW&∆VfVB¬6◊∆W26∆◊VBFÚ≤”¬“ÊB66∆VB'í3#scÇÉ„(i"3#scrí¿¢ÚÚFÜR6÷R4“66ï6WñÊe7VóFW2r76ó6∆ñ"Á6ñvÊ¬Áw&óFU˜vbw&óFW2ñ‚óFÜˆ‚‡¶Wá˜'BgVÊ7Fñˆ‚vd&∆ˆ"Ü'VffW"í∞¢6ˆÁ7B6ÜÊÊV«3÷'VffW"ÊÁV÷&W$ˆd6ÜÊÊV«2¬g&÷W3÷'VffW"Ê∆VÊwFÇ¬&FS÷'VffW"Á6◊∆U&FR¬6ó¶S÷g&÷W2¶6ÜÊÊV«2£#∞¢6ˆÁ7BfñWs÷ÊWrFFfñWrÜÊWr'&î'VffW"ÉCB∑6ó¶Ríí¬FWáC“ÜB«v˜&Bì”Â≤‚‚Áv˜&E“Êf˜$V6ÇÇÜ2∆íì”ÁfñWrÁ6WEVñÁCÇÜB∂í∆2Ê6Ü$6ˆFTBÉííì∞¢FWáBÉ¬u$îdbrì∑fñWrÁ6WEVñÁC3"ÉB√3b∑6ó¶R«G'VRì∑FWáBÉÇ¬utdRrì∑FWáBÉ"¬vf◊Brì∑fñWrÁ6WEVñÁC3"Éb√b«G'VRì∞¢fñWrÁ6WEVñÁCbÉ#√«G'VRì∑fñWrÁ6WEVñÁCbÉ#"∆6ÜÊÊV«2«G'VRì∑fñWrÁ6WEVñÁC3"É#B«&FR«G'VRì∑fñWrÁ6WEVñÁC3"É#Ç«&FR¶6ÜÊÊV«2£"«G'VRì∞¢fñWrÁ6WEVñÁCbÉ3"∆6ÜÊÊV«2£"«G'VRì∑fñWrÁ6WEVñÁCbÉ3B√b«G'VRì∑FWáBÉ3b¬vFFrì∑fñWrÁ6WEVñÁC3"ÉC«6ó¶R«G'VRì∞¢6ˆÁ7BFF‘'&íÊg&ˆ“á∂∆VÊwFÉ¶6ÜÊÊV«7“¬ÖÚ∆2ì”Ê'VffW"ÊvWD6ÜÊÊVƒFFÜ2íì∞¢f˜"Ü∆WBì”∆C”CC∂ì∆g&÷W3∂í≤≤íf˜"Ü6ˆÁ7B6ÜÊÊV¬ˆbFFí∞¢fñWrÁ6WDñÁCbÜBƒ÷FÇÊ÷ñ‚É3#scrƒ÷FÇÁ&˜VÊBÑ÷FÇÊ÷ÇÇ”ƒ÷FÇÊ÷ñ‚É∆6ÜÊÊV≈∂ï“íí£3#scÇíí«G'VRì∞¢B≥”#∞¢–¢&WGW&‚ÊWr&∆ˆ"Ö∑fñWu“«∑GóS¢vVFñÚ˜vbw“ì∞ß–¢"" †††¶FVbˆWÜ◊∆Uˆ6&G2Ü&6S¢7G"“"‚Ú"í”‚7G#†¢""%FÜRWÜ◊∆RvW226&G2¬FÜV‚FÜR6ˆ◊ˆÊVÁB7FFR6◊∆W2ÜV◊Gí¬W'&˜"¬fW'í∆ˆÊrFóF∆R¬3#Çì≤&6Vó2FÜRvíFÚWÜ◊∆W2ÚÜ‚ˆWÜ◊∆W2ˆg&ˆ“FÜRg&ˆÁBvRí‚"" ¢&WGW&‚Çs«6V7Fñˆ‚6∆73“'Ví÷w&ñB#„∆'Fñ6∆R6∆73“'Ví÷6&B#„∆É#‰6ˆ◊ˆÊVÁG3¬ˆÉ#„«ÂFˆ∂VÁ2¬ÊV«2¬6&G2¬Fw2¬6ˆÁG&ˆ«2ÊB˜WGWB7W&f6W2„¬˜‚p¢s«7‚6∆73“'Ví◊Fr#Ê÷ˆFW&„¬˜7„‚«7‚6∆73“'Ví◊Fr#Á7FFñ3¬˜7„„¬ˆ'Fñ6∆S‚p¢s∆'Fñ6∆R6∆73“'Ví÷6&B#„∆É#Ô	¯»“v˜&∆C¬ˆÉ#„«‰'Vñ«Bñ‚FÜR˜'Ffˆ∆ñÚˆ‚FÜW6R'G3¢∆á&Vc“&áGG3¢Úˆ◊ñˆ‚÷&ñˆñÊf˜&÷Fñ72ÊvóFáV"ÊñÚ˜Fˆˆ«2ˆFV÷˜2˜v˜&∆BÊáF÷¬#‚p¢	¯»“FÜRv˜&∆C¬ˆ‚¬FÜR66Üˆˆ¬¬FÜR&∆∆V¬6óFñW2ÊBFÜR6÷W&áFÜR	˙Io	˘H7GV'2&Rñ‚óG2∆á&Vc“&áGG3¢Úˆ◊ñˆ‚÷&ñˆñÊf˜&÷Fñ72ÊvóFáV"ÊñÚÚ7Fˆˆ«2#Ô	˙{Fˆˆ«3¬ˆ‚í„¬˜„¬ˆ'Fñ6∆S‚p¢s∆'Fñ6∆R6∆73“'Ví÷6&B#„∆É#ÂFÜV÷W3¬ˆÉ#„«„∆á&Vc’¬"r≤&6R≤vvóFáV"÷∆ñ∂RÊáF÷≈¬#‰vóDáV"÷∆ñ∂RFÜV÷S¬ˆ‚+r∆á&Vc’¬"r≤&6R≤w'G2ÊáF÷≈¬#Â'G29rFÜV÷W29r∆ñ˜WG3¬ˆ„¢WfW'í&∆ˆ6≤VÊFW"WfW'íFÜV÷R¬FÜR&Vw&W76ñˆ‚&6V∆ñÊR„¬˜„¬ˆ'Fñ6∆S‚p¢s∆'Fñ6∆R6∆73“'Ví÷6&B#„∆É#‰6ÜV∆√¬ˆÉ#„«„∆á&Vc’¬"r≤&6R≤w6Ü˜v66RÊáF÷≈¬#Â6Ü˜v66S¬ˆ„¢ÜVFW"¬&ñ¬˜"&˜GFˆ“&"¬6V7FñˆÁ2„¬˜„¬ˆ'Fñ6∆S‚p¢s∆'Fñ6∆R6∆73“'Ví÷6&B#„∆É#‰Fˆ˜"◊FÚ‘Fˆ˜#¬ˆÉ#„«„∆á&Vc’¬"r≤&6R≤vFˆ˜"ÊáF÷≈¬#ÂV∆¬÷F˜v‚ÊBV÷ˆ¶íG&Á6óFñˆÁ3¬ˆ„¢(i""¬(iB"„¬˜„¬ˆ'Fñ6∆S‚p¢s∆'Fñ6∆R6∆73“'Ví÷6&B#„∆É#‰7W'&VÁBóFV”¬ˆÉ#„«„∆á&Vc’¬"r≤&6R≤v7W'&VÁB÷óFV“ÊáF÷≈¬#‰ÜñvÜ∆ñváBFÜR7W'&VÁB7FWñ‚∆ó7C¬ˆ‚„¬˜„¬ˆ'Fñ6∆S‚p¢s∆'Fñ6∆R6∆73“'Ví÷6&B#„∆É#Â∆í7GVFñÛ¬ˆÉ#„«„∆á&Vc’¬"r≤&6R≤w∆í◊7GVFñÚÊáF÷≈¬#‰6˜VÁFW"v&FV‚ÊBó&ˆÁíVW7C¬ˆ‚„¬˜„¬ˆ'Fñ6∆S‚p¢s∆'Fñ6∆R6∆73“'Ví÷6&B#„∆É#ÂFñ÷V∆ñÊS¬ˆÉ#„«„∆á&Vc’¬"r≤&6R≤wFñ÷V∆ñÊRÊáF÷≈¬#‰FFVBWfVÁG2ñ‚UD2˜&FW#¬ˆ‚„¬˜„¬ˆ'Fñ6∆S‚p¢s∆'Fñ6∆R6∆73“'Ví÷6&B#„∆É#‰6ˆ˜&FñÊFW3¬ˆÉ#„«„∆á&Vc’¬"r≤&6R≤v6ˆ˜&FñÊFW2ÊáF÷≈¬#‰6ÜV6≤ˆñÁB¬&VB÷2U$¬¬g&÷R‚&V¬ˆ‚„¬˜„¬ˆ'Fñ6∆S‚p¢s∆'Fñ6∆R6∆73“'Ví÷6&B#„∆É#‰ñ÷vR7GVFñÛ¬ˆÉ#„«„∆á&Vc’¬"r≤&6R≤vñ÷vR◊7GVFñÚÊáF÷≈¬#‰∆ñW"6ÜW2¬FWáB¬Ü˜F˜2ÊBÜVF÷3≤Wá˜'B5dr¬‰r˜"&6ScC≤∂VWFÜRÜó7F˜'ì¬ˆ‚„¬˜„¬ˆ'Fñ6∆S„¬˜6V7Fñˆ„‚r≤7FFU˜6◊∆W5ˆáF÷¬Çíê††¶FVb7W'&VÁEˆóFV’ˆFˆ7V÷VÁBÇí”‚7G#†¢""%6Ü˜rFÜR7W'&VÁBóFV“ñ‚&WfñWrv˜&∂f∆˜rÊB&WfñWrVWVR‚"" ¢7FW2“7W'&VÁEˆóFV◊5ˆáF÷¬ÇÇ%&W&R"¬%fW&ñgí"¬%V&∆ó6Ç"í¬ñÊFWÉ”¬ñC“'&ˆ6W72◊7FW2"ê¢&WfñWr“7W'&VÁEˆóFV◊5ˆáF÷¬ÇÇ$ñÁG&ˆGV7Fñˆ‚"¬$˜fW'fñWr"¬$ñÁG&ˆGV7Fñˆ‚"í¬∆&V√“%&WfñWr"¬ñC“'&WfñWr÷óFV◊2"ê¢&ˆGí“Çs∆÷ñ‚6∆73“'Ví◊vRVí÷V∆V÷VÁG2#„∆É‰7W'&VÁBóFV”¬ˆÉ‚p¢s«6V7Fñˆ‚6∆73“'Ví◊ÊV¬#„∆É#Â&WfñWrv˜&∂f∆˜s¬ˆÉ#‚r≤7FW0¢≤s∆'WGFˆ‚ñC“&ÊWáB◊7FW"GóS“&'WGFˆ‚#‰ÊWáB7FW¬ˆ'WGFˆ„‚p¢s∆'WGFˆ‚ñC“&6∆V"◊7FW"GóS“&'WGFˆ‚#‰6∆V"7W'&VÁB7FW¬ˆ'WGFˆ„„¬˜6V7Fñˆ„‚p¢s«6V7Fñˆ‚6∆73“'Ví◊ÊV¬#„∆É#Â&WfñWrVWVS¬ˆÉ#‚r≤&WfñWp¢≤s∆'WGFˆ‚ñC“&ÊWáB◊&WfñWr"GóS“&'WGFˆ‚#‰ÊWáB&WfñWs¬ˆ'WGFˆ„„¬˜6V7Fñˆ„„¬ˆ÷ñ„‚rê¢67&óB“Ù•5≤&7W'&VÁB÷óFV“Êß2%“≤"" ¶f˜"Ü6ˆÁ7B∂∆ó7DñB¬'WGFˆ‰ñB¬ñÊóFñ≈“ˆbµ≤'&ˆ6W72◊7FW2"¬&ÊWáB◊7FW"¬“¬≤'&WfñWr÷óFV◊2"¬&ÊWáB◊&WfñWr"¬”’“í∞¢6ˆÁ7B∆ó7B“Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÜ∆ó7DñBì∞¢∆WBñÊFWÇ“ñÊóFñ√∞¢Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÜ'WGFˆ‰ñBíÊˆÊ6∆ñ6≤“Çí”‚∞¢ñÊFWÇ“ÜñÊFWÇ≤íR∆ó7BÊ6Üñ∆G&V‚Ê∆VÊwFÉ∞¢6WD7W'&VÁDóFV“Ü∆ó7B¬ñÊFWÇì∞¢”∞¢ñbÜ∆ó7DñB””“'&ˆ6W72◊7FW2"íFˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇ&6∆V"◊7FW"íÊˆÊ6∆ñ6≤“Çí”‚∞¢ñÊFWÇ“”∞¢6WD7W'&VÁDóFV“Ü∆ó7B¬ÁV∆¬ì∞¢”∞ß–¢"" ¢&WGW&‚&VÊFW%ˆFˆ7V÷VÁBáG'W7FVEˆáF÷√÷&ˆGí≤÷ˆGV∆U˜67&óBá67&óBí¬FóF∆S“$7W'&VÁBóFV“"¬773÷'VÊF∆VEˆ772Çíê††¶FVbWÜ◊∆U˜vW2Çí”‚Fñ7E∑7G"¬7G%”†¢""%FÜRvW2FÜBW6VBFÚ&RWÜ◊∆W2Ú¢ÊáF÷¬ÊB6ˆÁG&7B˜cˆWÜ◊∆RÊáF÷¬¬«W2FÜRg&ˆÁBvR¬'Vñ«Bñ‚÷V÷˜'íáFÇ”‚ÖD‘¬í‚"" ¢772“'VÊF∆VEˆ772Çê¢vR“∆÷&F&ˆGí¬FóF∆R¬FÜV÷S“&÷ˆFW&‚#¢&VÊFW%ˆFˆ7V÷VÁBáG'W7FVEˆáF÷√÷&ˆGí¬FóF∆S◊FóF∆R¬FÜV÷S◊FÜV÷R¬773÷772ê¢vóFáV%ˆ∆ñ∂R“Ä¢s∆÷ñ‚6∆73“'Ví◊vR#„∆É6∆73“'Ví◊FóF∆R#Â5t"+rvóDáV"÷∆ñ∂S¬ˆÉ‚p¢s«6∆73“'Ví÷◊WFVB#ÂFÜR6÷R6V÷ÁFñ26ˆ◊ˆÊVÁB6ˆÁG&7BvóFÇFñffW&VÁBFÜV÷R„¬˜„«6V7Fñˆ‚6∆73“'Ví÷w&ñB#‚p¢s∆'Fñ6∆R6∆73“'Ví÷6&B#„∆É#Â&W˜6óF˜'í6&C¬ˆÉ#„«ÂFÜV÷Rfñ∆W26ÜÊvR&W6VÁFFñˆ‚vóFÜ˜WB6ÜÊvñÊr6V÷ÁFñ26∆76W2„¬˜‚p¢s«7‚6∆73“'Ví◊Fr#ÁFÜV÷S¬˜7„‚«7‚6∆73“'Ví◊Fr#Ê6ˆÁG&7B◊c¬˜7„„¬ˆ'Fñ6∆S‚p¢s∆'Fñ6∆R6∆73“'Ví÷6&B#„∆É#‰6ˆÁG&ˆ«3¬ˆÉ#„∆∆&V¬f˜#“&WÜ◊∆R÷ñÁWB#‰WÜ◊∆RñÁWC¬ˆ∆&V√‚p¢s∆ñÁWB6∆73“'Ví÷ñÁWB"ñC“&WÜ◊∆R÷ñÁWB"f«VS“'6Ü&VB6V÷ÁFñ2ÖD‘¬#‚∆'WGFˆ‚6∆73“'Ví÷'WGFˆ‚"GóS“&'WGFˆ‚#‰WÜ◊∆R'WGFˆ„¬ˆ'WGFˆ„„¬ˆ'Fñ6∆S‚p¢s¬˜6V7Fñˆ„„«6V7Fñˆ‚6∆73“'Ví◊ÊV¬#„∆É#‰˜WGWC¬ˆÉ#„«&R6∆73“'Ví÷˜WGWB#ÁVí◊vRÚVí◊ÊV¬ÚVí÷6&BÚVí÷'WGFˆ‚ÚVí÷ñÁWC¬˜&S„¬˜6V7Fñˆ„„¬ˆ÷ñ„‚rê¢6ˆÁG&7B“Ä¢s∆÷ñ‚6∆73“'Ví◊vR#„∆É6∆73“'Ví◊FóF∆R#‰ÖD‘¬6ˆÁG&7Bc¬ˆÉ„«6∆73“'Ví÷◊WFVB#‰6ÊˆÊñ6¬6V÷ÁFñ2fóáGW&R„¬˜‚p¢s«6V7Fñˆ‚6∆73“'Ví◊ÊV¬#„∆Fób6∆73“'7GV"◊Fˆˆ∆&"#„∆∆&V¬f˜#“&6ˆÁG&7B◊VW'í#ÂVW'ì¬ˆ∆&V√‚p¢s∆ñÁWB6∆73“'Ví÷ñÁWB"ñC“&6ˆÁG&7B◊VW'í"f«VS“&WÜ◊∆R#‚∆'WGFˆ‚6∆73“'Ví÷'WGFˆ‚"GóS“&'WGFˆ‚#Â'V„¬ˆ'WGFˆ„„¬ˆFóc‚p¢s«6∆73“'7GV"◊7FGW2Ví÷◊WFVB#Â&VGí„¬˜„∆Fób6∆73“'7GV"÷÷WF#„«7‚6∆73“'Ví◊Fr#Ê6ˆÁG&7B◊c¬˜7„„¬ˆFóc„¬˜6V7Fñˆ„‚p¢s«6V7Fñˆ‚6∆73“'Ví÷w&ñB#„∆'Fñ6∆R6∆73“'Ví÷6&B#„∆É#‰6&C¬ˆÉ#„«‰6ˆÁ7V÷W"÷˜vÊVB6ˆÁFVÁB„¬˜„¬ˆ'Fñ6∆S„¬˜6V7Fñˆ„‚p¢s«&R6∆73“'Ví÷˜WGWB#ÁFWáB◊6fR˜WGWC¬˜&S„¬ˆ÷ñ„‚rê¢g&ˆ“7v∆ñ"Á6Ü˜v66Rñ◊˜'B6Ü˜v66UˆFˆ7V÷VÁB2	¯ÍÇ3sÜ6RC¢FÜR6Ü˜v66R∆ófW2ñ‚7v∆ñ"˜6Ü˜v66RÁê¢&WGW&‚∞¢&WÜ◊∆W2ˆñÊFWÇÊáF÷¬#¢vRÇs∆÷ñ‚6∆73“'Ví◊vR#„∆É6∆73“'Ví◊FóF∆R#Âï6óñÂvT&ˆÛ¬ˆÉ„«6∆73“'Ví÷◊WFVB#Â6Ü&VB7FFñ2Tí6ˆÁG&7Bf˜"p¢v◊ñˆ‚÷&ñˆñÊf˜&÷Fñ72&ˆ¶V7G2„¬˜‚r≤ˆWÜ◊∆Uˆ6&G2Çí≤#¬ˆ÷ñ„‚"¬%5t"WÜ◊∆W2"í¿¢&WÜ◊∆W2ˆvóFáV"÷∆ñ∂RÊáF÷¬#¢vRÜvóFáV%ˆ∆ñ∂R¬%5t"vóDáV"÷∆ñ∂RFÜV÷R"¬&vóFáV"÷∆ñ∂R"í¿¢&WÜ◊∆W2˜6Ü˜v66RÊáF÷¬#¢6Ü˜v66UˆFˆ7V÷VÁBÑUÑ’ƒU5≤'6Ü˜v66R%“í¿¢&WÜ◊∆W2ˆ6ˆ˜&FñÊFW2ÊáF÷¬#¢6ˆ◊ˆÊVÁEˆFˆ7V÷VÁBÇ&6ˆ˜&FñÊFW2"í¿¢&WÜ◊∆W2ˆ7W'&VÁB÷óFV“ÊáF÷¬#¢7W'&VÁEˆóFV’ˆFˆ7V÷VÁBÇí¿¢&WÜ◊∆W2˜∆í◊7GVFñÚÊáF÷¬#¢∆ïˆFˆ7V÷VÁBÇí¿¢&WÜ◊∆W2˜Fñ÷V∆ñÊRÊáF÷¬#¢Fñ÷V∆ñÊUˆFˆ7V÷VÁBÇí¿¢&WÜ◊∆W2ˆFˆ˜"ÊáF÷¬#¢6ˆ◊ˆÊVÁEˆFˆ7V÷VÁBÇ&Fˆ˜""¬UÑ’ƒU5≤&Fˆ˜"%“í¿¢&WÜ◊∆W2ˆñ÷vR◊7GVFñÚÊáF÷¬#¢6ˆ◊ˆÊVÁEˆFˆ7V÷VÁBÇ&ñ÷vW7GVFñÚ"í¿¢&WÜ◊∆W2˜'G2ÊáF÷¬#¢'G5ˆFˆ7V÷VÁBÇí¿¢&6ˆÁG&7B˜cˆWÜ◊∆RÊáF÷¬#¢vRÜ6ˆÁG&7B¬%5t"ÖD‘¬6ˆÁG&7BcfóáGW&R"í¿¢'VíÊáF÷¬#¢ˆñÊFWÖ˜vRÇí¬2	¯Èæ˚àÚFÜRg&ˆÁBÖG'íóB¬FÜRFÜV÷Rv∆¬¬&ˆˆ◊2ì≤FÜRW6vRwVñFRó2ñÊFWÇÊáF÷¿¢–††¢2“““WÜ◊∆RFF2óFÜˆ‚ÜÊÚWÜ◊∆W2Úfñ∆W2ì¢7V72FÜRFˆˆ«2ÊBvW2W6S≤“÷WÜ◊∆R‰‘V&ñÁG2ˆÊR2•4Ù‚“““““““““–†§UÑ’ƒU3¢Fñ7E∑7G"¬Áï““≤vf«WGFW"◊vW2s¢≤w66ÜV÷s¢w7v"÷f«WGFW"◊vW2Ûr¿¢v&6U˜W&¬s¢váGG3¢Úˆ◊ñˆ‚÷&ñˆñÊf˜&÷Fñ72ÊvóFáV"ÊñÚˆf«WGFW%ˆÊfñvFñˆÂˆ&6ñ2Úr¿¢w6˜W&6Rs¢vf«WGFW%ˆÊfñvFñˆÂˆ&6ñ2∆ñ"˜6Ü&VBˆÊfñvFñˆ‚˜vUˆñFVÁFóFñW2ÊrÊF'Br¿¢wvW2s¢∑≤w&˜WFRs¢rÚr¿¢v∂Wís¢	¯˙r¿¢v∆&V¬s¢tÜˆ÷Rr¿¢vFFW"s¢vf«WGFW"÷Üˆ÷Rr¿¢wW&¬s¢váGG3¢Úˆ◊ñˆ‚÷&ñˆñÊf˜&÷Fñ72ÊvóFáV"ÊñÚˆf«WGFW%ˆÊfñvFñˆÂˆ&6ñ2Ú2Úw“¿¢≤w&˜WFRs¢rˆáV"r¿¢v∂Wís¢	˘{Æ˚àÚr¿¢v∆&V¬s¢tÊfñvFñˆ‚áV"r¿¢vFFW"s¢vf«WGFW"÷áV"r¿¢wW&¬s¢váGG3¢Úˆ◊ñˆ‚÷&ñˆñÊf˜&÷Fñ72ÊvóFáV"ÊñÚˆf«WGFW%ˆÊfñvFñˆÂˆ&6ñ2Ú2ˆáV"w“¿¢≤w&˜WFRs¢rˆ6˜&Rˆ6∆ó&ˆ&B◊6ÜV∆br¿¢v∂Wís¢	˘8≤r¿¢v∆&V¬s¢t6∆ó&ˆ&B6ÜV∆br¿¢vFFW"s¢vf«WGFW"÷6∆ó&ˆ&B◊6ÜV∆br¿¢wW&¬s¢váGG3¢Úˆ◊ñˆ‚÷&ñˆñÊf˜&÷Fñ72ÊvóFáV"ÊñÚˆf«WGFW%ˆÊfñvFñˆÂˆ&6ñ2Ú2ˆ6˜&Rˆ6∆ó&ˆ&B◊6ÜV∆bw“¿¢≤w&˜WFRs¢r˜Fˆˆ«2˜Fñ÷RˆÊ˜r◊Fñ÷V∆ñÊRr¿¢v∂Wís¢	˘Y"r¿¢v∆&V¬s¢tÊ˜rFñ÷V∆ñÊRr¿¢vFFW"s¢vf«WGFW"÷Ê˜r◊Fñ÷V∆ñÊRr¿¢wW&¬s¢váGG3¢Úˆ◊ñˆ‚÷&ñˆñÊf˜&÷Fñ72ÊvóFáV"ÊñÚˆf«WGFW%ˆÊfñvFñˆÂˆ&6ñ2Ú2˜Fˆˆ«2˜Fñ÷RˆÊ˜r◊Fñ÷V∆ñÊRw“¿¢≤w&˜WFRs¢r˜Fˆˆ«2ˆ÷VFñ˜Ü˜FÚ◊7GVFñÚr¿¢v∂Wís¢	˘kŒ˚àÚr¿¢v∆&V¬s¢uÜ˜FÚ7GVFñÚr¿¢vFFW"s¢vf«WGFW"◊Ü˜FÚ◊7GVFñÚr¿¢wW&¬s¢váGG3¢Úˆ◊ñˆ‚÷&ñˆñÊf˜&÷Fñ72ÊvóFáV"ÊñÚˆf«WGFW%ˆÊfñvFñˆÂˆ&6ñ2Ú2˜Fˆˆ«2ˆ÷VFñ˜Ü˜FÚ◊7GVFñÚw“¿¢≤w&˜WFRs¢r˜Fˆˆ«2ˆáGG˜&WVW7B÷G&gBr¿¢v∂Wís¢	¯…r¿¢v∆&V¬s¢tÖEE&WVW7BG&gBr¿¢vFFW"s¢vf«WGFW"÷áGG◊&WVW7B÷G&gBr¿¢wW&¬s¢váGG3¢Úˆ◊ñˆ‚÷&ñˆñÊf˜&÷Fñ72ÊvóFáV"ÊñÚˆf«WGFW%ˆÊfñvFñˆÂˆ&6ñ2Ú2˜Fˆˆ«2ˆáGG˜&WVW7B÷G&gBw“¿¢≤w&˜WFRs¢rˆWÜ◊∆W2˜Ví◊6Ü˜v66Rr¿¢v∂Wís¢	¯ÍÇr¿¢v∆&V¬s¢uTí6Ü˜v66Rr¿¢vFFW"s¢vf«WGFW"◊Ví◊6Ü˜v66Rr¿¢wW&¬s¢váGG3¢Úˆ◊ñˆ‚÷&ñˆñÊf˜&÷Fñ72ÊvóFáV"ÊñÚˆf«WGFW%ˆÊfñvFñˆÂˆ&6ñ2Ú2ˆWÜ◊∆W2˜Ví◊6Ü˜v66Rw“¿¢≤w&˜WFRs¢rˆWÜ◊∆W2ˆ6˜VÁFW"◊∆ñw&˜VÊBr¿¢v∂Wís¢	˘‚r¿¢v∆&V¬s¢t6˜VÁFW"∆ñw&˜VÊBr¿¢vFFW"s¢vf«WGFW"÷6˜VÁFW"r¿¢wW&¬s¢váGG3¢Úˆ◊ñˆ‚÷&ñˆñÊf˜&÷Fñ72ÊvóFáV"ÊñÚˆf«WGFW%ˆÊfñvFñˆÂˆ&6ñ2Ú2ˆWÜ◊∆W2ˆ6˜VÁFW"◊∆ñw&˜VÊBw“¿¢≤w&˜WFRs¢r˜67&VV„r¿¢v∂Wís¢	¯»“r¿¢v∆&V¬s¢u67&VV‚r¿¢vFFW"s¢vf«WGFW"◊67&VV„r¿¢wW&¬s¢váGG3¢Úˆ◊ñˆ‚÷&ñˆñÊf˜&÷Fñ72ÊvóFáV"ÊñÚˆf«WGFW%ˆÊfñvFñˆÂˆ&6ñ2Ú2˜67&VV„w’◊“¿¢wvRs¢≤w66ÜV÷s¢w7v"◊vRÛr¿¢wFóF∆Rs¢u'V‚&W˜'Br¿¢vFW67&óFñˆ‚s¢tvR'Vñ«Bg&ˆ“FF¢FÜR6ˆÁ7V÷W"˜vÁ2FÜR•4Ù‚¬ó6óñÁvV&ˆÚFÜRÖD‘¬ÊB552‚r¿¢v&∆ˆ6∑2s¢∑≤wGóRs¢v&FvW2r¬vóFV◊2s¢≤v6á&ˆ÷óV“r¬≤wFWáBs¢s"72r¬w7FGW2s¢w72w“¬≤wFWáBs¢sfñ¬r¬w7FGW2s¢vfñ¬w’◊“¿¢≤wGóRs¢v∑br¬w&˜w2s¢µ≤v6ˆ÷÷óBr¬v&3#3Bu“¬≤w&V6˜&FVBr¬s##b””Çu’◊“¿¢≤wGóRs¢wF&∆Rr¬vÜVFW'2s¢≤vVÁfó&ˆÊ÷VÁBr¬wfW&Fñ7Bu“¬v6Fñˆ‚s¢wW"VÁfó&ˆÊ÷VÁBr¿¢w&˜w2s¢µ≤t∆ñÁWÇ÷6á&ˆ÷óV“÷FW6∑F˜r¬w72u“¬≤t∆ñÁWÇ÷6á&ˆ÷óV“◊óÜV¬r¬vfñ¬u’◊“¿¢≤wGóRs¢w6V7Fñˆ‚r¬wFóF∆Rs¢tFWFñ¬r¿¢v&∆ˆ6∑2s¢∑≤wGóRs¢wFWáBr¬wFWáBs¢uGvÚ&w&á2≈∆Â∆Á6W&FVB'í&∆Ê≤∆ñÊR‚r¬v◊WFVBs¢G'VW“¿¢≤wGóRs¢v˜WGWBr¬wFWáBs¢rB'VÂ∆Êˆ≤w“¿¢≤wGóRs¢v∆ñÊ∑2r¬vóFV◊2s¢∑≤v∆&V¬s¢w&V6VóBr¬vá&Vbs¢r‚˜&V6VóBÊß6ˆ‚w’◊’◊“¿¢≤wGóRs¢wF'2r¬wF'2s¢∑≤v∆&V¬s¢	¯È‚FV÷Úr¬v&∆ˆ6∑2s¢∑≤wGóRs¢wFWáBr¬wFWáBs¢ttîb˜"ñ÷vRvˆW2ÜW&R‚w’◊“¿¢≤v∆&V¬s¢	˙zífVGW&W2r¬v&∆ˆ6∑2s¢∑≤wGóRs¢wF&∆Rr¬vÜVFW'2s¢≤vfVGW&Rr¬vÜ˜ru“¿¢w&˜w2s¢µ≤w&W˜'Br¬vˆÊRvRg&ˆ“•4Ù‚u’◊’◊’◊’◊“¿¢wvR÷∆ñ˜WG2s¢≤w66ÜV÷s¢w7v"÷∆ñ˜WB◊&W6WG2Ûr¿¢vFVfV«Bs¢v6ˆ÷f˜'F&∆Rr¿¢w&W6WG2s¢∑≤vñBs¢v6ˆ÷f˜'F&∆Rr¬v∆&V¬s¢t6ˆ÷f˜'F&∆Rr¬vÊ˜FRs¢vFVfV«C¢gÇFWáB¬gÇ76ñÊr¬ìcÇvRr¿¢wf'2s¢≤r“◊Ví◊FWáBs¢sgÇr¬r“◊Ví◊76Rs¢sgÇr¬r“◊Ví÷÷Çs¢sìcÇw◊“¿¢≤vñBs¢v6ˆ◊7Br¬v∆&V¬s¢t6ˆ◊7Br¬vÊ˜FRs¢sGÇFWáB¬áÇ76ñÊs¢FVÁ6RF&∆W2ÊBFˆˆ«2r¿¢wf'2s¢≤r“◊Ví◊FWáBs¢sGÇr¬r“◊Ví◊76Rs¢sáÇr¬r“◊Ví÷÷Çs¢sìcÇw◊“¿¢≤vñBs¢wvñFRr¬v∆&V¬s¢uvñFRr¬vÊ˜FRs¢s#ÉÇvRf˜"6ñFR÷'í◊6ñFRÊV«2r¿¢wf'2s¢≤r“◊Ví◊FWáBs¢sgÇr¬r“◊Ví◊76Rs¢sgÇr¬r“◊Ví÷÷Çs¢s#ÉÇw◊“¿¢≤vñBs¢vFWfñ6Rr¬v∆&V¬s¢tFWfñ6RvñGFÇr¬vÊ˜FRs¢vgV∆¬vñGFÇ¬áÇ76ñÊs¢ÜˆÊW2ÊBV÷&VFFVBg&÷W2r¿¢wf'2s¢≤r“◊Ví◊FWáBs¢sWÇr¬r“◊Ví◊76Rs¢sáÇr¬r“◊Ví÷÷Çs¢sRw◊’◊“¿¢v∆ñ˜WB◊&W6WG2s¢≤w66ÜV÷s¢w7v"÷∆ñ˜WB◊&W6WG2Ûr¿¢vFVfV«Bs¢vw&ñCÇr¿¢w&W6WG2s¢∑≤vñBs¢vw&ñCÇr¿¢v∆&V¬s¢sáÇw&ñBr¿¢vÊ˜FRs¢vFVfV«C¢cÇFñ∆W2¬áÇ76ñÊrr¿¢wf'2s¢≤r“◊Ví÷÷G&óÇ÷6ˆ¬s¢scÇr¿¢r“◊Ví÷÷G&óÇ÷vs¢sáÇr¿¢r“◊Ví÷÷G&óÇ◊Bs¢sáÇw◊“¿¢≤vñBs¢v6ˆ◊7Br¿¢v∆&V¬s¢t6ˆ◊7Br¿¢vÊ˜FRs¢v÷˜&RFñ∆W2W"&˜rˆ‚6÷∆¬67&VVÁ2r¿¢wf'2s¢≤r“◊Ví÷÷G&óÇ÷6ˆ¬s¢s#Çr¿¢r“◊Ví÷÷G&óÇ÷vs¢sGÇr¿¢r“◊Ví÷÷G&óÇ◊Bs¢sGÇw◊“¿¢≤vñBs¢vFWfñ6Rr¿¢v∆&V¬s¢tFWfñ6RvñGFÇr¿¢vÊ˜FRs¢sìWÇ“Ü∆b‚ïÜˆÊRÉ3ìÇír¿¢wf'2s¢≤r“◊Ví÷÷G&óÇ÷6ˆ¬s¢sìWÇr¿¢r“◊Ví÷÷G&óÇ÷vs¢sgÇr¿¢r“◊Ví÷÷G&óÇ◊Bs¢sgÇw◊“¿¢≤vñBs¢wvñFRr¿¢v∆&V¬s¢uvñFRr¿¢vÊ˜FRs¢v∆&vW"Fñ∆W2f˜"FWFñ¬r¿¢wf'2s¢≤r“◊Ví÷÷G&óÇ÷6ˆ¬s¢s#CÇr¿¢r“◊Ví÷÷G&óÇ÷vs¢sgÇr¿¢r“◊Ví÷÷G&óÇ◊Bs¢sáÇw◊’◊“¿†¢vFˆ˜"s¢≤w66ÜV÷s¢w7v"÷Fˆ˜"Ûr¿¢v7W'&VÁBs¢r‚ˆFˆ˜"ÊáF÷¬r¿¢v≤s¢2¿¢w6VVBs¢##c2¿¢wvW2s¢∑≤vV÷ˆ¶ís¢	¯˙r¬v∆&V¬s¢tÜˆ÷Rr¬vá&Vbs¢r‚‚ˆñÊFWÇÊáF÷¬w“¿¢≤vV÷ˆ¶ís¢	˙z“r¬v∆&V¬s¢tWÜ◊∆W2r¬vá&Vbs¢r‚ˆñÊFWÇÊáF÷¬w“¿¢≤vV÷ˆ¶ís¢	¯ÍÇr¬v∆&V¬s¢t6ÜV∆¬6Ü˜v66Rr¬vá&Vbs¢r‚˜6Ü˜v66RÊáF÷¬w“¿¢≤vV÷ˆ¶ís¢	˘[é˚àÚr¬v∆&V¬s¢t‘57GV"r¬vá&Vbs¢r‚ˆ÷7◊7GV"ÊáF÷¬w“¿¢≤vV÷ˆ¶ís¢	¯…r¬v∆&V¬s¢tí7GV"r¬vá&Vbs¢r‚ˆí◊7GV"ÊáF÷¬w“¿¢≤vV÷ˆ¶ís¢	˘	ír¬v∆&V¬s¢tvóDáV"÷∆ñ∂RFÜV÷Rr¬vá&Vbs¢r‚ˆvóFáV"÷∆ñ∂RÊáF÷¬w“¿¢≤vV÷ˆ¶ís¢	˘™¢r¬v∆&V¬s¢tFˆ˜"◊FÚ‘Fˆ˜"r¬vá&Vbs¢r‚ˆFˆ˜"ÊáF÷¬w“¿¢≤vV÷ˆ¶ís¢	˘{Æ˚àÚr¬v∆&V¬s¢uv˜&∆Br¬vá&Vbs¢r‚‚ˆñÊFWÇÊáF÷¬7v˜&∆Br¬vw&˜Ws¢vFó66˜fW"w“¿¢≤vV÷ˆ¶ís¢	˘Irr¬v∆&V¬s¢u&WVW7BG&gBr¬vá&Vbs¢r‚‚ˆñÊFWÇÊáF÷¬67W&¬r¬vw&˜Ws¢vFó66˜fW"w“¿¢≤vV÷ˆ¶ís¢	¯»Çr¬v∆&V¬s¢u&ÊFˆ“FÜV÷W2r¬vá&Vbs¢r‚‚ˆñÊFWÇÊáF÷¬7v∆¬r¬vw&˜Ws¢vFó66˜fW"w“¿¢≤vV÷ˆ¶ís¢	¯Èæ˚àÚr¬v∆&V¬s¢uG'íóBr¬vá&Vbs¢r‚‚ˆñÊFWÇÊáF÷¬7G'ír¬vw&˜Ws¢vFó66˜fW"w“¿¢≤vV÷ˆ¶ís¢	˙z¢r¬v∆&V¬s¢t‘5ˆ‚FÜRg&ˆÁBvRr¬vá&Vbs¢r‚‚ˆñÊFWÇÊáF÷¬6÷7r¬vw&˜Ws¢vFó66˜fW"w“¿¢≤vV÷ˆ¶ís¢	˘:r¬v∆&V¬s¢tíˆ‚FÜRg&ˆÁBvRr¬vá&Vbs¢r‚‚ˆñÊFWÇÊáF÷¬6ír¬vw&˜Ws¢vFó66˜fW"w’◊“¬w6Ü˜v66Rs¢≤w66ÜV÷s¢w7v"◊6Ü˜v66RÛr¿¢vñBs¢w6Ü˜v66Rr¿¢wFóF∆Rs¢uTí6Ü˜v66Rr¿¢vV÷ˆ¶ís¢	¯ÍÇr¿¢vff˜&óFRs¢G'VR¿¢wFÜV÷W2s¢G'VR¿¢w6V7FñˆÁ2s¢∑≤vñBs¢v˜fW'fñWrr¿¢v∆&V¬s¢t˜fW'fñWrr¿¢vñ6ˆ‚s¢v˜fW'fñWrr¿¢vÜVFñÊrs¢tˆÊR6ÜV∆¬¬Áí6ˆÁFVÁBr¿¢v∆VBs¢uóFÜˆ‚'Vñ∆G2FÜó2vRg&ˆ“ˆÊR7V2‚ñ6≤6V7Fñˆ‚ˆ‚FÜR&ñ¬ávñFR67&VVÁ2í˜"FÜR&˜GFˆ“&"ÜÊ'&˜rˆÊW2í‚r¿¢wFw2s¢≤uóFÜˆ‚'Vñ∆G2óBr¬tÊÚ&V∆ˆBr¬tÊÚ67&óBFÚ7vóF6Çr¬tÁíFÜV÷Ru“¿¢v6&G2s¢∑≤vñ6ˆ‚s¢w&W7ˆÁ6ófRr¿¢wFóF∆Rs¢u&W7ˆÁ6ófRÊfñvFñˆ‚r¿¢v&ˆGís¢t&ñ¬ˆ‚vñFR67&VVÁ2ÊB&˜GFˆ“&"ˆ‚Ê'&˜rˆÊW3≤&˜FÇ6Üˆ˜6RFÜR6÷R6V7Fñˆ‚‚w“¿¢≤vñ6ˆ‚s¢wGVÊRr¿¢wFóF∆Rs¢tFFñ‚¬vR˜WBr¿¢v&ˆGís¢t∆&V«2¬ñ6ˆÁ2ÊB6V7FñˆÁ26ˆ÷Rg&ˆ“FF¬6ÚÊ˜FÜW"&W˜6óF˜'íˆÊ«í7W∆ñW2óG2˜v‚7V2‚w“¿¢≤vñ6ˆ‚s¢v∆ñW'2r¿¢wFóF∆Rs¢t∆˜r6˜W∆ñÊrr¿¢v&ˆGís¢u∆ñ‚Ví“¢6∆76W2ÊBFˆ∂VÁ2ˆÊ«ì¢WfW'íFÜV÷R¬ñÊ6«VFñÊr&ÊFˆ“ˆÊW2¬∆ñW2‚w’◊“¿¢≤vñBs¢v6ˆ◊ˆÊVÁG2r¿¢v∆&V¬s¢t6ˆ◊ˆÊVÁG2r¿¢vñ6ˆ‚s¢v6ˆ◊ˆÊVÁG2r¿¢vÜVFñÊrs¢t6ˆ◊ˆÊVÁG2r¿¢v∆VBs¢uFÜR6Ü&VB6ˆÁG&ˆ«2¬2FÜR7W'&VÁBFÜV÷RG&w2FÜV“‚r¿¢v6ˆÁG&ˆ«2s¢G'VW“¿¢≤vñBs¢vFFr¿¢v∆&V¬s¢tFFr¿¢vñ6ˆ‚s¢vFFr¿¢vÜVFñÊrs¢tFFr¿¢wF&∆Rs¢≤v6ˆ«V÷Á2s¢≤uñV6Rr¬uw&óGFV‚ñ‚r¬t6ÜV6∂VB'íu“¿¢w&˜w2s¢µ≤u'V∆W2r¬uóFÜˆ‚r¬wVÊóBFW7G2u“¿¢≤uvR67&óBr¬t¶f67&óBr¬t6á&ˆ÷óV“¬vñÁ7BóFÜˆ‚u“¿¢≤u7Gñ∆W2r¬t552¬g&ˆ“óFÜˆ‚r¬v6ˆÁG&7BÊB∆ñ˜WB7vVW2u’◊◊“¿¢≤vñBs¢v÷VFñr¿¢v∆&V¬s¢t÷VFñr¿¢vñ6ˆ‚s¢v÷VFñr¿¢vÜVFñÊrs¢t÷VFñr¿¢v∆VBs¢tñ÷vW2&R∆ñ‚ñ÷rV∆V÷VÁG2vóFÇ«BFWáC≤FF◊Ví÷∆ñváF&˜Ç˜VÁ2FÜV“∆&vW"‚r¿¢wFw2s¢≤vñ÷rr¬v«BFWáBr¬v∆ñváF&˜Çu◊’◊◊–††¢27ñÁFÜWFñ26ˆÁ7V÷W"FF¬Ê˜BfWF6ÜVB&W6V&6Ç&W7V«G2˜"6V6ˆÊB6˜W&6Rˆ`¢2&W˜6óF˜'í÷WFFF‚6ˆÁ7V÷W'2FBFÜVó"WÜó7FñÊr6˜W&6RˆbG'WFÇFÚFÜó2‡§UÑ’ƒU2ÁWFFRá∞¢&6F∆ˆr◊&W˜'B#¢∞¢'66ÜV÷#¢'7v"÷6F∆ˆrÛ"¬'FóF∆R#¢$Ê«ó6ó2&W˜'B"¿¢&FW67&óFñˆ‚#¢%7ñÁFÜWFñ2WÜ◊∆S¢6ˆ◊&Rˆ'6W'fFñˆÁ2ÊBñÁ7V7BFÜVó"WfñFVÊ6R‚"¿¢&óFV◊2#¢∞¢≤&ñB#¢&6ˆ◊&ó6ˆ‚"¬'FóF∆R#¢$˜WGWB6ˆ◊&ó6ˆ‚"¬&6FVv˜'í#¢%fW&ñfñ6Fñˆ‚"¿¢'7V÷÷'í#¢%FÜR6◊∆R˜WGWG2÷F6Ç‚"¬&FWFñ«2#¢$fóáGW&RˆÊ«ì≤ÊÚW&f˜&÷Ê6R6∆ñ“‚"¿¢&∆ñÊ∑2#¢∑≤&∆&V¬#¢$6ˆ◊&ó6ˆ‚FF"¬&á&Vb#¢"‚ˆWfñFVÊ6Rˆ6ˆ◊&ó6ˆ‚Êß6ˆ‚'’◊“¿¢≤&ñB#¢'Fñ÷ñÊr"¬'FóF∆R#¢$ñÁ7F∆∆Fñˆ‚Fñ÷R"¬&6FVv˜'í#¢$÷V7W&V÷VÁB"¿¢'7V÷÷'í#¢$Ê˜B÷V7W&VB‚"¬&FWFñ«2#¢$FÚÊ˜B&W∆6RVÊ∂Ê˜v‚f«VW2vóFÇ¶W&Ú‚"¿¢&∆ñÊ∑2#¢∑≤&∆&V¬#¢$÷WFÜˆB"¬&á&Vb#¢"‚ˆWfñFVÊ6Rˆ÷WFÜˆBÁGáB'’◊“¿¢“¿¢“¿¢&6F∆ˆr◊7FFW2#¢7FFUˆ6F∆ˆrÇí¬2FÜR6ˆ◊ˆÊVÁB7FFR6◊∆W2¬ˆÊRóFV“W"6ˆ◊ˆÊVÁBÊB7FFP¢&6F∆ˆr◊&ˆ¶V7G2#¢∞¢'66ÜV÷#¢'7v"÷6F∆ˆrÛ"¬'FóF∆R#¢%&ˆ¶V7BFó&V7F˜'í"¿¢&FW67&óFñˆ‚#¢%7ñÁFÜWFñ2WÜ◊∆S¢&W˜6óF˜'í÷˜vÊVB÷WFFF¬6Ü&VB&W6VÁFFñˆ‚‚"¿¢&óFV◊2#¢∞¢≤&ñB#¢'fñWvW""¬'FóF∆R#¢.ã8~iiû89>8:^8;Œ8*"	˘9¢"¬&6FVv˜'í#¢%Fˆˆ«2"¿¢'7V÷÷'í#¢$'&˜w6R∆ˆ6¬Fˆ7V÷VÁG2‚"¬&FWFñ«2#¢%óFÜˆ‚vVÊW&FW2FÜRvS≤ÊÚ'VÁFñ÷R6W'fW"ó2&WVó&VB‚"¿¢&∆ñÊ∑2#¢∑≤&∆&V¬#¢$Fˆ7V÷VÁFFñˆ‚"¬&á&Vb#¢"‚ˆwVñFRÊáF÷¬'’◊“¿¢≤&ñB#¢'&W˜'G2"¬'FóF∆R#¢%&W6V&6Ç&W˜'G2"¬&6FVv˜'í#¢%&W6V&6Ç"¿¢'7V÷÷'í#¢$ñÁ7V7B&W7V«G2ÊB∆ñ÷óFFñˆÁ2‚"¿¢&∆ñÊ∑2#¢∑≤&∆&V¬#¢%&W˜'G2"¬&á&Vb#¢"‚˜&W˜'G2ˆñÊFWÇÊáF÷¬'’◊“¿¢“¿¢“¿¢2Ê÷VBñÁFW&Ê¬◊Fˆˆ¬67&VV‚GFW&Á2ézKÓXh^88N8;Œ8:æ8ÓyKæô⁄.8ÓYË≤ì¢6÷R&ˆ¶V7B∆ó7B¬GvV«fR∆ñ˜WG2‡¢'Fˆˆ¬◊67&VVÁ2#¢∞¢'66ÜV÷#¢'7v"◊Fˆˆ¬◊67&VVÁ2Û"¿¢'GFW&Á2#¢∆ó7BÖDÙÙ≈ı45$TTÂıEDU$Â2í¿¢&∂Ê&‚#¢≤&6ˆ«V÷Á2#¢∞¢≤&ñB#¢'FˆFÚ"¬'FóF∆R#¢.i Æyÿhò≤"¬&óFV◊2#¢∑≤&ñB#¢'"¬'FóF∆R#¢$.zKÓXπ^yK≤"¬&÷WF#¢.KŸâzB'’◊“¿¢≤&ñB#¢&FˆñÊr"¬'FóF∆R#¢.ò.äŒKä“"¬&óFV◊2#¢∑≤&ñB#¢'""¬'FóF∆R#¢$zK‰≈"¬&÷WF#¢.yKKä“'“¬≤&ñB#¢'2"¬'FóF∆R#¢$>zKÓ8988Æ8;¬"¬&÷WF#¢.òãNi Ç'’◊“¿¢≤&ñB#¢'72"¬'FóF∆R#¢.ZËŒK®b"¬&óFV◊2#¢∑≤&ñB#¢'B"¬'FóF∆R#¢$NzKÓ888:û8+r"¬&÷WF#¢.öπéjò≤'’◊“¿¢◊“¿¢&vÁGB#¢≤'7F'B#¢###b”"”"¬&VÊB#¢###b”"”3"¬'Fñ6∑2#¢≤#"Û"¬#"ÛR"¬#"Û3%“¬'&˜w2#¢∞¢≤&ñB#¢&s"¬'FóF∆R#¢$zK‰≈"¬'7F'B#¢###b”"”"¬&VÊB#¢###b”"”""¬'7FGW2#¢&FˆñÊr'“¿¢≤&ñB#¢&s""¬'FóF∆R#¢$.zKÓXπ^yK≤"¬'7F'B#¢###b”"”Ç"¬&VÊB#¢###b”"”#"¬'7FGW2#¢'FˆFÚ'“¿¢≤&ñB#¢&s2"¬'FóF∆R#¢$>zKÓ8988Æ8;¬"¬'7F'B#¢###b”"”B"¬&VÊB#¢###b”"”#B"¬'7FGW2#¢&FˆñÊr'“¿¢◊“¿¢&6∆VÊF"#¢≤'ñV"#¢##b¬&÷ˆÁFÇ#¢"¬&WfVÁG2#¢∞¢≤&Fí#¢"¬'FóF∆R#¢$zK‰≈"¬&ñB#¢&3'“¬≤&Fí#¢b¬'FóF∆R#¢$>zKÓ8988Æ8;¬"¬&ñB#¢&3"'“¿¢≤&Fí#¢#¬'FóF∆R#¢$.zKÓXπ^yK≤"¬&ñB#¢&32'“¿¢◊“¿¢'Fñ÷V∆ñÊR#¢≤&VÁG&ñW2#¢∞¢≤&ñB#¢'C"¬'vÜV‚#¢#"ÛB"¬'FóF∆R#¢.K˙Ój⁄>KÈﬁöŒ8).X˘~88Ú'“¿¢≤&ñB#¢'C""¬'vÜV‚#¢#"Û"¬'FóF∆R#¢.Xâﬁzã˛8).h˘X{Æ8~8Ú'“¿¢≤&ñB#¢'C2"¬'vÜV‚#¢#"Ûí"¬'FóF∆R#¢.ähKªn8).z+ÆZÈÆ8~8Ú'“¿¢◊“¿¢&÷7FW"÷FWFñ¬#¢≤&ñB#¢&÷DFV÷Ú"¬&óFV◊2#¢∞¢≤&ñB#¢&”"¬'FóF∆R#¢$zK‰≈"¬'7V÷÷'í#¢.ò.äŒKä“"¬&f7G2#¢µ≤.h∏^[Ÿ2"¬.yKKä“%“¬≤.{zXàr"¬#"Û"%“¬≤.K®ézÈr"¬#CÉ√Xhb%’◊“¿¢≤&ñB#¢&”""¬'FóF∆R#¢$>zKÓ8988Æ8;¬"¬'7V÷÷'í#¢.ò.äŒKä“"¬&f7G2#¢µ≤.h∏^[Ÿ2"¬.òãNi Ç%“¬≤.{zXàr"¬#"Ûb%“¬≤.K®ézÈr"¬#3√Xhb%’◊“¿¢≤&ñB#¢&”2"¬'FóF∆R#¢$.zKÓXπ^yK≤"¬'7V÷÷'í#¢.i Æyÿhò≤"¬&f7G2#¢µ≤.h∏^[Ÿ2"¬.KŸâzB%“¬≤.{zXàr"¬#"Û#%“¬≤.K®ézÈr"¬#sS√Xhb%’◊“¿¢◊“¿¢&ñÊ&˜Ç#¢≤&óFV◊2#¢∞¢≤&ñB#¢&ì"¬'FóF∆R#¢.ZInk:éã+≤É√Xhb"¬&÷WF#¢$>zKÓ8988Æ8;¬"¬&'í#¢.òãNi Ç'“¿¢≤&ñB#¢&ì""¬'FóF∆R#¢.ã˚ﬁX™i*Ó[€CR√Xhb"¬&÷WF#¢$.zKÓXπ^yK≤"¬&'í#¢.KŸâzB'“¿¢◊“¿¢'vó¶&B#¢≤&ñB#¢'vó§FV÷Ú"¬'7FW2#¢∞¢≤'FóF∆R#¢.jéKªb"¬&áF÷¬#¢#«ÓjéKªnYﬁ8é{zXà~8).XZ^8(Œ8Ó8û8#¬˜‚'“¿¢≤'FóF∆R#¢.h∏^[Ÿ2"¬&áF÷¬#¢#«Óh∏^[Ÿ>à^8éK®ézÈ~8).XZ^8(Œ8Ó8û8#¬˜‚'“¿¢≤'FóF∆R#¢.z+Æä®“"¬&áF÷¬#¢#«ÓXh^ZÎû8).z+Æä®ﬁ8~8nyõæòÀ.8~8Ó8û8#¬˜‚'“¿¢◊“¿¢&F6Ü&ˆ&B#¢≤'7FG2#¢µ≤.ò.äŒKä“"¬%“¬≤.K∏Æi»éZ;.Kà¢"¬#séKà~Xhb%“¬≤.{zXà~ôi>ã˘"¬’◊“¿¢&'V∆≤#¢≤&ñB#¢&'V∆¥FV÷Ú"¬&ÜVFW'2#¢≤.jéKªb"¬.h∏^[Ÿ2%“¬'&˜w2#¢∞¢≤&ñB#¢&#"¬&6V∆«2#¢≤$zK‰≈"¬.yKKä“%◊“¬≤&ñB#¢&#""¬&6V∆«2#¢≤$.zKÓXπ^yK≤"¬.KŸâzB%◊“¿¢≤&ñB#¢&#2"¬&6V∆«2#¢≤$>zKÓ8988Æ8;¬"¬.òãNi Ç%◊“¿¢◊“¿¢&Üó7F˜'í#¢≤&VÁG&ñW2#¢∞¢≤&ñB#¢&É"¬'vÜV‚#¢#"ÛB£""¬'vÜÚ#¢.yKKä“"¬&fñV∆B#¢.{zXàr"¬&ˆ∆B#¢#"Ûb"¬&ÊWr#¢#"Ûí'“¿¢≤&ñB#¢&É""¬'vÜV‚#¢#"Û2c£C"¬'vÜÚ#¢.òãNi Ç"¬&fñV∆B#¢.h∏^[Ÿ2"¬&ˆ∆B#¢.KŸâzB"¬&ÊWr#¢.yKKä“'“¿¢◊“¿¢“¿ß“ê††¶FVbWÜ◊∆UˆFFÜÊ÷S¢7G"í”‚Áì†¢""$FVW6˜íˆbÊ÷VBUÑ’ƒU27V2¬ñÊ6«VFñÊrFÜRGvÚ6ˆÁ7V÷W"6F∆ˆw2‚"" ¢G'ì†¢&WGW&‚ß6ˆ‚Ê∆ˆG2Üß6ˆ‚ÊGV◊2ÑUÑ’ƒU5∂Ê÷U“íê¢WÜ6WB∂WîW'&˜#†¢&ó6Rf«VTW'&˜"Üb'VÊ∂Ê˜v‚WÜ◊∆S¢∂Ê÷W“ÜˆÊRˆb≤r¬rÊ¶ˆñ‚ÑUÑ’ƒU2ó“í"íg&ˆ“ÊˆÊP††¢27vVW&W7V«Bf˜"FÜR∆ñ˜WB7vóF6Çˆ‚FÜRg&ˆÁBvRáóFÜˆ‚÷“'F∂∆ñ"Ê∆ñ˜WE˜&W6WG27vVW‚‚‚“÷˜WB6ÊFñFFW2Êß6ˆ‚í‡•Ùî‰DUÖÙƒîıUEÙ4‰DîDDU2“≤'66ÜV÷#¢'7v"÷∆ñ˜WB÷6ÊFñFFW2Û"¬'&W6WG2#¢∞¢Ê÷S¢≤'76VB#¢≥3#¬3ÉB¬scÇ¬#É“¬&fñ∆VB#¢µ◊“f˜"Ê÷Rñ‚Ç&w&ñCÇ"¬&6ˆ◊7B"¬&FWfñ6R"¬'vñFR"ó◊–††¢2“““FÜRg&ˆÁBvR2vVÊW&ñ2∆ñ˜WC¢ˆÊR÷ñ‚fñWrÊB&ˆˆ◊2&VÜñÊB	˘™¢“““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““–¢2vóDáV"vW2ó2Ê˜BÜÊB÷'Vñ«C¢ñÊFWÇÊáF÷¬ó2g&ˆÁEˆFˆ7V÷VÁBÇí˜fW"FÜR∆ñ'&'íw2˜v‚'Vñ∆FW'2á6VRˆñÊFWÖ˜vRí¬∂WBWV¬'íFW7B‚FÚFB6ˆ÷WFÜñÊp¢2FÚFÜRvR¬FB&ˆˆ“÷FRg&ˆ“'Vñ∆FW#≤FÚñ◊&˜fRFÜRvR¬ñ◊&˜fRFÜR'Vñ∆FW"‚FÜR÷ñ‚fñWrfñ∆«2ˆÊRCáÇ÷&'&VBfñWw˜'C≤&ˆˆ“˜VÁ2˜fW"ó@¢2Fá&˜VvÇßF&vWBÜÊÚ67&óC≤¶Ü2ÉßF&vWBí6Ú∆ñÊ≤FÚ‚Ê6Ü˜"ñÁ6ñFR&ˆˆ“˜VÁ2óBFˆÚí‚óÜV¬f«VW2&R◊V«Fó∆W2ˆbÇ‡§e$ÙÂEı$U4U%dTB“'&ˆˆ◊2 ††††•Ùe$ÙÂEÙ552“Ä¢"ÁVí÷g&ˆÁG∂Fó7∆ì¶f∆WÉ∂f∆WÇ÷Fó&V7Fñˆ„¶6ˆ«V÷„∂ÜVñváC£fÉ∂ÜVñváC£GfÉ∂˜fW&f∆˜s¶ÜñFFV„∂&6∂w&˜VÊCßf"Ç“◊Ví÷&rì∂6ˆ∆˜#ßf"Ç“◊Ví÷fró“ ¢"ÁVí÷g&ˆÁB÷&"¬ÁVí◊&ˆˆ“÷&'∂Fó7∆ì¶f∆WÉ∂∆ñv‚÷óFV◊3¶6VÁFW#∂v£áÉ∂&˜Ç◊6ó¶ñÊs¶&˜&FW"÷&˜É∂ÜVñváC£CáÉ∑FFñÊs£áÉ∂&˜&FW"÷&˜GFˆ”£Ç6ˆ∆ñBf"Ç“◊Ví÷&˜&FW"ì≤ ¢&&6∂w&˜VÊCßf"Ç“◊Ví◊ÊV¬ó“ÁVí÷g&ˆÁB÷&'∂f∆WÉ¶ÊˆÊW“ÁVí◊&ˆˆ“÷&'∑˜6óFñˆ„ß7Fñ6∑ì∑F˜£∑¢÷ñÊFWÉ£#∂ßW7Fñgí÷6ˆÁFVÁC¶f∆WÇ÷VÊG“ ¢"ÁVí÷g&ˆÁB÷&#¶Ü2É‚ÁVí÷v¶Ró∑˜6óFñˆ„ß&V∆FófW“ÁVí÷g&ˆÁB÷&#‚ÁVí÷v¶W∑˜6óFñˆ„¶'6ˆ«WFS∂∆VgC£SS∑G&Á6f˜&”ßG&Á6∆FUÇÇ”SRó“ ¢"ÁVí÷g&ˆÁB÷&#¶Ü2É‚ÁVí÷v¶RíÁVí÷g&ˆÁB◊FóF∆W∂÷Ç◊vñGFÉ¶6∆2ÉSR“s'Çì∂÷&vñ‚◊&ñváC¶WF˜“ ¢"ÁVí÷g&ˆÁB÷&"ñ÷w∂f∆WÉ¶ÊˆÊS∑vñGFÉ£3'É∂ÜVñváC£3'É∂&˜&FW"◊&FóW3ßf"Ç“◊Ví◊&FóW2ó“ ¢"ÁVí÷g&ˆÁB◊FóF∆W∂f∆WÉ£∂÷ñ‚◊vñGFÉ£∂÷&vñ„£∂fˆÁB◊6ó¶S£&V”∂∆ñÊR÷ÜVñváC£„S∑vÜóFR◊76S¶Ê˜w&∂˜fW&f∆˜s¶ÜñFFV„∑FWáB÷˜fW&f∆˜s¶V∆∆ó6ó7“ ¢"ÁVí÷g&ˆÁB÷&"¬ÁVí÷g&ˆÁB÷&"'WGFˆ‚¬ÁVí◊&ˆˆ“÷&"∂Fó7∆ì¶f∆WÉ∂∆ñv‚÷óFV◊3¶6VÁFW#∂ßW7Fñgí÷6ˆÁFVÁC¶6VÁFW#∂f∆WÉ¶ÊˆÊS∑vñGFÉ£CÉ∂ÜVñváC£CÉ∂&˜Ç◊6ó¶ñÊs¶&˜&FW"÷&˜É≤ ¢'FFñÊs£∂fˆÁC¶ñÊÜW&óC∂fˆÁB◊6ó¶S£„#W&V”∂∆ñÊR÷ÜVñváC£∑FWáB÷FV6˜&Fñˆ„¶ÊˆÊS∂6ˆ∆˜#ßf"Ç“◊Ví÷frì∂&˜&FW#£Ç6ˆ∆ñBf"Ç“◊Ví÷&˜&FW"ì∂&6∂w&˜VÊCßf"Ç“◊Ví÷&rì≤ ¢&&˜&FW"◊&FóW3ßf"Ç“◊Ví◊&FóW2ì∂7W'6˜#ßˆñÁFW'“ ¢"ÁVí÷g&ˆÁC‚ÁVí◊v˜&∆G∂f∆WÉ£∂÷ñ‚÷ÜVñváC£∂Fó7∆ì¶f∆WÉ∂f∆WÇ÷Fó&V7Fñˆ„¶6ˆ«V÷„∂÷&vñ„£∂&˜&FW#£∂&˜&FW"◊&FóW3£“ ¢"ÁVí÷g&ˆÁC‚ÁVí◊v˜&∆BÁVí◊v˜&∆B÷&ˆGó∂f∆WÉ£∂÷ñ‚÷ÜVñváC£“ÁVí÷g&ˆÁC‚ÁVí◊v˜&∆BÁVí◊v˜&∆B◊fñWw∂ÜVñváC¶WF˜“ ¢"ÁVí÷g&ˆÁC‚ÁVí÷g&ˆÁB◊fñWw∂f∆WÉ£∂÷ñ‚÷ÜVñváC£∂˜fW&f∆˜s¶WF˜“ ¢"ÁVí◊&ˆˆ◊∑˜6óFñˆ„¶fóÜVC∂ñÁ6WC£∑¢÷ñÊFWÉ£#∂˜fW&f∆˜s¶WFÛ∑67&ˆ∆¬◊FFñÊr◊F˜£SgÉ∑fó6ñ&ñ∆óGì¶ÜñFFV„∂&6∂w&˜VÊCßf"Ç“◊Ví÷&rì∂6ˆ∆˜#ßf"Ç“◊Ví÷fró“ ¢"ÁVí◊&ˆˆ”¶ó2ÉßF&vWB√¶Ü2ÉßF&vWBíó∑fó6ñ&ñ∆óGìßfó6ñ&∆W“ ¢"ÁVí◊6VVG∂∆ñv‚÷óFV◊3¶6VÁFW'“ÁVí◊6VVB÷Fñ«∂f∆WÉ£∂÷ñ‚◊vñGFÉ£á&V”∂66VÁB÷6ˆ∆˜#ßf"Ç“◊Ví÷66VÁBó“ÁVí◊6VVB÷˜WG∂÷ñ‚◊vñGFÉ£66É∑FWáB÷∆ñv„¶6VÁFW'“ ¢"ÁVí◊v∆¬÷6V∆≈∂FF◊6VVE◊∂7W'6˜#ßˆñÁFW'“ÁVí◊v∆¬÷6V∆≈∂FF◊ñ6∂VE◊∂˜WF∆ñÊS£'Ç6ˆ∆ñBf"Ç“◊Ví÷66VÁBì∂˜WF∆ñÊR÷ˆfg6WC£'á“ ¢ê††¶FVbg&ˆÁEˆ772Çí”‚7G#†¢""%FÜR'V∆W2ˆbg&ˆÁEˆáF÷¬Çì¢FÜRfñWw˜'B÷ÜñvÇ÷ñ‚fñWr¬óG2&"¬FÜR&ˆˆ◊2¬ÊBFÜR6VVBFñ¬ÊBv∆¬6V∆«2FÜB&ñÊE6VVBÇñG&ófW2‚"" ¢&WGW&‚Ùe$ÙÂEÙ550††¶FVbg&ˆÁE˜&ˆˆ◊2á&ˆˆ◊3¢Áíí”‚∆ó7E∂Fñ7E∑7G"¬7G%’”†¢""$6ÜV6∂VB&ˆˆ◊3¢ñFÜ∆˜vW&66RFˆ∂V‚¬Ê˜B'&ˆˆ◊2"¬VÊóVRí¬V÷ˆ¶ñ¬FóF∆V¬FWáF¬˜FñˆÊ¬∆ñÊ∂ÊBáF÷∆áG'W7FVC≤óB◊W7BÜˆ∆BFÜRV∆V÷VÁBvóFÇFÜBñBí‚"" ¢ñbÊ˜Bó6ñÁ7FÊ6Rá&ˆˆ◊2¬Ü∆ó7B¬GW∆Ríí˜"Ê˜B√“∆V‚á&ˆˆ◊2í√“#C†¢&ó6Rf«VTW'&˜"Ç&g&ˆÁBvRÜ2‚„#B&ˆˆ◊2"ê¢6VV‚¬˜WB“6WBÇí¬µ–¢f˜"&ˆˆ“ñ‚&ˆˆ◊3†¢ñbÊ˜Bó6ñÁ7FÊ6Rá&ˆˆ“¬Fñ7Bí˜"6WBá&ˆˆ“í“≤&ñB"¬&V÷ˆ¶í"¬'FóF∆R"¬'FWáB"¬&∆ñÊ≤"¬&áF÷¬'“˜"Ê˜B≤&ñB"¬&V÷ˆ¶í"¬'FóF∆R"¬&áF÷¬'“√“6WBá&ˆˆ“ì†¢&ó6Rf«VTW'&˜"Ç&&ˆˆ“Ü2ñB¬V÷ˆ¶í¬FóF∆R¬áF÷¬ÊB˜FñˆÊ∆«íFWáBÊB∆ñÊ≤"ê¢&ñB“&ˆˆ’≤&ñB%–¢ñbÊ˜Bó6ñÁ7FÊ6Rá&ñB¬7G"í˜"Ê˜BıDÙ¥TÂı$RÊgV∆∆÷F6Çá&ñBí˜"&ñB”“e$ÙÂEı$U4U%dTB˜"&ñBñ‚6VV„†¢&ó6Rf«VTW'&˜"Ç&&ˆˆ“ñBó2VÊóVR∆˜vW&66RFˆ∂V‚¬ÊBÊ˜B"≤e$ÙÂEı$U4U%dTBê¢ñbÊ˜Bó6ñÁ7FÊ6Rá&ˆˆ’≤&áF÷¬%“¬7G"í˜"bvñC“'∑&ñG“"rÊ˜Bñ‚&ˆˆ’≤&áF÷¬%”†¢&ó6Rf«VTW'&˜"Ç&&ˆˆ“w2áF÷¬Üˆ∆G2FÜRV∆V÷VÁBvÜ˜6RñBó2FÜR&ˆˆ“w2ñB"ê¢6VV‚ÊFBá&ñBê¢˜WBÊVÊBá≤&ñB#¢&ñB¬&V÷ˆ¶í#¢˜FWáEˆfñV∆Bá&ˆˆ’≤&V÷ˆ¶í%“¬&V÷ˆ¶í"¬bí¬'FóF∆R#¢˜FWáEˆfñV∆Bá&ˆˆ’≤'FóF∆R%“¬'FóF∆R"¬cí¿¢'FWáB#¢˜FWáEˆfñV∆Bá&ˆˆ“ÊvWBÇ'FWáB"¬""í¬'FWáB"¬#¬&WVó&VC‘f«6Rí¿¢&∆ñÊ≤#¢˜FWáEˆfñV∆Bá&ˆˆ“ÊvWBÇ&∆ñÊ≤"¬$˜V‚"í¬&∆ñÊ≤"¬Cí¬&áF÷¬#¢&ˆˆ’≤&áF÷¬%◊“ê¢&WGW&‚˜W@††¶FVbg&ˆÁEˆáF÷¬Ü÷ñ„¢7G"¬&ˆˆ◊3¢Áí¬¢¬FóF∆S¢7G"¬∆VC¢7G"“""¬Fw3¢Áí“Çí¬ñ6ˆ„¢7G"¬ÊˆÊR“ÊˆÊR¬Fˆˆ«3¢7G"“""¬&6≥¢Áí“ÊˆÊRí”‚7G#†¢""$vRFÜBó2ˆÊRfñWrÊBFˆ˜#¢÷ñÊáG'W7FVBÖD‘¬ífñ∆«2FÜRfñWw˜'BVÊFW"&"Üñ6ˆÊ¬FÜRFóF∆V¬G'W7FVBFˆˆ«67V6Ç26VVE˜&ˆ∆≈ˆáF÷¬Çí¿¢ÊB	˘™¢ì≤	˘™¢˜VÁ2FÜR÷VÁRˆb&ˆˆ◊6ÊBV6Ç&ˆˆ“˜VÁ2˜fW"FÜRfñWr¬)…n˚àÚ6∆˜6W2óB‚FÜR÷VÁRw26&G2ÊBFÜR&'2&R'Vñ«BÜW&Rg&ˆ“FÜR&ˆˆ◊2rFF‡¢&6∂Ü2&6µˆÊeˆáF÷¬íWG2FÜRví&6≤fó'7Bñ‚FÜR÷VÁR¬6ÚFÜRfñWr∂VW2FÜRvÜˆ∆R67&VV‚‚"" ¢6ÜV6∂VB“g&ˆÁE˜&ˆˆ◊2á&ˆˆ◊2ê¢ñbÊ˜Bó6ñÁ7FÊ6RÜ÷ñ‚¬7G"í˜"Ê˜Bó6ñÁ7FÊ6RáFˆˆ«2¬7G"ì†¢&ó6Rf«VTW'&˜"Ç&÷ñ‚ÊBFˆˆ«2&RÖD‘¬7G&ñÊw2"ê¢ñbÊ˜Bó6ñÁ7FÊ6RáFw2¬Ü∆ó7B¬GW∆Ríí˜"∆V‚áFw2í‚c†¢&ó6Rf«VTW'&˜"Ç'Fw2∆ó7BB÷˜7BbVÁG&ñW2"ê¢ñbñ6ˆ‚ó2Ê˜BÊˆÊS†¢˜&WVó&Uˆ∆ˆ6≈ˆ˜%ˆáGG2Üñ6ˆ‚¬∆&V√“&ñ6ˆ‚"¬∆∆˜u˜VW'ì‘f«6Rê¢Ê÷R“˜FWáEˆfñV∆BáFóF∆R¬'FóF∆R"¬Éê¢Fˆ˜"“s∆á&Vc“"7&ˆˆ◊2"&ñ÷∆&V√“%&ˆˆ◊2"FóF∆S“%&ˆˆ◊2#Ô	˘™£¬ˆ‚p¢6∆˜6R“s∆á&Vc“"2"&ñ÷∆&V√“$6∆˜6R"FóF∆S“$6∆˜6R#Ó)…n˚àÛ¬ˆ‚p¢&ˆˆ““∆÷&FñÊÊW"¬&"¬&ñC“"#¢Çs«6V7Fñˆ‚6∆73“'Ví◊&ˆˆ“"r≤ÜbrñC“'∑&ñG“"rñb&ñBV«6R""í≤bs„∆Êb6∆73“'Ví◊&ˆˆ“÷&""&ñ÷∆&V√“%&ˆˆ◊2#Á∂&'”¬ˆÊc‚p¢bs∆Fób6∆73“'Ví◊vR#Á∂ñÊÊW'”¬ˆFóc„¬˜6V7Fñˆ„‚rê¢6&G2“""Ê¶ˆñ‚Übs∆'Fñ6∆R6∆73“'Ví÷6&B#„∆É#Á∂W66Rá%≤&V÷ˆ¶í%“ó“∂W66Rá%≤'FóF∆R%“ó”¬ˆÉ#„«Á∂W66Rá%≤'FWáB%“ó”¬˜„∆á&Vc“"7∑%≤&ñB%◊“#Á∂W66Rá%≤&∆ñÊ≤%“ó“(i#¬ˆ„¬ˆ'Fñ6∆S‚p¢f˜""ñ‚6ÜV6∂VBê¢÷VÁR“&ˆˆ“ÇÜ&6µˆÊeˆáF÷¬Ü&6≤íñb&6≤ó2Ê˜BÊˆÊRV«6R""í≤bs∆ÜVFW"6∆73“'7GV"÷ÜVFW"#„∆Fóc„∆É"6∆73“'Ví◊FóF∆R#Ô	˘™¢∂W66RÜÊ÷Ró”¬ˆÉ#„«6∆73“'Ví÷◊WFVB#Á∂W66RÜ∆VBó”¬˜„¬ˆFóc‚p¢bs∆Fób6∆73“'7GV"÷÷WF#Á≤""Ê¶ˆñ‚Ü&FvRÖ˜FWáEˆfñV∆BáB¬'Fr"¬#Bííf˜"Bñ‚Fw2ó”¬ˆFóc„¬ˆÜVFW#„«6V7Fñˆ‚6∆73“'Ví÷w&ñB#Á∂6&G7”¬˜6V7Fñˆ„‚r¬6∆˜6R¬e$ÙÂEı$U4U%dTBê¢ñ7GW&R“bs∆ñ÷r7&3“'∂W66RÜñ6ˆ‚¬V˜FS’G'VRó“"vñGFÉ“#3""ÜVñváC“#3""«C“'∂W66RÜÊ÷R¬V˜FS’G'VRó“ñ6ˆ‚#‚rñbñ6ˆ‚V«6R" ¢&WGW&‚Übs∆÷ñ‚6∆73“'Ví÷g&ˆÁB#„∆ÜVFW"6∆73“'Ví÷g&ˆÁB÷&"#Á∑ñ7GW&W”∆É6∆73“'Ví÷g&ˆÁB◊FóF∆R#Á∂W66RÜÊ÷Ró”¬ˆÉÁ∑Fˆˆ«7◊∂Fˆ˜'”¬ˆÜVFW#Á∂÷ñÁ”¬ˆ÷ñ„‚p¢≤÷VÁR≤""Ê¶ˆñ‚á&ˆˆ“á%≤&áF÷¬%“¬Fˆ˜"≤6∆˜6Ríf˜""ñ‚6ÜV6∂VBíê††¶FVbg&ˆÁEˆFˆ7V÷VÁBÜ÷ñ„¢7G"¬&ˆˆ◊3¢Áí¬¢¬FóF∆S¢7G"¬∆VC¢7G"“""¬Fw3¢Áí“Çí¬ñ6ˆ„¢7G"¬ÊˆÊR“ÊˆÊR¬Fˆˆ«3¢7G"“""¬773¢7G"“""¿¢67&óG3¢7G"“""¬Fˆ7V÷VÁE˜FóF∆S¢7G"¬ÊˆÊR“ÊˆÊR¬ffñ6ˆ„¢7G"¬ÊˆÊR“ÊˆÊR¬FÜV÷S¢7G"“&÷ˆFW&‚"¿¢v¶Uˆ∆&V√¢7G"¬ÊˆÊR“ÊˆÊR¬&6≥¢Áí“ÊˆÊRí”‚7G#†¢""&g&ˆÁEˆáF÷¬Çí26ñÊv∆R÷fñ∆RvS¢FÜR'VÊF∆VB552¬g&ˆÁEˆ772Çí¬ñ˜W"776áG'W7FVBí¬ÊB67&óG6áG'W7FVB÷ˆGV∆R67&óBFw2¬RÊr‚g&ˆ“÷ˆGV∆U˜67&óBÇíí‡¢6WBv¶Uˆ∆&V¬FÚFÜR&∆ñÊ≤7Fñˆ‚Ê÷RFÚñÊ6«VFRFÜRñÁFW&7FófRÜVFW"fF"‚"" ¢ñbv¶Uˆ∆&V¬ó2Ê˜BÊˆÊS†¢fF"“6ˆ◊ˆÊVÁE˜'G2Ç&v¶R÷fF""¬∆&V√÷v¶Uˆ∆&V¬ê¢Fˆˆ«2“fF%≤&áF÷¬%“≤Fˆˆ«0¢772≥“fF%≤&772%–¢67&óG2≥“÷ˆGV∆U˜67&óBÜfF%≤&ß2%“ê¢&WGW&‚&VÊFW%ˆFˆ7V÷VÁBáG'W7FVEˆáF÷√÷g&ˆÁEˆáF÷¬Ü÷ñ‚¬&ˆˆ◊2¬FóF∆S◊FóF∆R¬∆VC÷∆VB¬Fw3◊Fw2¬ñ6ˆ„÷ñ6ˆ‚¬Fˆˆ«3◊Fˆˆ«2¬&6≥÷&6≤í≤67&óG2¿¢FóF∆S÷Fˆ7V÷VÁE˜FóF∆R˜"FóF∆R¬FÜV÷S◊FÜV÷R¬773÷'VÊF∆VEˆ772Çí≤g&ˆÁEˆ772Çí≤772¬ffñ6ˆ„÷ffñ6ˆ‚¬F˜V6Öˆñ6ˆ„÷ñ6ˆ‚ê††¶FVbˆñÊFWÖ˜vRÇí”‚7G#†¢""%FÜRg&ˆÁBvRÜñÊFWÇÊáF÷¬ì¢g&ˆÁEˆFˆ7V÷VÁBÇí˜fW"FÜR∆ñ'&'íw2˜v‚'Vñ∆FW'3≤Ê˜FÜñÊrñ‚óBó2w&óGFV‚f˜"FÜRvR∆ˆÊR‡¢	¯Èæ˚àÚFÜR7vóF6ÜW2ÊB	¯Î"FÜR6VVFVBv∆¬&RFÜR÷ñ‚fñWráFÜRvV"TíÊBóG2FÜV÷W2ì≤FÜR'G2¬FÜR&WVW7BG&gBÊBFÜRvíFÚFÜP¢˜'Ffˆ∆ñÚw2FV÷˜2&R&ˆˆ◊2&VÜñÊB	˘™¢‚"" ¢&W6WG2“WÜ◊∆UˆFFÇ&∆ñ˜WB◊&W6WG2"ê¢Fñ∆W2“""Ê¶ˆñ‚Üb#∆∆ìÁFñ∆R∂ó”¬ˆ∆ì‚"f˜"íñ‚&ÊvRÉ¬ííê¢÷ñ‚“Çs∆Fób6∆73“'Ví÷g&ˆÁB◊fñWr#„∆Fób6∆73“'Ví◊vR#„«6V7Fñˆ‚6∆73“'Ví◊ÊV¬"ñC“'G'í#„∆É#Ô	¯Èæ˚àÚG'íóC¬ˆÉ#„«6∆73“'Ví÷◊WFVB#ÂFÜR7vóF6ÜW27BBˆÊ6S¢p¢vÊÚ&V∆ˆB‚FÜRFÜV÷RÊBFÜR6VVB&R6fVBñ‚FÜó2'&˜w6W#≤FÜR∆ñ˜WBó2∆ñ‚552‚FÜR6VVBó2FÜR6÷R∆WGFRóFÜˆ‚G&w2p¢brÉ∆6ˆFSÁó6óñÁvV&ˆÚÁ&ÊFˆ’˜FÜV÷S¬ˆ6ˆFS‚í„¬˜Á∑FÜV÷U˜7vóF6ÖˆáF÷¬Çó◊∑6VVEˆFñ≈ˆáF÷¬Çó◊∂∆ñ˜WE˜7vóF6ÖˆáF÷¬á&W6WG2¬Ùî‰DUÖÙƒîıUEÙ4‰DîDDU2ó“p¢bs«V¬6∆73“'Ví÷÷G&óÇ◊Fñ∆W2#Á∑Fñ∆W7”¬˜V√„¬˜6V7Fñˆ„„«6V7Fñˆ‚6∆73“'Ví◊ÊV¬"ñC“'v∆¬#„∆É#Ô	¯Î"&ÊFˆ“FÜV÷W2¬6ñFR'í6ñFS¬ˆÉ#‚p¢bs«6∆73“'Ví÷◊WFVB#ÂGvV«fR6VVFVB∆WGFW2BˆÊ6S≤FˆÊRFÚvV"óB‚WfW'íFWáBó"÷VWG2t4r'í6ˆÁ7G'V7Fñˆ‚„¬˜Á∑FÜV÷U˜v∆¬á&ÊvRÉ"íó“p¢s¬˜6V7Fñˆ„„¬ˆFóc„¬ˆFóc‚rê¢FV÷˜2“&áGG3¢Úˆ◊ñˆ‚÷&ñˆñÊf˜&÷Fñ72ÊvóFáV"ÊñÚ˜Fˆˆ«2ˆFV÷˜2Ú ¢&ˆˆ◊2“∞¢≤&ñB#¢''G2"¬&V÷ˆ¶í#¢/	˙zí"¬'FóF∆R#¢%'G2"¬'FWáB#¢$WfW'íWÜ◊∆RvS¢6ˆ◊ˆÊVÁG2¬FÜV÷W2¬FÜR6ÜV∆¬¬7GVFñ˜2¬GFW&Á2ÊB67&VVÁ2‚"¿¢&∆ñÊ≤#¢$˜V‚FÜR'G2"¬&áF÷¬#¢bs«6V7Fñˆ‚6∆73“'Ví◊ÊV¬"ñC“''G2#„∆É#Ô	˙zí'G3¬ˆÉ#ÁµˆWÜ◊∆Uˆ6&G2Ç"‚ˆWÜ◊∆W2Ú"ó”¬˜6V7Fñˆ„‚w“¿¢≤&ñB#¢&7W&¬"¬&V÷ˆ¶í#¢/	˘8≤"¬'FóF∆R#¢%&WVW7BG&gB"¬'FWáB#¢%7FR7W&¬6ˆ÷÷ÊC¢óBó2&VBñ‚FÜRvRÊBÊWfW"'V‚‚"¿¢&∆ñÊ≤#¢$˜V‚FÜRG&gB"¬&áF÷¬#¢7W&≈˜ÊV≈ˆáF÷¬Çó“¿¢≤&ñB#¢&FV÷˜2"¬&V÷ˆ¶í#¢/	¯»“"¬'FóF∆R#¢%v˜&∆B"¬'FWáB#¢/	¯»“FÜRv˜&∆B¬	¯˙≤FÜR66Üˆˆ¬¬	˘{¬FÜR&∆∆V¬6óFñW2ÊB	¯Í¬FÜR6÷W&¢'Vñ«Bˆ‚FÜW6R'G2 ¢&ÊBFÜV÷W2¬ñ‚FÜR˜'Ffˆ∆ñÚ‚"¬&∆ñÊ≤#¢$˜V‚FÜRv˜&∆B"¿¢&áF÷¬#¢s«6V7Fñˆ‚6∆73“'Ví◊ÊV¬"ñC“&FV÷˜2#„∆É#Ô	¯»“v˜&∆C¬ˆÉ#„«6∆73“'Ví÷◊WFVB#‰'Vñ«Bˆ‚FÜW6R'G2ÊBFÜV÷W2¬ñ‚FÜR˜'Ffˆ∆ñÚp¢rÜóG2	˙{Fˆˆ«2Ü2FÜR	˙Io	˘H7GV'2í„¬˜‚p¢s«6∆73“'Ví÷∆ñÊ∑2#‚r≤"+r"Ê¶ˆñ‚Übs∆á&Vc“'∂FV÷˜7◊∂á&Vg“#Á∂∆&V«”¬ˆ‚rf˜"∆&V¬¬á&Vbñ‚Ä¢Ç/	¯»“v˜&∆B"¬'v˜&∆BÊáF÷¬"í¬Ç/	¯˙≤66Üˆˆ¬"¬'v˜&∆BÊáF÷¬766Üˆˆ¬"í¬Ç/	˘{¬&∆∆V¬6óFñW2"¬'v˜&∆BÊáF÷¬7Fˆ∑ñÚ"í¬Ç/	¯Í¬6÷W&"¬'v˜&∆BÊáF÷¬66÷W&"ííí≤#¬˜„¬˜6V7Fñˆ„‚'“¿¢≤&ñB#¢&wVñFR"¬&V÷ˆ¶í#¢/	˙zí"¬'FóF∆R#¢.jô˛à;ﬁKàäjr"¬'FWáB#¢$WfW'í4ƒí˜Fñˆ‚ÊBV&∆ñ2Ê÷R¬&VBg&ˆ“FÜR6ˆFR‚"¿¢&∆ñÊ≤#¢$˜V‚FÜRwVñFR"¬&áF÷¬#¢s«6V7Fñˆ‚6∆73“'Ví◊ÊV¬"ñC“&wVñFR#„∆É#Ô	˙zíjô˛à;ﬁKàäjs¬ˆÉ#„«6∆73“'Ví÷◊WFVB#ÂFÜRW6vRwVñFR∆ó7G2p¢vWfW'í˜Fñˆ‚ÊBWfW'íV&∆ñ2Ê÷Rˆbó6óñÁvV&ˆÚÁí¬&VBg&ˆ“FÜR6ˆFRB'Vñ∆BFñ÷R„¬˜‚p¢s«6∆73“'Ví÷∆ñÊ∑2#„∆á&Vc“"‚Ú#Ô	˙zíjô˛à;ﬁKàäjs¬ˆ„¬˜„¬˜6V7Fñˆ„‚w“¿¢–¢772“∆ñ˜WE˜&W6WG5ˆ772á&W6WG2í≤ıtƒ≈Ù550¢67&óG2“Ü÷ˆGV∆U˜67&óBÑT‘$TDDTEıTïÙ•2≤&&ñÊEFÜV÷RÇìµ∆‚"í≤÷ˆGV∆U˜67&óBÖÙ•5≤'FÜV÷RÊß2%“≤&&ñÊE6VVBÇìµ∆‚"í≤÷ˆGV∆U˜67&óBÖÙ•5≤&7W&¬Êß2%“íê¢&WGW&‚g&ˆÁEˆFˆ7V÷VÁBÜ÷ñ‚¬&ˆˆ◊2¬FóF∆S“%ï6óñÂvT&ˆÚ"¬∆VC“%6Ü&VB7FFñ2÷fó'7BTí6ˆÁG&7Bf˜"◊ñˆ‚÷&ñˆñÊf˜&÷Fñ72&ˆ¶V7G2‚"¿¢Fw3“Ç'c"¬&'Vñ∆B÷g&VR"í¬ñ6ˆ„“"‚ˆFˆ72ˆ'&ÊBˆñ6ˆ‚ÁÊr"¬Fˆˆ«3◊6VVE˜&ˆ∆≈ˆáF÷¬Çí¬v¶Uˆ∆&V√“$&∆ñÊ≤"¬773÷772¬67&óG3◊67&óG2¿¢Fˆ7V÷VÁE˜FóF∆S“%ï6óñÂvT&ˆÚ(	B7FFñ2Tí6ˆÁG&7B"¬ffñ6ˆ„“"‚ˆFˆ72ˆ'&ÊBˆffñ6ˆ‚ÁÊr"¿¢&6≥“&◊ñˆ‚÷&ñˆñÊf˜&÷Fñ72ıï6óñÂvT&ˆÚ"í2	¯˙fó'7B&VÜñÊBFÜR	˘™¢Fˆ˜ ††¢2V&∆ó6ÇFÜR6÷R66˜VB7Gñ∆W2ñ‚FÜRWÜó7FñÊr'VÊF∆S≤7FFñ2vRg&v÷VÁG27Fñ∆¬W6P¢2÷VFñ˜Fñ÷V∆ñÊUˆ772ÇíFó&V7F«í‡•Ù555≤&÷VFñ◊Fñ÷V∆ñÊRÊ772%““$∆ñW"6ˆ◊ˆÊVÁG7≤"≤÷VFñ˜Fñ÷V∆ñÊUˆ772Çí≤'“ †¢2FÜR'&˜w6W"6∆ˆÊW2FÜRWÜó7FñÊr&VÊFW&W"w27G'V7GW&S≤ÊÚ6V6ˆÊBÖD‘¬&VÊFW&W"˜"6∆ˆ6≤‡•Ù‘TDîıDî‘Tƒî‰UıDT’ƒDR“÷VFñ˜Fñ÷V∆ñÊUˆáF÷¬Ä¢∑≤&ñB#¢'G&6≤"¬&∆&V¬#¢'G&6≤"¬&6∆ó2#¢∞¢≤&ñB#¢&6∆ó"¬&∆&V¬#¢&6∆ó"¬'7F'E˜W2#¢¬&GW&FñˆÂ˜W2#¢’◊’“¿¢GW&FñˆÂ˜W3”¿¢ê•Ù•5≤&÷VFñ◊Fñ÷V∆ñÊRÊß2%““Ä¢b&6ˆÁ7B‘ÖıU2“¥‘TDîÙ‘ÖıU7“¬‘ÖÙ4ƒï2“¥‘TDîÙ‘ÖÙ4ƒï7”µ∆‚ ¢≤&6ˆÁ7BDT’ƒDR“"≤ß6ˆ‚ÊGV◊2ÖÙ‘TDîıDî‘Tƒî‰UıDT’ƒDR¬VÁ7W&Uˆ66ñì’G'VRí≤#µ∆‚ ¢≤""" ¢ÚÚFÜRDÙ“FV◊∆FR6ˆ÷W2g&ˆ“÷VFñ˜Fñ÷V∆ñÊUˆáF÷√≤FÜó2÷ˆGV∆RˆÊ«í&ñÊG2ˆ'6W'fVBFñ÷RÊB6ÜÊvñÊr6∆óFF‡¶Wá˜'BgVÊ7Fñˆ‚6V6ˆÊG5FÙ÷VFñW2á6V6ˆÊG2í∞¢6ˆÁ7BW2“÷FÇÁ&˜VÊBá6V6ˆÊG2¢Sbì∞¢ñbáGóVˆb6V6ˆÊG2”“&ÁV÷&W""«¬ÁV÷&W"Êó4fñÊóFRá6V6ˆÊG2í«¬6V6ˆÊG2¬«¬ÁV÷&W"Êó56fTñÁFVvW"áW2íê¢Fá&˜rÊWr&ÊvTW'&˜"Ç&ñÁf∆ñB÷VFñ6V6ˆÊG2"ì∞¢&WGW&‚W3∞ß–¶6ˆÁ7BñÁFVvW"“áf«VR¬÷ñ‚¬÷Çí”‚∞¢ñbÇÁV÷&W"Êó56fTñÁFVvW"áf«VRí«¬f«VR¬÷ñ‚«¬f«VR‚÷ÇíFá&˜rÊWr&ÊvTW'&˜"Ç&ñÁf∆ñB÷VFñFñ÷R"ì∞¢&WGW&‚f«VS∞ß”∞¶6ˆÁ7BñFVÁFñfñW"“f«VR”‚∞¢ñbáGóVˆbf«VR”“'7G&ñÊr"«¬f«VRÊ∆VÊwFÇ‚É«¬ıÂ¥’¶◊•’¥’¶◊£”ïÚ’“¢ÉÚµ«5≈5“íÚÁFW7Báf«VRíê¢Fá&˜rÊWrW'&˜"Ç&ñÁf∆ñB÷VFññB"ì∞¢&WGW&‚f«VS∞ß”∞¶6ˆÁ7B∆&V≈FWáB“f«VR”‚∞¢ñbáGóVˆbf«VR”“'7G&ñÊr"«¬f«VRÁG&ñ“Çí«¬≤‚‚Áf«VU“Ê∆VÊwFÇ‚#«¬ıµ«É’«ÉÖ«É"’«Ée“ÚÁFW7Báf«VRí«¿¢≤‚‚Áf«VU“Á6ˆ÷RÜ2”‚2Ê∆VÊwFÇ””“bb2Ê6Ü$6ˆFTBÉí„“ÜCÉbb2Ê6Ü$6ˆFTBÉí√“ÜFffbíê¢Fá&˜rÊWrW'&˜"Ç&ñÁf∆ñB÷VFñ∆&V¬"ì∞¢&WGW&‚f«VS∞ß”∞¶6ˆÁ7BfñV∆G2“áf«VR¬∂Wó2í”‚f«VRbbGóVˆbf«VR””“&ˆ&¶V7B"bbˆ&¶V7BÊ∂Wó2áf«VRíÁ6˜'BÇíÊ¶ˆñ‚Ç"¬"í””“∂Wó3∞¶Wá˜'BgVÊ7Fñˆ‚÷VFñFñ÷V∆ñÊU7V2áG&6∑2¬GW&FñˆÂ˜W2í∞¢ñÁFVvW"ÜGW&FñˆÂ˜W2¬¬‘ÖıU2ì∞¢ñbÇ'&íÊó4'&íáG&6∑2í«¬G&6∑2Ê∆VÊwFÇ¬«¬G&6∑2Ê∆VÊwFÇ‚bíFá&˜rÊWrW'&˜"Ç'Fñ÷V∆ñÊRÊVVG2‚„bG&6∑2"ì∞¢6ˆÁ7BñG2“ÊWr6WBÇì∞¢∆WB6˜VÁB“∞¢&WGW&‚∂GW&FñˆÂ˜W2¬G&6∑3¢G&6∑2Ê÷áG&6≤”‚∞¢ñbÇfñV∆G2áG&6≤¬&6∆ó2∆ñB∆∆&V¬"ííFá&˜rÊWrW'&˜"Ç'G&6≤ÊVVG2ñB¬∆&V¬¬6∆ó2"ì∞¢6ˆÁ7BñB“ñFVÁFñfñW"áG&6≤ÊñBí¬∆&V¬“∆&V≈FWáBáG&6≤Ê∆&V¬í¬6∆óñG2“ÊWr6WBÇì∞¢ñbÜñG2ÊÜ2ÜñBííFá&˜rÊWrW'&˜"Ç&GW∆ñ6FR÷VFñG&6≤"ì∞¢ñG2ÊFBÜñBì∞¢ñbÇ'&íÊó4'&íáG&6≤Ê6∆ó2í«¬Ü6˜VÁB≥“G&6≤Ê6∆ó2Ê∆VÊwFÇí‚‘ÖÙ4ƒï2íFá&˜rÊWrW'&˜"Ç'Fñ÷V∆ñÊR6∆ó∆ñ÷óB"ì∞¢6ˆÁ7B6∆ó2“G&6≤Ê6∆ó2Ê÷Ü6∆ó”‚∞¢ñbÇfñV∆G2Ü6∆ó¬&GW&FñˆÂ˜W2∆ñB∆∆&V¬«7F'E˜W2"ííFá&˜rÊWrW'&˜"Ç&6∆óÊVVG2ñB¬∆&V¬¬7F'E˜W2¬GW&FñˆÂ˜W2"ì∞¢6ˆÁ7BñB“ñFVÁFñfñW"Ü6∆óÊñBí¬∆&V¬“∆&V≈FWáBÜ6∆óÊ∆&V¬í¬7F'E˜W2“ñÁFVvW"Ü6∆óÁ7F'E˜W2¬¬GW&FñˆÂ˜W2“ì∞¢ñbÜ6∆óñG2ÊÜ2ÜñBííFá&˜rÊWrW'&˜"Ç&GW∆ñ6FR÷VFñ6∆ó"ì∞¢6∆óñG2ÊFBÜñBì∞¢&WGW&‚∂ñB¬∆&V¬¬7F'E˜W2¬GW&FñˆÂ˜W3¢ñÁFVvW"Ü6∆óÊGW&FñˆÂ˜W2¬¬GW&FñˆÂ˜W2“7F'E˜W2ó”∞¢“íÁ6˜'BÇÜ¬"í”‚Á7F'E˜W2“"Á7F'E˜W2ì∞¢∆WBVÊB“∞¢f˜"Ü6ˆÁ7B6∆óˆb6∆ó2í∞¢ñbÜ6∆óÁ7F'E˜W2¬VÊBíFá&˜rÊWrW'&˜"Ç&˜fW&∆ñÊr6∆ó2ÊVVB6W&FRG&6∑2"ì∞¢VÊB“6∆óÁ7F'E˜W2≤6∆óÊGW&FñˆÂ˜W3∞¢–¢&WGW&‚∂ñB¬∆&V¬¬6∆ó7”∞¢“ó”∞ß–¶Wá˜'BgVÊ7Fñˆ‚÷VFñVFñıG&6≤á∆‚¬∂ñB“&VFñÚ"¬∆&V¬“.ô˚>z b'““∑“í∞¢ñbÇ'&íÊó4'&íá∆‚í«¬∆‚Ê∆VÊwFÇ‚‘ÖÙ4ƒï2íFá&˜rÊWrW'&˜"Ç&ñÁf∆ñBÊ˜FR∆‚"ì∞¢6ˆÁ7B6∆ó2“∆‚Ê÷ÇÜÊ˜FR¬íí”‚á∂ñC¢Ê˜FR“G∂ó÷¿¢∆&V√¢GóVˆbÊ˜FRÊÊ˜FR””“&ÁV÷&W""bbÁV÷&W"Êó4fñÊóFRÜÊ˜FRÊÊ˜FRíbbÊ˜FRÊÊ˜FR‚ ¢ÚG¥ÁV÷&W"ÜÊ˜FRÊÊ˜FRÁFÙfóÜVBÉ2íó“á¶¢Ê˜FRÊÊ˜FR¿¢7F'E˜W3¢Ê˜FRÁ7F'E˜W2¬GW&FñˆÂ˜W3¢Ê˜FRÊGW&FñˆÂ˜W7“íì∞¢&WGW&‚÷VFñFñ÷V∆ñÊU7V2Ö∑∂ñB¬∆&V¬¬6∆ó7’“¬‘ÖıU2íÁG&6∑5≥”∞ß–¶Wá˜'BgVÊ7Fñˆ‚÷VFñGW&FñˆÂW2áG&6∑2í∞¢&WGW&‚G&6∑2Á&VGV6RÇÜVÊB¬G&6≤í”‚G&6≤Ê6∆ó2Á&VGV6RÇÜ∆7B¬6∆óí”‚÷FÇÊ÷ÇÜ∆7B¬6∆óÁ7F'E˜W2≤6∆óÊGW&FñˆÂ˜W2í¬VÊBí¬ì∞ß–¶Wá˜'BgVÊ7Fñˆ‚÷VFñ7ÂG&6≤Ü∆&V«2¬7F'G2¬GW&FñˆÂ˜W2¬∂ñB“'6V7FñˆÁ2"¬∆&V¬“.XÀÆôi2'““∑“í∞¢ñÁFVvW"ÜGW&FñˆÂ˜W2¬¬‘ÖıU2ì∞¢ñbÇ'&íÊó4'&íÜ∆&V«2í«¬'&íÊó4'&íá7F'G2í«¬∆&V«2Ê∆VÊwFÇ”“7F'G2Ê∆VÊwFÇ«¬∆&V«2Ê∆VÊwFÇ‚‘ÖÙ4ƒï2ê¢Fá&˜rÊWrW'&˜"Ç&ñÁf∆ñB÷VFñ7Á2"ì∞¢6ˆÁ7BˆñÁG2“7F'G2Ê÷áf«VR”‚ñÁFVvW"áf«VR¬¬GW&FñˆÂ˜W2“íì∞¢6ˆÁ7B6∆ó2“∆&V«2Ê÷ÇÜÊ÷R¬íí”‚á∂ñC¢7‚“G∂ó÷¬∆&V√¢Ê÷R¬7F'E˜W3¢ˆñÁG5∂ï“¿¢GW&FñˆÂ˜W3¢áˆñÁG5∂í≤“ÛÚGW&FñˆÂ˜W2í“ˆñÁG5∂ï◊“íì∞¢&WGW&‚÷VFñFñ÷V∆ñÊU7V2Ö∑∂ñB¬∆&V¬¬6∆ó7’“¬GW&FñˆÂ˜W2íÁG&6∑5≥”∞ß–¶Wá˜'BgVÊ7Fñˆ‚7&VFT÷VFñFñ÷V∆ñÊRÜÜ˜7Bí∞¢6ˆÁ7BFV◊∆FR“Ü˜7BÊ˜vÊW$Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇ'FV◊∆FR"ì∞¢FV◊∆FRÊñÊÊW$ÖD‘¬“DT’ƒDS≤ÚÚG'W7FVB¬W66VB5t"÷vVÊW&FVBÖD‘√≤ÊWfW"ñÁFW'ˆ∆FR6∆∆W"FWáBÜW&P¢6ˆÁ7B&˜F˜GóR“FV◊∆FRÊ6ˆÁFVÁBÊfó'7DV∆V÷VÁD6Üñ∆C∞¢∆WBfñwW&R“ÁV∆¬¬GW&Fñˆ‚“¬∆ÊW2“µ”∞¢6ˆÁ7B7B“áf«VR¬F˜F¬í”‚G∑f«VR¢ÚF˜F«“V∞¢6ˆÁ7B6V2“f«VR”‚7G&ñÊráf«VRÚSbì∞¢ÚÚˆÊRWáFW&Ê¬6◊∆Rf˜"FÜR7W'6˜"ÊB∆¬6ˆÁ7V÷W'2‚ÁV∆¬÷VÁ27F˜VB¬Ê˜BB“‡¢gVÊ7Fñˆ‚˜6óFñˆ‚á˜6óFñˆÂ˜W2í∞¢ñbÇfñwW&Rí&WGW&‚∑”∞¢6ˆÁ7Bf«VR“˜6óFñˆÂ˜W2””“ÁV∆¬Ú¢÷FÇÊ÷ñ‚ÜñÁFVvW"á˜6óFñˆÂ˜W2¬¬ÁV÷&W"‰‘Öı4dUÙîÂDTtU"í¬GW&Fñˆ‚ì∞¢fñwW&RÊFF6WBÁ˜6óFñˆÂW2“7G&ñÊráf«VRì∞¢fñwW&RÁ7Gñ∆RÁ6WE&˜W'GíÇ"“◊Ví÷÷VFñ◊˜6óFñˆ‚"¬7Báf«VR¬GW&Fñˆ‚íì∞¢6ˆÁ7B7FófR“µ”∞¢f˜"Ü6ˆÁ7B∆ÊRˆb∆ÊW2í∞¢6ˆÁ7BñÊFWÇ“˜6óFñˆÂ˜W2””“ÁV∆¬Ú”¢∆ÊRÁG&6≤Ê6∆ó2ÊfñÊDñÊFWÇÄ¢2”‚2Á7F'E˜W2√“f«VRbbf«VR¬2Á7F'E˜W2≤2ÊGW&FñˆÂ˜W2ì∞¢6ˆÁ7BóFV““∆ÊRÊóFV◊5∂ñÊFWÖ”∞¢ñbÜ∆ÊRÊ7W'&VÁB”“óFV“í∞¢∆ÊRÊ7W'&VÁCÚÁ&V÷˜fTGG&ñ'WFRÇ&&ñ÷7W'&VÁB"ì∞¢óFV”ÚÁ6WDGG&ñ'WFRÇ&&ñ÷7W'&VÁB"¬'Fñ÷R"ì∞¢∆ÊRÊ7W'&VÁB“óFV”∞¢–¢ñbÜóFV“í7FófRÁW6ÇÖ∂∆ÊRÁG&6≤ÊñB¬∆ÊRÁG&6≤Ê6∆ó5∂ñÊFWÖ“ÊñE“ì∞¢–¢&WGW&‚ˆ&¶V7BÊg&ˆ‘VÁG&ñW2Ü7FófRì∞¢–¢&WGW&‚∞¢&VÊFW"áG&6∑2¬GW&FñˆÂ˜W2¬∂∆&V¬“.8+˛8*N8:8:û8*N8;2'““∑“í∞¢6ˆÁ7B7V2“÷VFñFñ÷V∆ñÊU7V2áG&6∑2¬GW&FñˆÂ˜W2ì∞¢6ˆÁ7BÊWáB“&˜F˜GóRÊ6∆ˆÊTÊˆFRáG'VRì∞¢ÊWáBÁVW'ï6V∆V7F˜"Ç&fñv6Fñˆ‚"íÁFWáD6ˆÁFVÁB“∆&V≈FWáBÜ∆&V¬ì∞¢ÊWáBÊFF6WBÊGW&FñˆÂW2“7G&ñÊrá7V2ÊGW&FñˆÂ˜W2ì∞¢ÊWáBÁVW'ï6V∆V7F˜"Ç"ÁVí÷÷VFñ÷Üó27„¶∆7B÷6Üñ∆B"íÁFWáD6ˆÁFVÁB“G∑6V2á7V2ÊGW&FñˆÂ˜W2ó“6∞¢6ˆÁ7BG&6µFV◊∆FR“ÊWáBÁVW'ï6V∆V7F˜"Ç"ÁVí÷÷VFñ◊G&6≤"ì∞¢6ˆÁ7B6∆óFV◊∆FR“G&6µFV◊∆FRÁVW'ï6V∆V7F˜"Ç"ÁVí÷÷VFñ÷6∆ó"íÊ6∆ˆÊTÊˆFRáG'VRì∞¢6∆óFV◊∆FRÁ&V÷˜fTGG&ñ'WFRÇ&&ñ÷7W'&VÁB"ì∞¢G&6µFV◊∆FRÁ&V÷˜fRÇì∞¢6ˆÁ7B&˜w2“µ”∞¢f˜"Ü6ˆÁ7BG&6≤ˆb7V2ÁG&6∑2í∞¢6ˆÁ7B&˜r“G&6µFV◊∆FRÊ6∆ˆÊTÊˆFRáG'VRí¬∆ÊR“&˜rÁVW'ï6V∆V7F˜"Ç"ÁVí÷÷VFñ÷∆ÊR"ì∞¢&˜rÊFF6WBÁG&6≤“G&6≤ÊñC∞¢&˜rÁVW'ï6V∆V7F˜"Ç"ÁVí÷÷VFñ÷∆&V¬"íÁFWáD6ˆÁFVÁB“G&6≤Ê∆&V√∞¢∆ÊRÁ6WDGG&ñ'WFRÇ&&ñ÷∆&V¬"¬G&6≤Ê∆&V¬ì∞¢∆ÊRÁ&W∆6T6Üñ∆G&V‚Ç‚‚ÁG&6≤Ê6∆ó2Ê÷Ü6∆ó”‚∞¢6ˆÁ7BóFV““6∆óFV◊∆FRÊ6∆ˆÊTÊˆFRáG'VRì∞¢6ˆÁ7BFW67&óFñˆ‚“G∂6∆óÊ∆&V«”¢G∑6V2Ü6∆óÁ7F'E˜W2óﬁ(	2G∑6V2Ü6∆óÁ7F'E˜W2≤6∆óÊGW&FñˆÂ˜W2ó“6∞¢óFV“ÊFF6WBÊ6∆ó“6∆óÊñC∞¢óFV“ÊFF6WBÁ7F'EW2“7G&ñÊrÜ6∆óÁ7F'E˜W2ì∞¢óFV“ÊFF6WBÊGW&FñˆÂW2“7G&ñÊrÜ6∆óÊGW&FñˆÂ˜W2ì∞¢óFV“ÁFWáD6ˆÁFVÁB“6∆óÊ∆&V√∞¢óFV“ÁFóF∆R“FW67&óFñˆ„∞¢óFV“Á6WDGG&ñ'WFRÇ&&ñ÷∆&V¬"¬FW67&óFñˆ‚ì∞¢óFV“Á7Gñ∆RÊ∆VgB“7BÜ6∆óÁ7F'E˜W2¬7V2ÊGW&FñˆÂ˜W2ì∞¢óFV“Á7Gñ∆RÁvñGFÇ“7BÜ6∆óÊGW&FñˆÂ˜W2¬7V2ÊGW&FñˆÂ˜W2ì∞¢&WGW&‚óFV”∞¢“íì∞¢&˜w2ÁW6Çá∑G&6≤¬óFV◊3¢'&íÊg&ˆ“Ü∆ÊRÊ6Üñ∆G&V‚ó“ì∞¢ÊWáBÊVÊBá&˜rì∞¢–¢Ü˜7BÁ&W∆6T6Üñ∆G&V‚ÜÊWáBì∞¢fñwW&R“ÊWáC∞¢GW&Fñˆ‚“7V2ÊGW&FñˆÂ˜W3∞¢∆ÊW2“&˜w3∞¢˜6óFñˆ‚Éì∞¢Ü˜7BÊÜñFFV‚“f«6S∞¢“¿¢˜6óFñˆ‚¿¢6∆V"Çí∞¢Ü˜7BÁ&W∆6T6Üñ∆G&V‚Çì∞¢Ü˜7BÊÜñFFV‚“G'VS∞¢fñwW&R“ÁV∆√∞¢GW&Fñˆ‚“∞¢∆ÊW2“µ”∞¢“¿¢”∞ß–¢"" ¢ê††¶FVb˜óFÜˆÂ˜&ˆˆ“Çí”‚7G"¬ÊˆÊS†¢""/	˘“‘¥î‘Ù‰Úw2ñˆFñFR&ˆˆ“ÜóFÜˆÂ&ˆˆ÷ì¢7v∆ñ"ˆ÷∂ñ÷ˆÊı˜ñˆFñFRÁí¬óG2ñˆFñFRÁífVÊF˜&VB'óFR÷f˜"÷'óFR¬∆ˆFVBˆ‚fó'7BW6R‡¢ÊˆÊRñ‚∆ˆÊR6˜ñVBó6óñÁvV&ˆÚÁí¬vÜ˜6R6ˆ◊ˆÊVÁG2FÜBÊVVBFÜR&ˆˆ“FÜV‚&VgW6R‚"" ¢G'ì†¢g&ˆ“7v∆ñ"Ê÷∂ñ÷ˆÊı˜ñˆFñFRñ◊˜'BóFÜˆÂ˜&ˆˆ’˜6˜W&6P¢WÜ6WB÷ˆGV∆TÊ˜Df˜VÊDW'&˜#†¢&WGW&‚ÊˆÊP¢&WGW&‚óFÜˆÂ˜&ˆˆ’˜6˜W&6RÇê††•Ù•5≤&V∆V÷VÁB÷V&Ê6RÊß2%““""""Ú¢¢	¯ÍÇV∆V÷VÁBV&Ê6R∂6ˆ∆˜"¬fˆÁB¬6ó¶R¬&ˆ∆CÚ¬óF∆ñ3˜“á7v∆ñ"ˆV∆V÷VÁEˆV&Ê6RÁíw2Gvñ‚ì¢ˆÊR6WBW"G&6≤˜"∆ñW"¬óG2˜v‡¢fñV∆G2˜fW"FÜR&VÁBw2è	¯…FÜR6ˆÊrw2˜"FÜR∆‚w2í˜fW"FÜRFVfV«G2‚ˆÊ«ívÜB6ˆ÷VˆÊR6WG2ó2∂WB¬6ÚDÙÙ‡¢˜&ñvñÊ¬7Fó226Ü˜'B2vÜBv26ÜÊvVB‚¢¶6ˆÁ7BTïÙdÙÂB“TïÙdÙÂEÙ•4Ù„∞¶6ˆÁ7BÑUÇ“ı‚5≥”ñ÷d‘e◊≥g“BÛ∞¶6ˆÁ7BdÙÂB“ıÂµ«¥«’«¥Á’Ú¬Â¬’“≤B˜S∞†¶Wá˜'BgVÊ7Fñˆ‚FVfV«DV&Ê6RÜñÊFWÇ¬6ˆ∆˜'2¬G&6¥ñB¬6ó¶W2“∑“í∞¢6ˆÁ7B6ˆ∆˜"“áG&6¥ñBbb6ˆ∆˜'5∑G&6¥ñE“í«¬6ˆ∆˜'5∂ñÊFWÇR6ˆ∆˜'2Ê∆VÊwFÖ“«¬"3#Sc6V"#∞¢&WGW&‚≤6ˆ∆˜#¢6ˆ∆˜"ÁFÙ∆˜vW$66RÇí¬fˆÁC¢$÷Vó'ñÚ"¬6ó¶S¢6ó¶W5∑G&6¥ñE“ÛÚB”∞ß–†¢Ú¢¢FÜRfñV∆G2&V6˜&B6WG2¬FÜRf∆ñBˆÊW2ˆÊ«íá∑“f˜"ÊˆÊRí‚¢¶Wá˜'BgVÊ7Fñˆ‚Wá∆ñ6óDV&Ê6Rá&rí∞¢6ˆÁ7B˜WB“∑”∞¢ñbÇ&r«¬GóVˆb&r”“&ˆ&¶V7B"í&WGW&‚˜WC∞¢ñbáGóVˆb&rÊ6ˆ∆˜"””“'7G&ñÊr"bbÑUÇÁFW7Bá&rÊ6ˆ∆˜"íí˜WBÊ6ˆ∆˜"“&rÊ6ˆ∆˜"ÁFÙ∆˜vW$66RÇì∞¢ñbáGóVˆb&rÊfˆÁB””“'7G&ñÊr"bbdÙÂBÁFW7Bá&rÊfˆÁBÁG&ñ“Çííí˜WBÊfˆÁB“&rÊfˆÁBÁG&ñ“Çì∞¢6ˆÁ7B6ó¶R“ÁV÷&W"á&rÁ6ó¶Rì∞¢ñbá&rÁ6ó¶R”“""bb&rÁ6ó¶R“ÁV∆¬bbÁV÷&W"Êó4ñÁFVvW"á6ó¶Ríbb6ó¶R„“Çbb6ó¶R√“ìbí˜WBÁ6ó¶R“6ó¶S∞¢f˜"Ü6ˆÁ7B∂Wíˆb≤&&ˆ∆B"¬&óF∆ñ2%“íñbáGóVˆb&u∂∂Wï“””“&&ˆˆ∆V‚"í˜WE∂∂Wï““&u∂∂Wï”≤ÚÚ	Ÿ	Ÿ¬ˆÊ«ívÜV‚6W@¢&WGW&‚˜WC∞ß–†¶Wá˜'BgVÊ7Fñˆ‚&W6ˆ«fTV&Ê6RÜ˜v‚¬&VÁB¬&6Rí∞¢&WGW&‚≤‚‚Ê&6R¬‚‚ÊWá∆ñ6óDV&Ê6Rá&VÁBí¬‚‚ÊWá∆ñ6óDV&Ê6RÜ˜v‚í”∞ß–†¢Ú¢¢&V6˜&Bf˜"‚˜&ñvñÊ√¢VÊFVfñÊVBvÜV‚óB6WG2Ê˜FÜñÊr¬6ÚFÜR∂Wíó2∆VgB˜WB‚¢¶Wá˜'BgVÊ7Fñˆ‚∂WDV&Ê6Rá&rí∞¢6ˆÁ7B˜WB“Wá∆ñ6óDV&Ê6Rá&rì∞¢&WGW&‚ˆ&¶V7BÊ∂Wó2Ü˜WBíÊ∆VÊwFÇÚ˜WB¢VÊFVfñÊVC∞ß–†¢Ú¢¢552Ú6Áf2fˆÁC¢	Ÿ&ˆ∆BG'VR(i"s¬f«6R(i"C¬VÁ6WB(i"FÜR6∆∆W"w2W7V¬vVñváC≤	Ÿ¬óF∆ñ2G'VR(i"óF∆ñ2‚¢¶Wá˜'BgVÊ7Fñˆ‚V&Ê6TfˆÁD772ÜV&Ê6R¬≤vVñváB“#c"““∑“í∞¢6ˆÁ7Bf6R“V&Ê6RÊ&ˆ∆B””“G'VRÚ#s"¢V&Ê6RÊ&ˆ∆B””“f«6RÚ#C"¢vVñváC∞¢&WGW&‚G∂V&Ê6RÊóF∆ñ2””“G'VRÚ&óF∆ñ2"¢"'“G∂f6W“G∂V&Ê6RÁ6ó¶W◊ÇG∂V&Ê6RÊfˆÁG“¬GµTïÙdÙÂG÷∞ß–†¶Wá˜'BgVÊ7Fñˆ‚«ïG&6¥6á&ˆ÷RÜ&˜Ç¬V&Ê6R¬775f"“"“◊7GVFñÚ◊G&6≤÷6ˆ∆˜""í∞¢ñbÇ&˜Ç«¬V&Ê6Rí&WGW&„∞¢&˜ÇÁ7Gñ∆RÁ6WE&˜W'GíÜ775f"¬V&Ê6RÊ6ˆ∆˜"ì∞ß–†¢Ú¢¢	˘JBFWáB˜fW"ñÁFVB7'&vv&#¢&∆6≤˜"vÜóFR¬vÜñ6ÜWfW"6ˆÁG&7G2÷˜&RÖt4s≤ˆÊRˆbFÜV“«vó2&V6ÜW2B„SÉ£í¬6Ú¢6∆ó7Fó2&VF&∆RvÜFWfW"FÜRFÜV÷R&˜VÊBóB‚¢¶Wá˜'BgVÊ7Fñˆ‚&VF&∆UFWáD6ˆ∆˜"Ü&6∂w&˜VÊBí∞¢6ˆÁ7B∑"¬r¬%““≥¬2¬U“Ê÷Üí”‚≤6ˆÁ7B2“'6TñÁBÜ&6∂w&˜VÊBÁ6∆ñ6RÜí¬í≤"í¬bíÚ#SS≤&WGW&‚2√“„CCRÚ2Ú"„ì"¢ÇÜ2≤„SRíÚ„SRí¢¢"„C≤“ì∞¢6ˆÁ7Bí“„##b¢"≤„sS"¢r≤„s#"¢#∞¢&WGW&‚É„RÚáí≤„Ríí„“Çáí≤„RíÚ„RíÚ"6fffffb"¢"3#∞ß–†¶Wá˜'BgVÊ7Fñˆ‚ñÁEFñ÷V∆ñÊTV&Ê6W2ÜÜ˜7B¬&˜w2í∞¢ñbÇÜ˜7B«¬&˜w3ÚÊ∆VÊwFÇí&WGW&„∞¢f˜"Ü6ˆÁ7B&˜rˆb&˜w2í∞¢6ˆÁ7B6ˆ∆˜"“&˜rÊV&Ê6SÚÊ6ˆ∆˜#∞¢ñbÇ6ˆ∆˜"í6ˆÁFñÁVS∞¢6ˆÁ7B∆ÊR“Ü˜7BÁVW'ï6V∆V7F˜"ÜÁVí÷÷VFñ◊G&6µ∂FF◊G&6≥“"G¥552ÊW66Rá&˜rÊñBó“%÷ì∞¢ñbÇ∆ÊRí6ˆÁFñÁVS∞¢6ˆÁ7BFWáB“ÑUÇÁFW7BÜ6ˆ∆˜"íÚ&VF&∆UFWáD6ˆ∆˜"Ü6ˆ∆˜"í¢"#∞¢∆ÊRÁVW'ï6V∆V7F˜$∆¬Ç"ÁVí÷÷VFñ÷6∆ó"íÊf˜$V6ÇÜ6∆ó”‚≤6∆óÁ7Gñ∆RÊ&6∂w&˜VÊB“6ˆ∆˜#≤ñbáFWáBí6∆óÁ7Gñ∆RÊ6ˆ∆˜"“FWáC≤“ì∞¢–ß–†¢Ú¢¢	¯ÍÇˆÊR&˜s¢ñ6≤	¯…∆¬áFÜR&VÁBí˜"G&6≤¬FÜV‚óG26ˆ∆˜W"¬fˆÁB¬6ó¶R¬∆#‰#¬ˆ#‚&ˆ∆BÊB∆ì‰ì¬ˆì‚óF∆ñ2‚	¯…6Ü˜w2FÜRFVfV«G2óB6WG2‡¢G&6≤6Ü˜w2ˆÊ«íFÜRfñV∆G2óB˜fW'&ñFW3¢‚ñÊÜW&óFVBfˆÁB˜"6ó¶R7Fó2&∆Ê≤¬vóFÇFÜRñÊÜW&óFVBf«VR2óG2∆6VÜˆ∆FW"¬ÊB‚ñÊÜW&óFV@¢&ˆ∆B˜"óF∆ñ27Fó2ñÊFWFW&÷ñÊFR‚fñV∆B6ÜÊvVBó2FÜRˆÊ«íˆÊR∂WC≤(k¢∆WG2FÜB6∆˜BñÊÜW&óBvñ‚‚&VD˜v‚Úw&óFT˜v‚Üˆ∆BG&6≤w2˜v‡¢&V6˜&B¬&VE&VÁBÚw&óFU&VÁBFÜR&VÁBw2‚¢¶Wá˜'BgVÊ7Fñˆ‚&ñÊE7GVFñıG&6¥V&Ê6Rá≤v˜&G2¬Ü˜7B¬∆ó7EG&6∑2¬&VD˜v‚¬w&óFT˜v‚¬&VE&VÁB¬w&óFU&VÁB¬&6Tˆb¬ˆ‰6ÜÊvR“í∞¢6ˆÁ7B&˜r“Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇ&Fób"ì∞¢&˜rÊ6∆74Ê÷R“'Ví◊7GVFñÚ◊G&6≤÷V&Ê6R#∞¢&˜rÊFF6WBÁ7GVFñıG&6¥V&Ê6R“"#∞¢6ˆÁ7B6∆˜B“Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇ'6V∆V7B"ì∞¢6∆˜BÊ6∆74Ê÷R“'Ví÷ñÁWB#∞¢6∆˜BÁ6WDGG&ñ'WFRÇ&&ñ÷∆&V¬"¬v˜&G2Á7GVFñı˜G&6µˆ6Üˆ˜6Rì∞¢6ˆÁ7B6ˆ∆˜"“Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇ&ñÁWB"ì∞¢6ˆ∆˜"ÁGóR“&6ˆ∆˜"#∞¢6ˆ∆˜"Á6WDGG&ñ'WFRÇ&&ñ÷∆&V¬"¬v˜&G2Á7GVFñıˆV&Ê6Uˆ6ˆ∆˜"ì∞¢6ˆÁ7BfˆÁB“Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇ&ñÁWB"ì∞¢fˆÁBÁGóR“'FWáB#∞¢fˆÁBÊ6∆74Ê÷R“'Ví÷ñÁWB#∞¢fˆÁBÁ6WDGG&ñ'WFRÇ&&ñ÷∆&V¬"¬v˜&G2Á7GVFñıˆV&Ê6UˆfˆÁBì∞¢fˆÁBÁ7V∆∆6ÜV6≤“f«6S∞¢6ˆÁ7B6ó¶R“Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇ&ñÁWB"ì∞¢6ó¶RÁGóR“&ÁV÷&W"#∞¢6ó¶RÊ6∆74Ê÷R“'Ví÷ñÁWB#∞¢6ó¶RÊ÷ñ‚“#Ç#∞¢6ó¶RÊ÷Ç“#ìb#∞¢6ó¶RÁ7FW“##∞¢6ó¶RÁ6WDGG&ñ'WFRÇ&&ñ÷∆&V¬"¬v˜&G2Á7GVFñıˆV&Ê6U˜6ó¶Rì∞¢6ˆÁ7B7vóF6ÜW2“ˆ&¶V7BÊg&ˆ‘VÁG&ñW2Ö≤&&ˆ∆B"¬&óF∆ñ2%“Ê÷Ü∂Wí”‚∞¢6ˆÁ7B&˜Ç“Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇ&ñÁWB"ì∞¢&˜ÇÁGóR“&6ÜV6∂&˜Ç#∞¢&˜ÇÁ6WDGG&ñ'WFRÇ&&ñ÷∆&V¬"¬v˜&G5∂7GVFñıˆV&Ê6UÚG∂∂Wó÷“ì∞¢&WGW&‚∂∂Wí¬&˜Ö”∞¢“íì∞¢6ˆÁ7B&W6WB“Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇ&'WGFˆ‚"ì∞¢&W6WBÁGóR“&'WGFˆ‚#∞¢&W6WBÊ6∆74Ê÷R“'Ví÷'WGFˆ‚#∞¢&W6WBÁFWáD6ˆÁFVÁB“v˜&G2Á7GVFñıˆV&Ê6U˜&W6WC∞¢6ˆÁ7B∆&V∆VB“áFWáB¬6ˆÁG&ˆ¬í”‚∞¢6ˆÁ7B∆&V¬“Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇ&∆&V¬"ì∞¢∆&V¬ÊVÊBáFWáB¬6ˆÁG&ˆ¬ì∞¢&WGW&‚∆&V√∞¢”∞¢ÚÚ"Úíñ‚FÜRTífˆÁBw2˜v‚vVñváBÊB6∆ÁBá∆ñ‚∆#‚¬∆ì‚ì¢÷FÜV÷Fñ6¬∆WGFW'26Ü˜r2FˆgRvÜW&RÊÚfˆÁBÜ2FÜV–¢6ˆÁ7B÷&≤“áFr¬∆WGFW"í”‚ˆ&¶V7BÊ76ñv‚ÜFˆ7V÷VÁBÊ7&VFTV∆V÷VÁBáFrí¬≤FWáD6ˆÁFVÁC¢∆WGFW"≤""“ì∞¢&˜rÊVÊBÄ¢∆&V∆VBáv˜&G2Á7GVFñı˜G&6µˆ6Üˆ˜6R≤""¬6∆˜Bí¿¢∆&V∆VBÇ/	¯ÍÇ"¬6ˆ∆˜"í¿¢∆&V∆VBáv˜&G2Á7GVFñıˆV&Ê6UˆfˆÁB≤""¬fˆÁBí¿¢∆&V∆VBáv˜&G2Á7GVFñıˆV&Ê6U˜6ó¶R≤""¬6ó¶Rí¿¢∆&V∆VBÜ÷&≤Ç&""¬$""í¬7vóF6ÜW2Ê&ˆ∆Bí¿¢∆&V∆VBÜ÷&≤Ç&í"¬$í"í¬7vóF6ÜW2ÊóF∆ñ2í¿¢&W6WB¿¢ì∞¢Ü˜7BÊVÊBá&˜rì∞†¢6ˆÁ7Bƒ¬“"#∞¢6ˆÁ7B˜v‚“ñB”‚Wá∆ñ6óDV&Ê6RÜñB””“ƒ¬Ú&VE&VÁBÇí¢&VD˜v‚ÜñBíì∞¢6ˆÁ7B6Ü˜v‚“ñB”‚ñB””“ƒ¬Ú&W6ˆ«fTV&Ê6Rá&VE&VÁBÇí¬ÁV∆¬¬&6TˆbÑƒ¬íê¢¢&W6ˆ«fTV&Ê6Rá&VD˜v‚ÜñBí¬&VE&VÁBÇí¬&6TˆbÜñBíì∞¢6ˆÁ7B∂VW“ÜñB¬&V6˜&Bí”‚∞¢ñbÜñB””“ƒ¬íw&óFU&VÁBá&V6˜&Bì∞¢V«6Rw&óFT˜v‚ÜñB¬&V6˜&Bì∞¢ˆ‰6ÜÊvRÜñBì∞¢”∞†¢6ˆÁ7B&Vg&W6Ñ˜FñˆÁ2“Çí”‚∞¢6ˆÁ7B6Ü˜6V‚“6∆˜BÁf«VS∞¢6ˆÁ7BG&6∑2“∆ó7EG&6∑2Çì∞¢6∆˜BÁ&W∆6T6Üñ∆G&V‚ÜÊWr˜Fñˆ‚áv˜&G2Á7GVFñıˆV&Ê6Uˆ∆¬¬ƒ¬í¬‚‚ÁG&6∑2Ê÷áG&6≤”‚ÊWr˜Fñˆ‚áG&6≤Ê∆&V¬¬G&6≤ÊñBííì∞¢6∆˜BÁf«VR“6Ü˜6V‚””“ƒ¬«¬G&6∑2Á6ˆ÷RáG&6≤”‚G&6≤ÊñB””“6Ü˜6V‚íÚ6Ü˜6V‚¢ƒ√∞¢7ñÊ4fñV∆G2Çì∞¢”∞†¢6ˆÁ7B7ñÊ4fñV∆G2“Çí”‚∞¢6ˆÁ7BñB“6∆˜BÁf«VR¬V&Ê6R“6Ü˜v‚ÜñBí¬∂WB“˜v‚ÜñBí¬G&6≤“ñB”“ƒ√∞¢6ˆÁ7BñÊÜW&óFVB“v˜&G2Á7GVFñıˆV&Ê6UˆñÊÜW&óB«¬"#∞¢6ˆ∆˜"Áf«VR“V&Ê6RÊ6ˆ∆˜#∞¢ñbáG&6≤bb∂WBÊ6ˆ∆˜"”“ÁV∆¬í6ˆ∆˜"ÊFF6WBÊñÊÜW&óFVB“"#∞¢V«6RFV∆WFR6ˆ∆˜"ÊFF6WBÊñÊÜW&óFVC∞¢6ˆ∆˜"ÁFóF∆R“G&6≤bb∂WBÊ6ˆ∆˜"”“ÁV∆¬ÚñÊÜW&óFVB¢"#∞¢ñbáG&6≤bb∂WBÊfˆÁB”“ÁV∆¬í≤fˆÁBÁf«VR“"#≤fˆÁBÁ∆6VÜˆ∆FW"“V&Ê6RÊfˆÁC≤–¢V«6R≤fˆÁBÁf«VR“V&Ê6RÊfˆÁC≤fˆÁBÁ∆6VÜˆ∆FW"“"#≤–¢ñbáG&6≤bb∂WBÁ6ó¶R”“ÁV∆¬í≤6ó¶RÁf«VR“"#≤6ó¶RÁ∆6VÜˆ∆FW"“7G&ñÊrÜV&Ê6RÁ6ó¶Rì≤–¢V«6R≤6ó¶RÁf«VR“7G&ñÊrÜV&Ê6RÁ6ó¶Rì≤6ó¶RÁ∆6VÜˆ∆FW"“"#≤–¢f˜"Ü6ˆÁ7B∂∂Wí¬&˜Ö“ˆbˆ&¶V7BÊVÁG&ñW2á7vóF6ÜW2íí∞¢6ˆÁ7Bfˆ∆∆˜w2“G&6≤bb∂WE∂∂Wï“”“ÁV∆√∞¢&˜ÇÊñÊFWFW&÷ñÊFR“fˆ∆∆˜w3∞¢&˜ÇÊ6ÜV6∂VB“V&Ê6U∂∂Wï“””“G'VS∞¢&˜ÇÁFóF∆R“fˆ∆∆˜w2ÚñÊÜW&óFVB¢"#∞¢–¢”∞†¢ÚÚfñV∆BGóVBó2∂WBˆÊ«ívÜV‚óBó2f∆ñC≤‚V◊FñVBfˆÁB˜"6ó¶RñÊÜW&óG2vñ‚‡¢ÚÚ&Ww&óFRFÜR&˜rˆ‚6ÜÊvR¬Ê˜Bˆ‚WfW'íñÁWC¢#"ó2Ê˜BñWB6ó¶R¬ÊB$Ê˜FÚ"ó2Ê˜BñWB$Ê˜FÚ6Á2"‡¢6ˆÁ7B6WB“ÜfñV∆B¬f«VRí”‚∞¢6ˆÁ7B&V6˜&B“≤‚‚Ê˜v‚á6∆˜BÁf«VRí¬∂fñV∆E”¢f«VR”∞¢∂VWá6∆˜BÁf«VR¬Wá∆ñ6óDV&Ê6Rá&V6˜&Bíì∞¢”∞†¢6∆˜BÊˆÊ6ÜÊvR“7ñÊ4fñV∆G3∞¢6ˆ∆˜"ÊˆÊñÁWB“Çí”‚≤6WBÇ&6ˆ∆˜""¬6ˆ∆˜"Áf«VRì≤7ñÊ4fñV∆G2Çì≤”∞¢fˆÁBÊˆÊñÁWB“Çí”‚6WBÇ&fˆÁB"¬fˆÁBÁf«VRì∞¢fˆÁBÊˆÊ6ÜÊvR“7ñÊ4fñV∆G3∞¢6ó¶RÊˆÊñÁWB“Çí”‚6WBÇ'6ó¶R"¬6ó¶RÁf«VR””“""Ú""¢ÁV÷&W"á6ó¶RÁf«VRíì∞¢6ó¶RÊˆÊ6ÜÊvR“7ñÊ4fñV∆G3∞¢f˜"Ü6ˆÁ7B∂∂Wí¬&˜Ö“ˆbˆ&¶V7BÊVÁG&ñW2á7vóF6ÜW2íí&˜ÇÊˆÊ6ÜÊvR“Çí”‚≤6WBÜ∂Wí¬&˜ÇÊ6ÜV6∂VBì≤7ñÊ4fñV∆G2Çì≤”∞¢&W6WBÊˆÊ6∆ñ6≤“Çí”‚≤∂VWá6∆˜BÁf«VR¬∑“ì≤7ñÊ4fñV∆G2Çì≤”∞†¢&Vg&W6Ñ˜FñˆÁ2Çì∞¢&WGW&‚≤&Vg&W6Ñ˜FñˆÁ2¬7ñÊ4fñV∆G2”∞ß–¢"""Á&W∆6RÇ%TïÙdÙÂEÙ•4Ù‚"¬ß6ˆ‚ÊGV◊2ÖTïÙdÙÂB¬VÁ7W&Uˆ66ñì‘f«6Ríê††¶FVbß5ˆ÷ˆGV∆W2Çí”‚Fñ7E∑7G"¬7G%”†¢""$WfW'í'&˜w6W"÷ˆGV∆R'ífñ∆RÊ÷RáVíÊß2¬6ˆÁG&ˆ«2Êß2¬6ˆ∆∆V7Fñˆ‚Êß2¬ÊfñvFñˆ‚Êß2¬&W˜6óF˜'í÷FñvÊ˜7Fñ72Êß2¬vñbÊß2¬7W&¬Êß2¬FÜV÷RÊß2¬6ÜV∆bÊß2¬Fˆ˜"Êß2¬6˜W&6RÊß2¬6ˆ˜&FñÊFW2Êß2¬Fñ¬Êß2¬vW"Êß2¬67&ˆ∆¬Êß2¬v¶R÷fF"Êß2í‚"" ¢&WGW&‚∂Ê÷S¢ß5˜6˜W&6RÜÊ÷Ríf˜"Ê÷Rñ‚Fñ7BÊg&ˆ÷∂Wó2ÇÇ•Ù•2¬&7ñÊ2◊F6≤Êß2"¬&Fñ¬Êß2"¬'vW"Êß2"¿¢&v¶R÷fF"Êß2"¬&6ˆ˜&FñÊFR◊&˜WFRÊß2"íó–††¶FVbß5˜6˜W&6RÜÊ÷S¢7G"í”‚7G#†¢""%&VBFÜR&WVW7FVB÷ˆGV∆RˆÊ«ì≤˜FñˆÊ¬&˜fñFW'2&R∆ˆFVBBFÜVó"˜v‚VÁG'íˆñÁG2‚"" ¢ñbÊ÷R”“&7ñÊ2◊F6≤Êß2#†¢&WGW&‚Ù•5∂Ê÷U“≤Ö˜óFÜˆÂ˜&ˆˆ“Çí˜"""ê¢ñbÊ÷R”“&Fñ¬Êß2#†¢&WGW&‚Dî≈Ù•0¢ñbÊ÷R”“'vW"Êß2#†¢&WGW&‚tU%Ù•0¢ñbÊ÷R”“&v¶R÷fF"Êß2#†¢g&ˆ“7v∆ñ"Á&˜VÊEˆf6Rñ◊˜'Bt§UÙdD%Ù•0¢&WGW&‚t§UÙdD%Ù•0¢ñbÊ÷R”“&6ˆ˜&FñÊFR◊&˜WFRÊß2#†¢g&ˆ“7v∆ñ"Ê6ˆ˜&FñÊFU˜&˜WFRñ◊˜'B•0¢&WGW&‚•0¢G'ì†¢&WGW&‚Ù•5∂Ê÷U–¢WÜ6WB∂WîW'&˜#†¢&ó6Rf«VTW'&˜"Üb'VÊ∂Ê˜v‚÷ˆGV∆S¢∂Ê÷W“"íg&ˆ“ÊˆÊP††¶FVbw&óFUˆß2ÜFó&V7F˜'ì¢7G"¬FÇí”‚∆ó7E∑7G%”†¢""%w&óFRFÜR'&˜w6W"÷ˆGV∆W2VÊFW"Fó&V7F˜'íˆß2ˆÜf˜"vW2FÜB∆ñÊ≤FÜV“¬ÊBf˜"FÜRÊˆFRFW7G2ì≤&WGW&Á2FÜRFá2‚"" ¢w&óGFV‚“µ–¢f˜"Ê÷R¬6˜W&6Rñ‚ß5ˆ÷ˆGV∆W2ÇíÊóFV◊2Çì†¢F&vWB“FÇÜFó&V7F˜'ííÚ&ß2"ÚÊ÷P¢F&vWBÁ&VÁBÊ÷∂Fó"á&VÁG3’G'VR¬WÜó7Eˆˆ≥’G'VRê¢vóFÇ˜V‚áF&vWB¬'r"¬VÊ6ˆFñÊs“'WFb”Ç"¬ÊWv∆ñÊS“%∆‚"í2ÜÊF∆S†¢ÜÊF∆RÁw&óFRá6˜W&6Rê¢w&óGFV‚ÊVÊBÜb&ß2˜∂Ê÷W“"ê¢&WGW&‚w&óGFV‡††¶FVbw&óFUˆWÜ◊∆W2ÜFó&V7F˜'ì¢7G"¬FÇí”‚∆ó7E∑7G%”†¢""%w&óFRV6ÇWÜ◊∆R7V22Fó&V7F˜'íˆWÜ◊∆W2Ù‰‘RÊß6ˆÊÜf˜"Fˆˆ«2vÜ˜6R4ƒíF∂W2fñ∆RFÇì≤&WGW&Á2FÜRFá2‚"" ¢w&óGFV‚“µ–¢f˜"Ê÷Rñ‚UÑ’ƒU3†¢F&vWB“FÇÜFó&V7F˜'ííÚ&WÜ◊∆W2"Úb'∂Ê÷W“Êß6ˆ‚ ¢F&vWBÁ&VÁBÊ÷∂Fó"á&VÁG3’G'VR¬WÜó7Eˆˆ≥’G'VRê¢vóFÇ˜V‚áF&vWB¬'r"¬VÊ6ˆFñÊs“'WFb”Ç"¬ÊWv∆ñÊS“%∆‚"í2ÜÊF∆S†¢ÜÊF∆RÁw&óFRÜß6ˆ‚ÊGV◊2ÑUÑ’ƒU5∂Ê÷U“¬VÁ7W&Uˆ66ñì‘f«6R¬ñÊFVÁC”"í≤%∆‚"ê¢w&óGFV‚ÊVÊBÜb&WÜ◊∆W2˜∂Ê÷W“Êß6ˆ‚"ê¢&WGW&‚w&óGFV‡††¶FVbw&óFU˜6óFRÜFó&V7F˜'ì¢7G"¬FÇí”‚∆ó7E∑7G%”†¢""%w&óFRWÜ◊∆U˜vW2ÇíÊBFÜR'&˜w6W"÷ˆGV∆W2VÊFW"Fó&V7F˜'ñÑ4í67&VVÁ6Ü˜G2¬∆ˆ6¬fñWvñÊr¬ÊˆFRFW7G2ì≤&WGW&Á2FÜRFá2‚"" ¢w&óGFV‚“µ–¢f˜"Ê÷R¬áF÷¬ñ‚WÜ◊∆U˜vW2ÇíÊóFV◊2Çì†¢F&vWB“FÇÜFó&V7F˜'ííÚÊ÷P¢F&vWBÁ&VÁBÊ÷∂Fó"á&VÁG3’G'VR¬WÜó7Eˆˆ≥’G'VRê¢vóFÇ˜V‚áF&vWB¬'r"¬VÊ6ˆFñÊs“'WFb”Ç"¬ÊWv∆ñÊS“%∆‚"í2ÜÊF∆S†¢ÜÊF∆RÁw&óFRÜáF÷¬ê¢w&óGFV‚ÊVÊBÜÊ÷Rê¢2FÜRvVÊW&FVBg&ˆÁBvR&VfW&VÊ6W2FÜW6R∆ˆ6¬'&ÊBñ÷vW2‡¢6˜W&6U˜&ˆ˜B“FÇÖıˆfñ∆UıÚíÁ&W6ˆ«fRÇíÁ&VÁ@¢f˜"Ê÷Rñ‚Ç&Fˆ72ˆ'&ÊBˆñ6ˆ‚ÁÊr"¬&Fˆ72ˆ'&ÊBˆffñ6ˆ‚ÁÊr"ì†¢6˜W&6R¬F&vWB“6˜W&6U˜&ˆ˜BÚÊ÷R¬FÇÜFó&V7F˜'ííÚÊ÷P¢F&vWBÁ&VÁBÊ÷∂Fó"á&VÁG3’G'VR¬WÜó7Eˆˆ≥’G'VRê¢ñb6˜W&6RÁ&W6ˆ«fRÇí“F&vWBÁ&W6ˆ«fRÇì†¢6áWFñ¬Ê6˜ñfñ∆Rá6˜W&6R¬F&vWBê¢w&óGFV‚ÊVÊBÜÊ÷Rê¢&WGW&‚w&óGFV‚≤w&óFUˆß2ÜFó&V7F˜'íí≤w&óFUˆWÜ◊∆W2ÜFó&V7F˜'íê††¶FVb˜w&óFU˜WFcÖ˜7FF˜WBáFWáC¢7G"í”‚ÊˆÊS†¢ñbÜ6GG"á7ó2Á7FF˜WB¬&'VffW""ì†¢7ó2Á7FF˜WBÊ'VffW"Áw&óFRáFWáBÊVÊ6ˆFRÇ'WFb”Ç"íê¢V«6S†¢7ó2Á7FF˜WBÁw&óFRáFWáBê††¶FVb˜&Vvó7FW%ˆ'&ÊE˜FÜV÷RáFÉ¢FÇí”‚7G#†¢'&ÊB“ß6ˆ‚Ê∆ˆG2áFÇÁ&VE˜FWáBÜVÊ6ˆFñÊs“'WFb”Ç"íê¢Ê÷R“7G"Ü'&ÊE≤&Ê÷R%“ê¢FÜV÷Uˆ772ÜÊ÷R¬Fñ7BÜ'&ÊE≤'Fˆ∂VÁ2%“íê¢&WGW&‚Ê÷P††¶FVbˆ˜fW&∆ïˆ÷ˆFV≈ˆ÷ñ‚á'6W#¢&w'6R‰&wV÷VÁE'6W"¬&w3¢&w'6R‰Ê÷W76Rí”‚ñÁC†¢ñbÊ˜BÜ&w2Á6óFRÊB&w2Ê˜fW&∆íÊB&w2Ê˜WGWEˆFó"ì†¢'6W"ÊW'&˜"Ç"“÷˜fW&∆í÷÷ˆFV¬&WVó&W2“◊6óFR¬“÷˜fW&∆íÊB“÷˜WGWB÷Fó""ê¢∆∆˜vVB“≤&˜fW&∆ïˆ÷ˆFV¬"¬'6óFR"¬&wVñFUˆFó""¬&˜fW&∆í"¬&˜fW&∆ï˜&ˆ˜B"¬&˜WGWEˆFó"'–¢6ˆÊf∆ñ7G2“∂7Fñˆ‚Ê˜FñˆÂ˜7G&ñÊw5≤”“f˜"7Fñˆ‚ñ‚'6W"Âˆ7FñˆÁ2ñb7Fñˆ‚Ê˜FñˆÂ˜7G&ñÊw2ÊB7Fñˆ‚ÊFW7BÊ˜Bñ‚∆∆˜vV@¢ÊBvWFGG"Ü&w2¬7Fñˆ‚ÊFW7B¬7Fñˆ‚ÊFVfV«Bí“7Fñˆ‚ÊFVfV«E–¢ñb6ˆÊf∆ñ7G3†¢'6W"ÊW'&˜"Ç"“÷˜fW&∆í÷÷ˆFV¬6ÊÊ˜B&R6ˆ÷&ñÊVBvóFÇ"≤"¬"Ê¶ˆñ‚Ü6ˆÊf∆ñ7G2íê¢ñb&w2Ê6ˆ÷÷ÊC†¢'6W"ÊW'&˜"Ç'VÊWáV7FVB&wV÷VÁG3¢"≤""Ê¶ˆñ‚Ü&w2Ê6ˆ÷÷ÊBíê¢ñb&w2ÊwVñFUˆFó"ÊBÜ&w2ÊwVñFUˆFó"Á7F'G7vóFÇÇ"Ú"í˜""‚‚"ñ‚FÇÜ&w2ÊwVñFUˆFó"íÁ'G2ì†¢'6W"ÊW'&˜"Ç"“÷wVñFR÷Fó"ó2fˆ∆FW"ñÁ6ñFR“◊6óFR"ê¢&ˆ˜B“&w2Ê˜fW&∆ï˜&ˆ˜B˜"&w2Á6óFP¢7GV¬“&w2Á6óFRÚ&w2ÊwVñFUˆFó"Ú&ñÊFWÇÊáF÷¬ ¢ñb&w2Ê˜fW&∆ïˆ÷ˆFV¬Á&W6ˆ«fRÇíÊó5˜&V∆FófU˜FÚá&ˆ˜BÁ&W6ˆ«fRÇíí˜"&w2Ê˜WGWEˆFó"Á&W6ˆ«fRÇíÊó5˜&V∆FófU˜FÚá&ˆ˜BÁ&W6ˆ«fRÇíì†¢'6W"ÊW'&˜"Ç'FÜR6fVB÷ˆFV¬ÊB˜fW&∆í˜WGWB◊W7B&R˜WG6ñFRFÜRV&∆ñ26óFR"ê¢ñbÊ˜B7GV¬Á&W6ˆ«fRÇíÊó5˜&V∆FófU˜FÚá&ˆ˜BÁ&W6ˆ«fRÇíì†¢'6W"ÊW'&˜"Ç"“◊6óFR◊W7B&RñÁ6ñFR“÷˜fW&∆í◊&ˆ˜B"ê¢G'ì†¢÷ˆFV¬“&w2Ê˜fW&∆ïˆ÷ˆFV¬Á&VE˜FWáBÜVÊ6ˆFñÊs“'WFb”Ç"ê¢ñbÊ˜B÷ˆFV¬Á7G&óÇì†¢'6W"ÊW'&˜"Ç"“÷˜fW&∆í÷÷ˆFV¬◊W7BÊ˜B&RV◊Gí"ê¢ñbÊ˜B7GV¬Êó5ˆfñ∆RÇì†¢'6W"ÊW'&˜"Ç"“◊6óFR◊W7B6ˆÁFñ‚FÜR«&VGí'Vñ«BñÊFWÇÊáF÷¬"ê¢f˜VÊB“wVñFUˆ˜fW&∆íÜ÷ˆFV¬¬7GV¬¬6óFU˜&ˆ˜C◊&ˆ˜B¬˜WGWEˆFó#÷&w2Ê˜WGWEˆFó"ê¢WÜ6WBÑı4W'&˜"¬f«VTW'&˜"¬GóTW'&˜"í2WÜ3†¢'6W"ÊW'&˜"á7G"ÜWÜ2íê¢f˜"FÇñ‚≤ß6˜'FVBÜ&w2Ê˜WGWEˆFó"Êv∆ˆ"Ç&˜fW&∆í“¢ÁÊr"íí¬&w2Ê˜WGWEˆFó"Ú&˜fW&∆íÊ÷B%”†¢&ñÁBáFÇê¢f˜"∆ñÊRñ‚f˜VÊC†¢˜6íÇ/	˙z¢"¬∆ñÊRê¢&WGW&‚ñbf˜VÊBÊB&w2Ê˜fW&∆í”“'7G&ñ7B"V«6R ††¶FVb˜vUˆ÷ñ‚á'6W#¢&w'6R‰&wV÷VÁE'6W"¬&w3¢&w'6R‰Ê÷W76Rí”‚ñÁC†¢ñb&w2Á6óFS¢2	˘9ÇFÜRvÜˆ∆RwVñFRVÊFW"Dï"¬2FÜRvW2v˜&∂f∆˜r'Vñ∆G2ó@¢G'ì†¢ñb&w2Ê'&ÊC†¢˜&Vvó7FW%ˆ'&ÊE˜FÜV÷RÜ&w2Ê'&ÊBê¢ñb&w2Ê˜fW&∆íÊBÊ˜B&w2Ê˜WGWEˆFó#†¢'6W"ÊW'&˜"Ç"“÷˜fW&∆íÊVVG2“÷˜WGWB÷Fó""ê¢f˜"FÇñ‚wVñFU˜6óFRÜ&w2ÁvR¬&w2Á6óFR¬Fó#÷&w2ÊwVñFUˆFó"¬&W˜6óF˜'ì÷&w2Á&W˜6óF˜'í¬fVGW&W3÷&w2ÊfVGW&W2˜"ÊˆÊR¿¢fVGW&W5ˆ6ˆÊfñs÷&w2ÊfVGW&W5ˆ6ˆÊfñr¬∆ñ˜WG3÷ß6ˆ‚Ê∆ˆG2Ü&w2Ê∆ñ˜WG2Á&VE˜FWáBÜVÊ6ˆFñÊs“'WFb”Ç"ííñb&w2Ê∆ñ˜WG2V«6RÊˆÊR¿¢∆ˆs◊7ó2Á7FFW'"¬Ü˜7FVEˆ÷ˆGV∆W3÷&w2ÊÜ˜7FVEˆ÷ˆGV∆W2¬˜fW&∆ì÷&w2Ê˜WGWEˆFó"ñb&w2Ê˜fW&∆íV«6RÊˆÊR¿¢˜fW&∆ï˜&ˆ˜C÷&w2Ê˜fW&∆ï˜&ˆ˜B¬÷ˆFV≈ˆ˜WGWC÷&w2Ê÷ˆFV≈ˆ˜WGWBì†¢&ñÁBáFÇê¢WÜ6WBÑı4W'&˜"¬f«VTW'&˜"¬∂WîW'&˜"¬GóTW'&˜"¬7ñÁFÑW'&˜"í2WÜ3†¢'6W"ÊW'&˜"á7G"ÜWÜ2íê¢ˆfb“∂∆ñÊRf˜"∆ñÊRñ‚Ü&w2Ê˜WGWEˆFó"Ú&˜fW&∆íÊ÷B"íÁ&VE˜FWáBÜVÊ6ˆFñÊs“'WFb”Ç"íÁ7∆óF∆ñÊW2Çíñb∆ñÊRÁ7F'G7vóFÇÇ"“"ï“ñb&w2Ê˜fW&∆íV«6Rµ–¢f˜"∆ñÊRñ‚ˆfc†¢˜6íÇ/	˙z¢"¬∆ñÊU≥#•“ê¢&WGW&‚ñbˆfbÊB&w2Ê˜fW&∆í”“'7G&ñ7B"V«6R ¢G'ì†¢7V2“˜7V5ˆfñ∆RÜ&w2ÁvRê¢ñb&w2Ê'&ÊC†¢˜&Vvó7FW%ˆ'&ÊE˜FÜV÷RÜ&w2Ê'&ÊBê¢∆ñ˜WG2“ß6ˆ‚Ê∆ˆG2Ü&w2Ê∆ñ˜WG2Á&VE˜FWáBÜVÊ6ˆFñÊs“'WFb”Ç"ííñb&w2Ê∆ñ˜WG2V«6RÊˆÊP¢ñb&w2ÊfVGW&W5ˆ6ˆÊfñs†¢ñb&w2ÊfVGW&W3†¢'6W"ÊW'&˜"Ç"“÷fVGW&W2÷6ˆÊfñr6ÊÊ˜B&R6ˆ÷&ñÊVBvóFÇ“÷fVGW&W2"ê¢6ˆÊfñr“˜7V5ˆfñ∆RÜ&w2ÊfVGW&W5ˆ6ˆÊfñrê¢7V2“˜WEˆfVGW&W2á7V2¬ˆfVGW&Uˆ6ˆÊfñu˜6V7FñˆÁ2Ü6ˆÊfñrí¬6˜W&6Uˆ∂Wì÷&w2ÊfVGW&W5ˆ6ˆÊfñrÊÊ÷Rê¢f˜"÷ˆGV∆Rñ‚&w2ÊfVGW&W3†¢7V2“FEˆfVGW&W2á7V2¬÷ˆGV∆Rê¢ñb&w2Á'VÂ˜7FW3†¢7V2“'VÂ˜7FW2á7V2¬7vC’FÇÊ7vBÇí¬∆ˆs◊7ó2Á7FFW'"ê¢ñb&w2ÊÜˆ÷U˜67&VV„†¢7V2¬fñ∆W2“Üˆ÷U˜67&VV‚á7V2¬&w2ÊÜˆ÷U˜67&VV‚ê¢ñb&w2ÁvRÁ7VffóÇ”“"ÁFˆˆ‚#¢2	˘9¬FÜR7V2ó2w&óGFV‚&6≤ñ‚FÜR∆ÊwVvRóBv2&VBñ‡¢ñ◊˜'B7v∆ñ"2	¯˚r6˜W&6R6ÜV6∂˜WBfñÊG2FÜRÜV∆Bó&ˆÊ∆ñ"áfVÊF˜"ˆó&ˆÊ∆ñ"íFá&˜VvÇ7v∆ñ ¢g&ˆ“ó&ˆÊ∆ñ"Êß6ˆÂ˜7G'V7GW&Rñ◊˜'BGV◊˜Fˆˆ‡¢w&óGFV‚“GV◊˜Fˆˆ‚á7V2ê¢V«6S†¢w&óGFV‚“ß6ˆ‚ÊGV◊2á7V2¬VÁ7W&Uˆ66ñì‘f«6R¬ñÊFVÁC”"í≤%∆‚ ¢f˜"Ê÷R¬FFñ‚≤¢¶fñ∆W2¬&w2ÁvRÊÊ÷S¢w&óGFV‚ÊVÊ6ˆFRÇ'WFb”Ç"ó“ÊóFV◊2Çì†¢Ü&w2ÊÜˆ÷U˜67&VV‚ÚÊ÷RíÁw&óFUˆ'óFW2ÜFFê¢vR“vUˆFˆ7V÷VÁBá7V2¬∆ñ˜WG3÷∆ñ˜WG2ê¢7ó2Á7FF˜WBÁw&óFRÜFEˆ&6µˆÊbávR¬&w2Á&W˜6óF˜'í¬6á&ˆ÷S’G'VRíñb&w2Á&W˜6óF˜'íV«6RvRê¢WÜ6WBÑı4W'&˜"¬f«VTW'&˜"¬∂WîW'&˜"¬GóTW'&˜"¬7ñÁFÑW'&˜"í2WÜ3†¢'6W"ÊW'&˜"á7G"ÜWÜ2íê¢&WGW&‚ ††¶FVbˆ'VÊF∆Uˆ÷ñ‚á'6W#¢&w'6R‰&wV÷VÁE'6W"¬&w3¢&w'6R‰Ê÷W76Rí”‚ñÁC†¢G'ì†¢'&ÊB“ÊˆÊP¢ñb&w2Ê'&ÊC†¢7V2“ß6ˆ‚Ê∆ˆG2Ü&w2Ê'&ÊBÁ&VE˜FWáBÜVÊ6ˆFñÊs“'WFb”Ç"íê¢'&ÊB“á7G"á7V5≤&Ê÷R%“í¬Fñ7Bá7V5≤'Fˆ∂VÁ2%“íê¢WáG&“&w2ÊWáG&ˆ772Á&VE˜FWáBÜVÊ6ˆFñÊs“'WFb”Ç"íñb&w2ÊWáG&ˆ772V«6R" ¢∆ñ˜WG2“ß6ˆ‚Ê∆ˆG2Ü&w2Ê∆ñ˜WG2Á&VE˜FWáBÜVÊ6ˆFñÊs“'WFb”Ç"ííñb&w2Ê∆ñ˜WG2V«6RÊˆÊP¢˜FñˆÁ2“≤'FÜV÷R#¢&w2ÁFÜV÷R¬&'&ÊB#¢'&ÊB¬&WáG&ˆ772#¢WáG&¬&∆ñ˜WG2#¢∆ñ˜WG7–¢ñb&w2Ê'VÊF∆S†¢fñV∆G2“w&óFUˆ'VÊF∆RÜ&w2Ê'VÊF∆R¬Ê˜FS÷&w2ÊÊ˜FR¬¢¶˜FñˆÁ2ê¢7ó2Á7FF˜WBÁw&óFRÜb'∂&w2Ê'VÊF∆W“6ˆ÷÷óC◊∂fñV∆G5≤v6ˆ÷÷óBu’≥£Ö◊“6Ü#Sc◊∂fñV∆G5≤w6Ü#Sbu’≥£Ö◊’∆‚"ê¢&ˆ&∆V◊2“6ÜV6µˆ'VÊF∆RÜ&w2Ê'VÊF∆Uˆ6ÜV6≤¬¢¶˜FñˆÁ2íñb&w2Ê'VÊF∆Uˆ6ÜV6≤V«6Rµ–¢WÜ6WBÑı4W'&˜"¬f«VTW'&˜"¬∂WîW'&˜"¬GóTW'&˜"í2WÜ3†¢'6W"ÊW'&˜"á7G"ÜWÜ2íê¢f˜"&ˆ&∆V“ñ‚&ˆ&∆V◊3†¢7ó2Á7FFW'"Áw&óFRá&ˆ&∆V“≤%∆‚"ê¢&WGW&‚ñb&ˆ&∆V◊2V«6R ††¶FVb÷ñ‚Ü&wc¢∆ó7E∑7G%“¬ÊˆÊR“ÊˆÊRí”‚ñÁC†¢'6W"“Ùñ6ˆÂ'6W"ÜFW67&óFñˆ„’ıˆFˆ5ıÚê¢'6W"ÊFEˆ&wV÷VÁBÇ"“◊FóF∆R"¬FVfV«C“%ï6óñÂvT&ˆÚ"¬ÜV«“'vRFóF∆RÜFVfV«BRÜFVfV«Bó2í"ê¢'6W"ÊFEˆ&wV÷VÁBÇ"“◊FÜV÷R"¬6Üˆñ6W3’DÑT‘U2≤4‰DîDDUıDÑT‘U2¬FVfV«C“&÷ˆFW&‚"¬ÜV«“'FÜV÷RÜFVfV«BRÜFVfV«Bó2í"ê¢'6W"ÊFEˆ&wV÷VÁBÇ"“÷772"¬GóS’FÇ¬ÜV«“'G'W7FVB552fñ∆RFÚV÷&VB"ê¢'6W"ÊFEˆ&wV÷VÁBÇ"“÷6F∆ˆr"¬GóS’FÇ¬÷WFf#“$dîƒR"¿¢ÜV«“'&ñÁB67&óB÷g&VRvRf˜"7v"÷6F∆ˆrÛ•4Ù‚7V2ÊBWÜóB"ê¢'6W"ÊFEˆ&wV÷VÁBÇ"“◊'G2"¬7Fñˆ„“'7F˜&U˜G'VR"¬ÜV«“'&ñÁBFÜR'G29rFÜV÷W29r∆ñ˜WG2vRá6VR'G5ˆFˆ7V÷VÁC≤“÷'&ÊBFG2&Vvó7FW&VBFÜV÷RíÊBWÜóB"ê¢'6W"ÊFEˆ&wV÷VÁBÇ"“◊vR"¬GóS’FÇ¬÷WFf#“$dîƒR"¿¢ÜV«“'&ñÁB6V∆b÷6ˆÁFñÊVBvRf˜"7v"◊vRÛ•4Ù‚7V2¬˜"	˘9¬DÙÙ‚vÜV‚dîƒRVÊG2ñ‚ÁFˆˆ‚á6VRvUˆFˆ7V÷VÁC≤“÷'&ÊB&Vvó7FW'2óG2FÜV÷R¬“÷∆ñ˜WG2FG2&W6WG2íÊBWÜóB"ê¢'6W"ÊFEˆ&wV÷VÁBÇ"“◊&W˜6óF˜'í"¬÷WFf#“$ıt‰U"ı$UÚ"¬ÜV«“'vóFÇ“◊vS¢WBFÜRví&6≤fó'7B(	B	¯˙FÜR˜vÊW"w2˜'Ffˆ∆ñÚ+r	˘	íFÜR&W˜6óF˜'íá6VR&6µˆÊeˆáF÷¬í"ê¢'6W"ÊFEˆ&wV÷VÁBÇ"“÷Üˆ÷R◊67&VV‚"¬GóS’FÇ¬÷WFf#“$Dï""¬ÜV«“'vóFÇ“◊vS¢	¯˙&VBFÜR7V2w2ñ6ˆ‚VÊFW"Dï"ÊBw&óFRñ6ˆ‚”ÉÛì"ÛS"ÁÊr¬FÜR÷ÊñfW7BÊBFÜR7V2vóFÇÜˆ÷RÑ&6ScB66ÜRíFÜW&Rá6VRÜˆ÷U˜67&VV‚í"ê¢'6W"ÊFEˆ&wV÷VÁBÇ"“÷fVGW&W2"¬GóS’FÇ¬7Fñˆ„“&VÊB"¬FVfV«C’µ“¬÷WFf#“$dîƒR"¬ÜV«“'vóFÇ“◊vS¢	˙zíFBWfW'í4ƒí6ˆ÷÷ÊBÊBV&∆ñ2Ê÷RˆbFÜó2óFÜˆ‚fñ∆RFÚFÜRjô˛à;ﬁKàäjrF"á&WVF&∆S≤6VRFEˆfVGW&W2í"ê¢'6W"ÊFEˆ&wV÷VÁBÇ"“÷fVGW&W2÷6ˆÊfñr"¬GóS’FÇ¬÷WFf#“$dîƒR"¿¢ÜV«“'vóFÇ“◊vS¢•4Ù‚∆ó7Bè	˘9¬DÙÙ‚f˜"¢ÁFˆˆ‚íˆbóFÜˆ‚6˜W&6W2ÊB&WVó&VB4ƒíñÁfˆ6FñˆÁ2"ê¢'6W"ÊFEˆ&wV÷VÁBÇ"“÷wVñFR÷Fó""¬FVfV«C“""¬ÜV«“&wVñFR7V&Fó&V7F˜'íñÁ6ñFR“◊6óFR"ê¢'6W"ÊFEˆ&wV÷VÁBÇ"“÷Ü˜7FVB÷÷ˆGV∆W2"¬7Fñˆ„“'7F˜&U˜G'VR"¬ÜV«“'vóFÇ“◊vRÊB“◊6óFS¢V&∆ó6ÇÊBñ◊˜'BFÜRwVñFRw2'VÊ&ˆˆ≤÷ˆGV∆W2"ê¢'6W"ÊFEˆ&wV÷VÁBÇ"“◊'V‚◊7FW2"¬7Fñˆ„“'7F˜&U˜G'VR"¬ÜV«“'vóFÇ“◊vS¢	˙Ib'V‚FÜR'VÊ&ˆˆ≤7FW2÷&∂VB'V„¢G'VRÜW&Rfó'7BÊB6Ü˜rvÜB6÷R˜WBá6VR'VÂ˜7FW2í"ê¢'6W"ÊFEˆ&wV÷VÁBÇ"“÷÷ˆFV¬÷˜WGWB"¬GóS’FÇ¬÷WFf#“$dîƒR"¬ÜV«“'vóFÇ“◊vRÊB“◊6óFS¢6fRFÜRVffV7FófRwVñFR÷ˆFV¬ÖD‘¬˜WG6ñFRFÜRV&∆ñ26óFRvóFÜ˜WB'&˜w6W"¬f˜"“÷˜fW&∆í÷÷ˆFV¬gFW"∆FW"'Vñ∆G2"ê¢'6W"ÊFEˆ&wV÷VÁBÇ"“÷˜fW&∆í÷÷ˆFV¬"¬GóS’FÇ¬÷WFf#“$dîƒR"¬ÜV«“'vóFÇ“◊6óFR¬“÷˜fW&∆íÊB“÷˜WGWB÷Fó#¢6ˆ◊&RFÜRWÜó7FñÊrñÊFWÇÊáF÷¬FÚFÜó26fVB÷ˆFV¬vóFÜ˜WB&VvVÊW&FñÊrFÜRwVñFR˜"óG276WG2"ê¢'6W"ÊFEˆ&wV÷VÁBÇ"“÷˜fW&∆í"¬6Üˆñ6W3“Ç'&W˜'B"¬'7G&ñ7B"í¬ÜV«“'vóFÇ“◊vR˜"“÷˜fW&∆í÷÷ˆFV¬¬“◊6óFRÊB“÷˜WGWB÷Fó#¢	˙z¢∆íFÜRwVñFRw2YË≤˜fW"FÜR'Vñ«BwVñFRá6VRwVñFUˆ÷ˆFV¬¬vUˆ˜fW&∆ííÊBw&óFR˜fW&∆í”«vñGFÉ‚ÁÊrÊB˜fW&∆íÊ÷BFÜW&S≤7G&ñ7BWÜóG2vÜW&RFÜWíFÚÊ˜B∆ñRˆ‚V6Ç˜FÜW"¬&W˜'BˆÊ«í6ó26Ú"ê¢'6W"ÊFEˆ&wV÷VÁBÇ"“÷˜fW&∆í◊&ˆ˜B"¬GóS’FÇ¬÷WFf#“$Dï""¬ÜV«“'vóFÇ“÷˜fW&∆í˜"“÷÷ˆFV¬÷˜WGWC¢V&∆ñ2&ˆ˜B6W'fVB'í'&˜w6W%FW7D∂óBÜFVfV«C¢“◊6óFRì≤“◊6óFR÷í&RwVñFR7V&Fó&V7F˜'íñÁ6ñFRóB¬vÜñ∆RFÜR6fVB÷ˆFV¬7Fó2˜WG6ñFR"ê¢'6W"ÊFEˆ&wV÷VÁBÇ"“÷6ˆ◊ˆÊVÁB"¬÷WFf#“$‰‘R"¬ÜV«“'&ñÁBˆÊR6ˆ◊ˆÊVÁBˆb4Ù’Ù‰TÂE2ÜvR'íFVfV«C≤“◊'BáF÷¬¬772¬ß2˜"ß6ˆ‚í‚ ¢"7V26ˆ÷W2g&ˆ““◊7V2dîƒRÇ“f˜"7FFñ‚í¬∂Wóv˜&B&wV÷VÁG2g&ˆ““◊6WB¥Uì’d≈TRÑ•4Ù‚f«VW2¬V«6RFWáBì≤“÷6ˆ◊ˆÊVÁB∆ó7BÊ÷W2FÜV“"ê¢'6W"ÊFEˆ&wV÷VÁBÇ"“◊7V2"¬GóS’FÇ¬÷WFf#“$dîƒR"¬ÜV«“'vóFÇ“÷6ˆ◊ˆÊVÁC¢FÜR7V2¬FÜR'Vñ∆FW"w2fó'7B&wV÷VÁBÇ“&VG27FFñ‚í"ê¢'6W"ÊFEˆ&wV÷VÁBÇ"“◊6WB"¬7Fñˆ„“&VÊB"¬FVfV«C’µ“¬÷WFf#“$¥Uì’d≈TR"¬ÜV«“'vóFÇ“÷6ˆ◊ˆÊVÁC¢ˆÊR∂Wóv˜&B&wV÷VÁBf˜"FÜR'Vñ∆FW""ê¢'6W"ÊFEˆ&wV÷VÁBÇ"“◊'B"¬6Üˆñ6W3“Ç'vR"¬&áF÷¬"¬&772"¬&ß2"¬&ß6ˆ‚"í¬FVfV«C“'vR"¬ÜV«“'vóFÇ“÷6ˆ◊ˆÊVÁC¢vÜBFÚ&ñÁBÜFVfV«BRÜFVfV«Bó2í"ê¢'6W"ÊFEˆ&wV÷VÁBÇ"“÷WÜ◊∆R"¬÷WFf#“$‰‘R"¬ÜV«“'&ñÁBˆÊRWÜ◊∆R7V22•4Ù‚ÊBWÜóBÜñÊ6«VFñÊr6F∆ˆr◊&W˜'B¬6F∆ˆr◊&ˆ¶V7G2í"ê¢'6W"ÊFEˆ&wV÷VÁBÇ"“÷'F≤÷FFW""¬÷WFf#“$îB"¬ÜV«“'&ñÁBˆÊR'&˜w6W%FW7D∂óB∆Ff˜&“FFW"Ü'F≤◊∆Ff˜&“÷FFW"Ûí2•4Ù‚ÊBWÜóC≤∆ó7FÊ÷W2FÜV“"ê¢'6W"ÊFEˆ&wV÷VÁBÇ"“◊W&¬"¬÷WFf#“%U$¬"¬ÜV«“'vóFÇ“÷'F≤÷FFW#¢FÜRFG&W72ˆbFÜRvRFÚ6ÜV6≤ÜFVfV«C¢FÜR∆ˆ6¬WÜ◊∆R6W'fW"í"ê¢'6W"ÊFEˆ&wV÷VÁBÇ"“◊6óFR"¬GóS’FÇ¬÷WFf#“$Dï""¿¢ÜV«“'w&óFRFÜRWÜ◊∆RvW2¬FÜRg&ˆÁBvRáVíÊáF÷¬í¬ß2ÚÊBWÜ◊∆W2Ú¢Êß6ˆ‚VÊFW"Dï"ÊBWÜóC≤ ¢"vóFÇ“◊vS¢	˘9ÇFÜR&W˜6óF˜'íw2wVñFRVÊFW"Dï"ÜñÊFWÇÊáF÷¬¬wVñFRÁvRÊß6ˆ‚¬ñ6ˆÁ2í¬FV6ñFVB24íFˆW2á6VRwVñFU˜6óFRí"ê¢'6W"ÊFEˆ&wV÷VÁBÇ"“◊FÜV÷R◊v∆¬"¬GóS÷ñÁB¬÷WFf#“$‚"¿¢ÜV«“'&ñÁBvR6Ü˜vñÊr‚6VVFVB&ÊFˆ“FÜV÷W26ñFR'í6ñFRÊBWÜóB"ê¢'6W"ÊFEˆ&wV÷VÁBÇ"“÷772÷'VÊF∆R"¬7Fñˆ„“'7F˜&U˜G'VR"¿¢ÜV«“&V÷&VBWfW'í5t"7Gñ∆W6ÜVWBÊBFÜV÷Rá6VR'VÊF∆VEˆ772íñ‚FÜRvR"ê¢'VÊF∆R“'6W"ÊFEˆ&wV÷VÁEˆw&˜WÇ/	˘:b6ˆÁ7V÷W"7Gñ∆W6ÜVWBá6VRw&óFUˆ'VÊF∆R¬6ÜV6µˆ'VÊF∆Rí"ê¢'VÊF∆RÊFEˆ&wV÷VÁBÇ"“÷'VÊF∆R"¬GóS’FÇ¬÷WFf#“$dîƒR"¬ÜV«“'w&óFR6˜&Uˆ772Ç“◊FÜV÷Rí≤“÷'&ÊB≤“÷WáG&÷772FÚdîƒRVÊFW"&˜fVÊÊ6RÜVFW"ÊBWÜóB"ê¢'VÊF∆RÊFEˆ&wV÷VÁBÇ"“÷'VÊF∆R÷6ÜV6≤"¬GóS’FÇ¬÷WFf#“$dîƒR"¬ÜV«“&WÜóBñbdîƒRó2Ê˜BvÜB“÷'VÊF∆Rv˜V∆Bw&óFRÊ˜r"ê¢'VÊF∆RÊFEˆ&wV÷VÁBÇ"“÷'&ÊB"¬GóS’FÇ¬÷WFf#“$dîƒR"¬ÜV«“'vóFÇ“÷'VÊF∆R¬“÷'VÊF∆R÷6ÜV6≤¬“◊vR˜"“◊'G3¢•4Ù‚µ¬&Ê÷U¬#¢‚‚‚¬¬'Fˆ∂VÁ5¬#¢µ¬"“◊Ví÷&u¬#¢‚‚Á◊“∆WGFR"ê¢'VÊF∆RÊFEˆ&wV÷VÁBÇ"“÷WáG&÷772"¬GóS’FÇ¬÷WFf#“$dîƒR"¬ÜV«“'vóFÇ“÷'VÊF∆R˜"“÷'VÊF∆R÷6ÜV6≥¢FÜR6ˆÁ7V÷W"w2˜v‚'V∆W2VÊFVBgFW"FÜRFÜV÷R"ê¢'VÊF∆RÊFEˆ&wV÷VÁBÇ"“÷∆ñ˜WG2"¬GóS’FÇ¬÷WFf#“$dîƒR"¬ÜV«“'vóFÇ“÷'VÊF∆R¬“÷'VÊF∆R÷6ÜV6≤˜"“◊vS¢7v"÷∆ñ˜WB◊&W6WG2Û•4Ù‚áóFÜˆ‚’2ó6óñÁvV&ˆÚÁí“÷WÜ◊∆RvR÷∆ñ˜WG2í÷FR7vóF6Ü&∆R"ê¢'VÊF∆RÊFEˆ&wV÷VÁBÇ"“÷Ê˜FR"¬FVfV«C“""¬ÜV«“'vóFÇ“÷'VÊF∆S¢ˆÊR∆ñÊR∂WBñ‚FÜRÜVFW"ávÜÚvVÊW&FVBóBí"ê¢'VÊF∆RÊFEˆ&wV÷VÁBÇ"“÷6ÜV6≤◊FÜV÷R"¬GóS’FÇ¬÷WFf#“$dîƒR"¬ÜV«“&WÜóB∆ó7FñÊrváíFÜR“÷'&ÊB◊6ÜVB•4Ù‚∆WGFRñ‚dîƒRv˜V∆BÊ˜B&VBá6VR6ÜV6µ˜FÜV÷Rí"ê¢'6W"ÊFEˆ&wV÷VÁBÇ"“÷76WB÷&6R"¬ÜV«“'vóFÇ“◊vóFÇ◊67&óG3¢∆ˆ6¬Fó&V7F˜'ívÜ˜6Rß2ÚÜˆ∆G2FÜR6Ü&VB÷ˆGV∆W2ÑÖEE2ó2&V¶V7FVBí"ê¢'6W"ÊFEˆ&wV÷VÁBÄ¢"“◊vóFÇ◊67&óG2"¿¢Ê&w3“"¢"¿¢÷WFf#“$‰‘R"¿¢ÜV«“&˜B÷ñ‚6Ü&VB•2÷ˆGV∆RÊ÷W2VÊFW"ß2Úá&WVó&W2∆ˆ6¬“÷76WB÷&6S≤FVfV«BVíÊß2í"¿¢ê¢'6W"ÊFEˆ&wV÷VÁBÇ"“÷V÷&VB◊Ví"¬7Fñˆ„“'7F˜&U˜G'VR"¬ÜV«“&V÷&VBFÜR'Vñ«B÷ñ‚VíÊß2U2÷ˆGV∆R"ê¢'6W"ÊFEˆ&wV÷VÁBÇ"“÷÷ˆGV∆R÷÷ˆFR"¬6Üˆñ6W3“Ç&ñÊ∆ñÊR"¬&FF"í¬FVfV«C“&ñÊ∆ñÊR"¬ÜV«“&Ü˜r“÷V÷&VB◊Ví6'&ñW2FÜR÷ˆGV∆RÜFVfV«BRÜFVfV«Bó2í"ê¢'6W"ÊFEˆ&wV÷VÁBÇ"“◊G'W7FVB÷áF÷¬"¬7Fñˆ„“'7F˜&U˜G'VR"¬ÜV«“&ñÁFW'&WB7FFñ‚2WFÜ˜&VBÖD‘¬¬Ê˜BW6W"FWáB"ê¢'6W"ÊFEˆ&wV÷VÁBÇ"“◊7&í"¬GóS’FÇ¬÷WFf#“$dîƒR"¿¢ÜV«“'&ñÁBFÜR6Ü3ÉB5$íÊB4Ñ”#SbÜWÇˆbdîƒRÜf˜"ñÊÊñÊrÊWr76WBíÊBWÜóB"ê¢'6W"ÊFEˆ&wV÷VÁBÇ"“÷˜WGWB÷Fó""¬GóS’FÇ¬÷WFf#“$Dï""¬ÜV«“'vóFÇ“÷˜fW&∆í˜"“÷˜fW&∆í÷÷ˆFV√¢vÜW&RóG2ñ7GW&W2ÊB˜fW&∆íÊ÷BvÚ"ê¢7GVFñÚ“'6W"ÊFEˆ&wV÷VÁEˆw&˜WÇ/	˘hŒ˚àÚñ÷vR7GVFñÚá6VR7GVFñı˜&VÊFW"¬7GVFñı˜Êu˜ñ∆ˆBí"ê¢7GVFñÚÊFEˆ&wV÷VÁBÇ"“◊7GVFñÚ◊&VÊFW""¬GóS’FÇ¬÷WFf#“$dîƒR"¬ÜV«“&6ÜV6≤‚ó&ˆÊ÷FR÷ñ÷vR◊7GVFñÚÛ66VÊRÊB&ñÁBóB25drÜ˜"“÷f˜&÷Bß6ˆ‚ì≤WÜóB"ˆ‚‚ñÁf∆ñB66VÊR"ê¢7GVFñÚÊFEˆ&wV÷VÁBÇ"“◊7GVFñÚ÷&6ScB"¬GóS’FÇ¬÷WFf#“$dîƒR"¬ÜV«“'&ñÁB‰rfñ∆R2&6ScBf˜"ÜÊB÷ˆfbÇ“÷FF◊W&íf˜"FFU$íì≤Êˆ‚’‰ró2WÜóB""ê¢7GVFñÚÊFEˆ&wV÷VÁBÇ"“÷f˜&÷B"¬6Üˆñ6W3“Ç'7fr"¬&ß6ˆ‚"í¬FVfV«C“'7fr"¬ÜV«“'vóFÇ“◊7GVFñÚ◊&VÊFW#¢5drÜFVfV«Bí˜"FÜR6ÜV6∂VB66VÊR2•4Ù‚"ê¢7GVFñÚÊFEˆ&wV÷VÁBÇ"“◊66∆R"¬GóS÷f∆ˆB¬FVfV«C”¬÷WFf#“$‚"¬ÜV«“'vóFÇ“◊7GVFñÚ◊&VÊFW#¢˜WGWB66∆R„#RFÚÇÜFVfV«Bí"ê¢7GVFñÚÊFEˆ&wV÷VÁBÇ"“÷FF◊W&í"¬7Fñˆ„“'7F˜&U˜G'VR"¬ÜV«“'vóFÇ“◊7GVFñÚ÷&6ScC¢&ñÁBFF¶ñ÷vR˜Ês∂&6ScB¬‚‚‚ñÁ7FVBˆbFÜR&&R&6ScB"ê¢7GVFñÚÊFEˆ&wV÷VÁBÇ"÷Ú"¬"“÷˜WGWB"¬GóS’FÇ¬÷WFf#“$dîƒR"¬ÜV«“'vóFÇFÜR“◊7GVFñÚ“¢˜FñˆÁ3¢w&óFRÜW&RñÁ7FVBˆb7FF˜WBá&VgW6W2FÚ˜fW'w&óFRí"ê¢7GVFñÚÊFEˆ&wV÷VÁBÇ"“÷f˜&6R"¬7Fñˆ„“'7F˜&U˜G'VR"¬ÜV«“'vóFÇ“÷˜WGWC¢&W∆6R‚WÜó7FñÊrfñ∆R"ê¢'6W"ÊFEˆ&wV÷VÁBÇ&6ˆ÷÷ÊB"¬Ê&w3“"¢"¬ÜV«÷&w'6RÂ5U$U52ê¢f˜"7Fñˆ‚ñ‚'6W"Âˆ7FñˆÁ3¢2FÜRñ6ˆ‚F&∆R&˜fR∆VG2V6Ç˜Fñˆ‚w2ÜV« ¢v«óÇ“4ƒïÙî4ÙÂ2ÊvWBÜ7Fñˆ‚ÊFW7Bê¢ñbv«óÇÊB7Fñˆ‚ÊÜV«ÊB7Fñˆ‚ÊÜV«ó2Ê˜B&w'6RÂ5U$U53†¢7Fñˆ‚ÊÜV«“ˆ6∆ïˆv«óÇÜv«óÇ¬7ó2Á7FF˜WBí≤7Fñˆ‚ÊÜV« ¢&w2“'6W"Á'6Uˆ&w2Ü&wbê¢ñb&w2Ê÷ˆFV≈ˆ˜WGWBó2Ê˜BÊˆÊRÊBÜÊ˜BÜ&w2ÁvRÊB&w2Á6óFRí˜"&w2Ê˜fW&∆ïˆ÷ˆFV¬ó2Ê˜BÊˆÊRì†¢'6W"ÊW'&˜"Ç"“÷÷ˆFV¬÷˜WGWB&WVó&W2“◊vRÊB“◊6óFR¬vóFÜ˜WB“÷˜fW&∆í÷÷ˆFV¬"ê¢ñb&w2Ê˜fW&∆ïˆ÷ˆFV¬ó2Ê˜BÊˆÊS†¢&WGW&‚ˆ˜fW&∆ïˆ÷ˆFV≈ˆ÷ñ‚á'6W"¬&w2ê¢ñb&w2Ê˜fW&∆íÊBÊ˜BÜ&w2ÁvRÊB&w2Á6óFRì†¢'6W"ÊW'&˜"Ç"“÷˜fW&∆í&WVó&W2“◊vRÊB“◊6óFR¬˜"“÷˜fW&∆í÷÷ˆFV¬"ê¢ñb&w2Á7GVFñı˜&VÊFW"˜"&w2Á7GVFñıˆ&6ScC†¢g&ˆ“7v∆ñ"Á7GVFñÚñ◊˜'B˜7GVFñıˆ÷ñ‚2	˘hŒ˚àÚ3ss¢FÜR7GVFñÚ∆ófW2ñ‚7v∆ñ"˜7GVFñÚÁê†¢&WGW&‚˜7GVFñıˆ÷ñ‚á'6W"¬&w2ê¢ñb&w2Ê6ˆ÷÷ÊC†¢'6W"ÊW'&˜"Ç'VÊWáV7FVB&wV÷VÁG3¢"≤""Ê¶ˆñ‚Ü&w2Ê6ˆ÷÷ÊBíê¢ñb&w2Á'G3†¢G'ì†¢FÜV÷W2“∆ó7BÖ%E5ıDÑT‘U2ê¢ñb&w2Ê'&ÊC†¢FÜV÷W2ÊVÊBÖ˜&Vvó7FW%ˆ'&ÊE˜FÜV÷RÜ&w2Ê'&ÊBíê¢7ó2Á7FF˜WBÁw&óFRá'G5ˆFˆ7V÷VÁBáFÜV÷W3◊FÜV÷W2íê¢WÜ6WBÑı4W'&˜"¬f«VTW'&˜"¬∂WîW'&˜"¬GóTW'&˜"í2WÜ3†¢'6W"ÊW'&˜"á7G"ÜWÜ2íê¢&WGW&‚ ¢ñb&w2ÊÜ˜7FVEˆ÷ˆGV∆W2ÊBÊ˜BÜ&w2ÁvRÊB&w2Á6óFRì†¢'6W"ÊW'&˜"Ç"“÷Ü˜7FVB÷÷ˆGV∆W2&WVó&W2“◊vRÊB“◊6óFR"ê¢ñb&w2Ê˜fW&∆ï˜&ˆ˜Bó2Ê˜BÊˆÊRÊBÊ˜BÜ&w2ÁvRÊB&w2Á6óFRÊBÜ&w2Ê˜fW&∆í˜"&w2Ê÷ˆFV≈ˆ˜WGWBíì†¢'6W"ÊW'&˜"Ç"“÷˜fW&∆í◊&ˆ˜B&WVó&W2“◊vR¬“◊6óFRÊB“÷˜fW&∆í˜"“÷÷ˆFV¬÷˜WGWB"ê¢ñb&w2ÁvS†¢&WGW&‚˜vUˆ÷ñ‚á'6W"¬&w2ê¢ñb&w2Ê6ÜV6µ˜FÜV÷S†¢G'ì†¢7V2“ß6ˆ‚Ê∆ˆG2Ü&w2Ê6ÜV6µ˜FÜV÷RÁ&VE˜FWáBÜVÊ6ˆFñÊs“'WFb”Ç"íê¢&ˆ&∆V◊2“6ÜV6µ˜FÜV÷RÜFñ7Bá7V5≤'Fˆ∂VÁ2%“ñb'Fˆ∂VÁ2"ñ‚7V2V«6R7V2íê¢WÜ6WBÑı4W'&˜"¬f«VTW'&˜"¬∂WîW'&˜"¬GóTW'&˜"í2WÜ3†¢'6W"ÊW'&˜"á7G"ÜWÜ2íê¢f˜"&ˆ&∆V“ñ‚&ˆ&∆V◊3†¢7ó2Á7FFW'"Áw&óFRá&ˆ&∆V“≤%∆‚"ê¢&WGW&‚ñb&ˆ&∆V◊2V«6R ¢ñb&w2Ê'VÊF∆R˜"&w2Ê'VÊF∆Uˆ6ÜV6≥†¢&WGW&‚ˆ'VÊF∆Uˆ÷ñ‚á'6W"¬&w2ê¢ñb&w2Á7&ì†¢G'ì†¢&r“&w2Á7&íÁ&VEˆ'óFW2Çê¢WÜ6WBı4W'&˜"2WÜ3†¢'6W"ÊW'&˜"á7G"ÜWÜ2íê¢7ó2Á7FF˜WBÁw&óFRÜb'∑7&íá&ró’∆Á6Ü#Sb∂Ü6Ü∆ñ"Á6Ü#Sbá&ríÊÜWÜFñvW7BÇó’∆‚"ê¢&WGW&‚ ¢ñb&w2Ê6ˆ◊ˆÊVÁC†¢G'ì†¢&W7V«B“ˆ6ˆ◊ˆÊVÁEˆ÷ñ‚Ü&w2ê¢WÜ6WBÑı4W'&˜"¬f«VTW'&˜"¬GóTW'&˜"í2WÜ3†¢'6W"ÊW'&˜"á7G"ÜWÜ2íê¢˜w&óFU˜WFcÖ˜7FF˜WBá&W7V«Bê¢&WGW&‚ ¢ñb&w2ÊWÜ◊∆S†¢G'ì†¢&W7V«B“ß6ˆ‚ÊGV◊2ÜWÜ◊∆UˆFFÜ&w2ÊWÜ◊∆Rí¬VÁ7W&Uˆ66ñì‘f«6R¬ñÊFVÁC”"í≤%∆‚ ¢˜w&óFU˜WFcÖ˜7FF˜WBá&W7V«Bê¢WÜ6WBf«VTW'&˜"2WÜ3†¢'6W"ÊW'&˜"á7G"ÜWÜ2íê¢&WGW&‚ ¢ñb&w2Ê'FµˆFFW#†¢G'ì†¢7ó2Á7FF˜WBÁw&óFRÇ%∆‚"Ê¶ˆñ‚á6˜'FVBÑ%DµÙDDU%2íí≤%∆‚"ñb&w2Ê'FµˆFFW"”“&∆ó7B ¢V«6Rß6ˆ‚ÊGV◊2Ü'FµˆFFW"Ü&w2Ê'FµˆFFW"¬&w2ÁW&¬í¬VÁ7W&Uˆ66ñì‘f«6R¬ñÊFVÁC”"í≤%∆‚"ê¢WÜ6WBf«VTW'&˜"2WÜ3†¢'6W"ÊW'&˜"á7G"ÜWÜ2íê¢&WGW&‚ ¢ñb&w2Á6óFS†¢G'ì†¢f˜"Ê÷Rñ‚w&óFU˜6óFRÜ&w2Á6óFRì†¢&ñÁBÜÊ÷Rê¢WÜ6WBı4W'&˜"2WÜ3†¢'6W"ÊW'&˜"á7G"ÜWÜ2íê¢&WGW&‚ ¢ñb&w2Ê6F∆ˆs†¢G'ì†¢&W7V«B“6F∆ˆuˆFˆ7V÷VÁBÜß6ˆ‚Ê∆ˆG2Ü&w2Ê6F∆ˆrÁ&VE˜FWáBÜVÊ6ˆFñÊs“'WFb”Ç"íí¬FÜV÷S÷&w2ÁFÜV÷Rê¢WÜ6WBÑı4W'&˜"¬f«VTW'&˜"í2WÜ3†¢'6W"ÊW'&˜"á7G"ÜWÜ2íê¢˜w&óFU˜WFcÖ˜7FF˜WBá&W7V«Bê¢&WGW&‚ ¢ñb&w2ÁFÜV÷U˜v∆¬ó2Ê˜BÊˆÊS†¢G'ì†¢7ó2Á7FF˜WBÁw&óFRáFÜV÷U˜v∆≈ˆFˆ7V÷VÁBÜ&w2ÁFÜV÷U˜v∆¬íê¢WÜ6WBÑı4W'&˜"¬f«VTW'&˜"í2WÜ3†¢'6W"ÊW'&˜"á7G"ÜWÜ2íê¢&WGW&‚ ¢ñb&w2ÁvóFÖ˜67&óG2ó2Ê˜BÊˆÊRÊBÊ˜B&w2Ê76WEˆ&6S†¢'6W"ÊW'&˜"Ç"“◊vóFÇ◊67&óG2&WVó&W2“÷76WB÷&6R"ê¢G'ì†¢6ˆÁFVÁB“7ó2Á7FFñ‚Á&VBÇê¢772“Ü'VÊF∆VEˆ772Çíñb&w2Ê775ˆ'VÊF∆RV«6R""í≤Ü&w2Ê772Á&VE˜FWáBÜVÊ6ˆFñÊs“'WFb”Ç"íñb&w2Ê772V«6R""ê¢ñb&w2ÁvóFÖ˜67&óG2ó2ÊˆÊS†¢67&óG3¢GW∆U∑7G"¬‚‚Â““Çê¢V«6S†¢Ê÷W2“GW∆RÜ&w2ÁvóFÖ˜67&óG2íñb&w2ÁvóFÖ˜67&óG2V«6RÇ'VíÊß2"¬ê¢67&óG2“6Ü&VE˜67&óG2Ü&w2Ê76WEˆ&6R¬Ê÷W3÷Ê÷W2ê¢&W7V«B“&VÊFW%ˆFˆ7V÷VÁBÄ¢6ˆÁFVÁB¿¢FóF∆S÷&w2ÁFóF∆R¿¢FÜV÷S÷&w2ÁFÜV÷R¿¢773÷772¿¢67&óG3◊67&óG2¿¢V÷&VFFVEˆ÷ˆGV∆W3“Ç'VíÊß2"¬íñb&w2ÊV÷&VE˜VíV«6RÇí¿¢÷ˆGV∆Uˆ÷ˆFS÷&w2Ê÷ˆGV∆Uˆ÷ˆFR¿¢G'W7FVEˆáF÷√÷6ˆÁFVÁBñb&w2ÁG'W7FVEˆáF÷¬V«6RÊˆÊR¿¢ê¢WÜ6WBÑı4W'&˜"¬f«VTW'&˜"í2WÜ3†¢'6W"ÊW'&˜"á7G"ÜWÜ2íê¢7ó2Á7FF˜WBÁw&óFRá&W7V«Bê¢&WGW&‚ ††•Ù•2Â˜&VGí“G'VR2	˘hŒ˚àÚ3ss¢g&ˆ“ÜW&R¬&VFñÊrÜVF÷÷6ˆ∆˜"Êß2˜"ñ÷vW7GVFñÚÊß2w&óFW2FÜR7GVFñÚ6ˆÁ7FÁG2ñ‡†¶ñbıˆÊ÷UıÚ”“%ıˆ÷ñÂıÚ#†¢&ó6R7ó7FV‘WÜóBÜ÷ñ‚Çíê††