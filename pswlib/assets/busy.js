/* ⏳ busy_html and 📊 progress_html (#269 04/05, 投稿 2-04): setBusy and setProgress, and the ui-busy / ui-progress events for pages that do not import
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
