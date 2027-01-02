"""Browser modules and stylesheets as data: the _JS and _CSS tables, css_source, bundled_css, js_source and js_modules, split out of pysaiyanweboo.py (#710).

``pysaiyanweboo`` does not re-export these names: callers import them from ``pswlib.sources``.
"""

from __future__ import annotations

import json
import re
from html.parser import HTMLParser
from pathlib import Path

from pswlib.assets import asset_text
from pswlib.play import IRONY_CARDS
from pswlib import chrome as chromelib  # 🧰 #710: the page chrome lives in pswlib/chrome.py
from pswlib import page as pagelib  # 📄 #710: page documents live in pswlib/page.py
from pswlib import study_media as studylib  # 📖 #710: the media timeline lives in pswlib/study_media.py
from pswlib import theme as themelib  # 🎨 #710: themes and presets live in pswlib/theme.py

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

_JS = _JSModules({   # 📦 #710: the core browser modules are package data in pswlib/assets/
    "ui.js": asset_text("ui.js"),
    "records.js": asset_text("records.js"),
    "controls.js": asset_text("controls.js"),
    "handwriting.js": asset_text("handwriting.js"),
    "camera-session.js": asset_text("camera-session.js"),
    "marker-camera.js": asset_text("marker-camera.js"),
    "collection.js": asset_text("collection.js"),
    "navigation.js": asset_text("navigation.js"),
    "repository-diagnostics.js": asset_text("repository-diagnostics.js"),
    "gif.js": asset_text("gif.js"),
    "artifact-tabs.js": asset_text("artifact-tabs.js"),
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

# The stylesheets, as data: Python is the only source (there are no css/ files). Names are kept so the bundle order is stable.
_CSS = {   # 📦 #710: the stylesheets are package data in pswlib/assets/
    "shell.css": asset_text("shell.css"),
    "tokens.css": asset_text("tokens.css"),
    "base.css": asset_text("base.css"),
    "components.css": asset_text("components.css"),
    "shared.css": asset_text("shared.css"),
    "matrix.css": asset_text("matrix.css"),
    "repository-diagnostics.css": asset_text("repository-diagnostics.css"),
    "stub.css": asset_text("stub.css"),
    "themes/github-like.css": asset_text("themes__github-like.css"),
    "themes/terminal.css": asset_text("themes__terminal.css"),
    "themes/modern.css": asset_text("themes__modern.css"),
}

_CSS["parts.css"] = asset_text("parts.css")

_CSS["records.css"] = asset_text("records.css")

_CSS_CORE = ("tokens.css", "base.css", "components.css")

def css_source(name: str) -> str:
    """One stylesheet source by name, e.g. ``tokens.css`` or ``themes/modern.css`` (raw text).

    ``tokens.css`` is the ``:root`` defaults plus one generated block per token-only theme (CANDIDATE_THEMES)."""
    try:
        text = _CSS[name]
    except KeyError:
        raise ValueError(f"unknown stylesheet: {name}") from None
    return text.rstrip("\n") + "\n" + themelib._token_theme_css() if name == "tokens.css" else text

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
    for text in (t.strip("\n") for t in (*_CSS.values(), themelib._token_theme_css(), pagelib._TABS_CSS, pagelib._PAGE_FRAGMENT_CSS)):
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

def module_asset(name: str = "ui.js") -> tuple[bytes, str]:
    """Return immutable bundled module bytes and the JavaScript MIME type."""
    if name != "ui.js":
        raise ValueError("unknown embedded module")
    return EMBEDDED_UI_JS.encode("utf-8"), "text/javascript; charset=utf-8"

_CSS["highlight.css"] = asset_text("highlight.css")

_CSS["annotate.css"] = asset_text("annotate.css")

_CSS["count-badge.css"] = asset_text("count-badge.css")

_CSS["revision.css"] = asset_text("revision.css")

# --- Tool-screen patterns (社内ツールの画面の型): named layouts from existing parts -----------------
# Request by pattern name. Markup + CSS only (no animation, no plotting engine, no domain actions).
# Kanban / master-detail / wizard / bulk use native radios or :has(:checked). Approve, save, drag and
# dependency shifting stay with the consumer. Gantt uses native CSS Grid day tracks, not DRAgoWing charts.








































_CSS["tool-screens.css"] = asset_text("tool-screens.css")

_JS["study.js"] = asset_text("study.js")

_JS["quiz.js"] = asset_text("quiz.js")

_CSS["states.css"] = asset_text("states.css")

_CSS["file-capacity.css"] = asset_text("file-capacity.css")

_JS["file-capacity.js"] = asset_text("file-capacity.js")

_CSS["input.css"] = asset_text("input.css")

_JS["input.js"] = asset_text("input.js")

_CSS["bubble.css"] = asset_text("bubble.css")

_CSS["switch.css"] = asset_text("switch.css")

_JS["switch.js"] = asset_text("switch.js")

_CSS["conclusion.css"] = asset_text("conclusion.css")

_CSS["skeleton.css"] = asset_text("skeleton.css")

DIAL_CSS = asset_text("dial-css.css")

DIAL_JS = asset_text("dial-js.js")

# ✋ One hand over a surface: take, move, spread, let go. ``hand`` knows no DOM: it takes ids, points and times, so a camera or an XR hand can feed the
# same grab / move / drop as a finger or a mouse later. bindHand is the finger-and-mouse adapter.
HAND_JS = r"""/* ✋ hand.js: hand(tool) turns points into one vocabulary (grab, move, spread, drop, cancel); bindHand feeds it fingers, a mouse and its wheel. Nothing is sent or kept. */
const DEG=180/Math.PI;
export const nearAngle=a=>((a+180)%360+360)%360-180;
export const angleAt=(x,y)=>Math.atan2(x,-y)*DEG;
/** tool: grab(point,{turning}) says whether something was taken; move(point); spread({scale,turn}) since the second finger came (turn in degrees, clockwise);
 * drop({x,y,vx,vy,tap}) with the speed in px/s; cancel() puts it back. Optional motion(point,timestamp) receives a held single-pointer position, never the final camera release position.
 * Any source calls down / move / up / cancel with an id, a point and a time in ms. */
export function hand(tool){
 const fingers=new Map();let held=false,pair=null,swing=null,settled=false,trail=[],way=0;
 const two=()=>{const [a,b]=[...fingers.values()];return{size:Math.max(1,Math.hypot(b.x-a.x,b.y-a.y)),angle:angleAt(b.x-a.x,b.y-a.y)}};
 const start=(p,t,turning)=>{held=Boolean(tool.grab(p,{turning}));pair=null;swing=held&&turning?p:null;settled=false;way=0;trail=[{...p,t}];if(held&&!turning)tool.motion?.(p,t);return held};
 return{
  get held(){return held},
  down(id,p,t=0,{turning=false}={}){
   if(fingers.size>1)return held;
   fingers.set(id,p);
   if(fingers.size===1)return start(p,t,turning);
   const [a,b]=[...fingers.values()];
   if(!held)start({x:(a.x+b.x)/2,y:(a.y+b.y)/2},t,false);
   if(held){pair={...two(),turn:0};way=Infinity}
   return held},
  move(id,p,t=0,{releasing=false}={}){
   const last=fingers.get(id);if(!last)return held;
   fingers.set(id,p);if(!held)return false;
   way+=Math.hypot(p.x-last.x,p.y-last.y);
   if(pair&&fingers.size===2){const now=two();pair.turn+=nearAngle(now.angle-pair.angle);pair.angle=now.angle;tool.spread({scale:now.size/pair.size,turn:pair.turn})}
   else if(swing)tool.spread({scale:1,turn:(p.x-swing.x)/2});
   else if(!settled){trail=[...trail.filter(one=>t-one.t<=100),{...p,t}];tool.move(p);if(!releasing)tool.motion?.(p,t)}
   return true},
  up(id,p,t=0){
   if(!fingers.has(id))return held;
   const at=p??fingers.get(id);fingers.delete(id);
   if(!held)return false;
   if(fingers.size){pair=null;settled=true;return true}
   held=false;
   const from=trail.find(one=>t-one.t<=100)??{...at,t},dt=(t-from.t)/1000,still=settled||swing||dt<=0;
   tool.drop({...at,vx:still?0:(at.x-from.x)/dt,vy:still?0:(at.y-from.y)/dt,tap:way<6});
   return true},
  holds(id){return held&&fingers.has(id)},
  lose(id){if(!fingers.has(id))return;if(fingers.size>1)this.up(id);else this.cancel()},   // no longer seen: with another still on it only lifts, the last one puts it back
  cancel(){fingers.clear();if(held){held=false;tool.cancel()}}}}
/** Fingers and a mouse on surface. What tool.grab refuses stays the surface's own (a 3D view turns its camera). The right button or Shift turns; the wheel
 * scales (with Shift: turns) what tool.over(point) names, through tool.nudge({scale,turn}). Returns {hand, dispose}. */
export function bindHand(surface,tool){
 const one=hand(tool),stop=new AbortController(),on=(kind,run,more)=>surface.addEventListener(kind,run,{capture:true,signal:stop.signal,...more});
 const at=e=>{const box=surface.getBoundingClientRect();return{x:e.clientX-box.left,y:e.clientY-box.top}};
 on("pointerdown",e=>{
  if(e.pointerType==="mouse"&&e.button===1)return;
  if(!one.down(e.pointerId,at(e),e.timeStamp,{turning:e.pointerType==="mouse"&&(e.button===2||e.shiftKey)}))return;
  e.preventDefault();e.stopPropagation();try{surface.setPointerCapture(e.pointerId)}catch{}});
 on("pointermove",e=>{if(one.move(e.pointerId,at(e),e.timeStamp))e.stopPropagation()});
 on("pointerup",e=>{if(one.up(e.pointerId,at(e),e.timeStamp))e.stopPropagation()});
 on("pointercancel",()=>one.cancel());
 // the surface's own mouse and touch listeners stay quiet while something is held; a held touch never scrolls the page
 for(const kind of ["mousedown","mousemove","touchstart","touchmove"])on(kind,e=>{if(!one.held)return;e.stopPropagation();if(e.cancelable)e.preventDefault()},{passive:false});
 on("contextmenu",e=>{if(tool.over?.(at(e)))e.preventDefault()});
 on("wheel",e=>{if(!tool.over?.(at(e)))return;e.preventDefault();e.stopPropagation();
  const by=e.deltaY||e.deltaX;tool.nudge(e.shiftKey?{scale:1,turn:Math.sign(by)*5}:{scale:Math.exp(-Math.max(-100,Math.min(100,by))/1000),turn:0})},{passive:false});
 return{hand:one,dispose(){one.cancel();stop.abort()}}}

/** A deliberate short back-and-forth excursion, in caller-normalized surface units.
 * One event per qualified reversal; no timer, device sensor, or sound dependency.
 * Sample the held point with the existing monotonic input timestamp; reset on release/cancel/spread. */
export function shakeMotion({excursion=.07,maximumGap=300,swingTime=450,cooldown=150,maximumJump=.5,reversal=.6}={}){
 if(![excursion,maximumGap,swingTime,cooldown,maximumJump,reversal].every(Number.isFinite)||excursion<=0||maximumJump<excursion||maximumGap<=0||swingTime<=0||cooldown<0||reversal<=0||reversal>1)throw TypeError("shake motion options");
 let anchor=null,previous=null,direction=null,lastRing=-Infinity,watermark=-Infinity;
 const clear=()=>{anchor=previous=direction=null};
 function reset(){clear();lastRing=watermark=-Infinity}
 function sample(point,t){
  const {x,y}=point??{};
  if(!Number.isFinite(t)||t<=watermark){clear();return false}
  const gap=t-watermark;watermark=t;
  if(![x,y].every(Number.isFinite)){clear();return false}
  const now={x,y,t};
  if(gap>maximumGap||previous&&Math.hypot(x-previous.x,y-previous.y)>maximumJump){clear();anchor=previous=now;return false}
  previous=now;
  if(!anchor||t-anchor.t>swingTime){anchor=now;direction=null;return false}
  const dx=x-anchor.x,dy=y-anchor.y,length=Math.hypot(dx,dy);
  if(length<excursion)return false;
  const next={x:dx/length,y:dy/length,t},back=direction&&t-direction.t<=swingTime&&next.x*direction.x+next.y*direction.y<=-reversal;
  anchor=now;direction=next;
  if(back&&t-lastRing>=cooldown){lastRing=t;return true}
  return false
 }
 return{sample,reset}
}

/** One hand of a detector (21 points, 0..1 of the picture, wrist first) as a place and a grip: between the tips of the thumb and the index finger, held while they
 * are closed. It closes at a third of the palm and opens at half, so a trembling pinch stays one. mirror: a camera that faces the person.
 * other: the thumb on the middle (12) or ring finger (16) instead, with the index finger clearly off it, is a sign of its own and never a grip; 0 when it is not made.
 * Pass the last answer's other back, as holding. A pinch of thumb, index and middle finger together is the ordinary grip. */
export function pinchSample(points,{aspect=1,mirror=true,holding=false,other=0}={}){
 if(!Array.isArray(points)||points.length!==21)return null;
 const far=(a,b)=>Math.hypot((points[a].x-points[b].x)*aspect,points[a].y-points[b].y),palm=Math.max(far(0,9),1.2*far(5,17));
 const grip=k=>{const n=far(4,k)/palm;return Number.isFinite(n)?n:Infinity},index=grip(8),held=index<(holding?.5:1/3);
 const sign=held?0:[12,16].filter(k=>grip(k)<(k===other?.5:1/3)&&grip(k)*1.5<index).sort((a,b)=>grip(a)-grip(b))[0]??0,tip=sign||8;
 const x=(points[4].x+points[tip].x)/2,y=(points[4].y+points[tip].y)/2;
 if(!(palm>0)||![x,y,index].every(Number.isFinite))return null;
 return{x:mirror?1-x:x,y,holding:held,other:sign}}
// A camera, controller, synthetic robot or other point source supplies normalized
// positions with confidence and monotonic timestamp; no frame or model here.
// project maps those positions into the same surface pixels as bindHand.
// joins: this hand may come to what another already holds, as a second finger does (spread); it then only lifts when it is lost.
export function trackedHand(one,{project,minimumConfidence=.7,maximumGap=300,maximumJump=.45,stable=2,joins=false}={}){
 if(typeof project!=="function"||!Number.isFinite(minimumConfidence)||minimumConfidence<0||minimumConfidence>1||!Number.isFinite(maximumGap)||maximumGap<=0||!Number.isFinite(maximumJump)||maximumJump<=0||maximumJump>Math.SQRT2||!Number.isInteger(stable)||stable<1||typeof joins!=="boolean")throw TypeError("tracked hand options");
 const id=Symbol("tracked");let enabled=false,held=false,ready=false,open=0,closed=0,last=-Infinity,previous=null,sweep=null;
 function cancel(){if(held)joins?one.lose(id):one.cancel();held=false;ready=false;open=closed=0;previous=null;sweep=null}
 function stop(){cancel();enabled=false;last=-Infinity}
 function start(){stop();enabled=true}
 // An explicitly armed, selected target may instead be brushed away by an open hand.
 // hit uses the existing surface coordinates; motion thresholds are normalized to the surface.
 // The caller verifies target identity in active() and performs its existing reversible action.
 function armSweep({hit,active,complete}={}){
  if(![hit,active,complete].every(fn=>typeof fn==="function"))throw TypeError("sweep target");
  if(sweep)cancel();
  if(!enabled||held||one.held)return false;
  try{if(!active())return false}catch{return false}
  cancel();sweep={hit,active,complete,contact:null,start:null,last:null,path:0};return true
 }
 function sweepSample(p,at,holding){
  const a=sweep;
  try{if(holding||one.held||!a.active()){cancel();return}}catch{cancel();return}
  const {x,y,timestamp:t}=at,dist=(b,c)=>Math.hypot(b.x-c.x,b.y-c.y);
  const now={x,y,t};
  a.first??=t;if(t-a.first>4000){cancel();return}
  if(!a.start){
   try{if(!a.hit(p)){a.contact=null;return}}catch{cancel();return}
   if(!a.contact||dist(a.contact,now)>.035){a.contact=now;return}
   if(t-a.contact.t>=80){a.start=a.last=now}
   return
  }
  a.path+=dist(a.last,now);a.last=now;
  const dt=t-a.start.t,length=dist(a.start,now);
  if(dt>600){cancel();return}
  if(dt>=100&&length>=.25&&length/(dt/1000)>=.65&&length>=a.path*.85){
   cancel();a.complete()
  }
 }
 function tick(now){if(enabled&&(!Number.isFinite(now)||now<last||now-last>maximumGap)){cancel();if(Number.isFinite(now)&&now>last)last=now;return true}return false}
 function consume(value,paired=false){
  if(!enabled)return;
  const {timestamp,confidence,holding,x,y}=value??{};
  // Loss and malformed/out-of-order input cancel the operation, not its timestamp watermark.
  if(!Number.isFinite(timestamp)||timestamp<=last){cancel();return}
  if(last!==-Infinity&&timestamp-last>maximumGap){cancel();last=timestamp;return}
  last=timestamp;
  if((!paired&&(!Number.isFinite(confidence)||confidence<minimumConfidence||confidence>1))||typeof holding!=="boolean"||![x,y].every(v=>Number.isFinite(v)&&v>=0&&v<=1)){cancel();return}
  if(previous&&(held||sweep)&&Math.hypot(x-previous.x,y-previous.y)>maximumJump){cancel();return}
  previous={x,y};
  let p;try{p=project(previous)}catch{cancel();return}
  if(!p||![p.x,p.y].every(Number.isFinite)){cancel();return}
  if(sweep){sweepSample(p,{x,y,timestamp},holding);return}
  if(held&&joins&&!one.holds(id)){held=false;ready=false}   // the other hand ended it
  if(!holding){closed=0;open++;if(held&&open>=stable){one.move(id,p,timestamp,{releasing:true});one.up(id,p,timestamp);held=false}if(open>=stable)ready=true;return}
  open=0;if(held){one.move(id,p,timestamp);return}
  if(!ready)return;
  if(++closed>=stable){ready=false;closed=0;if(one.held&&!joins)return;one.down(id,p,timestamp);held=one.holds(id);if(!held)one.up(id,p,timestamp)}
 }
 // A paired marker locator returns a verified position or null, not a probability.
 // It can only brush an explicitly armed target, never trigger the ordinary grab transaction.
 function sampleMarker(timestamp,point){
  if(!sweep)return;
  if(!point){cancel();return}
  consume({timestamp,x:point.x,y:point.y,holding:false},true);
 }
 return{start,stop,tick,sample:value=>{consume(value);return previous!==null},sampleMarker,armSweep,disarmSweep(){if(sweep)cancel()},get sweepArmed(){return sweep!==null}}
}

// Explicit pen/scroll modes only; the default pinchSample remains unchanged.
// Uncertain/finger-switch poses are loss, never a pen release or a scroll.
export function gestureSample(points,{aspect=1,mirror=true,previous=null}={}){
 if(!Number.isFinite(aspect)||aspect<=0||!Array.isArray(points)||points.length!==21||[...points].some(p=>![p?.x,p?.y].every(v=>Number.isFinite(v)&&v>=0&&v<=1)))return null;
 const v=(a,b)=>({x:(points[b].x-points[a].x)*aspect,y:points[b].y-points[a].y});
 const len=p=>Math.hypot(p.x,p.y),far=(a,b)=>len(v(a,b)),palm=Math.max(far(0,9),1.2*far(5,17));
 if(!(palm>0))return null;
 const at=(k,mode,withThumb=false)=>({x:mirror?1-(withThumb?(points[k].x+points[4].x)/2:points[k].x):withThumb?(points[k].x+points[4].x)/2:points[k].x,y:withThumb?(points[k].y+points[4].y)/2:points[k].y,mode,finger:k,holding:mode==="pen"});
 const grip=k=>far(4,k)/palm,close=[8,12].filter(k=>grip(k)<1/3);
 if(previous?.mode==="pen"){
   const k=previous.finger;
   if(![8,12].includes(k))return null;
   if(grip(k)<.5)return at(k,"pen",true);
   if(close.length)return null;
 }else if(close.length===1)return at(close[0],"pen",true);
 else if(close.length>1)return null;
 // Do not turn an impending pinch into scrolling.
 if([8,12].some(k=>grip(k)<.5))return null;
 const fingers=[8,12,16,20].map(k=>{
  const a=v(k-3,k-2),b=v(k-2,k),normal=len(a)*len(b);
  if(!normal)return null;
  const cos=(a.x*b.x+a.y*b.y)/normal,reach=(far(0,k)-far(0,k-2))/palm;
  return cos>=.8&&reach>=.22?1:cos<=.5||reach<=.03?0:null;
 });
 if(fingers.some(n=>n===null))return null;
 if(previous?.mode==="pen")return at(previous.finger,"neutral",true);
 const extended=fingers.flatMap((n,i)=>n?[8+4*i]:[]);
 if(extended.length===1)return at(extended[0],"scroll");
 return at(0,"neutral");
}
// Pen is the existing transaction; scrolling is a caller-owned explicit viewport callback,
// never synthesized wheel/key events or document-level scrolling. No frames are accepted.
export function gestureHand(one,{project,active,scroll,maximumGap=300,maximumJump=.25}={}){
 if(![project,active,scroll].every(fn=>typeof fn==="function")||!Number.isFinite(maximumGap)||!(maximumGap>0)||!(maximumJump>0&&maximumJump<=.45))throw TypeError("gesture options");
 const pen=trackedHand(one,{project,maximumGap,maximumJump});
 let enabled=false,last=-Infinity,previous=null,mode=null,neutral=0,penNeutral=0,count=0,heldAt=null,point=null;
 function cancel(){pen.stop();mode=null;neutral=penNeutral=count=0;previous=heldAt=point=null;if(enabled)pen.start()}
 function stop(){enabled=false;cancel();last=-Infinity}
 function start(){stop();enabled=true;pen.start()}
 function allowed(){try{return enabled&&active()}catch{return false}}
 function tick(t){if(!enabled)return true;if(Number.isFinite(t)&&t>last)last=t;cancel();return true}
 function sample(value){
  const {timestamp:t,confidence,mode:kind,finger,x,y}=value??{};
  if(!enabled)return false;
  if(!allowed()||!Number.isFinite(t)||t<=last||t-last>maximumGap&&last!==-Infinity){if(Number.isFinite(t)&&t>last)last=t;cancel();return false}
  last=t;
  if(!["pen","scroll","neutral"].includes(kind)||!(confidence>=.7&&confidence<=1)||!Number.isFinite(confidence)||![x,y].every(v=>Number.isFinite(v)&&v>=0&&v<=1)||kind==="pen"&&![8,12].includes(finger)||kind==="scroll"&&![8,12,16,20].includes(finger)){cancel();return false}
  const here={x,y,timestamp:t,confidence};
  if(mode==="pen"&&kind!=="pen"){
    // Release only at the final ink point. A single extended finger during
    // release is not permission to scroll; rearm from neutral again.
    if(!pen.sample({...heldAt,timestamp:t,confidence,holding:false})){cancel();return false}
    previous=null;if(++neutral>=2){mode=null;neutral=penNeutral=0;heldAt=point=null;count=0;pen.start()}
    return true
  }
  if(previous&&Math.hypot(x-previous.x,y-previous.y)>maximumJump){cancel();return false}
  if(kind==="neutral"){
    if(mode==="scroll"){pen.start();neutral=penNeutral=0}
    mode=null;neutral++;count=0;heldAt=point=null;
    if(pen.sample({...here,holding:false}))penNeutral=Math.min(2,penNeutral+1);
    else{pen.start();penNeutral=0}  // outside canvas may still be a valid scroll viewport
    previous=null;return true
  }
  if(mode&&mode!==kind||mode&&point?.finger!==finger){cancel();return false}
  if(mode==="pen"&&neutral){cancel();return false}  // ambiguous reopen during release
  if(!mode){if(neutral<2||kind==="pen"&&penNeutral<2)return true;mode=kind;count=0}
  neutral=penNeutral=0;count++;
  if(kind==="pen"){
    heldAt=here;if(!pen.sample({...here,holding:true})){cancel();return false}
  }else if(count>2&&previous){
    // Physical finger motion is translated only by the supplied active viewport.
    const dy=y-previous.y;if(Math.abs(dy)>=.003)try{if(scroll({dy,x,y,finger})===false){cancel();return false}}catch{cancel();return false}
  }
  previous=here;point={...here,finger};return true
 }
 return{start,stop,tick,sample}
}


// Passive feedback only. Host supplies an existing dedicated, positioned overlay
// and the same calibrated project function; never a document/system cursor.
export function trackingCursor(overlay,{active,project,changed=()=>{}}={}){
 if(!overlay?.ownerDocument||![active,project,changed].every(fn=>typeof fn==="function"))throw TypeError("tracking cursor options");
 const doc=overlay.ownerDocument,ns="http://www.w3.org/2000/svg",svg=doc.createElementNS(ns,"svg"),shape=doc.createElementNS(ns,"path");
 svg.setAttribute("viewBox","0 0 24 24");svg.setAttribute("width","24");svg.setAttribute("height","24");svg.setAttribute("aria-hidden","true");
 shape.setAttribute("fill","none");shape.setAttribute("stroke","currentColor");shape.setAttribute("stroke-width","2.5");shape.setAttribute("stroke-linecap","round");shape.setAttribute("stroke-linejoin","round");svg.append(shape);
 const paths={pinch:"M4 4L12 12L4 20M20 4L12 12L20 20",release:"M8 4L4 4V20H8M16 4H20V20H16",scroll:"M12 3V21M8 7L12 3L16 7M8 17L12 21L16 17",neutral:"M12 6A6 6 0 1 0 12 18A6 6 0 1 0 12 6"};
 overlay.setAttribute("aria-hidden","true");overlay.style.pointerEvents="none";overlay.replaceChildren(svg);let state=null;
 const notify=mode=>{if(mode!==state){state=mode;try{changed(mode)}catch{}}};
 const clear=()=>{overlay.hidden=true;overlay.removeAttribute("data-tracking-state");notify(null)};
 function show(sample){
  try{
   if(!sample||!overlay.isConnected||overlay.closest("[hidden]:not([data-tracking-cursor])")||doc.hidden||!active()||![sample.x,sample.y].every(v=>Number.isFinite(v)&&v>=0&&v<=1)){clear();return null}
   const mode=sample.mode==="pen"?"pinch":sample.mode==="scroll"?"scroll":sample.mode==="neutral"?"neutral":sample.mode!==undefined?null:typeof sample.holding==="boolean"?(sample.holding?"pinch":"release"):null,point=project(sample);
   if(!mode||!point||![point.x,point.y].every(Number.isFinite)){clear();return null}
   if(mode!==state){shape.setAttribute("d",paths[mode]);overlay.setAttribute("data-tracking-state",mode);notify(mode)}
   overlay.style.left=point.x+"px";overlay.style.top=point.y+"px";overlay.hidden=false;
   return state
  }catch{clear();return null}
 }
 overlay.setAttribute("data-tracking-cursor","");clear();return{show,clear,get state(){return state}}
}
"""

# 🎙️ One explicit listening session: the browser's own speech recognition, where the sound goes named before it starts. A short sentence at a time.
VOICE_JS = r"""/* 🎙️ voice.js: one explicit listening session per document, on the browser's own speech recognition. No recording, storage or request of its own. */
/** options: root (what the session belongs to), lang, heard(texts, final, origin) with the likeliest wording first (origin: "interim", "final", or "fallback" on disconnect), changed(state), active() and quiet (ms without a word
 * before it switches itself off). States: idle, preparing, fetching (the language, once), live, and why it ended: quiet, denied, silent (no microphone),
 * network, missing (not on this device), unavailable. */
export function voiceSession(options){
 const {root,lang="ja-JP",heard,changed=()=>{},active=()=>true,quiet=120000}=options;
 if(!root?.ownerDocument||typeof lang!=="string"||![heard,changed,active].every(run=>typeof run==="function")||!(quiet>0)||
    Object.keys(options).some(key=>!["root","lang","heard","changed","active","quiet"].includes(key)))throw TypeError("voice session options");
 const doc=root.ownerDocument,win=doc.defaultView,owner={},events=new AbortController(),here={langs:[lang],processLocally:true};
 const Recognition=win.SpeechRecognition??win.webkitSpeechRecognition;
 // 🚪 Where the reader may have the sound recognised: "device" (stays on it), "outside" (the browser may send it to its maker's service; a browser that cannot
 // promise more has only this). Read from the shape of the API: the question itself, available(), ends the whole page in Chromium-built browsers without the
 // service (electron/electron#52955), so it waits for the press.
 let places=!Recognition?[]:typeof Recognition.available==="function"&&typeof Recognition.install==="function"?["device","outside"]:["outside"];
 let state="idle",one=null,token=0,misses=0,spoke=0,again,watch,disposed=false;
 const allowed=()=>!disposed&&root.isConnected&&!doc.hidden&&!root.closest("[hidden]")&&active();
 const say=next=>{state=next;try{changed(next)}catch{}};
 const on=()=>["preparing","fetching","live"].includes(state);
 function stop(reason="idle"){
  token++;clearTimeout(again);clearInterval(watch);
  const last=one;one=null;try{last?.abort()}catch{}   // abort, not stop: nothing said before OFF arrives after it
  if(state!==reason)say(reason)}
 /** place is the reader's own choice: "device" never falls back to "outside". Call it from a press. */
 async function start(place){
  if(!["device","outside"].includes(place))throw TypeError("voice session place");
  if(on())return false;
  if(!Recognition||!allowed()){say("unavailable");return false}
  const mine=++token;misses=0;say("preparing");
  doc.dispatchEvent(new win.CustomEvent("ui-voice-owner",{detail:owner}));
  watch=setInterval(()=>{if(!allowed())stop();else if(state==="live"&&Date.now()-spoke>=quiet)stop("quiet")},500);   // a view that leaves the page tells nobody
  if(place==="device"){
   let at="unavailable";
   try{
    at=await Recognition.available(here);
    if(mine===token&&(at==="downloadable"||at==="downloading")){say("fetching");if(await Recognition.install(here))at="available"}
   }catch{at="unavailable"}
   if(mine!==token)return false;
   if(at!=="available"){places=["outside"];stop("missing");return false}}
  listen(mine,place);return on()}
 function listen(mine,place){
  if(!allowed())return stop();
  const now=new Recognition(),begun=Date.now();let said=false,last="";
  const current=()=>mine===token&&one===now,tell=(texts,final,origin)=>{if(final){said=true;misses=0}heard(texts,final,origin)};
  one=now;now.lang=lang;now.continuous=false;now.interimResults=true;now.maxAlternatives=4;   // one sentence a session: continuous repeats or never settles in some browsers
  if(place==="device")now.processLocally=true;
  now.onstart=()=>{if(!current())return;if(!allowed())stop();else if(state!=="live"){spoke=Date.now();say("live")}};
  now.onresult=event=>{
   if(!current()||said)return;
   if(!allowed())return stop();
   spoke=Date.now();
   const parts=Array.from(event.results),done=parts.find(part=>part.isFinal);
   last=parts.map(part=>part[0]?.transcript??"").join("").trim();
   const texts=done?[...new Set(Array.from(done,({transcript})=>transcript.trim()))].filter(Boolean):[last];
   if(texts[0])tell(texts,Boolean(done),done?"final":"interim")};
  now.onerror=({error})=>{
   if(!current()||error==="no-speech")return;   // its end follows, and the next sentence is awaited
   stop({aborted:"idle","not-allowed":"denied","audio-capture":"silent",network:"network"}[error]??"unavailable")};
  now.onend=()=>{
   if(!current())return;
   if(!allowed())return stop();
   if(!said&&last)tell([last],true,"fallback");   // end is a disconnect, not a final recognition; retain the dictation text only
   if(!current())return;
   one=null;
   if(!allowed())return stop();
   misses=said||Date.now()-begun>=1000?0:misses+1;
   if(misses>3)return stop("unavailable");   // it ends at once every time
   again=setTimeout(()=>{if(mine===token)listen(mine,place)},misses*256)};
  try{now.start()}catch{if(current())stop("unavailable")}}
 const hear=(target,kind,run)=>target.addEventListener(kind,run,{signal:events.signal}),leave=()=>{if(on()&&!allowed())stop()};
 hear(doc,"ui-voice-owner",event=>{if(event.detail!==owner&&on())stop()});
 hear(doc,"visibilitychange",leave);hear(doc,"ui-view-loading",leave);hear(doc,"ui-chrome-view",leave);
 hear(win,"pagehide",()=>{if(on())stop()});
 return{get places(){return[...places]},start,stop,get state(){return state},dispose(){if(!disposed){if(on())stop();disposed=true;events.abort()}}}}
"""

# The seed dial: random_theme() is the reference, theme.js is Python's own generator written out for the page (CPython's Mersenne Twister, seeded the way
# random.Random(int) seeds it, then the same steps in the same order), so one seed gives the same tokens here and there (checked on thousands of seeds).
_JS["theme.js"] = asset_text("theme.js")

_CSS["output.css"] = asset_text("output.css")

_CSS["dial.css"] = asset_text("dial.css")

# --- Scroll regions: a row or a table wider than its place gets ‹ › buttons, edge fades and (tables) a second scrollbar on top.
# Lifted from the parent repository's observatory (site/ui/scroll-controls.js and its rules), so no page keeps its own copy.
_CSS["scroll.css"] = asset_text("scroll.css")

_JS["scroll.js"] = asset_text("scroll.js")

_CSS["toast.css"] = asset_text("toast.css")

_JS["toast.js"] = asset_text("toast.js")

# --- 🗂️ Rows a person deletes (🗑️) and reorders (⬆️ ⬇️) with buttons (#269 09, 20): no swipe or drag needed, keys and taps reach every action ---






_CSS["rows.css"] = asset_text("rows.css")

_JS["rows.js"] = asset_text("rows.js")

# --- 🖼️ A fixed display area and 🧭 page controls in variants: the slide-on-a-phone parts Ironmate's slide editor drew by hand ----------------


















_CSS["busy.css"] = asset_text("busy.css")

_JS["busy.js"] = asset_text("busy.js")

_CSS["notice.css"] = asset_text("notice.css")

# One row per part of a pager: (part, emoji, action, the variants that show it), in the order they stand. Every variant is in the markup and the
# stylesheet shows one, so setting data-ui-pager switches it with no reload: ⬅️ 1/N ➡️ (arrows), ⏮️ ⬅️ 1/N ➡️ ⏭️ (ends), a cross-key with
# ⬆️ first and ⬇️ last around 1/N (dpad), one ● per page (dots), a range (slider) or a rotary dial (dial, turned by dial.js). A new variant is a word.









_CSS["stage.css"] = asset_text("stage.css")

_CSS["operation-bar.css"] = asset_text("operation-bar.css")

_CSS["status.css"] = asset_text("status.css")

_CSS["pager.css"] = asset_text("pager.css")
_CSS["artifact-tabs.css"] = asset_text("artifact-tabs.css")

# --- 🎠 An image slider (#269 12): ⬅️ ➡️ and one dot per slide, a swipe on a touch screen and ←/→/Home/End; pager_index is the reference ---






_CSS["carousel.css"] = asset_text("carousel.css")

_JS["carousel.js"] = asset_text("carousel.js")

# --- 🔀 Before and after: two images, one native range reveals the before image over the after one (still, no hover) ---




_CSS["compare.css"] = asset_text("compare.css")

_CSS["params.css"] = asset_text("params.css")

_CSS["keyboard.css"] = asset_text("keyboard.css")

_CSS["trackpad.css"] = asset_text("trackpad.css")

_JS["compare.js"] = asset_text("compare.js")

_JS["keyboard.js"] = asset_text("keyboard.js")

_JS["trackpad.js"] = asset_text("trackpad.js")
_JS["hand.js"] = HAND_JS   # ✋ above, beside the dial
_JS["voice.js"] = VOICE_JS   # 🎙️ above, beside the hand

_CSS["toolbar.css"] = asset_text("toolbar.css")

_CSS["current-item.css"] = asset_text("current-item.css")

_JS["async-task.js"] = asset_text("async-task.js")

_JS["current-item.js"] = asset_text("current-item.js")

# --- 🎬 A capture overlay (#269): what a recorder shows over the page while it shoots GIF demos and screenshots ---------------------------








_CSS["capture.css"] = asset_text("capture.css")

_JS["capture.js"] = asset_text("capture.js")

# --- 🪟 A bottom sheet (#269 15): a modal <dialog> that opens from the bottom edge on a phone and on a PC; ✖️, Esc and the backdrop close it ---




_CSS["sheet.css"] = asset_text("sheet.css")

_JS["sheet.js"] = asset_text("sheet.js")

_CSS["confirm.css"] = asset_text("confirm.css")

_JS["confirm.js"] = asset_text("confirm.js")

# --- 🔦 Coachmarks and a tour (はじめての案内): one target lit at a time, the rest dimmed, nothing that moves ---




_CSS["coachmark.css"] = asset_text("coachmark.css")

_JS["coachmark.js"] = asset_text("coachmark.js")

# --- Pages and examples as Python data: specs in, single-file pages out (no HTML files) ---------------
# MCP/API stubs and mocks are one function call. The mock is declarative: a JSON template whose "$input"
# is replaced by what was typed, evaluated the same way here (stub_response) and in the browser.

_CSS["coordinates.css"] = asset_text("coordinates.css")

# 🎛️ studio.css: the shared row of controls (.ui-studio-row: the GIF maker, the play studio, the portfolio's tools and DRAgoWing's heatmap page).
_CSS["studio.css"] = asset_text("studio.css")

_CSS["chat.css"] = asset_text("chat.css")

_JS["local-model.js"] = asset_text("local-model.js")

_JS["nli-judge.js"] = asset_text("nli-judge.js")

_JS["chat.js"] = asset_text("chat.js")

_CSS["pylab.css"] = asset_text("pylab.css")

_JS["pylab.js"] = asset_text("pylab.js")

_CSS["journal.css"] = asset_text("journal.css")

_JS["journal.js"] = asset_text("journal.js")

_CSS["imagestudio.css"] = asset_text("imagestudio.css")

# 🏭 The pages of Ironmate's studio as Ironmate draws them (image studio, browser tools, the one slide editor), by
# ``<body data-page="studio">`` / ``"tools"`` / ``"slides"``: the three-column workspace, the
# board and its handles, the shelf cards, the inspector, the tool sections, the slide controls and the pinned slide. Every
# selector waits for its ``data-page`` (zero specificity, so the cascade is the page's), so the sheet does nothing anywhere else.
# The colours are the theme's tokens only, so the pages read under every palette, light or dark; the one literal colours left are
# the picture's (the board's, thumbnails' and pixel preview's transparency checker, the white slide and its shadow). Unlayered,
# like the page CSS it was: a consumer loads it after core_css (``write_bundle(extra_css=css_source("studio-pages.css"))``).
_CSS["studio-pages.css"] = asset_text("studio-pages.css")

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

# The chrome body follows the canonical shell at build time; the raw asset carries no duplicate catalogue.
# The chrome and records use exactly one authored codec; the standalone chrome receives it at build time.
_spell_codec = _JS["records.js"]
_spell_codec = _spell_codec[_spell_codec.index("const KANA="):_spell_codec.index("function layoutBits")].replace("export function ", "function ")
_JS["chrome.js"] = (asset_text("chrome.js").replace("/* __PSWB_CAMERA_SESSION__ */\n", _js_take("camera-session.js", "cameraSession"), 1)
                    .replace("/* __PSWB_FRAME_PIXELS__ */\n", _js_take("marker-camera.js", "framePixels"), 1)
                    .replace("/* __PSWB_SPELL_CODEC__ */\n", _spell_codec, 1)
                    .replace("/* __PSWB_ROUND_FACE_MODEL__ */", asset_text("round-face-model.js"), 1)
                    .replace("/* __PSWB_OPERATION_BAR__ */\n", _js_take("ui.js", "bindOperationBar"), 1))

_JS["coordinates.js"] = asset_text("coordinates.js")

_JS["views.js"] = asset_text("views.js")

_JS["door.js"] = asset_text("door.js")

_JS["curl.js"] = asset_text("curl.js")

_CSS["source.css"] = asset_text("source.css")

_JS["source.js"] = asset_text("source.js")

# A small standalone browser module for heatmap consumers that do not need the editor.
_JS["heatmap-color.js"] = asset_text("heatmap-color.js")

# 🟦 The pixel grid for a page (Ironmate's browser tools): the functions of pixel_grid_* and base64_length, the same values.
_JS["pixel-grid.js"] = asset_text("pixel-grid.js")

_JS["pixel-editor.js"] = asset_text("pixel-editor.js")

# 📽️ The slide deck for a page (Ironmate's one slide editor): the functions of slide_deck_*, the same values.
# ✂️ 🌫️ An image layer's crop and blur (pswlib.studio: studio_image_effects, studio_image_svg, studio_crop_rect, studio_crop_layer), once for
# imagestudio.js (joined in below, like heatmap-color.js), whose scene functions are the workbench's StudioCore too.
_JS["image-effects.js"] = asset_text("image-effects.js")

_JS["imagestudio.js"] = asset_text("imagestudio.js")

# 🔗 Lines several modules share, written once. Each module runs alone on its page, so it carries its own copy right after its first
# comment, in the order its row names them (a part that needs another comes after it): the Python str.strip whitespace and pyStrip,
# and full-width ASCII folding.
_JS_LINES = {"space": r"""const SPACE="\\t\\n\\v\\f\\r\\x1c-\\x1f \\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000";
""",
             "pyStrip": r"""export const pyStrip=s=>s.replace(new RegExp("^["+SPACE+"]+|["+SPACE+"]+$","g"),"");
""",
             "ascii": r"""const ascii=s=>{let o="";for(const c of s){const n=c.codePointAt(0);o+=n>=0xFF01&&n<=0xFF5E?String.fromCodePoint(n-0xFEE0):n===0x3000?" ":n===0x2212?"-":c}return o};
"""}

_IMAGE_STUDIO_PREAMBLE = [_js_take("input.js", "historyClass")]  # keep the existing shared lines at the front; history follows them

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
                                                  "scroll.js", "switch.js", "input.js"),
                              ("confirm.js", "askConfirm"): ("imagestudio.js",)}.items():
    for _module in _into:
        _code = _js_take(_from, _name)
        if _module == "imagestudio.js":
            _IMAGE_STUDIO_PREAMBLE.append(_code)
        else:
            _JS[_module] = _js_after_header(_JS[_module], _code)

