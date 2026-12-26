from support import node_js


def test_local_model_warms_only_code_and_loads_weights_on_explicit_generation():
    node_js(r"""
import assert from "node:assert/strict";
import {createLocalModel} from "./js/local-model.js";
const runtime={wllama:"https://runtime.test/",model:"https://weights.test/test.gguf"};
const requests=[],status=[],calls=[];
let line={saveData:true},reject=true;
class Mock {
  constructor(wasm){assert.deepEqual(wasm,{default:"https://runtime.test/wasm/wllama.wasm"});}
  async loadModelFromUrl(url,opts){
    requests.push(url); assert.equal(opts.n_ctx,2048);
    if(reject) throw Error("failed to load");
    opts.progressCallback({loaded:5,total:10});
  }
  async exit(){requests.push("exit");}
  getLoadedContextInfo(){return {n_ctx:2048,n_ctx_train:2048};}
  async createChatCompletion(call){
    calls.push(call);
    if(call.stream)call.onData({choices:[{delta:{content:"answer"}}]});
    else return {choices:[{message:{tool_calls:[{id:"one",function:{name:"safe",arguments:"{}"}}]}}],usage:{completion_tokens:2}};
  }
}
const gen=createLocalModel(runtime,{
 importModule:async url=>{requests.push(url);return {Wllama:Mock};},
 fetchWasm:async url=>requests.push(url),connection:()=>line,memory:()=>8
});
assert.deepEqual(requests,[]);
gen.warmRuntime(); assert.deepEqual(requests,[]);
line={saveData:false,effectiveType:"4g"}; gen.warmRuntime(); gen.warmRuntime();   // the code once, however often a hand comes near
assert.deepEqual(requests,["https://runtime.test/index.js","https://runtime.test/wasm/wllama.wasm"]);
assert.ok(!requests.includes(runtime.model));
const messages=[{role:"user",content:"a question"}],show=(...values)=>status.push(values);
await assert.rejects(gen(messages,show), /failed to load/);
assert.deepEqual(requests.slice(-2),[runtime.model,"exit"]);
reject=false;
const pending=gen(messages,show,97,{list:[{function:{name:"safe"}}],call:async()=>({result:"tool-result"})});
await assert.rejects(gen(messages,show), /生成中/);
const answer=await pending;
assert.deepEqual([answer.output,answer.tokens],["answer",3]);
assert.deepEqual(calls.map(call=>call.max_tokens),[97,97]);
assert.equal(calls[1].tool_choice,"none");
assert.equal(calls[1].messages.at(-1).content,"tool-result");
assert.ok(status.some(([,bar])=>bar?.value===5&&bar.max===10));
const previous=requests.filter(x=>x===runtime.model).length;
await gen(messages,show);
assert.equal(requests.filter(x=>x===runtime.model).length,previous);
// 🔥 warm(): the weights, then one token of the messages (with tools, as a question's first pass); a question meanwhile waits, then answers
const cold=createLocalModel(runtime,{importModule:async url=>{requests.push(url);return {Wllama:Mock};},fetchWasm:async url=>requests.push(url),connection:()=>line,memory:()=>8});
calls.length=0;const before=requests.filter(x=>x===runtime.model).length;
const tools=[{type:"function",function:{name:"safe"}}],warming=cold.warm(messages,show,tools);
assert.strictEqual(cold.warm(messages,show,tools),warming);            // one warm at a time
const asked=cold(messages,show);
await warming;
assert.deepEqual([requests.filter(x=>x===runtime.model).length-before,calls[0].max_tokens,calls[0].tools,calls[0].tool_choice],[1,1,tools,"auto"]);
assert.equal((await asked).output,"answer");
assert.equal(requests.filter(x=>x===runtime.model).length-before,1);   // the question used the weights warm() read
assert.ok(status.some(([text])=>text==="⏳ 🔥 …"));
""")


