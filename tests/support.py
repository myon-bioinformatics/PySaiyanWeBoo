"""Helpers the test modules share (a test module imports them as ``from support import ...``; pytest puts this directory on the path)."""
from __future__ import annotations

# 🌱 The environment variables the tests read (everything else is a fixed path: build/… for evidence, .browsertestkit for the CI BTK checkout).
#    ⚙️ = a workflow sets it, so rename both together. Every variable here uses PSWB_.
#    ⚙️ PSWB_BROWSER   platform-matrix.yml, successor-studios.yml (the engine of the matrix row) → integration/pages_browser.py, integration/flutter_browser.py
#    ⚙️ GITHUB_ACTIONS  GitHub itself (CI must have the JUnit importer; locally the test skips)   → test_tooling.py
#    🟢 NODE           by hand: the Node to use instead of the one on PATH (vendor/fleet_check.py node(), like cli_args.run_node) → node26 below
#    🎞️ PSWB_GIFS     by hand: "DIR [--prefix P] [--suffix S] [--timestamp] [--git-commit] [--force]" keeps the demo GIFs → integration/pages_browser.py
#    📸 PSWB_SHOTS    by hand: DIR keeps a screenshot of every cities check                     → integration/worlds_browser.py (its page: city_gallery below)

import json, math, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

try:
    import pytest
except ImportError:  # `python -S -m unittest discover -p test_pages.py -k Class`: no pytest, so only unittest.TestCase classes run
    class _Pytest:
        """Enough of pytest for a module to import: marks become unittest skips or no-ops, pytest-only functions are never collected."""
        def __getattr__(self, name):
            return self
        def __call__(self, *args, **kwargs):
            return args[0] if len(args) == 1 and callable(args[0]) and not kwargs else self
        def skipif(self, condition, *args, reason="", **kwargs):
            return unittest.skipIf(condition, reason)
        def skip(self, reason="", *args, **kwargs):
            return unittest.skip(reason)
    pytest = _Pytest()

ROOT = Path(__file__).resolve().parents[1]

def copy_runtime_sources(destination, source=ROOT):
    """A checkout's complete offline runtime, using the existing wheel layout."""
    shutil.copyfile(source / "pysaiyanweboo.py", destination / "pysaiyanweboo.py")
    for name, origin in (("pswlib", source / "pswlib"),
                         ("ironlib", source / "vendor/ironlib"),
                         ("toon_format", source / "vendor/toon_format")):
        shutil.copytree(origin, destination / name, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))


