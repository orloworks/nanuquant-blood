import { sharpeRelation, stressInterval } from "./exact.mjs";
import { createNanuQuant as attachBridge } from "./_blood_bridge/adapter.mjs";
import { Unsupported } from "./_blood_bridge/index.mjs";
import {
  fomcCalendar,
  earningsCalendar,
  fetchEventCalendar,
} from "./calendars.mjs";
import {
  install,
  installIndicators,
  installRandom,
  installStatistics,
  installCash,
  installSimulation,
  installInference,
} from "./helpers.mjs";
import sections from "./report.json" with { type: "json" };
import ops from "./operations.json" with { type: "json" };

function flat(x) {
  if (typeof x === "number") return [[x], 0];
  if (!Array.isArray(x) && !ArrayBuffer.isView(x))
    throw new TypeError("expected a numeric array");
  if (!Array.isArray(x[0]) && !ArrayBuffer.isView(x[0])) return [x, 0];
  const n = x[0].length;
  if (!n || x.some((r) => r.length !== n))
    throw new RangeError("expected rectangular matrix");
  return [x.flatMap((r) => Array.from(r)), n];
}
import constants from "./constants.json" with { type: "json" };
import {
  EmptySeriesError,
  MetricsError,
  InsufficientDataError,
  BenchmarkMismatchError,
} from "./exceptions.mjs";
export { EmptySeriesError };
export class MetricsConfig {
  constructor({
    periodsPerYear = 252,
    riskFreeRate = 0,
    mar = 0,
    ddof = 1,
  } = {}) {
    Object.assign(this, { periodsPerYear, riskFreeRate, mar, ddof });
  }
}
// Null observations have NanuQuant-specific missing-value semantics.
function numeric(values) {
  if (values instanceof Float64Array) return values;
  const result = new Float64Array(values.length);
  for (let i = 0; i < values.length; i++) result[i] = values[i] ?? NaN;
  return result;
}

function rowWidth(op, rate) {
  if ([214, 215, 240].includes(op)) return 4;
  if (op === 164 || op === 258) return 7;
  if (op === 173) return rate >= 2 ? 6 : 5;
  if (op === 178 || (op >= 181 && op <= 184)) return 3;
  if (op >= 228 && op <= 230) return { 228: 6, 229: 5, 230: 2 }[op];
  if (
    (op >= 135 && op <= 138) ||
    [202, 231, 236, 237, 238, 253, 257].includes(op)
  )
    return 1;
  return 0;
}