def test_local_model_initialization_deadline_and_explicit_unload():
    node_js(r"""
import assert from "node:assert/strict";
import {createLocalModel} from "./js/local-model.js";
const runtime={wllama:"https://runtime.test/",model:"https://weights.test/demo.gguf"};
const msgs=[{role:"user",content:"test"}], rows=[];
let unblock, progress, signal, inference=0, exits=0, starts=0;
class Model {
  async loadModelFromUrl(url, opts){
    starts++;
    if(starts!==1)return;
    ({progressCallback:progress,signal}=opts);
    progress({loaded:10,total:10});
    await new Promise(done=>{unblock=done;});
  }
  async exit(){exits++;}
  async createChatCompletion(opts){
    inference++;
    opts.onData?.({choices:[{delta:{content:"ok"}}]});
  }
}
const make=()=>createLocalModel(runtime,{importModule:async()=>({Wllama:Model}),loadTimeoutMs:30,memory:()=>8});
const generate=make(), show=(...row)=>rows.push(row);
const warming=generate.warm(msgs,show), waiting=generate(msgs,show);
await Promise.all([assert.rejects(warming,{name:"TimeoutError"}),
                   assert.rejects(waiting,{name:"TimeoutError"})]);
assert.ok(signal.aborted);
assert.ok(rows.some(([label,gauge])=>label.includes("初期化中")&&!Object.hasOwn(gauge,"value")));
assert.equal(inference,0);
assert.equal(exits,1);
await assert.rejects(generate(msgs,show),/終了待ち/);
const before=rows.length;
progress({loaded:1,total:10});
unblock();
await new Promise(resolve=>setImmediate(resolve));
assert.equal(rows.length,before);
assert.deepEqual([inference,exits],[0,2]);
assert.equal((await generate(msgs,show)).output,"ok");
await generate.unload();
assert.deepEqual([starts,inference,exits],[2,1,3]);
assert.equal((await generate(msgs,show)).output,"ok");
assert.equal(starts,3);

let imported;
const importing=new Promise(resolve=>{imported=resolve;});
let constructed=0;
const cancelled=createLocalModel(runtime,{
 importModule:()=>importing,loadTimeoutMs:1000,memory:()=>8,
});
const loading=cancelled(msgs,show), rejected=assert.rejects(loading,{name:"AbortError"});
await Promise.resolve();  // let it wait for the runtime import
await cancelled.unload();
await rejected;
imported({Wllama:class {constructor(){constructed++}}});
await new Promise(resolve=>setImmediate(resolve));
assert.equal(constructed,0);

class BadModel {
  async loadModelFromUrl(){throw new Error("original load failure")}
  async exit(){throw new Error("cleanup failure")}
}
const bad=createLocalModel(runtime,{importModule:async()=>({Wllama:BadModel}),loadTimeoutMs:1000,memory:()=>8});
await assert.rejects(bad(msgs,show),/original load failure/);
await assert.rejects(bad(msgs,show),/ページを開き直して/);
""")


