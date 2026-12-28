/* Optional local entailment judge. Importing this module does not fetch a model. */
import {workerClient} from "./async-task.js";

const TRANSFORMERS = "https://cdn.jsdelivr.net/npm/@huggingface/transformers@3.8.1/dist/transformers.min.js";
const WASM = "https://cdn.jsdelivr.net/npm/onnxruntime-web@1.22.0-dev.20250409-89f8206ba4/dist/";
// The pinned community export has these ONNX files. Their WASM support/accuracy is
// an experiment, not inferred from file presence. Original fp32 remains the reference.
const COMMUNITY = {model: "onnx-community/multilingual-MiniLMv2-L6-mnli-xnli-ONNX", revision: "ca5daf3d11b6c4b3143b1f4602a2edfb64c3ad7e",
    path: "{model}/resolve/{revision}/", subfolder: "onnx"};
const ORIGINAL = {model: "MoritzLaurer/multilingual-MiniLMv2-L6-mnli-xnli", revision: "0a71e92a985b6e1ad1828cf67ce9c459639c1dca",
    path: "{model}/resolve/{revision}/onnx/", subfolder: ""};
const DTYPES = ["fp32","q8","int8","uint8","fp16","q4","bnb4","q4f16"];

export function createNliJudge({dtype = "q8", source = dtype==="fp32"?"original":"community", timeoutMs = 180000} = {}) {
    if (!DTYPES.includes(dtype)) throw new RangeError(`dtype is one of ${DTYPES.join(", ")}`);
    if (source!=="community" && !(source==="original" && dtype==="fp32")) throw new RangeError("unsupported NLI source/dtype");
    let client;
    const ask = async (payload, classify = false) => {
        if (!client || client.closed) client = workerClient(new Worker(import.meta.url, {type: "module"}), {timeoutMs});
        const current = client;
        try {
            return await current.request([...payload, dtype, source, classify]).promise;
        } catch (error) {
            current.close(error);
            throw error;
        }
    };
    return {
        dtype, source,
        async score(question, hypotheses) {
            if (!Object.keys(hypotheses).length) return {};
            return ask([question, hypotheses]);
        },
        // The same model distinguishes entailment, contradiction and neutral for an explicit premise/hypothesis.
        async classify(premise, hypothesis) {
            if (typeof premise !== "string" || !premise.trim() || typeof hypothesis !== "string" || !hypothesis.trim())
                throw new TypeError("premise and hypothesis must be nonempty strings");
            return (await ask([premise, {hypothesis}], true)).hypothesis;
        },
        // 🔥 The weights alone, so the judge can start when the answer model does (local-model.js's judge option).
        async warm() { await ask(["", {}]); },
        close() { client?.close(); },
    };
}

async function loadJudge(dtype, source) {
    const {AutoTokenizer, AutoModelForSequenceClassification, env} = await import(TRANSFORMERS);
    const {model: MODEL, revision: REVISION, path, subfolder} = source==="original"?ORIGINAL:COMMUNITY;
    env.allowLocalModels = false;
    env.remotePathTemplate = path;
    const wasm = env.backends.onnx.wasm;
    wasm.numThreads = 1;
    wasm.wasmPaths = WASM;
    const [tokenizer, model] = await Promise.all([
        AutoTokenizer.from_pretrained(MODEL, {revision: REVISION}),
        AutoModelForSequenceClassification.from_pretrained(MODEL, {revision: REVISION, subfolder, dtype, device: "wasm"}),
    ]);
    const entailment = Object.entries(model.config.id2label).find(([, label]) => label.toLowerCase() === "entailment");
    if (!entailment) throw new Error("The judge has no entailment label");
    const index = Number(entailment[0]);
    const labels = Object.fromEntries(Object.entries(model.config.id2label).map(([id, label]) => [label.toLowerCase(), Number(id)]));
    return async (question, hypotheses, classify = false) => {
        if (classify && !["entailment", "contradiction", "neutral"].every(label => Number.isInteger(labels[label])))
            throw new Error("The judge has no complete NLI labels");
        const pairs = Object.entries(hypotheses);
        const input = tokenizer(pairs.map(() => question), {
            text_pair: pairs.map(([, hypothesis]) => hypothesis),
            padding: true, truncation: !classify, max_length: 256,
        });
        if (classify && input.input_ids.dims.at(-1) > 256) throw new RangeError("NLI pair exceeds 256 tokens");
        const rows = (await model(input)).logits.tolist();
        return Object.fromEntries(pairs.map(([family], row) => {
            const logits = rows[row];
            const max = Math.max(...logits);
            const weights = logits.map(logit => Math.exp(logit - max));
            const total = weights.reduce((sum, weight) => sum + weight, 0);
            const score = classify ? Object.fromEntries(["entailment", "contradiction", "neutral"].map(label => [label, weights[labels[label]] / total])) : weights[index] / total;
            return [family, score];
        }));
    };
}

if (typeof WorkerGlobalScope !== "undefined" && self instanceof WorkerGlobalScope) {
    let judge;
    self.onmessage = async ({data: [id, question, hypotheses, dtype, source, classify]}) => {
        try {
            const score = await (judge ??= loadJudge(dtype, source));   // one worker, one precision: createNliJudge() fixes it
            self.postMessage([id, null, Object.keys(hypotheses).length ? await score(question, hypotheses, classify) : {}]);
        } catch (error) {
            self.postMessage([id, String(error?.message ?? error)]);
        }
    };
}
