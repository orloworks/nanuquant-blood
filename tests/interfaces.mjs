import nq from "../dist/node.mjs";
import * as ref from "../.work/ts/dist/index.mjs";
import assert from "node:assert/strict";
import fs from "node:fs";
const x = Array.from(
  { length: 400 },
  (_, i) => 0.0004 + 0.013 * Math.sin(i * 0.783),
);
const y = x.map((v, i) => 0.002 + 0.01 * Math.cos(i * 0.3));
function close(a, b, key = "") {
  if (typeof b === "number")
    assert.ok(
      Object.is(a, b) || Math.abs(a - b) <= 1e-12 + 1e-9 * Math.abs(b),
      key + " " + a + " " + b,
    );
  else if (b && typeof b === "object") {
    assert.deepEqual(Object.keys(a).sort(), Object.keys(b).sort(), key);
    for (const k of Object.keys(b)) close(a[k], b[k], key + "." + k);
  } else assert.equal(a, b, key);
}
const input = [[x, y], () => [0.3, 0.7], { trainDays: 252, testDays: 40 }];
close(nq.runWalkForward(...input), ref.runWalkForward(...input));
const dates = x.map((_, i) => new Date((18262 + i) * 86400000));
const table = nq.monthlyReturnsMatrix(x, dates),
  original = ref.monthlyReturnsMatrix(x, dates);
close([...table.data], [...original.data]);
assert.equal(
  nq.count(x, (v) => v > 0),
  ref.count(x, (v) => v > 0),
);
assert.deepEqual(
  nq.filter(x, (v) => v > 0),
  ref.filter(x, (v) => v > 0),
);
assert.throws(() => nq.validateBenchmarkMatch(x, []));
assert.throws(() => nq.validateMinLength([], 2));
assert.equal(nq.isMissing(null), true);
assert.equal(nq.getAnnualizationFactor(undefined, "W"), 52);
assert.deepEqual(nq.matCreate(3, 2, 4), ref.matCreate(3, 2, 4));
nq.setConfig({ riskFreeRate: 0.04, periodsPerYear: 52 });
close(nq.sharpe(x), nq.compute("sharpe", x, [], { periods: 52, rate: 0.04 }));
nq.resetConfig();
for (const [i, width] of [252, 2520, 100000, 2520, 2520].entries()) {
  const raw = fs.readFileSync(".work/" + i + ".bin");
  const data = new Float64Array(raw.buffer, raw.byteOffset, raw.length / 8);
  const bytes = fs.readFileSync(".work/" + i + ".gold");
  const expected = new Float64Array(
    bytes.buffer,
    bytes.byteOffset,
    bytes.length / 8,
  );
  const answer = nq.batchMetrics(data, width);
  close(answer, expected);
}
assert.throws(() => nq.batchMetrics([1, 2], 3));
console.log("WASM batch and structured APIs passed");
