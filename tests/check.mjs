import * as ref from "../.work/ts/dist/index.mjs";
import nq from "../dist/node.mjs";
import fs from "node:fs";
const cases = JSON.parse(fs.readFileSync(0, "utf8"));
function compare(c) {
  const { name, x, y, options, alias, args } = c;
  const actual = nq.compute(name, x, y, options);
  if (name === "period_returns") args[1] = y.map((d) => new Date(d * 86400000));
  if (
    name === "compute_rebalance_weights" ||
    name === "run_rebalance_backtest"
  ) {
    const config = {
      allocationMethod: ["equal_weight", "inverse_volatility", "custom"][y[0]],
      minWeight: y[1],
      maxWeight: y[2],
      driftThreshold: y[3],
      lookbackDays: y[4],
      rebalanceFrequency: "weekly",
      transactionCostBps: y[6],
      initialCapital: y[7],
      targetWeights: y[0] === 2 ? y.slice(8, 11) : undefined,
    };
    args.splice(
      0,
      2,
      config,
      name === "compute_rebalance_weights"
        ? {
            returnSeries: x,
            currentWeights: y.slice(-3),
            targetWeights: config.targetWeights,
          }
        : x,
    );
  }
  if (name === "buy_and_hold_returns") {
    const walk = ref.runWalkForward(
      x.map((r) => [0, ...r]),
      () => y,
      { trainDays: 1, minTrainDays: 1, testDays: x[0].length },
    );
    return { actual, expected: walk.stitchedReturns };
  }
  if (
    name === "cash_overlay_backtest" ||
    name === "run_multi_profile_backtest"
  ) {
    args.splice(
      0,
      2,
      x,
      [0.2, 0.3, 0.5],
      y.map(([dayIndex, ...weights]) => ({ dayIndex, weights })),
    );
    if (name === "cash_overlay_backtest") args.push("moderate");
  }
  if (name === "twr_with_diagnostics")
    args.splice(
      0,
      2,
      x.map((value, i) => ({ value, transferAmount: y[i] })),
    );
  if (name === "generate_grid" || name === "run_plateau_sweep") {
    const sweep = {
      methods: ["equal_weight", "inverse_volatility"],
      lookbacks: [7, 10],
      frequencies: ["weekly"],
      maxWeights: [0.5, 0.7],
      driftThresholds: [0.03],
      ewmaHalfLifes: [63],
      transactionCosts: [3],
      initialCapital: 1000,
      maxGridPoints: options.param ?? 2000,
    };
    if (name === "generate_grid")
      return {
        actual,
        expected: ref
          .generateGrid(sweep)
          .map((v) => [
            sweep.methods.indexOf(v.allocationMethod),
            sweep.lookbacks.indexOf(v.lookbackDays),
            0,
            sweep.maxWeights.indexOf(v.maxWeight),
            0,
            0,
            0,
          ]),
      };
    const r = ref.runPlateauSweep(sweep, x);
    return {
      actual,
      expected: [
        ...r.grid.flatMap((v) => [v.sharpe, v.maxDD, v.calmar, v.totalReturn]),
        r.grid.indexOf(r.bestPoint),
        r.robustnessScore,
        r.plateauWidth,
        r.smoothness,
        r.worstCaseRatio,
        r.baselineBeatRate,
      ],
    };
  }
  let expected = args ? ref[alias](...args) : null;
  if (name === "marginal_contribution_to_risk")
    expected = [...expected.mcr, ...expected.pcr, expected.totalRisk];
  if (name === "tilt_allocate" || name.endsWith("_tilt_weights"))
    expected = expected.weights;
  if (name === "cash_overlay")
    expected = [
      expected.overlay,
      expected.inefficacy,
      ["none", "endogenous", "drawdown"].indexOf(expected.trigger),
    ];
  if (name === "optimize_at_target_risk") expected = expected.weights;
  if (name === "generate_efficient_frontier")
    expected = expected.points.map((p) => [p.targetVol, ...p.weights]);
  if (name === "correlation_excess_series")
    expected = expected.map((row) => Object.values(row));
  if (name === "compute_correlation_multipliers")
    expected = expected.corrMultipliers;
  if (name === "compute_rebalance_weights")
    expected = [
      ...expected.baseWeights,
      ...expected.finalWeights,
      expected.maxDrift,
      Number(expected.shouldRebalance),
    ];
  if (name === "run_rebalance_backtest")
    expected = [
      ...expected.portfolioReturns,
      ...expected.portfolioCurve,
      ...expected.buyAndHoldCurve,
      expected.rebalanceCount,
      expected.totalTurnover,
      expected.totalCost,
    ];
  if (name === "cash_overlay_backtest")
    expected = [expected.withOverlayEquity, expected.counterfactualEquity];
  if (name === "run_multi_profile_backtest")
    expected = Object.values(expected).flatMap((v) => [
      v.withOverlayEquity,
      v.counterfactualEquity,
    ]);
  if (name === "twr_with_diagnostics")
    expected = [
      expected.value,
      expected.diagnostics.validPeriods,
      expected.diagnostics.totalPeriods,
      ...expected.diagnostics.skippedPeriods.map((r) => r.index),
    ];
  return { actual, expected };
}
console.log(
  JSON.stringify(
    {
      implemented: Object.keys(nq),
      exports: Object.keys(ref),
      results: cases.map(compare),
    },
    (_, v) => (typeof v === "number" && !Number.isFinite(v) ? String(v) : v),
  ),
);
