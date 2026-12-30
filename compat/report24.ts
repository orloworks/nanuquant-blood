import { getConfig } from "./config";
import { packedReport } from "./adapter";
import { checkingReference } from "./metric";
// IMPORTS

const metrics = { /* FUNCTIONS */ };
type Report = Record<keyof typeof metrics, number>;

export function tryReport24(returns: number[] | Float64Array): Report | undefined {
  if (checkingReference()) return undefined;
  const config = getConfig();
  const names = Object.keys(metrics) as (keyof Report)[];
  if (returns.length >= 4 && config.ddof === 1 && config.riskFreeRate === 0 &&
      config.periodsPerYear === 252 && Reflect.get(globalThis,"WebAssembly") && typeof atob === "function") {
    try {
      const result = packedReport(returns);
      if (result) {
        const report = {} as Report;
        for (let i = 0; i < names.length; i++) report[names[i]] = result[i];
        return report;
      }
    } catch(error) {
      if (!(error instanceof RangeError || (error instanceof Error && error.name === "CompileError"))) throw error;
    }
  }
  return undefined;
}

/** Compute all 24 default daily metrics, preserving the public scalar fallbacks. */
export function report24(returns: number[] | Float64Array): Report {
  const packed = tryReport24(returns);
  if (packed) return packed;
  const names = Object.keys(metrics) as (keyof Report)[];
  const data = Array.isArray(returns) ? returns : Array.from(returns);
  return Object.fromEntries(names.map(name=>[name,metrics[name](data)])) as Report;
}
