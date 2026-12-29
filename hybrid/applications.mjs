import { readFileSync, writeFileSync } from "node:fs";
import assert from "node:assert/strict";
const [target, path, phase] = process.argv.slice(2);
const api = await import(
  target === "upstream"
    ? "../.work/ts/dist/index.mjs"
    : "../.work/release-check/node_modules/nanuquant-ts/dist/index.mjs"
);
assert.equal(typeof api.report24 === "function", target === "hybrid");
const bytes = readFileSync(".work/scale24/100000.bin");
const x = Array.from({ length: 4 }, (_, i) =>
  Array.from(
    new Float64Array(bytes.buffer, bytes.byteOffset + 8 * i * 2520, 2520),
  ),
);
const calls = {
  runWalkForward: () =>
    api.runWalkForward(x, () => [0.25, 0.25, 0.25, 0.25], {
      trainDays: 252,
      testDays: 63,
    }),
  generateEfficientFrontier: () =>
    api.generateEfficientFrontier(
      x,
      {
        maxIterations: 100,
        tolerance: 1e-7,
        initialStep: 0.05,
        restarts: 1,
        seed: 17,
      },
      {
        nPoints: 8,
        covarianceMethod: "sample",
        riskAxis: "volatility",
        minWeight: 0,
        maxWeight: 1,
      },
    ),
};
function compare(a, b) {
  if (typeof a === "number" && !Number.isFinite(a)) assert.equal(String(a), b);
  else if (typeof b === "number")
    assert.ok(
      Math.abs(a - b) <= 1e-12 + 1e-9 * Math.abs(b),
      a + " differs from " + b,
    );
  else if (b && typeof b === "object") {
    assert.deepEqual(Object.keys(a), Object.keys(b));
    for (const k of Object.keys(b)) compare(a[k], b[k]);
  } else assert.equal(a, b);
}
if (phase === "reference") {
  const values = Object.fromEntries(
    Object.entries(calls).map(([k, fn]) => [k, fn()]),
  );
  writeFileSync(
    path,
    JSON.stringify(values, (_, v) =>
      typeof v === "number" && !Number.isFinite(v) ? String(v) : v,
    ),
  );
} else {
  const ref = JSON.parse(readFileSync(path));
  const times = { runWalkForward: [], generateEfficientFrontier: [] };
  for (
    let i = phase === "measure" ? -10 : 0;
    i < (phase === "measure" ? 50 : 1);
    i++
  ) {
    for (const [key, fn] of Object.entries(calls)) {
      const start = process.hrtime.bigint();
      const result = fn();
      const elapsed = Number(process.hrtime.bigint() - start);
      compare(result, ref[key]);
      if (i >= 0) times[key].push(elapsed);
    }
  }
  console.log(JSON.stringify(times));
}
