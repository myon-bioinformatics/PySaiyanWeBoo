"""A local, north-up reference line between chosen coordinates.

No geolocation, storage, sharing, network lookup or road routing. Geometry
extends the spherical distance and coordinate parser in coordinates.js.
"""
from __future__ import annotations

import html
import json


WORDS = {
    "title": "Straight-line reference",
    "lead": "Choose two known places, paste coordinates (lat, lon), or paste a full Maps URL. No current location is requested.",
    "start": "Start", "end": "Destination", "observer": "Known observation point (optional)",
    "landmarks": "Landmarks", "clear": "Clear", "swap": "Swap start and destination", "show": "Show reference",
    "corridor": "Distance from reference line", "none": "No landmarks",
    "no_catalog": "No landmark catalogue supplied.", "no_match": "No catalogue landmarks within this corridor.",
    "source": "Local catalogue only; it does not cover every public facility.",
    "no_point": "Choose a named place or enter a valid latitude, longitude pair.",
    "ambiguous": "More than one named place matches. Choose a full name.",
    "degenerate": "A direction is undefined for identical/antipodal points or a polar endpoint.",
    "forward": "Start → destination", "reverse": "Destination → start",
    "to_end": "Observation point → destination", "from_end": "Destination → observation point",
    "offset": "Distance from the reference great circle", "left": "Left", "right": "Right", "on": "On line",
    "before": "Before start (extension)", "after": "Beyond destination (extension)", "between": "Between endpoints",
    "unknown": "Undefined", "legend": "North-up schematic. A start, B destination, C chosen observation point; numbers indicate catalogue landmarks.",
    "notice": "Spherical great-circle distance and initial true-north direction, not an actual street or driving route. Roads, crossings, obstacles and access are not checked.",
    "choose": "Choose a landmark as observation point", "north": "N",
    "directions": "N,NE,E,SE,S,SW,W,NW",
}


def route_html(spec):
    """Render validated local catalogue and endpoints; all text is escaped."""
    words = {**WORDS, **spec["words"]}
    w = lambda k: html.escape(words[k], quote=True)
    key = spec["id"]
    inp = lambda p, value: (f'<label for="{key}-{p}">{w(p)}</label>'
                            f'<input class="ui-input" id="{key}-{p}" data-route-{p} list="{key}-places"'
                            f' value="{html.escape(value, quote=True)}" maxlength="1024" autocomplete="off">')
    def point_text(p):
        label = p.get("label")
        matches = [row for row in spec["places"] if row["label"] == label]
        if len(matches) == 1 and all(matches[0][k] == p[k] for k in ("lat", "lon")):
            return label
        return f'{p["lat"]}, {p["lon"]}'

    options = "".join(f'<option value="{html.escape(p["label"], quote=True)}"></option>' for p in spec["places"])
    radii = "".join(f'<option value="{r}"{" selected" if r == spec["radius"] else ""}>{str(r)+" m" if r else w("none")}</option>'
                    for r in (0,25,100,350,1000,3000))
    attrs = html.escape(json.dumps(spec, ensure_ascii=False, separators=(",", ":")), quote=True)
    return f'''<section class="ui-panel ui-coordinate-route" data-coordinate-route="{attrs}" id="{key}" translate="no">
<h2>{w("title")}</h2><p class="ui-muted">{w("lead")}</p>
<div class="ui-coordinate-route-fields">
<div>{inp("start",point_text(spec["point"]))}</div><div>{inp("end",point_text(spec["end"]))}</div>
</div><datalist id="{key}-places">{options}</datalist>
<div class="ui-studio-row"><button type="button" class="ui-button" data-route-show>{w("show")}</button>
<button type="button" class="ui-button" data-route-swap>{w("swap")}</button></div>
<p data-route-status role="status" aria-live="polite"></p>
<div data-route-result hidden>
<output data-route-summary aria-live="polite"></output>
<svg data-route-map viewBox="0 0 360 280" role="img" aria-label="{w("legend")}"></svg>
<p class="ui-muted">{w("legend")}</p></div>
<label for="{key}-radius">{w("corridor")}</label><select class="ui-input" data-route-radius id="{key}-radius">{radii}</select>
<p class="ui-muted">{w("source")}</p><p data-route-landmark-status role="status"></p>
<ol data-route-landmarks></ol>
<label for="{key}-pick">{w("choose")}</label><select class="ui-input" data-route-pick id="{key}-pick"><option value="">{w("none")}</option></select>
<details><summary>{w("observer")}</summary>{inp("observer","")}
<div class="ui-studio-row"><button type="button" class="ui-button" data-route-observe>{w("show")}</button><button type="button" class="ui-button" data-route-clear>{w("clear")}</button></div>
</details><output data-route-observation aria-live="polite"></output>
<p class="ui-muted">{w("notice")}</p>
</section>'''


