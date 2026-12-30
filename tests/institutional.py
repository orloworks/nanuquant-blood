"""Independent hand cases for the private packed Blood operations on both targets."""

import ctypes as c
import json
import math
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "dist"))
from nanuquant_blood import _bridge, _lib

cases = []


def case(op, x, expected, *, y=(), q=0, p=252, r=0, rc=1):
    cases.append(dict(op=op, x=x, y=y, q=q, p=p, r=r, expected=expected, rc=rc))


case(261, [25, 100, 0.2, 0.1, 0.5], [0.01 / math.sqrt(252)])
case(262, [99, 198], [200], y=[101, 202])
case(263, [10, 14], [13], y=[1, 3])
case(264, [10, 14], [3000], y=[1, 3], q=10, r=1)
case(265, [10, 14], [16, 4, 8, 4, 3000, 4, 16], y=[1, 3, 10, 1, 11, 14, 1])
case(266, [1, 2, 3], [0], q=1)
case(267, [-1, -1, 1, 1], [1, 1, 1, 1, 1, 1, 1, 1, 0], q=2)
case(268, [4, 3, 3, 9], [1, 0.5, 0.5, 1], q=2)
case(269, [4, 3, 3, 9], [math.sqrt(19)], q=2, p=4, y=[0.5, 0.5])
case(270, [1, 2, 3], [0.5], y=[2, 1, 3], q=2, r=1)
case(271, [4, 3, 3, 9], [1.5, 0.5, 0.75], q=2, r=1)
case(272, [0] * 20, [0] * 23, q=2)
case(273, [1] * 24, [0, 1], q=3)
case(
    274,
    [1, 2, 100, 4, 3, 2, 105, 0, 0, 0, 0, 0, 2, 2, 110, 4, 0, 0, 0, 0],
    [798, 210, 1008, 0.008, 1016, 0, 1016, 8 / 1008],
    q=1000,
    rc=3,
)
case(275, [0.1, 0, -0.1], [1, 1, 6], y=[1, 2, 3])
case(269, [1, 2, 3], [], q=2, y=[1, 1], rc=-2)
case(273, [1, 2, 3], [], q=2, rc=-2)

js = """
import fs from 'node:fs';
import {createNanuQuant} from './dist/_blood_bridge/adapter.mjs';
import assert from 'node:assert/strict';
const instance=new WebAssembly.Instance(new WebAssembly.Module(fs.readFileSync('dist/nanuquant.wasm')));
const e=instance.exports;
e.__wasm_call_ctors();
const adapter=createNanuQuant(instance);
const results=JSON.parse(fs.readFileSync(0,'utf8')).map(({op,x,y,p,q,r,expected})=>{
  const ptr=e.blood_alloc(8192,16);
  try {
    const data=new Float64Array(e.memory.buffer,ptr,1024);
    data.fill(NaN);
    data.set(x);data.set(y,256);
    const rc=e.nq(ptr,x.length,ptr+2048,y.length,op,p,q,r,ptr+4096,512);
    const raw=data.slice(512,512+expected.length);
    const layout=op===274 ? {capacity:512,rowWidth:4} : {capacity:512,length:expected.length};
    const result=adapter.compute(x,y,op,p,q,r,layout);
    assert.equal(result.status,rc);
    assert.deepEqual(result.values,raw);
    return [rc,...raw];
  } finally {e.blood_free(ptr,8192)}
});
console.log(JSON.stringify(results));
"""
results = json.loads(
    subprocess.check_output(
        ["node", "--input-type=module", "-e", js],
        input=json.dumps(cases),
        text=True,
        cwd=root,
    )
)
for item, wasm in zip(cases, results, strict=True):
    x, y, expected = item["x"], item["y"], item["expected"]
    assert max(len(x), len(y)) <= 256
    out = (c.c_double * 512)(*([math.nan] * 512))
    rc = _lib.nq(
        (c.c_double * len(x))(*x),
        len(x),
        (c.c_double * len(y))(*y),
        len(y),
        item["op"],
        item["p"],
        item["q"],
        item["r"],
        out,
        512,
    )
    layout = (
        {"capacity": 512, "row_width": 4}
        if item["op"] == 274
        else {"capacity": 512, "length": len(expected)}
    )
    packed = _bridge.compute(x, y, item["op"], item["p"], item["q"], item["r"], layout)
    assert packed["status"] == rc and packed["values"].tolist() == out[: len(expected)]
    for target, values in [("native", [rc, *out[: len(expected)]]), ("wasm", wasm)]:
        assert values[0] == item["rc"], (target, item, values)
        for got, want in zip(values[1:], expected, strict=True):
            assert math.isclose(got, want, abs_tol=1e-12, rel_tol=1e-12), (
                target,
                item,
                values,
            )
print(len(cases), "institutional and ledger cases passed on native and WASM")