def test_local_model_memory_guard_context_judge_and_release():
    node_js(r"""
import assert from "node:assert/strict";
import {createLocalModel, deviceMemoryGb} from "./js/local-model.js";
// 🧠 the smaller of deviceMemory and the heap limit; Safari without either remains unobserved
assert.equal(deviceMemoryGb({navigator:{deviceMemory:8},performance:{memory:{jsHeapSizeLimit:2**30}}}),1);
assert.equal(deviceMemoryGb({navigator:{deviceMemory:0.5},performance:{}}),0.5);
assert.equal(deviceMemoryGb({navigator:{userAgent:"Mozilla/5.0 (X11; Linux x86_64)"}}),undefined);
// desktop Chrome: an 8 GB bucket and a heap limit 256 KiB short of 4 GiB read as 4, so the default leanGb (4) loads the full model
const desktop={navigator:{deviceMemory:8},performance:{memory:{jsHeapSizeLimit:4294705152}}};
assert.equal(deviceMemoryGb(desktop),4);
assert.equal(createLocalModel({wllama:"https://runtime.test/",model:"https://weights.test/full.gguf"},{memory:()=>deviceMemoryGb(desktop)}).plan().level,"full");
// a ~2 GiB heap stays lean whatever the bucket; a missing, NaN or negative heap leaves the bucket alone
assert.equal(deviceMemoryGb({navigator:{deviceMemory:8},performance:{memory:{jsHeapSizeLimit:2172649472}}}),2);
for(const jsHeapSizeLimit of [undefined,NaN,Infinity,-1,0])
  assert.equal(deviceMemoryGb({navigator:{deviceMemory:8},performance:{memory:{jsHeapSizeLimit}}}),8);
// A positive heap ceiling is evidence even if nearest-1/8 rounding would yield zero or cross a guard.
for(const bucket of [undefined,8]){
  for(const mib of [32,63,64,960,1023]){
    const memory=()=>deviceMemoryGb({navigator:{deviceMemory:bucket},performance:{memory:{jsHeapSizeLimit:mib*2**20}}});
    assert.ok(memory()>0&&memory()<=mib/1024);
    const plan=createLocalModel({wllama:"https://runtime.test/",model:"https://weights.test/full.gguf"},{memory}).plan();
    assert.equal(plan.level,"none"); assert.equal(plan.model,null);
  }
}
// Do not promote a substantially smaller ceiling to the full-model threshold.
for(const mib of [4032,4095.5]){
  const memory=()=>deviceMemoryGb({navigator:{deviceMemory:8},performance:{memory:{jsHeapSizeLimit:mib*2**20}}});
  assert.equal(createLocalModel({wllama:"https://runtime.test/",model:"https://weights.test/full.gguf"},{memory}).plan().level,"lean");
}

const runtime={wllama:"https://runtime.test/",model:"https://weights.test/full.gguf",lite:"https://weights.test/lite.gguf"};
const msgs=[{role:"user",content:"q"}], show=()=>{};
let events=[];
class Model {
  async loadModelFromUrl(url,{n_ctx}){events.push(["load",url,n_ctx]);await new Promise(r=>setTimeout(r,5));events.push(["loaded"])}
  async exit(){events.push(["exit"])}
  getLoadedContextInfo(){return {n_ctx:1024,n_ctx_train:4096}}
  async createChatCompletion(opts){events.push(["chat",!!opts.tools]);opts.onData?.({choices:[{delta:{content:"ok"}}]})}
}
const judge={warm:async()=>{events.push(["judge"])},close(){events.push(["judge-close"])}};
const page=new EventTarget();
const make=(gb,extra={})=>createLocalModel(extra.runtime??runtime,{importModule:async()=>({Wllama:Model}),fetchWasm:async()=>{},
  memory:()=>gb,judge,page,...extra});
const settle=()=>new Promise(r=>setTimeout(r,20));

// full: the page's weights with its n_ctx, and the judge starts with them
const full=make(8,{nCtx:4096});
assert.deepEqual(full.plan(),{level:"full",gb:8,n_ctx:4096,model:runtime.model});
await full(msgs,show);await settle();
assert.deepEqual(events.slice(0,2),[["judge"],["load",runtime.model,4096]]);
// unload releases the weights and the judge; pagehide does the same
events=[];await full.unload();
assert.deepEqual(events,[["judge-close"],["exit"]]);
await full(msgs,show);events=[];
page.dispatchEvent(new Event("pagehide"));await settle();
assert.deepEqual(events,[["judge-close"],["exit"]]);

// lean: the lighter weights, half the context (🔧 tools stay off), the judge only once the answer model is in
const lean=make(2);events=[];
const tools={list:[{function:{name:"safe"}}],call:async()=>({result:""})};
await lean(msgs,show,64,tools);await settle();
assert.deepEqual(events.slice(0,3),[["load",runtime.lite,2048],["loaded"],["judge"]]);
assert.equal(lean.plan().n_ctx,2048);   // lite keeps nCtx; only the same full weights lose half the context
assert.ok(events.some(([kind,withTools])=>kind==="chat"&&!withTools));
// lean without lighter weights keeps the page's model at half the context
const plain=make(2,{runtime:{wllama:runtime.wllama,model:runtime.model}});
assert.deepEqual(plain.plan(),{level:"lean",gb:2,n_ctx:1024,model:runtime.model});

// none: only the lighter weights, or no answer model at all — the judge alone, and nothing fetched ahead
assert.deepEqual(make(0.5).plan().model,runtime.lite);
const fetched=[];
const refused=createLocalModel({wllama:runtime.wllama,model:runtime.model},{importModule:async url=>{fetched.push(url);return {Wllama:Model}},
  fetchWasm:async url=>fetched.push(url),connection:()=>({effectiveType:"4g"}),memory:()=>0.5,judge,page});
refused.warmRuntime();
assert.deepEqual(fetched,[]);
events=[];
await assert.rejects(refused(msgs,show),{message: /^🧠 0\.5 GB/});   // no leading ⚠️: the caller adds it
await settle();
assert.deepEqual(events,[["judge"]]);
// Missing or invalid estimates never select the full model or concurrent startup.
for(const invalid of [undefined,null,NaN,Infinity,-Infinity,-1,0,"8"]){
  const candidate=make(invalid);events=[];
  assert.deepEqual(candidate.plan(),{level:"none",gb:undefined,n_ctx:2048,model:runtime.lite});
  await candidate(msgs,show);await settle();
  assert.deepEqual(events.slice(0,3),[["load",runtime.lite,2048],["loaded"],["judge"]]);
  await candidate.unload();
  const reads=[];
  const blocked=make(invalid,{runtime:{wllama:runtime.wllama,model:runtime.model},
    importModule:async url=>reads.push(url),fetchWasm:async url=>reads.push(url),
    connection:()=>({effectiveType:"4g"})});
  assert.equal(blocked.plan().model,null);
  events=[];
  blocked.warmRuntime();
  await assert.rejects(blocked(msgs,show),{message: /^🧠 メモリ未観測/});
  await settle();
  assert.deepEqual(reads,[]);
  assert.deepEqual(events,[]);
}
// a judge that cannot start never breaks the answer
const broken=make(8,{judge:{warm:async()=>{throw new Error("offline")},close(){}}});
assert.equal((await broken(msgs,show)).output,"ok");
""")

