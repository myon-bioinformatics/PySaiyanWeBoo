from support import node_js


def test_nli_judge_starts_lazily_reuses_worker_and_recovers():
    node_js(r"""
import assert from "node:assert/strict";
import {createNliJudge} from "./js/nli-judge.js";

const workers = [];
globalThis.Worker = class extends EventTarget {
    constructor(url, options) {
        super();
        assert.match(url, /nli-judge\.js$/);
        assert.equal(options.type, "module");
        workers.push(this);
    }
    postMessage([id, question, hypotheses]) {
        const response = question === "fail" ? [id, "offline"] : [id, null, {none: 0.7}];
        assert.deepEqual(hypotheses, {none: "No tool required"});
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
await assert.rejects(judge.score("fail", hypotheses), /offline/);
assert.equal(workers[0].terminated, true);
assert.deepEqual(await judge.score("hello", hypotheses), {none: 0.7});
assert.equal(workers.length, 2);
judge.close();
assert.equal(workers[1].terminated, true);
""")
