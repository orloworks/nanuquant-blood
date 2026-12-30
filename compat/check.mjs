import assert from "node:assert/strict";
import { createRequire } from "node:module";
import * as candidate from "nanuquant-ts";
import * as reference from "../ts/dist/index.mjs";

const require = createRequire(import.meta.url);
const cjs = require("nanuquant-ts");
assert.deepEqual(
  Object.keys(candidate).sort(),
  [...Object.keys(reference), "report24", "pathSensitivity", "horizonRisk", "reverseStressTest", "sharpeDecision", "oosSharpeDecisions", "counterexampleSearch", "strategyFragilityReport", "strategyReplay"].sort(),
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
    .replace(/interface ExecutionScenario [\s\S]*?declare function strategyReplay[^;]+;\n\n/, "")
    .replace(/type (ExecutionScenario|ReplayBar|ReplayComparison|ReplayRun|ReplayState|StrategyReplay|StrategyReplayOptions), /g, "")
    .replace(", strategyReplay, ", ", ")
    .replace(/interface StrategyPositions [\s\S]*?declare function strategyFragilityReport[^;]+;\n\n/, "")
    .replace(/type (FragilityScenario|PositionSummary|StrategyFragilityOptions|StrategyFragilityReport|StrategyPositions|TradingActivity), /g, "")
    .replace(", strategyFragilityReport, ", ", ")
    .replace(/interface CounterexampleOptions [\s\S]*?declare function counterexampleSearch[^;]+;\n\n/, "")
    .replace(/type Counterexample(Options|Result), /g, "")
    .replace(", counterexampleSearch, ", ", ")
    .replace(/type Relation = -1 \| 0 \| 1;[\s\S]*?declare function oosSharpeDecisions[^;]+;\n\n/, "")
    .replace(/type (SharpeDecisionOptions|SharpeDecision|OosSharpeDecisions), /g, "")
    .replace(", sharpeDecision, ", ", ")
    .replace(", oosSharpeDecisions, ", ", ")
    .replace(/interface HorizonRiskOptions [\s\S]*?declare function horizonRisk[^;]+;\n\n/, "")
    .replace(/type HorizonRisk(Options)?, /g, "")
    .replace(", horizonRisk, ", ", ")
    .replace(/interface ReverseStressOptions [\s\S]*?declare function reverseStressTest[^;]+;\n\n/, "")
    .replace(/type (ReverseStressOptions|ReverseStressResult|StressOffset), /g, "")
    .replace(", reverseStressTest, ", ", ")
    .replace(/type PathMetrics = [\s\S]*?declare function pathSensitivity[^;]+;\n\n/, "")
    .replace(/type Path(Episode|Metrics|Sensitivity|Summary), /g, "")
    .replace(", pathSensitivity, ", ", ")
    .replace(", report24, ", ", ");
  assert.ok(cleaned === original, "original declarations changed: " + ext);
}
const observed = [];
const corpus = JSON.parse(readFileSync("../../tests/fixtures/risk_diagnostics_v1.json"));
const camel = (name) => name.replace(/_(.)/g, (_, c) => c.toUpperCase());
function checkReplay(api, accelerated) {
  const { positions } = JSON.parse(readFileSync("../../tests/fixtures/strategy_fragility_v1.json"));
  const repeat = rows => Array(42).fill(rows).flat();
  observed.length = 0;
  const report = api.strategyFragilityReport({
    ...positions, weights: repeat(positions.weights), assetReturns: repeat(positions.assetReturns),
  }, { horizons: [3], stressReturns: Array(80).fill([-0.03, 0.01]).flat(), lossBudget: 0.03 });
  assert.equal(report.positions.sideFlips, 84);
  assert.equal(report.positions.meanNet, 0);
  assert.ok(report.trading.breakEvenExtraBps > 0 && report.trading.breakEvenExtraBps < 10);
  assert.deepEqual(observed, accelerated ?
    [...Array(4).fill(operations.horizon_risk[0]), operations.stress_interval[0]] : []);
  observed.length = 0;
  const path = api.strategyReplay(
    [[-0.06, 0.04], ...Array(251).fill([0.005, 0])],
    () => state => state.drawdown < -0.04 ? [0, 0] : [0.5, -0.5],
    { horizons: [3] },
  );
  assert.equal(path.scenarios[0].changedDecisions, 251);
  assert.deepEqual(observed, accelerated ? Array(3).fill(operations.horizon_risk[0]) : []);
  const sample = corpus.replays[0].returns;
  observed.length = 0;
  const winner = api.counterexampleSearch(sample, { horizons: [10], maxCandidates: 200 });
  assert.deepEqual(winner.move, [25, 225]);
  assert.deepEqual([winner.attempts, winner.accepted, winner.complete], [200, 200, false]);
  assert.deepEqual(winner.comparison.changedMetrics, []);
  assert.equal(observed.filter(v => v === operations.move_drawdowns[0]).length, Number(accelerated));
  observed.length = 0;
  assert.throws(() => api.counterexampleSearch(sample, { horizons: [10], maxCandidates: 0 }), api.MetricsError);
  const near = [0.001, -0.0001, 0.0015, -5e-13, 0.001, -0.00005];
  assert.equal(api.counterexampleSearch(near, { horizons: [2], maxCandidates: 1 }).accepted, 0);
  assert.deepEqual(observed, []);
  for (const c of [...corpus.sharpe, ...corpus.decision_edges]) {
    for (const e of c.decisions) {
      const threshold = Buffer.from(e.threshold_bits, 'hex').readDoubleBE();
      for (const comparison of ['gt', 'gte']) {
        const row = api.sharpeDecision(c.returns, { threshold, comparison });
        assert.equal(row.relation, e.relation);
        assert.equal(row.passed, e[comparison]);
        assert.equal(row.reason, e.relation === null ? "zero_variance" : null);
      }
    }
  }
  const windows = [...corpus.sharpe.map(c => c.returns), [0, 0]];
  observed.length = 0;
  const counts = api.oosSharpeDecisions(windows);
  assert.deepEqual(observed, accelerated ? Array(3).fill(operations.sharpe_relation[0]) : []);
  assert.equal(counts.decisions[0].method, accelerated ? 'blood_sum' : 'exact_sum');
  assert.deepEqual([counts.passedCount, counts.undefinedCount, counts.consistency], [1, 1, 0.25]);
  observed.length = 0;
  const extreme = Array(60).fill([1, -1, 2 ** -60]).flat();
  assert.equal(api.sharpeDecision(extreme).method, 'exact_sum');
  assert.deepEqual(observed, accelerated ? [operations.sharpe_relation[0]] : []);
  observed.length = 0;
  assert.equal(api.oosSharpeDecisions(windows, {threshold: 1, comparison: 'gte'}).passedCount, 1);
  assert.equal(api.sharpeDecision([0, 1]).method, 'exact_sum');
  assert.throws(() => api.sharpeDecision(windows[0], {threshold: Infinity}), api.MetricsError);
  assert.deepEqual(observed, []);
  for (const c of corpus.stress_cases) {
    const [a, b] = [c.baseline, c.stress].map(data => data.map(x => x ?? NaN));
    const r = api.reverseStressTest(a, b, {
      horizon: c.horizon, confidence: c.confidence, lossBudget: c.loss_budget,
    });
    compare(r.interval, c.interval);
    assert.equal(r.firstWeight, r.interval?.[0] ?? null);
  }
  const base = Array(128).fill(-0.04);
  const stress = Array.from({length:150}, (_, i) => i % 25 === 0 ? -0.1 : 0);
  observed.length = 0;
  const result = api.reverseStressTest(base, stress, { horizon: 1, lossBudget: 0.085 });
  assert.deepEqual(observed, accelerated ? [operations.stress_interval[0]] : []);
  compare(result.interval, [15/16, 143/144]);
  observed.length = 0;
  assert.throws(() => api.reverseStressTest(base, stress, { horizon: 1, lossBudget: -1 }), api.MetricsError);
  assert.deepEqual(observed, []);
  for (const test of corpus.horizon_cases) {
    const data = test.returns.map(x => x ?? NaN);
    observed.length = 0;
    const rows = api.horizonRisk(data, { horizons: test.horizons, confidence: test.confidence });
    // On the 252-row examples, only 5 and 10 are eligible. Shorter
    // fixtures stay on the JS implementation even with WASM enabled.
    const expectedCalls = accelerated && data.length === 252 ? 2 : 0;
    assert.deepEqual(observed, Array(expectedCalls).fill(operations.horizon_risk[0]));
    assert.equal(rows.length, test.rows.length);
    for (const [i, row] of rows.entries()) {
      for (const [field, expected] of Object.entries(test.rows[i])) {
        const actual = row[camel(field)];
        if (Number.isInteger(expected)) assert.equal(actual, expected);
        else assert.ok(Math.abs(actual - expected) <= 1e-25 + 1e-12 * Math.abs(expected));
      }
    }
  }
  observed.length = 0;
  const invalid = Array(252).fill(NaN);
  assert.throws(() => api.horizonRisk(invalid, { horizons: [5, 5] }), api.MetricsError);
  assert.deepEqual(observed, []);
  assert.throws(() => api.horizonRisk(invalid, { horizons: [5] }), api.InsufficientDataError);
  assert.throws(() => api.horizonRisk(Array(252).fill(1e308), { horizons: [2] }), api.MetricsError);
  for (const test of corpus.replays) {
    observed.length = 0;
    const result = api.pathSensitivity(test.returns, test.order);
    assert.deepEqual(observed, accelerated ? ["report24", "report24"] : []);
    assert.deepEqual(result.changedMetrics, test.changed_metrics.map(camel));
    for (const side of ["before", "after"]) {
      const path = result[side], expected = test[side];
      const data = side === "before" ? test.returns : test.order.map(i => test.returns[i]);
      compare(path.metrics, expectedReport(data));
      assert.deepEqual(Object.keys(path.metrics), keys);
      assert.equal(path.longestUnderwater, expected.longest_underwater);
      const { depth, ...episode } = expected.deepest;
      compare(path.deepest.depth, depth);
      for (const [name, value] of Object.entries(episode)) {
        assert.equal(path.deepest[camel(name)], value);
      }
    }
  }
  observed.length = 0;
  for (const order of corpus.invalid_orders) {
    assert.throws(() => api.pathSensitivity([-0.5, 1, -0.5, 1], order), api.MetricsError);
  }
  assert.deepEqual(observed, []);
}
const wasm = globalThis.WebAssembly;
try {
  globalThis.WebAssembly = undefined;
  for (const api of [candidate, cjs]) checkReplay(api, false);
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
    [...Object.keys(reference), "report24", "pathSensitivity", "horizonRisk", "reverseStressTest", "sharpeDecision", "oosSharpeDecisions", "counterexampleSearch", "strategyFragilityReport", "strategyReplay"].sort(),
  );
  checkReplay(api, true);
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