# 📋 the chrome keeps its copies by the temporary clipboard's rules (session_clip_save): the same function, its limits from Python
_JS["chrome.js"] = (chromelib.shell_js() + f"const SESSION_CLIP_MAX_ENTRIES={SESSION_CLIP_MAX_ENTRIES},SESSION_CLIP_MAX_CHARS={SESSION_CLIP_MAX_CHARS};\n"
                    + r"""function sessionClipSave(entries,text){if(!text)return[[...entries],"noText"];if(text.length>SESSION_CLIP_MAX_CHARS)return[[...entries],"tooLarge"];return[[text,...entries.filter(e=>e!==text)].slice(0,SESSION_CLIP_MAX_ENTRIES),"saved"]}
""" + _JS["chrome.js"])   # after the shell it shares with a world

_JS["play.js"] = "const CARDS=" + json.dumps(IRONY_CARDS, ensure_ascii=False) + ";\n" + asset_text("play.js")

_JS["timeline.js"] = asset_text("timeline.js")

_JS["studio-audio.js"] = asset_text("studio-audio.js")

_JS["sfx.js"] = asset_text("sfx.js")

# Publish the same scoped styles in the existing bundle; static page fragments still use
# media_timeline_css() directly.
_CSS["media-timeline.css"] = asset_text("media-timeline.css")