CSS = """@layer components{
.ui-coordinate-route label{display:block;margin:8px 0 4px;font-weight:600}
.ui-coordinate-route .ui-input{width:100%;min-width:0;box-sizing:border-box;min-height:44px}
.ui-coordinate-route-fields{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,12rem),1fr));gap:8px}
.ui-coordinate-route output{display:block;white-space:pre-line;overflow-wrap:anywhere}
.ui-coordinate-route output:empty,.ui-coordinate-route [data-route-status]:empty,.ui-coordinate-route [hidden]{display:none}
.ui-coordinate-route [data-route-map]{display:block;width:100%;height:auto;max-height:420px;background:var(--ui-bg);border:1px solid var(--ui-border);border-radius:var(--ui-radius);color:var(--ui-fg)}
.ui-coordinate-route [data-route-map] text{fill:currentColor;font:600 15px Meiryo,sans-serif}
.ui-coordinate-route [data-route-map] :is([data-route-line],[data-route-arrow]){stroke:var(--ui-accent);stroke-width:3;fill:none}
.ui-coordinate-route [data-route-map] [data-route-label-guide]{stroke:currentColor;stroke-width:1;opacity:.55;fill:none}
.ui-coordinate-route [data-route-map] [data-observation-line]{stroke:currentColor;stroke-width:2;stroke-dasharray:5 4;fill:none}
.ui-coordinate-route [data-route-map] circle{fill:var(--ui-panel);stroke:currentColor;stroke-width:2}
.ui-coordinate-route [data-route-map] [data-route-end]{fill:var(--ui-accent);stroke:currentColor}
.ui-coordinate-route ol:empty{display:none}.ui-coordinate-route ol{padding-inline-start:1.5rem}
.ui-coordinate-route select{max-width:100%}.ui-coordinate-route output{font-variant-numeric:tabular-nums}
}"""


LABEL_ROWS_JS = r"""// Coordinate-free label spreading, adapted from Portfolio world's row separation.
// Each preferred rectangle uses display coordinates; an earlier label wins.
// Return vertical offsets in input order; null means no room within bounds.
export function spreadLabelRows(rectangles,{obstacles=[],bounds=null,gap=2,downOnly=false}={}){
 const valid=r=>r&&[r.l,r.r,r.t,r.b].every(Number.isFinite)&&r.l<r.r&&r.t<r.b;
 if(!Array.isArray(rectangles)||!Array.isArray(obstacles)||!rectangles.every(valid)||!obstacles.every(valid)||
    (bounds!==null&&!valid(bounds))||!Number.isFinite(gap)||gap<0||typeof downOnly!=="boolean")throw new Error("label rectangles");
 const placed=[...obstacles];
 return rectangles.map(r=>{
  if(bounds&&(r.l<bounds.l||r.r>bounds.r||r.b-r.t>bounds.b-bounds.t))return null;
  const near=placed.filter(p=>r.l<p.r+gap&&r.r>p.l-gap),
  moves=[0,...near.flatMap(p=>[p.b+gap-r.t,p.t-gap-r.b])];
  if(bounds)moves.push(bounds.t-r.t,bounds.b-r.b);
  moves.sort((a,b)=>Math.abs(a)-Math.abs(b)||b-a);
  const dy=moves.find(d=>(!downOnly||d>=0)&&(!bounds||(r.t+d>=bounds.t&&r.b+d<=bounds.b))&&
   near.every(p=>r.t+d>=p.b+gap||r.b+d<=p.t-gap));
  if(dy===undefined)return null;
  placed.push({...r,t:r.t+dy,b:r.b+dy});return dy
 })
}
"""


