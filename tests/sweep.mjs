import * as ref from "../.work/ts/dist/index.mjs";
import nq from "../dist/node.mjs";
import fs from "node:fs";
const { x, sweep } = JSON.parse(fs.readFileSync(".work/sweep.json"));
const periods = {
  weekly: 5,
  monthly: 21,
  quarterly: 63,
  semiannual: 126,
  annual: 252,
};
const configs = ref.generateGrid(sweep);
const plans = configs.map((c) => [
  Number(c.allocationMethod === "inverse_volatility"),
  c.minWeight,
  c.maxWeight,
  c.driftThreshold,
  c.lookbackDays,
  periods[c.rebalanceFrequency],
  c.transactionCostBps,
  c.initialCapital,
]);
fs.writeFileSync(".work/plans.json", JSON.stringify(plans));
const target = process.argv[2];
const api =
  target === "release"
    ? await import(
        "../.work/release-check/node_modules/nanuquant-ts/dist/index.mjs"
      )
    : ref;
const structured = target !== "wasm";
const start = performance.now();
const r = structured
  ? api.runPlateauSweep(sweep, x)
  : nq.compute("run_plateau_sweep", x, plans);
const ms = performance.now() - start;
if (structured && (r.failures.length || r.sampled))
  throw Error("incomplete reference");
const values = structured
  ? [
      ...r.grid.flatMap((v) => [v.sharpe, v.maxDD, v.calmar, v.totalReturn]),
      r.grid.indexOf(r.bestPoint),
      r.robustnessScore,
      r.plateauWidth,
      r.smoothness,
      r.worstCaseRatio,
      r.baselineBeatRate,
    ]
  : r;
fs.writeFileSync(".work/" + target + ".sweep", new Float64Array(values));
console.log(JSON.stringify({ ms, rss: process.resourceUsage().maxRSS }));
