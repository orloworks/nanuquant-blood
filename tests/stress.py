"""Independent mixture oracle using tail membership changes and linear interpolation."""

import itertools
import json
import math
import random
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path("dist").resolve()))
import nanuquant_blood as nq


def oracle(base, stress, budget, confidence):
    q = 1 - Fraction(confidence)
    target = Fraction(budget)
    pool = sorted(
        [(Fraction(v), False) for v in base] + [(Fraction(v), True) for v in stress],
        reverse=True,
    )
    # ES is affine between consecutive weights at which tail membership changes.
    knots = {Fraction(0), Fraction(1)}
    a = b = Fraction(0)
    for _, crisis in pool:
        if crisis:
            b += Fraction(1, len(stress))
        else:
            a += Fraction(1, len(base))
        if a != b:
            w = (q - a) / (b - a)
            if 0 < w < 1:
                knots.add(w)

    def residual(w):
        left, loss = q, Fraction(0)
        for value, crisis in pool:
            take = min(left, w / len(stress) if crisis else (1 - w) / len(base))
            loss += take * value
            left -= take
            if left == 0:
                break
        return loss - target * q

    points = [(w, residual(w)) for w in sorted(knots)]
    hits = [w for w, r in points if r >= 0]
    for (w, r), (v, s) in itertools.pairwise(points):
        if r * s < 0:
            hits.append(w + (v - w) * r / (r - s))
    return [float(min(hits)), float(max(hits))] if hits else [-1.0, -1.0]


rng = random.Random(9375)
cases = []
for case in json.loads(Path("tests/fixtures/risk_diagnostics_v1.json").read_text())[
    "stress_cases"
]:
    if case["horizon"] == 1:
        cases.append(
            (
                [-v for v in case["baseline"]],
                [-v for v in case["stress"]],
                case["loss_budget"],
                case["confidence"],
            )
        )
for _ in range(350):
    x, y = [
        [rng.randint(-3, 8) / 8 for _ in range(rng.randint(1, 11))] for _ in range(2)
    ]
    budget = rng.randrange(9) / 8
    confidence = rng.choice([0.5, 0.95, 0.625, 0.999, math.nextafter(1.0, 0.0), 0.01])
    cases.extend([(x, y, budget, confidence), (y, x, budget, confidence)])
cases.extend(
    [
        ([-1e308, -1e308], [1.0, 0.0], 0.5, 0.25),
        ([0.0], [1.0], math.ulp(0.0), 0.5),
        ([0.5, 0.0], [1.0, -1e308], math.nextafter(0.5, 1), 0.5),
        ([0.0], [1.0], 1e-220, math.nextafter(1.0, 0.0)),
        ([0.75, 0.25], [0.5, 0.5], 0.5, math.ulp(0.0)),
    ]
)

javascript = """
import fs from 'node:fs';
import assert from 'node:assert/strict';
import api from './dist/node.mjs';
for (const args of [
  [[], [0]], [[0], []], [[NaN], [0]], [[0], [Infinity]], [[0], [0], {lossBudget:-1}],
  [[0], [0], {lossBudget:NaN}], [[0], [0], {confidence:0}], [[0], [0], {confidence:1}],
]) assert.throws(() => api.stressInterval(...args));
const cases = JSON.parse(fs.readFileSync(0,'utf8'));
const results = cases.map(([a,b,lossBudget,confidence]) => {
  const inputs = [Float64Array.from(a), Float64Array.from(b)];
  const result = api.stressInterval(...inputs, {lossBudget,confidence});
  if (inputs[0].some((v,i)=>v!==a[i]) || inputs[1].some((v,i)=>v!==b[i])) throw Error('mutation');
  return result;
});
console.log(JSON.stringify(results));
"""
results = json.loads(
    subprocess.check_output(
        ["node", "--input-type=module", "-e", javascript],
        input=json.dumps(cases),
        text=True,
    )
)
for case, wasm in zip(cases, results, strict=True):
    x, y, budget, confidence = case
    expected = oracle(*case)
    native = nq.stress_interval(x, y, loss_budget=budget, confidence=confidence)
    assert expected == native == wasm, (case, expected, native, wasm)
for x, y, options in [
    ([], [0], {}),
    ([0], [], {}),
    ([math.nan], [0], {}),
    ([0], [math.inf], {}),
    ([0], [0], {"loss_budget": -1}),
    ([0], [0], {"loss_budget": math.nan}),
    ([0], [0], {"confidence": 0}),
    ([0], [0], {"confidence": 1}),
]:
    try:
        nq.stress_interval(x, y, **options)
    except (nq.MetricsError, nq.EmptySeriesError):
        continue
    raise AssertionError((x, y, options))
print(
    len(cases), "native and WASM stress intervals match exact, directly weighted tails"
)