def test_unmeasured_apple_device_does_not_start_full_model():
    node_js(r"""
import assert from "node:assert/strict";
import {createLocalModel, deviceMemoryGb} from "./js/local-model.js";
const full="https://weights.test/full.gguf", lite="https://weights.test/lite.gguf";
for (const navigator of [
  {userAgent:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"},
  {userAgent:"Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15)",platform:"MacIntel",maxTouchPoints:5},
]) {
  const requests=[];
  const runtime={wllama:"https://runtime.test/",model:full};
  const hooks={
    memory:()=>deviceMemoryGb({navigator,performance:{}}),
    connection:()=>({effectiveType:"4g"}),
    importModule:async url=>{requests.push(url); throw Error("unexpected import")},
    fetchWasm:async url=>requests.push(url),
  };
  const generate=createLocalModel(runtime,hooks);
  assert.deepEqual(generate.plan(),{level:"none",gb:undefined,n_ctx:1024,model:null});   // no lite: fail closed, half context unused
  generate.warmRuntime();
  await assert.rejects(generate.warm([]), {message: /^🧠 メモリ未観測/});
  await assert.rejects(generate([],()=>{}), {message: /^🧠 メモリ未観測/});
  assert.deepEqual(requests,[]);
  assert.equal(createLocalModel({...runtime,lite},hooks).plan().model,lite);
  assert.equal(createLocalModel({...runtime,lite},hooks).plan().n_ctx,2048);
  assert.equal(deviceMemoryGb({navigator:{...navigator,deviceMemory:8},performance:{}}),8);
}
""")


