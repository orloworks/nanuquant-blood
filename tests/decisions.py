"""Exact cross-target checks, including both checked-accumulator fallback causes."""

import json
import math
import random
import struct
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path("dist").resolve()))
import nanuquant_blood as nq


def reference(xs, threshold):
    if all(x == xs[0] for x in xs):
        return None
    total = sum(map(Fraction, xs))
    if not threshold:
        return (total > 0) - (total < 0)
    mean = total / len(xs)
    if (mean < 0) != (threshold < 0):
        return -1 if mean < 0 else 1
    variance = sum((Fraction(x) - mean) ** 2 for x in xs) / (len(xs) - 1)
    delta = 252 * mean**2 / variance - Fraction(threshold) ** 2
    return ((delta > 0) - (delta < 0)) * (-1 if mean < 0 else 1)


corpus = json.loads(Path("tests/fixtures/risk_diagnostics_v1.json").read_text())
cases = []
for c in corpus["sharpe"] + corpus["decision_edges"]:
    for e in c["decisions"]:
        t = struct.unpack(">d", bytes.fromhex(e["threshold_bits"]))[0]
        cases.append((c["returns"], t, None))

rng = random.Random(322)
for _ in range(160):
    # Matched opposite pairs stress both low and high limb comparisons.
    exponent = rng.randint(-1022, 989)
    group = [
        math.ldexp(rng.uniform(1, 1.99), exponent + rng.randint(0, 31))
        for _ in range(16)
    ]
    for residual in (-1, 0, 1):
        xs = group + [-x for x in group] + [math.ldexp(residual, exponent - 52)]
        rng.shuffle(xs)
        cases.append((xs, 0.0, 3 if residual == 0 else 1))
    cases.append((group, rng.uniform(-25, 25), 2))
    # One ULP residual, without increasing the exponent spread.
    xs = group + [-x for x in group]
    i = xs.index(min(group))
    xs[i] = math.nextafter(xs[i], math.inf)
    cases.extend([(xs, 0.0, 3), ([-x for x in xs], 0.0, 3)])

# 8192 copies at a 31-bit gap fill a 96-bit bucket. The last term can
# overflow it even when substantial opposite-sign cancellation follows.
for direction in [1, -1]:
    unit = direction * 2.0**31
    for count in [8191, 8192]:
        xs = [float(direction)] + [unit] * count + [-unit] * count
        cases.append((xs, 0.0, 3 if count == 8191 else 1))
cases.extend(
    [
        ([0.0, 1.0, -1.0, 2.0**-31], 0.0, 3),
        ([0.0, 1.0, -1.0, 2.0**-32], 0.0, 1),
        ([math.ulp(0.0), -math.ulp(0.0), -0.0], 0.0, 3),
        ([2.0**-1022, -(2.0**-1022), math.ulp(0.0)], 0.0, 3),
        ([0.0, -0.0], 0.0, 0),
    ]
)

js = """
import fs from 'node:fs';
import assert from 'node:assert/strict';
import api from './dist/node.mjs';
for (const x of [[], [1], [0, NaN], [0, Infinity], [0, -Infinity], [0, null]]) {
  assert.throws(() => api.sharpeRelation(x));
}
assert.throws(() => api.sharpeRelation([1, 2], {threshold:NaN}));
const cases = JSON.parse(fs.readFileSync(0, 'utf8'));
const answers = cases.map(([x,threshold]) => {
  const input = Float64Array.from(x);
  const row = api.sharpeRelation(input, {threshold});
  assert.deepEqual(input, Float64Array.from(x));
  return row;
});
console.log(JSON.stringify(answers));
"""
answers = json.loads(
    subprocess.check_output(
        ["node", "--input-type=module", "-e", js],
        input=json.dumps(cases),
        text=True,
    )
)
for i, ((xs, t, method), wasm) in enumerate(zip(cases, answers, strict=True)):
    expected = reference(xs, t)
    native = nq.sharpe_relation(xs, threshold=t)
    assert native == wasm, (i, native, wasm)
    relation, code = native
    assert (relation if code else None) == expected, (i, native, expected)
    if method is not None:
        assert code == method, (i, code, method)
for x, t in [
    ([], 0.0),
    ([0], 0.0),
    ([0, math.nan], 0.0),
    ([0, None], 0.0),
    ([0, math.inf], 0.0),
    ([1, -1], math.inf),
]:
    try:
        nq.sharpe_relation(x, threshold=t)
    except nq.MetricsError:
        continue
    raise AssertionError((x, t))
print(
    len(cases),
    "native and WASM decisions matched rational comparisons and checked fallback",
)
