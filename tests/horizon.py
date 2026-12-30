"""Exercise the raw horizon layout against direct products and exact probability weights."""

import itertools
import json
import math
from fractions import Fraction
from pathlib import Path
import subprocess
import sys

import numpy as np

sys.path.insert(0, str(Path("dist").resolve()))
import nanuquant_blood as nq


def oracle(data, h, confidence):
    losses = []
    for start in range(len(data) - h + 1):
        window = data[start : start + h]
        if None not in window:
            loss = (
                1.0
                if -1 in window
                else (-window[0] if h == 1 else 1 - math.prod(1 + x for x in window))
            )
            losses.append((loss, start))
    if not losses:
        return "InsufficientDataError"
    losses.sort(key=lambda pair: -pair[0])
    n = len(losses)
    q = 1 - Fraction(str(confidence))
    count = q * n
    included = losses[: math.ceil(count)]
    total = sum(Fraction(x) * min(count - i, 1) for i, (x, _) in enumerate(included))
    worst, first = losses[0]
    return [
        n,
        len(data) - h + 1 - n,
        float(total / count),
        included[-1][0],
        float(q),
        float(count),
        worst,
        first,
        first + h,
    ]


cases = [
    (x, h, c)
    for x in itertools.product([None, -1, -0.125, 0.25], repeat=5)
    for h, c in [(1, 0.6), (2, 0.95), (3, 0.5), (5, 0.8)]
]
for size in [20, 100, 243, 252, 2520]:
    for c in [0.95, 0.58, 0.99, 0.99999]:
        cases.append(([i / size - 0.5 for i in range(size)], 1, c))
cases.extend([([-1e-20], 1, 0.95), ([1e308, 1e308, -1], 3, 0.95)])
expected = [oracle(*case) for case in cases]
cases.extend([([1e308, 1e308], 2, 0.5), ([-0.999999] * 60, 60, 0.95)])
expected.extend(["MetricsError", "MetricsError"])

js = """
import api from "./dist/node.mjs";
import fs from "node:fs";
const cases = JSON.parse(fs.readFileSync(0, "utf8"));
const rows = cases.map(([data, horizon, confidence]) => {
  const input = Float64Array.from(data, v => v ?? NaN);
  try { return api.horizonRisk(input, {horizon, confidence}); }
  catch (error) { return error.name; }
  finally {
    if(input.some((x,i) => !Object.is(x, data[i] ?? NaN))) throw Error("mutated input");
  }
});
console.log(JSON.stringify(rows));
"""
wasm = json.loads(
    subprocess.check_output(
        ["node", "--input-type=module", "-e", js], input=json.dumps(cases), text=True
    )
)
for (values, h, c), want, result in zip(cases, expected, wasm, strict=True):
    data = np.array(values, dtype=float)
    data.flags.writeable = False
    try:
        native = nq.horizon_risk(data, horizon=h, confidence=c)
    except nq.MetricsError as error:
        native = type(error).__name__
    if isinstance(want, str):
        assert result == native == want
    else:
        for row in [native, result]:
            assert row[:2] == want[:2] and row[7:] == want[7:]
            assert row[3] == want[3] and row[6] == want[6]
            assert row[4] == 1 - c
            np.testing.assert_allclose(row, want, rtol=1e-9, atol=1e-12)
print(len(cases), "horizon cases passed on native and WASM")
