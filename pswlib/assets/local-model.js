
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
