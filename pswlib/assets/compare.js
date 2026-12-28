/* 🔀 compare_slider_html: the native range moves the cut (--ui-compare on the figure) and says both shares in aria-valuetext; each move sends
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
