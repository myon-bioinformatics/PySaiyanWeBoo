// Capture strokes through native Canvas and replace an explicitly
// selected range only after the caller's recognizer returns and the user confirms.
// No model or automatic calculation belongs to this input component.
export function bindHandwriting(root,input,recognize,{validate=()=>true,isCurrent=null}={}) {
  const lifetime=new AbortController(), current=()=>!lifetime.signal.aborted&&(!isCurrent||isCurrent());
  const on=(node,event,fn)=>node.addEventListener(event,fn,{signal:lifetime.signal});
  const q=s=>root.querySelector(s), pad=q("[data-hand-pad]"), ctx=pad.getContext("2d",{willReadFrequently:true});
  const target=q("[data-hand-target]"), selection=q("[data-hand-selection]"), draft=q("[data-hand-draft]");
  const status=q("[data-hand-status]"), read=q("[data-hand-read]"), confirm=q("[data-hand-confirm]");
  let range, epoch=0, recognized=-1, pointer, previous, ink=false, tracked=false, beforeStroke=null;
  const snapshot=()=>({text:input.value,start:input.selectionStart,end:input.selectionEnd});
  const setRange=(start,end)=>{
    if(range&&(start!==range.start||end!==range.end)){changed();draft.value="";}
    input.setSelectionRange(start,end);
    range=snapshot();
    selection.textContent=start===end?"挿入位置: "+start:"置換: "+range.text.slice(start,end);
    for(const b of target.children)b.setAttribute("aria-pressed",String(Number(b.dataset.start)>=start&&Number(b.dataset.end)<=end));
  };
  const render=()=>{
    target.replaceChildren();
    let start=0;
    for(const ch of [...input.value].slice(0,128)){
      const a=start,b=a+ch.length;start=b;
      const el=document.createElement("button");
      el.type="button";el.className="ui-button";el.textContent=ch===" "?"␣":ch;
      el.dataset.start=String(a);el.dataset.end=String(b);
      el.setAttribute("aria-label","置換する文字 "+ch+" "+a);
      el.setAttribute("aria-pressed","false");
      el.addEventListener("click",()=>{if(current())setRange(a,b)});
      target.append(el);
    }
    setRange(input.selectionStart,input.selectionEnd);
  };
  const changed=()=>{++epoch;recognized=-1;confirm.disabled=true;status.textContent="";};
  const clear=()=>{changed();ctx.clearRect(0,0,pad.width,pad.height);ink=false;draft.value="";tracked=false;beforeStroke=null;previous=undefined;};
  const point=e=>{const b=pad.getBoundingClientRect();return[(e.clientX-b.left)*pad.width/b.width,(e.clientY-b.top)*pad.height/b.height]};
  function put(a,b){ctx.strokeStyle="#111";ctx.lineWidth=6;ctx.lineCap="round";ctx.lineJoin="round";ctx.beginPath();ctx.moveTo(...a);ctx.lineTo(...b);ctx.stroke();}
  on(pad,"pointerdown", e=>{
    if(!current()||pointer!==undefined||tracked||e.button!==0)return;
    e.preventDefault();if(!range||range.text!==input.value)range=snapshot();changed();draft.value="";
    pointer=e.pointerId;pad.setPointerCapture(pointer);
    const a=point(e);put(a,[a[0]+0.1,a[1]]);ink=true;previous=a;
  });
  on(pad,"pointermove",e=>{
    if(!current()||e.pointerId!==pointer)return;
    const samples=e.getCoalescedEvents?.();
    for(const event of samples?.length?samples:[e]){
      const next=point(event);put(previous,next);previous=next;
    }
  });
  const release=e=>{if(e.pointerId===pointer){pointer=undefined;previous=undefined}};
  on(pad,"pointerup",release);on(pad,"pointercancel",release);on(pad,"lostpointercapture",release);
  // The same stroke capture as a hand.js tool, so trackedHand(hand(strokeTool),{project})
  // feeds tracked points (projected into pad pixels) into this pad with no second
  // stroke store: drop keeps the ink for the existing read/confirm path, and cancel
  // (tracking lost) restores the canvas to before this tentative stroke only.
  const strokeTool={
    grab(p){
      if(!current()||pointer!==undefined||tracked||!p||![p.x,p.y].every(Number.isFinite)
        ||p.x<0||p.y<0||p.x>pad.width||p.y>pad.height)return false;
      beforeStroke={image:ctx.getImageData(0,0,pad.width,pad.height),ink};
      if(!range||range.text!==input.value)range=snapshot();
      changed();draft.value="";tracked=true;
      previous=[p.x,p.y];put(previous,[p.x+0.1,p.y]);ink=true;return true;
    },
    move(p){
      if(!tracked||!current()||!p||![p.x,p.y].every(Number.isFinite))return;
      const next=[p.x,p.y];put(previous,next);previous=next;
    },
    drop(){if(tracked){tracked=false;previous=undefined;beforeStroke=null;}},
    cancel(){
      if(!tracked)return;
      tracked=false;previous=undefined;
      if(beforeStroke){ctx.putImageData(beforeStroke.image,0,0);ink=beforeStroke.ink;beforeStroke=null;}
    },
  };
  on(q("[data-hand-all]"),"click",()=>{if(current())setRange(0,input.value.length)});
  on(q("[data-hand-clear]"),"click",clear);
  on(input,"input",()=>{changed();if(current())render()});
  on(input,"select",()=>{if(current()&&document.activeElement===input){const next=snapshot();if(range&&(next.start!==range.start||next.end!==range.end)){changed();draft.value="";}range=next;selection.textContent=range.start===range.end?"挿入位置: "+range.start:"置換: "+range.text.slice(range.start,range.end);}});
  on(read,"click",async()=>{
    if(!current()||!range||range.text!==input.value){status.textContent="編集対象が変わりました";return}
    if(!ink){status.textContent="手書きしてください";return}
    const mine=++epoch;recognized=-1;confirm.disabled=true;
    const data=ctx.getImageData(0,0,pad.width,pad.height).data;
    const w=pad.width,h=pad.height,mask=new Uint8Array(w*h);
    let x0=w,y0=h,x1=-1,y1=-1;
    for(let i=0;i<mask.length;i++)if(data[4*i+3]>127){mask[i]=1;const x=i%w,y=Math.floor(i/w);x0=Math.min(x0,x);y0=Math.min(y0,y);x1=Math.max(x1,x);y1=Math.max(y1,y);}
    if(x1<x0){status.textContent="手書きしてください";return}
    read.disabled=true;status.textContent="認識中…";
    try{
      const result=await recognize({ink:mask,w,h,box:{x:x0,y:y0,width:x1-x0+1,height:y1-y0+1}});
      if(mine!==epoch||!current()||!range||range.text!==input.value)return;
      draft.value=result.text||"";recognized=mine;
      confirm.disabled=!draft.value;
      status.textContent=draft.value?"認識候補。内容を確認してから確定":"認識できません。書き直してください";
    }catch(error){if(mine===epoch&&current())status.textContent="認識できませんでした";}
    finally{read.disabled=false;}
  });
  on(confirm,"click",()=>{
    if(!current()||recognized!==epoch||!range||range.text!==input.value){status.textContent=isCurrent?"編集対象が変わりました。選び直してください":"式が変わりました。対象を選び直してください";return}
    if(!validate(draft.value)||(input.maxLength>=0&&input.value.length-(range.end-range.start)+draft.value.length>input.maxLength)){status.textContent="認識した文字を確かめてください";return}
    input.setRangeText(draft.value,range.start,range.end,"end");
    input.dispatchEvent(new Event("input",{bubbles:true}));
    clear();render();status.textContent="選択範囲だけ置換しました";
  });
  render();
  // An owner invalidates on layer/track/scene changes even if its text is identical.
  // Closing removes listeners on the external field and invalidates pending recognition.
  const invalidate=()=>{const active=pointer;pointer=undefined;previous=undefined;if(active!==undefined&&pad.hasPointerCapture(active))pad.releasePointerCapture(active);clear()};
  return {strokeTool,invalidate,dispose(){lifetime.abort();invalidate();target.replaceChildren();}};
}
