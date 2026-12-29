import nq from "../dist/node.mjs";
import * as ts from "../.work/ts/dist/index.mjs";
import assert from "node:assert/strict";
const results = [];
for (const n of [1, 2, 3, 5]) {
  const objective = (w) =>
    w.reduce((s, v, i) => s + (v - ((i + 1) * 2) / (n * (n + 1))) ** 2, 0);
  const args = [
    objective,
    n,
    { minWeight: 0.05, maxWeight: 0.8 },
    { seed: 57 },
  ];
  const expected = ts.optimizeWeights(...args);
  const actual = nq.optimizeWeights(...args);
  results.push({ expected, actual });
}
const result = nq.optimizeWeights(() => NaN, 3);
assert.equal(result.converged, false);
assert.ok(result.nanCount > 0);
const nested = nq.optimizeWeights((w) => nq.volatility(w), 2);
assert.ok(nested.objectiveValue < 1e-6);
console.log(JSON.stringify(results));