# Shared by Node and the actual engine lanes; no simulated deflate or speech.
NATIVE_OPAQUE_PROBE = r"""async m=>{
  const codec=m.nativeOpaqueWaveformCodec(),digest=async bytes=>Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",bytes)),
    n=>n.toString(16).padStart(2,"0")).join("");
  const same=(a,b)=>a.length===b.length&&a.every((x,i)=>x===b[i]),utf8=x=>new TextEncoder().encode(JSON.stringify(x)).byteLength;
  let state=0x12345678;const noise=Uint8Array.from({length:68652},()=>{state^=state<<13;state^=state>>>17;state^=state<<5;return state&255});
  const input=Uint8Array.from({length:68652},(_,n)=>n%31),packed=await codec.pack(input),sha=await digest(input);
  const options={expected_source_sha256:sha},storage=packed.storage,row=storage.objects[sha];
  const restored=await codec.restore(storage,options),short=await codec.pack(new Uint8Array([1,2,3])),random=await codec.pack(noise);
  const expectedReceipt={schema:"talkcompress-waveform/1",method:"identity",bytes:input.length,sha256:sha,
    parts:{source:sha},meta:{format:"opaque",sample_width:null,channels:null,sample_rate:null,signed:null,frames:null,period_frames:null},numeric:null};
  const base64=bytes=>{let s="";for(let i=0;i<bytes.length;i+=16384)s+=String.fromCharCode(...bytes.subarray(i,i+16384));return btoa(s)};
  const {body,...meta}=row,transport={schema:storage.schema,receipt_b64:base64(storage.receipt),parts:storage.parts,
    objects:{[sha]:{...meta,b64:base64(body)}}};
  const logical={...storage,receipt:null,objects:{[sha]:{...meta,body:null}}};
  const rejected=[];async function reject(value,opt=options){
    try{await codec.restore(value,opt);rejected.push(false)}catch{rejected.push(true)}
  }
  await reject(storage,{expected_source_sha256:"0".repeat(64)});
  await reject(storage,{expected_source_sha256:sha,start:0,stop:1});
  await reject(storage,{});
  await reject({...storage,receipt:new Uint8Array([...storage.receipt,32])});
  const bad=structuredClone(storage);bad.objects[sha].body[0]^=1;await reject(bad);
  const wrongSize=structuredClone(storage);wrongSize.objects[sha].bytes++;await reject(wrongSize);
  // A rehashed malformed encoded object must still fail; the encoded digest
  // alone cannot prove exactly one valid member with the expected source.
  if(row.encoding==="deflate")for(const wrong of [body.slice(0,-1),new Uint8Array([...body,0]),new Uint8Array([...body,...body]),
    new Uint8Array([...body,0x78,0x9c,3,0,0,0,0,1])]){
    const bad=structuredClone(storage);Object.assign(bad.objects[sha],{body:wrong,stored_bytes:wrong.length,stored_sha256:await digest(wrong)});
    await reject(bad);
  }
  if(row.encoding==="deflate"){
    // Both members decode to the independently expected complete source and
    // fit its declared size. Only strict single-member semantics may refuse.
    const doubleRaw=new Uint8Array([...input,...input]),doubleSha=await digest(doubleRaw),doubleBody=new Uint8Array([...body,...body]);
    const doubleReceipt=new TextEncoder().encode(JSON.stringify({...expectedReceipt,bytes:doubleRaw.length,
      sha256:doubleSha,parts:{source:doubleSha}}));
    await reject({schema:storage.schema,receipt:doubleReceipt,parts:{source:doubleSha},objects:{
      [doubleSha]:{encoding:"deflate",bytes:doubleRaw.length,stored_bytes:doubleBody.length,stored_sha256:await digest(doubleBody),body:doubleBody}
    }},{expected_source_sha256:doubleSha});
  }
  // Direct callers may supply accessors rather than structured-cloned data.
  // A forged short receipt cannot be validated using one size and restored
  // using a different value returned by a subsequent property access.
  const tampered=structuredClone(short.storage),tinySha=short.sourceSha256,tiny=JSON.parse(new TextDecoder().decode(tampered.receipt));
  tiny.bytes=1;tampered.receipt=new TextEncoder().encode(JSON.stringify(tiny));
  let reads=0;Object.defineProperty(tampered.objects[tinySha],"bytes",{enumerable:true,get(){return ++reads<=4?1:3}});
  await reject(tampered,{expected_source_sha256:tinySha});
  class Liar extends Uint8Array {get byteLength(){return 1}}
  const lyingBody=structuredClone(short.storage);lyingBody.objects[tinySha].body=new Liar(lyingBody.objects[tinySha].body);
  lyingBody.objects[tinySha].stored_bytes=1;await reject(lyingBody,{expected_source_sha256:tinySha});
  const lyingReceipt=structuredClone(storage);lyingReceipt.receipt[0]^=1;lyingReceipt.receipt.every=()=>true;
  await reject(lyingReceipt);
  let oversize=false,lyingOversize=false;try{await codec.pack(new Uint8Array(16*1024*1024))}catch{oversize=true}
  try{await codec.pack(new Liar(16*1024*1024))}catch{lyingOversize=true}
  const transportExact=packed.transportBytes===utf8(transport)&&packed.storedBytes===utf8(logical)+body.byteLength+storage.receipt.byteLength&&
    m.waveformStoredBytes(storage)===packed.storedBytes&&m.waveformStoredBytes(random.storage)===random.storedBytes;
  const badSizes=[];
  function badSize(wrong){try{m.waveformStoredBytes(wrong);badSizes.push(false)}catch{badSizes.push(true)}}
  const tooFew=structuredClone(storage);tooFew.objects[sha].stored_bytes--;badSize(tooFew);
  const tooMany=structuredClone(storage);tooMany.objects[sha].bytes=16*1024*1024+1;badSize(tooMany);
  const extraObject=structuredClone(storage);extraObject.objects["f".repeat(64)]={...extraObject.objects[sha]};badSize(extraObject);
  badSize({...storage,parts:{source:"not a SHA"}});
  badSize({...storage,parts:[sha]});
  badSize({...storage,receipt:new Uint8Array(8193)});
  const lyingSize=structuredClone(storage);lyingSize.objects[sha].body=new Liar(lyingSize.objects[sha].body);
  lyingSize.objects[sha].stored_bytes=1;badSize(lyingSize);
  const surplusField=structuredClone(storage);surplusField.objects[sha].untrusted="x";badSize(surplusField);
  const impossibleRaw=structuredClone(short.storage);impossibleRaw.objects[short.sourceSha256].bytes=4;badSize(impossibleRaw);
  const duplicateRoles={...storage,parts:{source:sha,also:sha}};
  const sameObjects=m.waveformStoredBytes(duplicateRoles)>m.waveformStoredBytes(storage);
  const overflowRoles=structuredClone(duplicateRoles);Object.assign(overflowRoles.objects[sha],{encoding:"deflate",bytes:9*1024*1024,stored_bytes:8,body:new Uint8Array(8)});
  badSize(overflowRoles);
  return {compressed:row.encoding==="deflate",size:packed.storedBytes,identity:packed.identityStoredBytes,
    exact:same(restored.raw,input)&&restored.source_sha256_verified&&restored.encoded_sha256_verified,
    receipt:new TextDecoder().decode(storage.receipt)===JSON.stringify(expectedReceipt),
    rawFallback:short.storage.objects[short.sourceSha256].encoding==="raw"&&random.storage.objects[random.sourceSha256].encoding==="raw",
    transportExact,oversize,lyingOversize,rejected,badSizes,sameObjects};
}"""