def test_selective_release_and_context_policy():
    node_js(r"""
import assert from "node:assert/strict";
import {createLocalModel, deviceMemoryGb} from "./js/local-model.js";
import {readFileSync} from "node:fs";
const uiLocalModel=readFileSync(new URL("./js/local-model.js", import.meta.url),"utf8");
const runtime={wllama:"https://runtime.test/",model:"https://weights.test/full.gguf",lite:"https://weights.test/lite.gguf"};
const msgs=[{role:"user",content:"test"}],show=()=>{},events=[];
let unblock,stopInference;
class Model {
 async loadModelFromUrl(url,{n_ctx}){events.push(["load",url,n_ctx]);if(unblock===true)await new Promise(r=>{unblock=r})}
 getLoadedContextInfo(){return {n_ctx:8192,n_ctx_train:8192}}
 async createChatCompletion(opts){
  events.push(["chat",!!opts.tools]);
  if(stopInference===true)await new Promise(r=>{stopInference=r});
  opts.onData?.({choices:[{delta:{content:"ok"}}]});
 }
 async exit(){events.push(["exit"])}
}
const judge={warm:async()=>{events.push(["judge"])},close(){events.push(["close"])}};
const tick=()=>new Promise(r=>setImmediate(r));
const make=(gb,opts={})=>createLocalModel(runtime,{memory:()=>gb,judge,importModule:async()=>({Wllama:Model}),page:new EventTarget(),...opts});
const full=make(8,{nCtx:2048});
assert.deepEqual(events,[]);
await full(msgs,show);await tick();
assert.ok(events.some(x=>x[0]==="judge"));
events.length=0;
await full.unload("nli");await full(msgs,show);
assert.deepEqual(events,[["close"],["chat",false]]); // LLM is still resident
events.length=0;
await full.unload("llm");
assert.deepEqual(events,[["exit"]]); // NLI worker is not closed
await assert.rejects(full.unload("bad"),RangeError);
assert.deepEqual(events,[["exit"]]);
await full.unload();assert.deepEqual(events,[["exit"],["close"]]);
for(const nCtx of [0,1,NaN,Infinity,2.5,"2048"])assert.throws(()=>make(8,{nCtx}),RangeError);
assert.equal(make(2,{nCtx:4097}).plan().n_ctx,4097);   // lite keeps nCtx
assert.equal(createLocalModel({wllama:runtime.wllama,model:runtime.model},{memory:()=>2,nCtx:4097}).plan().n_ctx,2048);   // same full weights: half
const lean=make(2,{nCtx:8192});
events.length=0;unblock=true;
const pending=lean(msgs,show,64,{list:[{function:{name:"safe"}}],call:async()=>({result:""})});
await tick();assert.equal(typeof unblock,"function");
await lean.unload("nli");unblock();await pending;await tick();
assert.deepEqual(events,[["load",runtime.lite,8192],["close"],["chat",false]]);
// NLI-only release is allowed during LLM inference; LLM/all still refuse.
events.length=0;stopInference=true;
const active=lean(msgs,show);await tick();
await assert.rejects(lean.unload("llm"),/生成中/);
await assert.rejects(lean.unload(),/生成中/);
await lean.unload("nli");stopInference();await active;
assert.deepEqual(events,[["chat",false],["close"]]);
await lean.unload("llm");
// local-model.js never prefixes ⚠️: chat.js adds it. iOS Safari without deviceMemory stays fail-closed without lite.
assert.equal(/throw new Error\("[^"]*⚠/.test(uiLocalModel),false);
assert.equal(deviceMemoryGb({navigator:{userAgent:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"},performance:{}}),undefined);
// Cancelling full startup with llm target does not close the judge.
events.length=0;unblock=true;
const loading=full(msgs,show),rejected=assert.rejects(loading,{name:"AbortError"});
await tick();await full.unload("llm");await rejected;unblock();await tick();
assert.ok(events.some(x=>x[0]==="judge"));assert.ok(!events.some(x=>x[0]==="close"));
assert.equal(events.filter(x=>x[0]==="exit").length,2);
""")
