import { getConfig } from "./config";
import { packedReport } from "./adapter";
// IMPORTS

const metrics = { /* FUNCTIONS */ };
type Report = Record<keyof typeof metrics, number>;

/** Compute all 24 default daily metrics, preserving the public scalar fallbacks. */
export function report24(returns: number[] | Float64Array): Report {
  const config = getConfig();
  const names = Object.keys(metrics) as (keyof Report)[];
  if (returns.length >= 4 && config.ddof === 1 && config.riskFreeRate === 0 &&
      config.periodsPerYear === 252 && Reflect.get(globalThis,"WebAssembly") && typeof atob === "function") {
    try {
      const result = packedReport(returns);
      if (result) return Object.fromEntries(names.map((name,i)=>[name,result[i]])) as Report;
    } catch(error) {
      if (!(error instanceof RangeError || (error instanceof Error && error.name === "CompileError"))) throw error;
    }
  }
  const data = Array.isArray(returns) ? returns : Array.from(returns);
  return Object.fromEntries(names.map(name=>[name,metrics[name](data)])) as Report;
}
