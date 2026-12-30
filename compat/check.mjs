import assert from "node:assert/strict";
import { createRequire } from "node:module";
import * as candidate from "nanuquant-ts";
import * as reference from "../ts/dist/index.mjs";

const require = createRequire(import.meta.url);
const cjs = require("nanuquant-ts");
assert.deepEqual(
  Object.keys(candidate).sort(),
  [...Object.keys(reference), "report24"].sort(),
);
const x = Array.from({ length: 4 }, (_, i) =>
  Array.from(
    { length: 504 },
    (_, j) => Math.sin(i + j * (i + 1)) * 0.02 + 0.0001,
  ),
);
const sweep = {
  methods: ["equal_weight", "inverse_volatility"],
  lookbacks: [12, 32, 80],
  frequencies: ["weekly", "monthly"],
  maxWeights: [0.4, 0.7],
  driftThresholds: [0, 0.05],
  ewmaHalfLifes: [63],
  transactionCosts: [0, 5],
};
function compare(actual, expected) {
  if (typeof expected === "number" && Number.isFinite(expected)) {
    assert.ok(
      Math.abs(actual - expected) <= 1e-12 + 1e-9 * Math.abs(expected),
      `${actual} differs from ${expected}`,
    );
  } else if (expected && typeof expected === "object") {
    assert.deepEqual(Object.keys(actual).sort(), Object.keys(expected).sort());
    for (const key of Object.keys(expected))
      compare(actual[key], expected[key]);
  } else assert.deepEqual(actual, expected);
}
import { readFileSync } from "node:fs";
const names = JSON.parse(readFileSync("../../scale24/metrics.json"));
const operations = JSON.parse(readFileSync("../../bindings/operations.json"));
const data = Array.from(
  { length: 10000 },
  (_, i) => 0.0004 + 0.015 * Math.sin(i * 0.75),
);
const keys = names.map((name) =>
  name === "var"
    ? "varMetric"
    : name.replace(/_(.)/g, (_, s) => s.toUpperCase()),
);
const expectedReport = (x) =>
  Object.fromEntries(keys.map((k) => [k, reference[k](x)]));