JS = LABEL_ROWS_JS + r"""// North-up spherical reference. No fetch, geolocation, storage or share.
import {parseCoordinate,tryParseMapsUrl,distanceMeters,coordinateText,fixed} from './coordinates.js';
const R=6371008.8,rad=v=>v*Math.PI/180,deg=v=>v*180/Math.PI,
 dot=(a,b)=>a.reduce((s,v,i)=>s+v*b[i],0),
 cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],
 norm=v=>Math.hypot(...v),clamp=v=>Math.max(-1,Math.min(1,v)),
 unit=p=>{const a=rad(p.lat),l=rad(p.lon);return[Math.cos(a)*Math.cos(l),Math.cos(a)*Math.sin(l),Math.sin(a)]};
function checked(p){if(!p||typeof p!=="object")throw new Error("coordinate");
 const[lat,lon]=parseCoordinate(String(p.lat),String(p.lon));return{lat,lon,label:typeof p.label==="string"?p.label:""}}
function frame(a,b){a=checked(a);b=checked(b);const u=unit(a),v=unit(b),axis=cross(u,v),n=norm(axis),span=Math.atan2(n,dot(u,v));
 // A meridian at a geographic pole has no unambiguous true-north bearing.
 if(n<1e-12||Math.abs(a.lat)===90||Math.abs(b.lat)===90)throw new Error("undefined direction");
 const normal=axis.map(z=>z/n);return{a,b,u,normal,tangent:cross(normal,u),span}}
export function referenceBearing(a,b){const f=frame(a,b),p=rad(f.a.lat),l=rad(f.a.lon),east=[-Math.sin(l),Math.cos(l),0],
 north=[-Math.sin(p)*Math.cos(l),-Math.sin(p)*Math.sin(l),Math.cos(p)];
 return (deg(Math.atan2(dot(f.tangent,east),dot(f.tangent,north)))+360)%360}
export function referenceLine(a,b){const f=frame(a,b);return{distance_m:distanceMeters(f.a,f.b),bearing:referenceBearing(f.a,f.b),reverse:referenceBearing(f.b,f.a)}}
export function referenceOffset(a,b,p){const f=frame(a,b),v=unit(checked(p)),x=dot(v,f.u),y=dot(v,f.tangent);
 if(Math.hypot(x,y)<1e-12)throw new Error("undefined projection");
 const along=Math.atan2(y,x)*R,cross_m=Math.asin(clamp(dot(v,f.normal)))*R,span=f.span*R;
 return{along_m:along,cross_m,position:along<-.001?"before":along>span+.001?"after":"between"}}
export function corridorLandmarks(a,b,places,radius,limit=3){frame(a,b);
 if(!Array.isArray(places)||!Number.isFinite(radius)||radius<0||!Number.isInteger(limit)||limit<0||limit>200)throw new Error("corridor");
 if(!radius)return[];
 const hits=[];for(const p of places){const point=checked(p);
 if(Math.abs(point.lat)===90||distanceMeters(a,point)<.001||distanceMeters(b,point)<.001)continue;
 try{const m=referenceOffset(a,b,point);if(m.position==="between"&&Math.abs(m.cross_m)<=radius)hits.push({...point,id:p.id,...m})}catch{}}
 return hits.sort((a,b)=>Math.abs(a.cross_m)-Math.abs(b.cross_m)||a.along_m-b.along_m||String(a.id).localeCompare(String(b.id))).slice(0,limit).sort((a,b)=>a.along_m-b.along_m)}
const normalized=s=>String(s).normalize("NFKC").trim().toLowerCase();
export function resolveReferencePoint(text,places){const raw=String(text).trim(),s=normalized(raw);if(!s)throw new Error("no_point");
 const exact=places.filter(p=>normalized(p.label)===s||normalized(p.id)===s);if(exact.length===1)return checked(exact[0]);if(exact.length>1)throw new Error("ambiguous");
 const url=tryParseMapsUrl(raw),parts=url||raw.normalize("NFKC").split(/[,、\s]+/);
 if(parts.length===2)try{const[lat,lon]=parseCoordinate(String(parts[0]),String(parts[1]));return{lat,lon,label:coordinateText(lat,lon)}}catch{}
 const matches=places.filter(p=>normalized(p.label).includes(s));if(matches.length===1)return checked(matches[0]);if(matches.length>1)throw new Error("ambiguous");
 throw new Error("no_point")}
const svgNS="http://www.w3.org/2000/svg";
const el=(tag,attrs,text)=>{const item=document.createElementNS(svgNS,tag);for(const[k,v]of Object.entries(attrs))item.setAttribute(k,String(v));if(text)item.textContent=text;return item};
const direction=(degrees,words)=>{const dirs=words.directions.split(",");return dirs[Math.round(degrees/45)%8]+" "+fixed(degrees,1)+"°"};
const meters=n=>Math.abs(n)>=1000?fixed(Math.abs(n)/1000,2)+" km":fixed(Math.abs(n),1)+" m";
function project(a,p){if(distanceMeters(a,p)<.001)return{x:0,y:0};const t=rad(referenceBearing(a,p)),d=distanceMeters(a,p);return{x:d*Math.sin(t),y:-d*Math.cos(t)}}
function draw(svg,a,b,hits,observer,words){svg.replaceChildren();const points=[{p:a,k:"A"},{p:b,k:"B"},...hits.map((p,i)=>({p,k:String(i+1)}))];
 if(observer){const named=points.find(item=>distanceMeters(item.p,observer)<.001);
 if(named){named.k+="/C";named.observer=true}else points.push({p:observer,k:"C",observer:true})}
 const projected=points.flatMap(item=>{try{return[{...item,...project(a,item.p)}]}catch{return[]}});
 const xs=projected.map(p=>p.x),ys=projected.map(p=>p.y),x0=Math.min(...xs),x1=Math.max(...xs),y0=Math.min(...ys),y1=Math.max(...ys),
 scale=Math.min(280/Math.max(1,x1-x0),200/Math.max(1,y1-y0)),at=p=>[180+(p.x-(x0+x1)/2)*scale,140+(p.y-(y0+y1)/2)*scale];
 const from=at(projected[0]),to=at(projected[1]),line=(u,v,attr)=>el("line",{x1:u[0],y1:u[1],x2:v[0],y2:v[1],[attr]:""});
 const north=el("text",{x:18,y:22},words.north+" ↑");svg.append(line(from,to,"data-route-line"),north);
 const dx=to[0]-from[0],dy=to[1]-from[1],len=Math.hypot(dx,dy);
 if(len>20){const ux=dx/len,uy=dy/len,tip=[to[0]-9*ux,to[1]-9*uy],
 back=[tip[0]-12*ux,tip[1]-12*uy];svg.append(el("path",{d:`M ${back[0]-5*uy} ${back[1]+5*ux} L ${tip[0]} ${tip[1]} L ${back[0]+5*uy} ${back[1]-5*ux}`,"data-route-arrow":""}))}
 const obs=projected.find(p=>p.observer);if(obs)svg.append(line(at(obs),to,"data-observation-line"));
 // Markers keep their exact projected coordinates. Only the short labels move.
 const markerRects=[],labels=[];
 const box=(text,x,y)=>{let b;try{b=text.getBBox()}catch{}const w=15*text.textContent.length,left=text.getAttribute("text-anchor")==="end"?x-w:x;
  return b?.width>0&&b?.height>0?{l:b.x,r:b.x+b.width,t:b.y,b:b.y+b.height}:{l:left,r:left+w,t:y-15,b:y+5}};
 for(const point of projected){const[x,y]=at(point),r=point.k.startsWith("A")||point.k.startsWith("B")?7:5;
 const attrs={cx:x,cy:y,r,"data-route-marker":point.k};if(point.k.startsWith("B"))attrs["data-route-end"]="";
 const marker=el("circle",attrs);marker.append(el("title",{},point.k+": "+(point.p.label||coordinateText(point.p.lat,point.p.lon))));
 svg.append(marker);markerRects.push({l:x-r-1,r:x+r+1,t:y-r-1,b:y+r+1});
 const label=el("text",{x:x+11,y:y-8,"data-route-label":point.k},point.k);svg.append(label);
 let rect=box(label,x+11,y-8);
 if(rect.r>358){label.setAttribute("x",x-11);label.setAttribute("text-anchor","end");rect=box(label,x-11,y-8)}
 labels.push({label,x,y,rect})}
 const offsets=spreadLabelRows(labels.map(q=>q.rect),{obstacles:[...markerRects,box(north,18,22)],bounds:{l:2,r:358,t:2,b:278}});
 labels.forEach(({label,x,y,rect},i)=>{const dy=offsets[i];
  if(dy===null){label.setAttribute("visibility","hidden");return}
  if(dy){label.setAttribute("y",y-8+dy);const nearY=Math.max(rect.t+dy,Math.min(y,rect.b+dy)),nearX=Math.max(rect.l,Math.min(x,rect.r));
   svg.insertBefore(line([x,y],[nearX,nearY],"data-route-label-guide"),svg.querySelector("[data-route-marker]"))}
 })
}
export function bindCoordinateRoutes(root=document){return[...root.querySelectorAll("[data-coordinate-route]:not([data-route-bound])")].map(box=>{
 box.dataset.routeBound="";const spec=JSON.parse(box.dataset.coordinateRoute),w=spec.words,places=spec.places,catalog=places.filter(p=>spec.landmarks.includes(p.id)),
 $=s=>box.querySelector(s),aInput=$("[data-route-start]"),bInput=$("[data-route-end]"),cInput=$("[data-route-observer]"),radius=$("[data-route-radius]"),
 status=$("[data-route-status]"),summary=$("[data-route-summary]"),result=$("[data-route-result]"),svg=$("[data-route-map]"),list=$("[data-route-landmarks]"),
 pick=$("[data-route-pick]"),observation=$("[data-route-observation]"),landmarkStatus=$("[data-route-landmark-status]");
 let current=null,observer=null;
 const error=e=>{status.textContent=w[e.message]||w.degenerate};
 const label=p=>p.label||coordinateText(p.lat,p.lon);
 const desc=(title,a,b)=>{if(distanceMeters(a,b)<.001)return title+": 0.0 m / "+w.unknown;try{return title+": "+meters(distanceMeters(a,b))+" / "+direction(referenceBearing(a,b),w)}catch{return title+": "+meters(distanceMeters(a,b))+" / "+w.unknown}};
 const clear=()=>{current=null;observer=null;result.hidden=true;summary.textContent="";svg.replaceChildren();list.replaceChildren();pick.replaceChildren(new Option(w.none,""));landmarkStatus.textContent="";pick.disabled=true;observation.textContent=""};
 const observe=()=>{observation.textContent="";if(!current)return;const{a,b,hits}=current;
 if(observer){const lines=[label(observer),desc(w.to_end,observer,b),desc(w.from_end,b,observer)];try{const m=referenceOffset(a,b,observer);
 lines.push(w.offset+": "+meters(m.cross_m)+" / "+w[Math.abs(m.cross_m)<.001?"on":m.cross_m>0?"left":"right"]+" / "+w[m.position])}catch{lines.push(w.offset+": "+w.unknown)}
 observation.textContent=lines.join("\n")}
 draw(svg,a,b,hits,observer,w)};
 const show=()=>{clear();status.textContent="";try{const a=resolveReferencePoint(aInput.value,places),b=resolveReferencePoint(bInput.value,places),route=referenceLine(a,b),
 hits=corridorLandmarks(a,b,catalog,Number(radius.value));current={a,b,hits};result.hidden=false;
 summary.textContent="A: "+label(a)+"\nB: "+label(b)+"\n"+w.forward+": "+meters(route.distance_m)+" / "+direction(route.bearing,w)+"\n"+w.reverse+": "+direction(route.reverse,w);
 landmarkStatus.textContent=!Number(radius.value)?w.none:!catalog.length?w.no_catalog:!hits.length?w.no_match:"";
 for(const p of hits){const i=hits.indexOf(p)+1,li=document.createElement("li");li.textContent=label(p)+" ("+meters(p.cross_m)+")";list.append(li);pick.add(new Option(i+". "+label(p),p.id))}
 pick.disabled=!hits.length;observe()}catch(e){error(e)}};
 const resetInput=()=>{clear();status.textContent=""};
 aInput.addEventListener("input",resetInput);bInput.addEventListener("input",resetInput);radius.addEventListener("change",show);
 $("[data-route-show]").addEventListener("click",show);$("[data-route-swap]").addEventListener("click",()=>{[aInput.value,bInput.value]=[bInput.value,aInput.value];show()});
 for(const input of[aInput,bInput])input.addEventListener("keydown",e=>{if(e.key==="Enter"&&!e.isComposing){e.preventDefault();show()}});
 pick.addEventListener("change",()=>{observer=current?.hits.find(p=>p.id===pick.value)||null;cInput.value=observer?label(observer):"";status.textContent="";observe()});
 $("[data-route-observe]").addEventListener("click",()=>{observer=null;pick.value="";status.textContent="";try{observer=resolveReferencePoint(cInput.value,places)}catch(e){error(e)}observe()});
 $("[data-route-clear]").addEventListener("click",()=>{observer=null;cInput.value="";pick.value="";status.textContent="";observe()});
 cInput.addEventListener("input",()=>{observer=null;pick.value="";observe()});
 show();return box})}
if(typeof document!=="undefined")bindCoordinateRoutes();
"""
