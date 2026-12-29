import { getConfig } from "./config";
import type { RebalanceBacktestConfig } from "./portfolio/backtest";
import { scores } from "./adapter";

const periods: Record<string, number> = {
  weekly: 5,
  monthly: 21,
  quarterly: 63,
  semiannual: 126,
  annual: 252,
};

export function bloodSweep(
  configs: RebalanceBacktestConfig[],
  x: number[][],
  extra: number[][],
) {
  if (!Reflect.get(globalThis, "WebAssembly") || typeof atob !== "function")
    return;
  const metrics = getConfig();
  if (
    metrics.ddof !== 1 ||
    metrics.periodsPerYear !== 252 ||
    metrics.riskFreeRate !== 0
  )
    return;
  if (
    !configs.length ||
    configs.length > 100000 ||
    extra.length ||
    x.length < 2
  )
    return;
  const days = x[0].length;
  if (
    x.some(
      (row) =>
        row.length !== days || row.some((v) => !Number.isFinite(v) || v <= -1),
    )
  )
    return;
  const plans = [];
  for (const c of configs) {
    const method = c.allocationMethod;
    const period = periods[c.rebalanceFrequency];
    if (
      (method !== "equal_weight" && method !== "inverse_volatility") ||
      !period ||
      c.tiltMode ||
      c.cashVolThreshold !== undefined ||
      (c.periodsPerYear ?? 252) !== 252 ||
      (c.covarianceDdof ?? 1) !== 1 ||
      !Number.isInteger(c.lookbackDays) ||
      c.lookbackDays < 2 ||
      c.lookbackDays >= days - 1 ||
      !(
        c.initialCapital > 0 &&
        c.transactionCostBps >= 0 &&
        c.driftThreshold >= 0 &&
        c.minWeight >= 0 &&
        c.minWeight * x.length <= 1 &&
        c.maxWeight * x.length >= 1 &&
        c.maxWeight <= 1
      )
    )
      return;
    plans.push([
      Number(method === "inverse_volatility"),
      c.minWeight,
      c.maxWeight,
      c.driftThreshold,
      c.lookbackDays,
      period,
      c.transactionCostBps,
      c.initialCapital,
    ]);
  }
  try {
    const packed = scores(x, plans);
    if (packed.length === 4 * plans.length + 6 && packed.every(Number.isFinite))
      return packed;
  } catch (error) {
    // A host may disable WebAssembly, or a grid may exceed linear memory.
    if (
      !(
        error instanceof RangeError ||
        error instanceof ReferenceError ||
        (error instanceof Error && error.name === "CompileError")
      )
    )
      throw error;
  }
  return undefined;
}