# Shared real Pylab input; browser probes must not import another test suite.
PYLAB_RUNTIME = 'https://cdn.jsdelivr.net/pyodide/v314.0.8/full/'
PYLAB_RENDERER = ROOT / 'build/browser-modules/plotly.js'
PYLAB_RENDERER_OPTIONS = {'inheritTheme': True, 'layout': {'autosize': True, 'margin': {'t': 48, 'l': 48, 'r': 16, 'b': 40}},
                        'config': {'responsive': True, 'displaylogo': False}}
PYLAB_LAB = '''import json

ticks = 0
definition = ""

def view(*args):
    return json.dumps({"figures": [{"data": [{"type": "scatter", "x": [0], "y": [ticks], "mode": "markers"}],
                                   "layout": {"title": {"text": "Python recovery"}}}],
                       "status": f"tick {ticks}: {definition}", "details": "", "items": [["tank", "Tank"]],
                       "focus": "tank", "knobs": [], "text": definition})

def load(text):
    global ticks, definition
    if text == "invalid":
        raise ValueError("initial definition rejected")
    ticks, definition = 0, text
    return view()

def tick(amount=1):
    global ticks
    ticks += amount
    return view()
'''


if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from scripts.pswb_support import cli_args
from pswlib import sources as sourceslib  # #710: split out of pysaiyanweboo.py

fleet = cli_args.load_vendored("pysaiyanweboo_vendor_fleet_check", ROOT / "vendor/fleet_check.py")
blueprobe = cli_args.load_vendored("pysaiyanweboo_vendor_blueprobe", ROOT / "vendor/blueprobe.py")
makimono_curl = cli_args.load_vendored("pysaiyanweboo_vendor_makimono_curl", ROOT / "vendor/makimono_curl.py")   # 📋 MAKIMONO's curl parser: the oracle for curl.js


def node26() -> str | None:
    """The path of an existing Node 26 or newer, else None: the Node-side tests skip, nothing is installed (the fleet's one lookup: ``$NODE``, then PATH)."""
    return fleet.node()


def pswb_cli(*args, python_options=("-S",), **kwargs):
    """``python -S pysaiyanweboo.py ARGS`` once, through the vendored ``cli_args.run_cli`` (keywords: stdin, cwd, env, timeout).

    The result has ``returncode``, ``stdout`` and ``stderr`` (UTF-8 text; a timeout is ``returncode`` None, not an exception)."""
    return cli_args.run_cli(ROOT / "pysaiyanweboo.py", *args, python_options=python_options, **kwargs)


def node_js(source: str, *argv: str, timeout: float = 60) -> subprocess.CompletedProcess[str]:
    """Run ``source``, an ES module kept as a string in a Python test, in Node 26+; returns the finished process, or raises AssertionError with Node's stderr.

    There are no .js test files: like pysaiyanweboo.py's browser modules, the Node side of a test is Python data. pysaiyanweboo writes the modules beside the
    script under ``./js/``; ``require`` (for the UMD modules: ``require("./js/gif.js")``) and ``REPO`` (this repository, for fixtures) are bound
    first, and ``argv`` follows the script in ``process.argv``."""
    import pysaiyanweboo
    with tempfile.TemporaryDirectory(prefix="pswb-node-") as tmp:
        sourceslib.write_js(tmp)
        script = Path(tmp) / "check.mjs"
        script.write_text('import {createRequire} from "node:module";const require=createRequire(import.meta.url);'
                          f"const REPO={json.dumps(str(ROOT))};\n" + source, encoding="utf-8")
        done = cli_args.run_node(script, *argv, timeout=timeout)
    if done.returncode != 0:
        raise AssertionError(f"node exited with {done.returncode}\n{done.stderr}")
    return done


def node_value(source: str, expression: str, data=None, *, timeout: float = 60):
    """The JSON value of ``expression`` in Node after ``source`` (a module's text, or imports from ``./js/``), with ``data`` bound to ``data``."""
    script = f"{source}\nconst data={json.dumps(data, ensure_ascii=False)};\nconsole.log(JSON.stringify({expression}));"
    return json.loads(node_js(script, timeout=timeout).stdout)


def studio_norm(value):
    """JavaScript cannot tell 1 from 1.0, so integral floats compare as integers."""
    if isinstance(value, float):
        return int(value) if math.isfinite(value) and value.is_integer() and abs(value) < 2 ** 53 else value
    if isinstance(value, (list, tuple)):
        return [studio_norm(v) for v in value]
    if isinstance(value, dict):
        return {k: studio_norm(v) for k, v in value.items()}
    return value


def studio_canon(value, *, allow_nan: bool = False):
    return json.dumps(studio_norm(value), sort_keys=True, ensure_ascii=False, allow_nan=allow_nan)

