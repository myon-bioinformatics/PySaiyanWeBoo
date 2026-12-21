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
 fetchWasm:async url=>requests.push(url),connection:()=>line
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
const cold=createLocalModel(runtime,{importModule:async url=>{requests.push(url);return {Wllama:Mock};},fetchWasm:async url=>requests.push(url),connection:()=>line});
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
const make=()=>createLocalModel(runtime,{importModule:async()=>({Wllama:Model}),loadTimeoutMs:30});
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
 importModule:()=>importing,loadTimeoutMs:1000,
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
const bad=createLocalModel(runtime,{importModule:async()=>({Wllama:BadModel}),loadTimeoutMs:1000});
await assert.rejects(bad(msgs,show),/original load failure/);
await assert.rejects(bad(msgs,show),/ページを開き直して/);
""")
