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
line={saveData:false,effectiveType:"4g"}; gen.warmRuntime();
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
""")
