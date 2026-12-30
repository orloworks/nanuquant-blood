import { getConfig } from "./config";
import { scalar } from "./adapter";

// Synchronous scalar checks also cover nested metric calls such as Calmar.
let checking = false;
export function scalarReference<T>(profile: (x: number[]) => T, data: number[]): T {
  const previous = checking;
  checking = true;
  try { return profile(data); }
  finally { checking = previous; }
}
export function checkingReference(): boolean { return checking; }

interface MetricOptions {
  riskFreeRate?: number | number[];
  periodsPerYear?: number;
  annualize?: boolean;
  ddof?: number;
  excludeZeros?: boolean;
  threshold?: number;
  strict?: boolean;
  confidence?: number;
  sigma?: number;
}
const sensitive = new Set([
  "volatility",
  "sharpe",
  "skewness",
  "kurtosis",
  "var",
  "cvar",
]);

export function bloodMetric(
  name: string,
  x: number[],
  o: MetricOptions = {},
): number | undefined {
  if (
    checking ||
    !x?.length ||
    !o ||
    !Reflect.get(globalThis, "WebAssembly") ||
    typeof atob !== "function"
  )
    return;
  const config = getConfig();
  const periods = o.periodsPerYear ?? config.periodsPerYear;
  if (!Number.isSafeInteger(periods) || periods <= 0) return;
  if ((name === "sharpe" || name === "volatility") && config.ddof !== 1) return;
  if (
    (name === "sharpe" || name === "sortino") &&
    (o.riskFreeRate ?? config.riskFreeRate) !== 0
  )
    return;
  if (
    (o.ddof ?? 0) !== 0 ||
    o.annualize === false ||
    o.strict ||
    (o.sigma ?? 1) !== 1
  )
    return;
  if (
    name === "omega" &&
    ((o.threshold ?? 0) !== 0 || (o.riskFreeRate ?? 0) !== 0)
  )
    return;
  let param: number | undefined;
  if (name === "avg_return" || name === "win_rate")
    param = o.excludeZeros === false ? 0 : 1;
  if (name === "var" || name === "cvar") {
    param = o.confidence ?? 0.95;
    if (!(param > 0 && param < 1)) return;
  }
  let lo = Infinity,
    hi = -Infinity;
  for (let i = 0; i < x.length; i++) {
    const v = x[i];
    if (!Number.isFinite(v)) return;
    if (v < lo) lo = v;
    if (v > hi) hi = v;
  }
  if (
    sensitive.has(name) &&
    hi - lo <= 1e-8 * Math.max(1, Math.abs(lo), Math.abs(hi))
  )
    return;
  if ((name === "cagr" || name === "calmar") && lo <= -1) return;
  try {
    const result = scalar(name, x, periods, param);
    if ((name === "cagr" || name === "calmar") && result < 0) return;
    return result;
  } catch (e) {
    if (
      e instanceof RangeError ||
      (e instanceof Error && e.name === "CompileError")
    )
      return;
    throw e;
  }
}
