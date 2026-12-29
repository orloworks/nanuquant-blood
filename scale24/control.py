"""Paired control for the four benchmark metrics served by the separate metrics export."""

import ctypes as c
import hashlib
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import time

root = Path(__file__).resolve().parent
os.chdir(root.parent)
previous = Path(sys.argv[1]).resolve()
manifest = json.loads((root / "environment.json").read_text())
old = json.loads((root / "baseline/environment.json").read_text())
os.sched_setaffinity(0, {manifest["cpu"]})
for folder, meta in [(previous, old), (Path("dist"), manifest)]:
    for file in ("libnanuquant.so", "nanuquant.wasm"):
        assert (
            hashlib.sha256((folder / file).read_bytes()).hexdigest()
            == meta["hashes"]["dist/" + file]
        )
n = 10_000_000
source = Path(".work/scale24/10000000.bin")
assert (
    hashlib.sha256(source.read_bytes()).hexdigest()
    == manifest["inputs"][str(n)]["sha256"]
)
modes = dict(volatility=1, max_drawdown=3, sharpe=4, sortino=5)
names = json.loads((root / "metrics.json").read_text())
ref = json.loads((root / "values.json").read_text())[str(n)]["py_ready"]
warm = 4
rounds = 20
plan = []
for i in range(warm + rounds):
    for j in range(len(modes)):
        key = list(modes)[(i + j) % len(modes)]
        plan.append([key, modes[key], i % 2, ref[names.index(key)]])


def native():
    buf = bytearray(source.read_bytes())
    x = (c.c_double * n).from_buffer(buf)
    z = (c.c_double * 1)()
    kernels = []
    for folder in (previous, Path("dist")):
        fn = c.CDLL(str(folder / "libnanuquant.so")).metrics
        fn.argtypes = [
            c.POINTER(c.c_double),
            c.c_size_t,
            c.c_uint64,
            c.c_uint32,
            c.POINTER(c.c_double),
            c.c_size_t,
        ]
        kernels.append(fn)
    results = []
    for _, mode, first, want in plan:
        pair = [0, 0]
        for idx in (first, 1 - first):
            fn = kernels[idx]
            t = time.perf_counter_ns()
            rc = fn(x, n, n, mode, z, 1)
            pair[idx] = time.perf_counter_ns() - t
            assert rc == 1 and abs(z[0] - want) <= 1e-12 + 1e-9 * abs(want)
        results.append(pair)
    return results


js = """
import fs from 'node:fs';
const {plan,files,source}=JSON.parse(fs.readFileSync(0,'utf8'));
const data=fs.readFileSync(source),n=data.length/8,width=BigInt(n);
const kernels=files.map(path=>{
 const e=new WebAssembly.Instance(new WebAssembly.Module(fs.readFileSync(path))).exports;
 e.__wasm_call_ctors();
 const p=e.blood_alloc(data.length+8,16)>>>0;
 if(!p)throw Error("alloc");
 new Uint8Array(e.memory.buffer,p,data.length).set(data);
 const out=p+data.length;
 return {e,p,out,value:new Float64Array(e.memory.buffer,out,1)};
});
const rows=[];
for(const [,mode,first,want] of plan){
 const pair=[0,0];
 for(const idx of [first,1-first]){
  const {e,p,out,value}=kernels[idx];
  const t=process.hrtime.bigint();
  const rc=e.metrics(p,n,width,mode,out,1);
  pair[idx]=Number(process.hrtime.bigint()-t);
  if(rc!==1||!(Math.abs(value[0]-want)<=1e-12+1e-9*Math.abs(want)))throw Error("mismatch");
 }
 rows.push(pair);
}
console.log(JSON.stringify(rows));
"""


def wasm():
    payload = dict(
        plan=plan,
        files=[str(previous / "nanuquant.wasm"), "dist/nanuquant.wasm"],
        source=str(source),
    )
    return json.loads(
        subprocess.check_output(
            ["node", "--input-type=module", "-e", js],
            input=json.dumps(payload),
            text=True,
        )
    )


result = {}
for target, measure in [("native", native), ("wasm", wasm)]:
    samples = measure()
    result[target] = {}
    for name in modes:
        pairs = [p for (k, *_), p in zip(plan, samples, strict=True) if k == name][
            warm:
        ]
        assert len(pairs) == rounds
        result[target][name] = pairs
        print(
            target,
            name,
            "old/new",
            round(statistics.median(a / b for a, b in pairs), 3),
            flush=True,
        )
(root / "control.json").write_text(json.dumps(result, indent=1) + "\n")