export function createNanuQuant(bytes) {
  const instance = new WebAssembly.Instance(
    bytes instanceof WebAssembly.Module ? bytes : new WebAssembly.Module(bytes),
  );
  const e = instance.exports;
  e.__wasm_call_ctors();
  const bridge = attachBridge(instance);
  // Single-series calls use one or five fixed slots. Bridge has already
  // checked the export signatures and shares this initialized instance.
  let slot = 0,
    reserved = 0;
  function singleSeries(a, op, periods, param, rate) {
    if (!a.length) throw new EmptySeriesError();
    const count = op === 0 ? 5 : 1;
    const size = 8 * (a.length + count);
    if (!Number.isSafeInteger(size) || size >= 2 ** 31)
      throw new RangeError("too large for wasm32");
    if (size > reserved) {
      if (slot) e.blood_free(slot, reserved);
      reserved = 0;
      slot = e.blood_alloc(size, 16) >>> 0;
      if (!slot) throw new RangeError("allocation failed");
      reserved = size;
    }
    const data = new Float64Array(e.memory.buffer, slot, a.length);
    if (a instanceof Float64Array) data.set(a);
    else for (let i = 0; i < a.length; i++) data[i] = a[i] ?? NaN;
    const end = slot + 8 * a.length;
    const rc =
      op <= 5
        ? e.metrics(slot, a.length, BigInt(a.length), op, end, count)
        : e.nq(slot, a.length, slot, 0, op, periods, param, rate, end, 1);
    if (rc === -1) throw new EmptySeriesError();
    if (rc !== 1) throw new RangeError("invalid scalar arguments");
    const result = new Float64Array(e.memory.buffer, end, count);
    return op === 0 ? result.slice() : result[0];
  }
  const defaults = { periodsPerYear: 252, riskFreeRate: 0, mar: 0, ddof: 1 };
  const config = { ...defaults };
  function compute(name, x, y = [], options = {}) {
    if (!Object.hasOwn(ops, name)) throw new RangeError(name);
    const [op, defaultParam = 0, defaultPeriods = 252] = ops[name];
    let {
      param = defaultParam,
      periods = defaultPeriods,
      rate = ops[name][3] ?? 0,
    } = options;
    if (
      options.periods === undefined &&
      [1, 2, 4, 5, 7, 19, 20, 22, 30, 47, 48, 81, 85, 147].includes(op)
    )
      periods = config.periodsPerYear;
    if (
      options.rate === undefined &&
      [4, 5, 20, 22, 30, 47, 48, 85, 147].includes(op)
    )
      rate = config.riskFreeRate;
    if (op === 67 || op === 107) {
      if (!Number.isSafeInteger(x) || x < 0)
        throw new RangeError("expected nonnegative count");
      if (x === 0) return [];
      x = new Float64Array(x);
    }
    let [a, n] = flat(x);
    if (
      (op <= 5 && periods === 252 && rate === 0 && param === 0) ||
      (op >= 6 && op <= 39)
    )
      return singleSeries(a, op, periods, param, rate);
    let [b, m] = flat(
      (op >= 181 && op <= 188) || op === 225 || op === 227 || op === 235
        ? Array.from(y, (v) =>
            v instanceof Date ? Math.floor(+v / 86400000) : v,
          )
        : y,
    );
    let length = a.length,
      width = 0,
      scalar = true;
    let scratch = 0;
    if (op === 279) {
      if (!a.length) throw new EmptySeriesError("empty series");
      if (n || !Number.isSafeInteger(param) || param < 0 || param >= a.length ||
          !Number.isSafeInteger(periods) || periods <= 0)
        throw new MetricsError("Expected a vector, valid move index and positive budget");
      periods = Math.min(periods, a.length);
      scalar = false;
      length = 2 * Math.min(periods, a.length - param - 1);
    } else if (op === 278) {
      if (n || !Number.isFinite(param)) throw new MetricsError("Expected a return vector and finite threshold");
      a = numeric(a);
      scalar = false;
      length = 2;
    } else if (op === 277) {
      if (n || m || !Number.isFinite(param) || param < 0 || !Number.isFinite(rate) || rate <= 0 || rate >= 1)
        throw new MetricsError("expected two loss vectors, nonnegative budget and confidence in (0,1)");
      a = numeric(a).slice().sort();
      b = numeric(b).slice().sort();
      if (!a.every(Number.isFinite) || !b.every(Number.isFinite))
        throw new MetricsError("stress_interval expects finite losses");
      scalar = false;
      length = 2;
    } else if (op === 276) {
      if (n || !Number.isSafeInteger(param) || !Number.isFinite(rate))
        throw new RangeError("expected a return vector, integer horizon and finite confidence");
      length = 9;
      scalar = false;
    } else if (op === 260) {
      length = Math.max(0, a.length - 1);
      scalar = false;
    } else if (op === 258) {
      if (n !== 7 || !Number.isInteger(param) || param < 0 || param > 1e6)
        throw new RangeError("invalid grid");
      scratch = 7 * param;
    } else if (op === 259) {
      if (!n || m !== 8) throw new RangeError("invalid sweep");
      periods = n;
      scalar = false;
      length = 4 * (b.length / 8) + 6;
      scratch = 4 * (a.length / n) + 4 * n + 16 + 5 * (b.length / 8);
    } else if (op === 255 || op === 256) {
      if (!n || (b.length && m !== a.length / n + 1))
        throw new RangeError("invalid schedule");
      periods = n;
      scalar = false;
      width = n + 1;
      length = width * (op === 255 ? 2 : 6);
      scratch = 12 * n + 2 * (a.length / n) + 32;
    } else if (op === 257) scratch = 3 * a.length + 4;
    else if (op >= 252 && op <= 254) {
      if (!n) throw new RangeError("expected matrix");
      periods = n;
      scalar = false;
      const rows = a.length / n;
      length = op === 252 ? 2 * rows + 2 : n;
      scratch = 4 * rows + 4 * n + 10;
    } else if (op >= 248 && op <= 251) {
      if (!n) throw new RangeError("expected matrix");
      periods = n;
      scalar = false;
      const rows = a.length / n;
      width = op === 250 ? 3 : 0;
      length = { 248: 2, 249: 3, 250: 3 * n, 251: rows }[op];
      scratch = 5 * n + 2 * rows + 4;
    } else if (op === 246 || op === 247) {
      if (
        !n ||
        a.length / n > 4096 ||
        (op === 247 &&
          (!Number.isInteger(param) || param < 2 || param > 100000))
      )
        throw new RangeError("invalid frontier");
      periods = n;
      scalar = false;
      const rows = a.length / n;
      width = op === 247 ? rows + 1 : 0;
      length = op === 247 ? width * param : rows;
      scratch = 24 + 6 * rows + rows ** 2 + a.length + length + 1;
    } else if (op >= 241 && op <= 244) {
      if (!n || b.length !== a.length / n)
        throw new RangeError("incompatible baseline");
      periods = n;
      scalar = false;
      length = b.length;
      scratch = n + length + 10;
    } else if (op === 237) {
      if (!Number.isSafeInteger(param) || param < 1 || param > 1e6)
        throw new RangeError("invalid simulation count");
      scratch = 9 * a.length + param + 4;
    } else if (op === 238) {
      if (n !== 4) throw new RangeError("expected four trade columns");
    } else if (op === 239) {
      scalar = false;
      length = 3;
    } else if (op === 240) scratch = 7 * a.length;
    else if (op === 228) {
      if (n !== 3 || !(param >= 0 && param <= 1e7 && rate >= 0 && rate <= 1e7))
        throw new RangeError("expected event data");
      scratch =
        6 * b.length * Math.min(a.length / 3, Math.floor(param + rate + 1));
    } else if (op === 229 || op === 230 || op === 231) scratch = 5 * a.length;
    else if (op === 233) {
      scalar = false;
      length = 4;
    } else if (op === 235) {
      scalar = false;
      length = 4;
      scratch = 3 * a.length;
    } else if (op === 226) {
      length = 9;
      scalar = false;
    } else if (op >= 219 && op <= 221) {
      scratch = 2 * a.length;
      scalar = false;
    } else if (op >= 222 && op <= 224) {
      if (!n) throw new RangeError("expected candidate matrix");
      periods = n;
      const rows = a.length / n;
      scratch = 10 * rows + 2 * n + 8;
      scalar = false;
      length = { 222: 4, 223: 6, 224: 2 * rows + 2 }[op];
    } else if (op === 214 || op === 215) {
      if (!Number.isSafeInteger(a[0]) || a[0] < 0 || a[0] > 1e7)
        throw new RangeError("invalid window count");
      scratch = 4 * a[0];
    } else if (op === 216) {
      scalar = false;
      length = 6;
    } else if (op === 217 || op === 218) {
      if (!n || a.length / n > 4096)
        throw new RangeError("invalid asset matrix");
      periods = n;
      scalar = false;
      length = a.length / n;
      scratch = 8 * length ** 2 + 10 * length;
    } else if (op >= 200 && op <= 204) {
      if (!n) throw new RangeError("expected matrix");
      const rows = a.length / n;
      if (op === 204 && b.length && m !== rows)
        throw new RangeError("invalid weights");
      periods = n;
      scratch = 3 * rows + n + 1;
      scalar = false;
      length = { 202: n, 203: 2 * rows + 1, 204: n + 1 }[op] ?? rows;
    } else if (op === 207 || op === 208) {
      scalar = false;
      length = op - 205;
    } else if (op >= 190 && op <= 194) {
      if (!Number.isSafeInteger(param) || param < 1 || param > 1e6)
        throw new RangeError("invalid simulation count");
      scalar = false;
      length = {
        190: 2,
        191: 7,
        192: 5,
        193: 3,
        194: param * (a.length + 5) + 5 * (a.length + 1) + 1,
      }[op];
      if (op === 194 && b.length >= 6) {
        if (!Number.isSafeInteger(b[4]) || b[4] < 1)
          throw new RangeError("invalid horizon");
        length = param * (b[4] + 5) + (b.length - 6) * (b[4] + 1) + 1;
      }
      scratch = 10 + a.length * 2 + param + length;
    } else if (
      (op >= 181 && op <= 188) ||
      op === 225 ||
      op === 227 ||
      op === 235
    ) {
      scalar = false;
      if (op === 225) {
        length = 13;
        scratch = 3 * a.length;
      }
      if (op === 227) {
        scalar = true;
        length = 1;
        scratch = 6 * a.length + 4;
      }
      if (op === 185) length = 8;
    } else if (op >= 100 && op <= 114) {
      if (op === 106 || op === 107) n = a.length;
      if (!n) throw new RangeError("expected matrix");
      const rows = a.length / n;
      if (op === 103 && (!m || b.length / m !== n))
        throw new RangeError("incompatible shapes");
      if ((op === 102 || op === 108) && m !== n)
        throw new RangeError("incompatible shapes");
      periods = n;
      width = op === 100 ? rows : op === 103 ? m : n;
      length = op === 103 ? rows * m : op >= 106 ? n * n : a.length;
      if ([104, 105, 108, 113].includes(op)) {
        width = 0;
        length = { 104: Math.min(n, rows), 105: 1, 108: rows, 113: n }[op];
      }
      scalar = op === 105;
    } else if ([139, 141, 142, 143, 144].includes(op)) {
      scalar = false;
      length = { 139: 3, 141: 5, 142: 3, 143: 2, 144: 2 }[op];
    } else if (op >= 150 && op <= 162) {
      scalar = false;
      if (op >= 157 && op <= 160) {
        width = length;
        length *= 3;
      }
    } else if (op === 163) {
      scalar = false;
      length = 10;
    } else if ([172, 175, 177, 180].includes(op)) {
      scalar = false;
      length = { 172: 11, 175: 4, 177: 2, 180: 2 }[op];
    } else if (op === 174 || op === 179) {
      width = op === 174 ? b.length || 512 : a.length;
      scalar = false;
      length = 2 * width;
    } else if (op === 81) {
      scalar = false;
      length = 2;
    } else if (
      (op >= 60 && op <= 73) ||
      (op >= 90 && op <= 99) ||
      (op >= 124 && op <= 126)
    )
      scalar = false;
    else length = 1;
    const cap = Math.max(
      11,
      scratch,
      op >= 181 && op <= 184 ? 3 * a.length : 0,
      op === 180 ? 2 * a.length : 0,
      op === 173 && param <= 1e6 ? (rate >= 2 ? 6 : 5) * Math.floor(param) : 0,
      op === 178 ? 5 * a.length : 0,
      op === 164 ? 7 * a.length : 0,
      op >= 6 && op <= 39 ? 1 : a.length,
      length,
      op === 124 ? 3 * a.length : 0,
      op >= 109 && op <= 114 ? 2 * n * n + n : 0,
    );
    const size = 8 * (cap + a.length + b.length);
    if (!Number.isSafeInteger(size) || size <= 0 || size >= 2 ** 31)
      throw new RangeError("too large for wasm32");
    const stride = rowWidth(op, rate);
    const layout = stride
      ? { capacity: cap, rowWidth: stride }
      : { capacity: cap, length: scalar ? 1 : length };
    const { status: rc, values: result } = bridge.compute(
      numeric(a),
      numeric(b),
      op,
      periods,
      param,
      rate,
      layout,
    );
    if (op === 279 && rc === -4) throw new MetricsError("Cannot resolve drawdown at this wealth scale");
    if (op === 279 && rc === -2) throw new MetricsError("Expected finite simple returns above -1");
    if (op === 278) {
      if (rc === -3) throw new InsufficientDataError(2, a.length, "sharpeRelation");
      if (rc === -2) throw new MetricsError("Sharpe decisions require finite inputs");
      if (rc === 0) return [sharpeRelation(a, param), param ? 2 : 1];
    }
    if (op === 277 && (rc === 0 || rc === 1))
      return stressInterval(a, b, param, rate, rc ? result : undefined) ?? [-1, -1];
    if (op === 276 && rc === -3)
      throw new InsufficientDataError(1, 0, "complete windows of length " + param);
    if (op === 276 && rc === -4)
      throw new MetricsError("Holding-period product overflow or underflow");
    if (rc === -1) throw new EmptySeriesError("empty series");
    if (rc <= 0) throw new RangeError("invalid arguments to " + name);
    if (op === 240) {
      const rows = Array.from(result);
      if (options.rawEpisodes) return rows;
      const keys =
        "mean std min max count median p5 p95 pct_positive skew kurtosis".split(
          " ",
        );
      const stats = {
        episodes: rc - 1,
        unrecovered: rows.filter((v, i) => i % 4 === 2 && Number.isNaN(v))
          .length,
      };
      for (const [j, k] of [
        "depth",
        "time_to_valley",
        "recovery_time",
        "duration",
      ].entries()) {
        const summary = compute(
          "summary_stats",
          rows.filter((_, i) => i % 4 === j),
        );
        stats[k] = Object.fromEntries(keys.map((key, i) => [key, summary[i]]));
      }
      return stats;
    }
    if (op === 230)
      return [0, 1].map((j) =>
        Array.from({ length: rc - 1 }, (_, i) => result[2 * i + j]),
      );
    if (op === 234 && Number.isNaN(result[0])) return null;
    if (op === 132)
      return (
        ["robust", "stable", "moderate", "fragile", "very fragile"][
          result[0]
        ] ?? null
      );
    if (!stride && scalar) return result[0];
    const cols = stride || width;
    if (cols && stride !== 1)
      return Array.from({ length: result.length / cols }, (_, i) =>
        Array.from(result.subarray(i * cols, (i + 1) * cols)),
      );
    const output = new Array(result.length);
    for (let i = 0; i < result.length; i++) output[i] = result[i];
    return output;
  }
  const api = {
    compute,
    ...constants,
    EmptySeriesError,
    MetricsError,
    InsufficientDataError,
    BenchmarkMismatchError,
    MetricsConfig,
  };
  api.optimizeWeights = (
    objective,
    n,
    { minWeight = 0, maxWeight = 1 } = {},
    {
      maxIterations = 500,
      tolerance = 1e-8,
      initialStep = 0.05,
      restarts = 4,
      seed = 42,
    } = {},
  ) => {
    if (!Number.isInteger(n) || n < 1 || n > 4096)
      throw new RangeError("invalid asset count");
    const len = 24 + 6 * n + n * n,
      ptr = e.blood_alloc(len * 8, 16) >>> 0;
    if (!ptr) throw new RangeError("allocation failed");
    // The callback may re-enter WASM and grow memory. Refresh views on return.
    const view = () => new Float64Array(e.memory.buffer, ptr, len);
    try {
      view().fill(0);
      view().set([
        minWeight,
        maxWeight,
        maxIterations,
        tolerance,
        initialStep,
        restarts,
        seed,
      ]);
      for (;;) {
        const rc = e.nq_optimize(BigInt(n), ptr, len);
        if (rc < 0) throw new RangeError("invalid optimizer configuration");
        const state = view(),
          weights = Array.from(state.subarray(24, 24 + n));
        if (rc === 0)
          return {
            weights,
            objectiveValue: state[15],
            converged: !!state[13],
            iterations: state[12],
            nanCount: state[14],
          };
        const value = objective(weights);
        view()[7] = value;
      }
    } finally {
      e.blood_free(ptr, len * 8);
    }
  };
  function report(
    x,
    benchmark,
    {
      periods = config.periodsPerYear,
      rate = config.riskFreeRate,
      confidence = 0.95,
    } = {},
    summary = false,
  ) {
    const cache = new Map();
    function metric(key) {
      let name = key,
        idx;
      if (key === "total_return") name = "comp";
      if (["alpha", "beta"].includes(key)) {
        name = "greeks";
        idx = Number(key === "beta");
      }
      for (const test of ["shapiro_wilk", "jarque_bera"])
        if (key.startsWith(test + "_")) {
          name = test;
          idx = Number(key.endsWith("pvalue"));
        }
      const opts = {
        rate,
        periods: name === "information_ratio" ? 1 : periods,
      };
      if (["var", "cvar"].includes(name)) opts.param = confidence;
      if (!cache.has(name))
        cache.set(
          name,
          compute(
            name,
            x,
            [
              "greeks",
              "information_ratio",
              "treynor_ratio",
              "r_squared",
            ].includes(name)
              ? benchmark
              : [],
            opts,
          ),
        );
      const val = cache.get(name);
      return idx === undefined ? val : val[idx];
    }
    const fields = (names) =>
      Object.fromEntries(names.split(" ").map((k) => [k, metric(k)]));
    if (summary)
      return fields(
        sections.summary + (benchmark ? " alpha beta information_ratio" : ""),
      );
    return Object.fromEntries(
      Object.entries(sections)
        .filter(([g]) => g !== "summary")
        .map(([g, names]) => [
          g,
          g === "benchmark_metrics" && !benchmark ? null : fields(names),
        ]),
    );
  }
  api.metricsSummary = (x, y, opts) => report(x, y, opts, true);
  api.fullMetrics = (x, y, opts) => report(x, y, opts);
  for (const name of Object.keys(ops)) {
    const alias =
      name === "var"
        ? "varMetric"
        : name.replace(/_([a-z])/g, (_, c) => c.toUpperCase());
    api[alias] = (x, y, opts) => {
      if (
        y &&
        typeof y === "object" &&
        !Array.isArray(y) &&
        !ArrayBuffer.isView(y) &&
        opts === undefined
      ) {
        opts = y;
        y = [];
      }
      if (name === "move_drawdowns" && opts)
        return compute(name, x, y, { param: opts.moveIndex ?? opts.param, periods: opts.maxCandidates ?? opts.periods });
      if (name === "sharpe_relation" && opts)
        return compute(name, x, y, { param: opts.threshold ?? opts.param });
      if (name === "stress_interval" && opts)
        return compute(name, x, y, { param: opts.lossBudget ?? opts.param, rate: opts.confidence ?? opts.rate });
      if (name === "horizon_risk" && opts)
        return compute(name, x, y, { param: opts.horizon ?? opts.param, rate: opts.confidence ?? opts.rate });
      if (opts)
        opts = {
          ...opts,
          periods: opts.periods ?? opts.periodsPerYear,
          rate: opts.rate ?? opts.riskFreeRate ?? opts.seed,
          param: opts.param ?? opts.rollingPeriod ?? opts.confidence,
        };
      if (typeof y === "number" && ops[name][0] >= 90 && ops[name][0] <= 99)
        return compute(name, x, [], { ...opts, param: y });
      return compute(name, x, y, opts);
    };
  }
  Object.assign(api, { fomcCalendar, earningsCalendar, fetchEventCalendar });
  api.distribution = (x, dates = [], { compounded = true, bins } = {}) => {
    const result = {};
    for (const label of ["Daily", "Weekly", "Monthly", "Quarterly", "Yearly"]) {
      const values =
        label === "Daily"
          ? Array.from(x)
          : compute(label.toLowerCase() + "_returns", x, dates, {
              param: Number(!compounded),
            }).map((row) => row[2]);
      result[label] = {
        values,
        outliers: compute("iqr_outliers", values),
        ...api.summaryStats(values, { bins }),
      };
    }
    return result;
  };
  install(api, config, defaults);
  installIndicators(api);
  installRandom(api, e);
  installStatistics(api);
  installCash(api);
  installSimulation(api, e);
  installInference(api);
  api.batchMetrics = (values, width = values.length) => batch(values, width);
  api.packedReport = (values) => {
    if (!values.length) throw new EmptySeriesError();
    if (!(values instanceof Float64Array)) {
      for (const v of values) if (typeof v !== "number") return undefined;
    }
    try {
      return bridge.packed("report24", values);
    } catch (error) {
      if (error instanceof Unsupported) return undefined;
      throw error;
    }
  };
  function batch(values, width) {
    if (!values.length) throw new EmptySeriesError();
    if (!Number.isSafeInteger(width) || width <= 0 || values.length % width)
      throw new RangeError("invalid width");
    if (values.length === width) return singleSeries(values, 0);
    const length = 5 * (values.length / width);
    const result = bridge.metrics(numeric(values), width, 0, {
      capacity: length,
      length,
    });
    if (result.status === -1) throw new EmptySeriesError();
    if (result.status !== 1) throw new RangeError("batch failed");
    return result.values;
  }
  return api;
}
