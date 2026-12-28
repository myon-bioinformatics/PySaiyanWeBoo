// Quiz sessions: one item at a time, immediate grading, staged hints, score and retry.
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
      const submit=item.querySelector("[data-quiz-submit]");submit.hidden=false;submit.disabled=false;submit.textContent=at===order.length-1&&item===card()?"結果":"回答";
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
      out.textContent=ok?"正解":"不正解。正解: "+shown;
      out.hidden=false;item.querySelector("[data-quiz-explain]").hidden=false;
      fields.querySelectorAll("input").forEach(input=>input.disabled=true);
      const submit=item.querySelector("[data-quiz-submit]");
      submit.textContent=at===order.length-1?"結果":"次へ";
      setProgress(set.querySelector("[data-ui-progress]"),answered,order.length);
      item.dispatchEvent(new CustomEvent("ui-quiz-answered",{bubbles:true,detail:{
        id:set.id.slice("ui-quiz-".length),index:cards.indexOf(item),kind,given,correct:ok,model:item.dataset.quizModel||null}}));
    };
    const finish=()=>{
      for(const item of cards)item.hidden=true;
      summary.hidden=false;
      score.textContent=correct+" / "+order.length+" 正解";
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
