"""Check each Blood screen against explicit single-move drawdown paths."""

import itertools
import json
import math
import random
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path("dist").resolve()))
import nanuquant_blood as nq


def reference(values, source, budget):
    scores = []
    for dest in range(source + 1, min(len(values), source + 1 + budget)):
        moved = values.copy()
        moved.insert(dest, moved.pop(source))
        wealth = list(
            itertools.accumulate((1 + x for x in moved), float.__mul__, initial=1.0)
        )
        peak = list(itertools.accumulate(wealth, max))
        dd = [a / b - 1 for a, b in zip(wealth, peak, strict=True)]
        peaks = [i for i, d in enumerate(dd) if d == 0] + [len(dd)]
        scores.extend([min(dd), max(b - a - 1 for a, b in itertools.pairwise(peaks))])
    return scores


corpus = json.loads(Path("tests/fixtures/risk_diagnostics_v1.json").read_text())
cases = []
for c in corpus["search_cases"]:
    cases.append((corpus["replays"][c["replay"]]["returns"], c["source"], c["budget"]))
for sample in itertools.product([-0.5, 0.0, 1.0], repeat=5):
    for i in range(5):
        cases.append((list(sample), i, 11))
rng = random.Random(2026)
for _ in range(80):
    x = [rng.uniform(-0.2, 0.2) for _ in range(rng.randrange(4, 120))]
    cases.append((x, rng.randrange(len(x)), rng.randint(1, 40)))
for x in [math.nextafter(1.0, -math.inf), 1.0, math.nextafter(1.0, math.inf)]:
    cases.append(([-0.5, x, 0.0, 0.0, -0.03125], 1, 4))

js = """
import fs from 'node:fs';
import assert from 'node:assert/strict';
import api from './dist/node.mjs';
for (const [x,moveIndex,maxCandidates] of [
  [[],0,1], [[1,2],-1,1], [[1,2],2,1], [[1,2],0,0], [[1,2],0.5,1], [[1,2],0,1.5],
  [[1,NaN],0,1], [[1,Infinity],0,1], [[1,-1],0,1], [[1e308,1e308],0,1]
]) assert.throws(() => api.moveDrawdowns(x,{moveIndex,maxCandidates}));
const cases = JSON.parse(fs.readFileSync(0,'utf8'));
const scores = cases.map(([x,moveIndex,maxCandidates]) => {
  const data = Float64Array.from(x);
  const row = api.moveDrawdowns(data,{moveIndex,maxCandidates});
  assert.deepEqual(data, Float64Array.from(x));
  return row;
});
console.log(JSON.stringify(scores));
"""
answers = json.loads(
    subprocess.check_output(
        ["node", "--input-type=module", "-e", js],
        input=json.dumps(cases),
        text=True,
    )
)
moves = 0
for case, wasm in zip(cases, answers, strict=True):
    values, source, budget = case
    data = np.array(values)
    data.flags.writeable = False
    native = nq.move_drawdowns(data, move_index=source, max_candidates=budget)
    expected = reference(*case)
    assert expected == native == wasm, (case, expected, native, wasm)
    assert data.tolist() == values
    moves += len(expected) // 2
for x, source, budget in [
    ([], 0, 1),
    ([1, 2], -1, 1),
    ([1, 2], 2, 1),
    ([1, 2], 0, 0),
    ([1, 2], 0.5, 1),
    ([1, 2], 0, 1.5),
    ([1, math.nan], 0, 1),
    ([1, math.inf], 0, 1),
    ([1, -1], 0, 1),
    ([1e308, 1e308], 0, 1),
]:
    try:
        nq.move_drawdowns(x, move_index=source, max_candidates=budget)
    except nq.MetricsError:
        continue
    raise AssertionError((x, source, budget))
print(
    len(cases),
    "searches and",
    moves,
    "moved paths matched direct enumeration on native and WASM",
)