for (const ext of ["d.ts", "d.mts"]) {
  const original = readFileSync("../ts/dist/index." + ext, "utf8");
  const candidateTypes = readFileSync(
    "node_modules/nanuquant-ts/dist/index." + ext,
    "utf8",
  );
  const cleaned = candidateTypes
    .replace(
      /declare const metrics: \{[\s\S]*?declare function report24[^;]+;\n\n/,
      "",
    )
    .replace(", report24, ", ", ");
  assert.ok(cleaned === original, "original declarations changed: " + ext);
}
const observed = [];
const wasm = globalThis.WebAssembly;
try {
  globalThis.WebAssembly = undefined;
  compare(candidate.report24(data), expectedReport(data));
  compare(candidate.sharpe(data), reference.sharpe(data));
  compare(
    candidate.runPlateauSweep(sweep, x),
    reference.runPlateauSweep(sweep, x),
  );
} finally {
  globalThis.WebAssembly = wasm;
}
const Instance = WebAssembly.Instance;
let calls = 0;
WebAssembly.Instance = class extends Instance {
  get exports() {
    const e = super.exports;
    // A proxy keeps the export arity visible to the ABI checks.
    const observe = (fn, key) => new Proxy(fn, {
      apply(target, self, args) {
        observed.push(key(args));
        return Reflect.apply(target, self, args);
      },
    });
    return {
      ...e,
      nq_report24: observe(e.nq_report24, () => "report24"),
      metrics: observe(e.metrics, args => args[3]),
      nq: observe(e.nq, args => args[4]),
    };
  }
  constructor(...args) {
    super(...args);
    calls++;
  }
};
for (const api of [candidate, cjs]) {
  assert.deepEqual(
    Object.keys(api).sort(),
    [...Object.keys(reference), "report24"].sort(),
  );
  for (const input of [data, new Float64Array(data)]) {
    observed.length = 0;
    compare(api.report24(input), expectedReport(data));
    assert.deepEqual(observed, ["report24"]);
  }
  for (const edge of [
    [0.01],
    [0, 0, 0, 0],
    [0.1, -0.1, 0, 0],
    [0.01, NaN, 0.02, -0.01],
    [-1, 0.01, 0.02, -0.03],
  ])
    compare(api.report24(edge), expectedReport(edge));
  const mutable = new Float64Array([0.03, -0.015, 0.01, -0.01, 0.005]);
  const first = api.report24(mutable);
  mutable[0] = 0.07;
  compare(api.report24(mutable), expectedReport(Array.from(mutable)));
  assert.equal(first.best, 0.03);
  for (const name of names) {
    const key =
      name === "var"
        ? "varMetric"
        : name.replace(/_(.)/g, (_, s) => s.toUpperCase());
    observed.length = 0;
    compare(api[key](data), reference[key](data));
    assert.deepEqual(observed, [operations[name][0]], name);
    for (const edge of [
      [0.01],
      [0, 0],
      [-0.1, 0.1],
      [-1, 0.1],
      [0.01, 0.01],
      [0.01, -0.01, 0, 0.02, -0.05],
    ])
      compare(api[key](edge), reference[key](edge));
  }
  observed.length = 0;
  for (const [key, values, options] of [
    ["sharpe", [0.01, 0.01], {}],
    ["sortino", data, { ddof: 1 }],
    ["varMetric", data, { sigma: 2 }],
  ]) {
    compare(api[key](values, options), reference[key](values, options));
  }
  assert.deepEqual(observed, []);
  for (const options of [
    sweep,
    { ...sweep, gridMode: "sample", maxGridPoints: 11 },
    { ...sweep, methods: ["hrp"] },
  ]) {
    compare(
      api.runPlateauSweep(options, x),
      reference.runPlateauSweep(options, x),
    );
  }
}
assert.equal(calls, 2);
console.log(
  "ESM and CommonJS exports, 24 WASM metrics, fallback, exhaustive, sampled and HRP results passed",
);

// Exercise the sampled planner without materializing a billion configurations.
const large = {
  ...sweep,
  gridMode: "sample",
  maxGridPoints: 2000,
  lookbacks: Array.from({ length: 400 }, (_, i) => i + 5),
  maxWeights: Array.from({ length: 250 }, (_, i) => 0.25 + i / 400),
  driftThresholds: Array.from({ length: 250 }, (_, i) => i / 1000),
  transactionCosts: Array.from({ length: 20 }, (_, i) => i),
};
const sampled = candidate.runPlateauSweep(large, x);
assert.equal(sampled.totalGridPoints, 1002500000);
assert.equal(sampled.grid.length, 2000);
assert.equal(sampled.sampled, true);
compare(sampled, reference.runPlateauSweep(large, x));
console.log("2,000 reproducibly sampled points from 1,002,500,000 matched");

for (const api of [candidate, cjs]) {
  for (const periodsPerYear of [252, 52]) {
    const options = { trainDays: 252, testDays: 63, periodsPerYear };
    const weights = () => [0.25, 0.25, 0.25, 0.25];
    observed.length = 0;
    compare(
      api.runWalkForward(x, weights, options),
      reference.runWalkForward(x, weights, options),
    );
    assert.equal(observed.includes("report24"), periodsPerYear === 252);
  }
}
console.log(
  "Walk-forward reports matched upstream defaults and custom annualization",
);

const frontierArgs = [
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
];
const frontier = reference.generateEfficientFrontier(...frontierArgs);
for (const api of [candidate, cjs]) {
  observed.length = 0;
  compare(api.generateEfficientFrontier(...frontierArgs), frontier);
  assert.ok(observed.includes("report24"));
}
console.log("Efficient frontier metrics and allocations matched upstream");