# The browser clones the existing renderer's structure; no second HTML renderer or clock.
_MEDIA_TIMELINE_TEMPLATE = studylib.media_timeline_html(
    [{"id": "track", "label": "track", "clips": [
        {"id": "clip", "label": "clip", "start_us": 0, "duration_us": 1}]}],
    duration_us=1,
)

_JS["media-timeline.js"] = asset_text("media-timeline.js")

def _python_room() -> str | None:
    """🐍 MAKIMONO's Pyodide room (``pythonRoom``): pswlib/makimono_pyodide.py, its pyodide.py vendored byte-for-byte, loaded on first use.
    None in a lone copied pysaiyanweboo.py, whose components that need the room then refuse."""
    try:
        from pswlib.makimono_pyodide import python_room_source
    except ModuleNotFoundError:
        return None
    return python_room_source()

_JS["element-appearance.js"] = asset_text("element-appearance.js")

def js_modules() -> dict[str, str]:
    """Every browser module by file name (ui.js, controls.js, collection.js, navigation.js, repository-diagnostics.js, gif.js, curl.js, theme.js, shelf.js, door.js, source.js, coordinates.js, dial.js, pager.js, scroll.js, gaze-avatar.js)."""
    return {name: js_source(name) for name in dict.fromkeys((*_JS, "async-task.js", "dial.js", "pager.js",
                                                            "gaze-avatar.js", "coordinate-route.js", "deadline-clock.js"))}

def js_source(name: str) -> str:
    """Read the requested module only; optional providers are loaded at their own entry points."""
    if name == "async-task.js":
        return _JS[name] + (_python_room() or "")
    if name == "dial.js":
        return DIAL_JS
    if name == "pager.js":
        return asset_text("pager-js.js")
    if name == "gaze-avatar.js":
        from pswlib.round_face import GAZE_AVATAR_JS
        return GAZE_AVATAR_JS
    if name == "coordinate-route.js":
        from pswlib.coordinate_route import JS
        return JS
    if name == "deadline-clock.js":
        from pswlib.alarm import DEADLINE_CLOCK_JS
        return DEADLINE_CLOCK_JS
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

_JS._ready = True   # 🖌️ #717: from here, reading heatmap-color.js or imagestudio.js writes the studio constants in
