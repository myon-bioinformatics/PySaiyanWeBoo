// Study sessions: native radio groups, explicit grading and wrong-only review.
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
