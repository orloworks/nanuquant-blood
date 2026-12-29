"""Exercise both scalar entry points against an independent sorted oracle."""

from pathlib import Path
import itertools
import json
import math
import random
import subprocess
import sys

sys.path.insert(0, str(Path("dist").resolve()))
import nanuquant_blood as blood

rng = random.Random(20261229)
probs = [0, 0.01, 0.05, 0.25, 0.49, 0.5, 0.75, 0.95, 0.99, 1]
cases = [
    list(x)
    for n in range(1, 7)
    for x in itertools.product([-0.25, 0.0, 0.125], repeat=n)
]
for n in [7, 8, 19, 20, 21, 22, 31, 64, 127, 128, 129, 257, 1024, 4097, 16383]:
    a = [(i - n // 2) / n for i in range(n)]
    cases.extend(
        [
            a,
            a[::-1],
            a[::2] + a[1::2][::-1],
            a[n // 3 :] + a[: n // 3],
            [None if i % 7 == 0 else rng.random() - 0.5 for i in range(n)],
            [rng.choice([-0.125, 0.0, 0.25]) for _ in range(n)],
            [0.0] * n,
            [0.125] * n,
        ]
    )
js = """
import fs from "node:fs";
import api from "./dist/node.mjs";
const {cases,probs}=JSON.parse(fs.readFileSync(0,'utf8'));
const rows=cases.map(x=>{
 const input=Float64Array.from(x,v=>v??NaN);
 const result=probs.map(param=>api.compute('quantile',input,[],{param}));
 result.push(api.compute('tail_ratio',input));
 if(input.some((v,i)=>!Object.is(v,x[i]??NaN)))throw Error("input mutated");
 return result;
});
console.log(JSON.stringify(rows));
"""
wasm = json.loads(
    subprocess.check_output(
        ["node", "--input-type=module", "-e", js],
        text=True,
        input=json.dumps(dict(cases=cases, probs=probs)),
    )
)


def oracle(data, p):
    h = (len(data) - 1) * p
    i = math.floor(h)
    if i == len(data) - 1:
        return data[i]
    return data[i] + (h - i) * (data[i + 1] - data[i])


for a, w in zip(cases, wasm, strict=True):
    data = sorted(x for x in a if x is not None)
    expected = [oracle(data, p) for p in probs]
    lo = oracle(data, 0.05)
    expected.append(abs(oracle(data, 0.95) / lo) if lo else 0.0)
    native = [blood.compute("quantile", a, param=p) for p in probs] + [
        blood.compute("tail_ratio", a)
    ]
    assert native == expected and w == expected, (len(a), expected, native, w)
print(len(cases) * len(expected), "quantile and tail cases passed on native and WASM")
