from support import node_js


def test_nli_judge_starts_lazily_reuses_worker_and_recovers():
    node_js(r"""
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {createNliJudge} from "./js/nli-judge.js";

// Reject moving source revisions in the generated judge module.
const source = readFileSync(new URL("./js/nli-judge.js", import.meta.url), "utf8");
assert.match(source, /COMMUNITY = \{model: "onnx-community\/multilingual-MiniLMv2-L6-mnli-xnli-ONNX", revision: "ca5daf3d11b6c4b3143b1f4602a2edfb64c3ad7e"/);
assert.match(source, /ORIGINAL = \{model: "MoritzLaurer\/multilingual-MiniLMv2-L6-mnli-xnli", revision: "0a71e92a985b6e1ad1828cf67ce9c459639c1dca"/);

const workers = [];
globalThis.Worker = class extends EventTarget {
    constructor(url, options) {
        super();
        assert.match(url, /nli-judge\.js$/);
        assert.equal(options.type, "module");
        workers.push(this);
    }
    postMessage([id, question, hypotheses, dtype, source, classify]) {
        this.sources = [...this.sources ?? [], source];
        this.dtypes = [...this.dtypes ?? [], dtype];
        const response = question === "fail" ? [id, "offline"] : [id, null, classify ? {hypothesis: {entailment:0.9, contradiction:0.05, neutral:0.05}} : Object.keys(hypotheses).length ? {none: 0.7} : {}];
        if (classify) assert.deepEqual(hypotheses, {hypothesis: "The sky is blue"});
        else if (question) assert.deepEqual(hypotheses, {none: "No tool required"});
        this.dispatchEvent(new MessageEvent("message", {data: response}));
    }
    terminate() { this.terminated = true; }
};
const judge = createNliJudge(), hypotheses = {none: "No tool required"};
assert.deepEqual(await judge.score("hello", {}), {});
assert.equal(workers.length, 0);
assert.deepEqual(await judge.score("hello", hypotheses), {none: 0.7});
assert.deepEqual(await judge.score("hello again", hypotheses), {none: 0.7});
assert.equal(workers.length, 1);
assert.deepEqual(await judge.classify("The blue sky is clear", "The sky is blue"), {entailment:0.9, contradiction:0.05, neutral:0.05});
assert.equal(workers.length, 1);
await assert.rejects(judge.classify("", "The sky is blue"), TypeError);
await assert.rejects(judge.score("fail", hypotheses), /offline/);
assert.equal(workers[0].terminated, true);
assert.deepEqual(await judge.score("hello", hypotheses), {none: 0.7});
assert.equal(workers.length, 2);
judge.close();
assert.equal(workers[1].terminated, true);
// 🗜️ q8 by default (the dtype goes with every request); fp32 on request; warm() reads the weights without a question
assert.equal(judge.dtype, "q8");
assert.ok(workers[0].dtypes.every(dtype => dtype === "q8"));
const exact = createNliJudge({dtype: "fp32"});
await exact.warm();
assert.equal(workers.length, 3);
assert.deepEqual(workers[2].dtypes, ["fp32"]);
assert.deepEqual(await exact.score("hello", hypotheses), {none: 0.7});
assert.equal(workers.length, 3);
exact.close();
assert.deepEqual(workers[2].sources, ["original", "original"]);
for(const dtype of ["fp32","q8","uint8","int8","fp16","q4","bnb4","q4f16"]){
    const candidate=createNliJudge({dtype,source:"community"});
    const before=workers.length;assert.equal(candidate.source,"community");
    await candidate.warm();assert.equal(workers.length,before+1);
    assert.deepEqual(workers.at(-1).dtypes,[dtype]);
    assert.deepEqual(workers.at(-1).sources,["community"]);
    candidate.close();
}
assert.throws(() => createNliJudge({dtype:"q2"}), RangeError);
assert.throws(() => createNliJudge({dtype:"q8",source:"original"}), RangeError);
""")


def test_nli_judge_classifies_all_labels_without_changing_routing_scores():
    node_js(r"""
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
const source = readFileSync(new URL("./js/nli-judge.js", import.meta.url), "utf8");
const start = source.indexOf("async function loadJudge(");
const end = source.indexOf("\nif (typeof WorkerGlobalScope", start);
const env = {backends:{onnx:{wasm:{}}}};
let length = 16;
let logits = [0, 2, 1];   // labels intentionally not in conventional order
const mock = {env, AutoTokenizer:{from_pretrained:async()=>()=>({input_ids:{dims:[1,length]}})},
    AutoModelForSequenceClassification:{from_pretrained:async()=>{
        const model = async()=>({logits:{tolist:()=>[logits]}});
        model.config={id2label:{0:"neutral",1:"entailment",2:"contradiction"}};
        return model;
    }}};
const load = new Function("mock","COMMUNITY","ORIGINAL","WASM",
    source.slice(start,end).replace("await import(TRANSFORMERS)","mock") + "\nreturn loadJudge;")
    (mock,{model:"test",revision:"fixed",path:"",subfolder:""},{}, "");
const score = await load("q8","community");
for (const row of [[0,2,1],[3,0,1],[0,1,3]]) {
    logits=row;
    const old = (await score("premise",{h:"hypothesis"})).h;
    const all = (await score("premise",{h:"hypothesis"},true)).h;
    assert.equal(old,all.entailment);
    assert.ok(Math.abs(all.entailment+all.contradiction+all.neutral-1)<1e-12);
    assert.equal(Object.keys(all).reduce((a,b)=>all[a]>all[b]?a:b),["neutral","entailment","contradiction"][row.indexOf(Math.max(...row))]);
}
length = 257;
await assert.rejects(score("premise",{h:"hypothesis"},true), /256 tokens/);
assert.equal(typeof (await score("premise",{h:"hypothesis"})).h,"number");
""")
