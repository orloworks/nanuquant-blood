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
export function createNanuQuant(bytes) {
  const e = new WebAssembly.Instance(
    bytes instanceof WebAssembly.Module ? bytes : new WebAssembly.Module(bytes),
  ).exports;
  e.__wasm_call_ctors();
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
    if (op <= 5 && periods === 252 && rate === 0 && param === 0)
      return batch(a, a.length, op)[0];
    const [b, m] = flat(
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
    if (op === 260) {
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
    const ptr = e.blood_alloc(size, 16) >>> 0;
    if (!ptr) throw new RangeError("allocation failed");
    try {
      const mid = ptr + a.length * 8,
        end = mid + b.length * 8;
      function copy(v, d) {
        const dst = new Float64Array(e.memory.buffer, d, v.length);
        if (v instanceof Float64Array) dst.set(v);
        else for (let i = 0; i < v.length; i++) dst[i] = v[i] ?? NaN;
      }
      copy(a, ptr);
      copy(b, mid);
      const rc = e.nq(
        ptr,
        a.length,
        mid,
        b.length,
        op,
        periods,
        param,
        rate,
        end,
        cap,
      );
      if ((op === 214 || op === 215) && rc > 0)
        return Array.from({ length: rc - 1 }, (_, i) =>
          Array.from(new Float64Array(e.memory.buffer, end + i * 32, 4)),
        );
      if (rc > 0 && (op === 237 || op === 238 || op === 253 || op === 257))
        return Array.from(new Float64Array(e.memory.buffer, end, rc - 1));
      if (rc > 0 && op === 240) {
        const rows = Array.from(
          new Float64Array(e.memory.buffer, end, 4 * (rc - 1)),
        );
        if (options.rawEpisodes) return rows;
        const keys =
          "mean std min max count median p5 p95 pct_positive skew kurtosis".split(
            " ",
          );
        const result = {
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
          const stats = compute(
            "summary_stats",
            rows.filter((_, i) => i % 4 === j),
          );
          result[k] = Object.fromEntries(keys.map((k, i) => [k, stats[i]]));
        }
        return result;
      }
      if (rc > 0 && (op === 228 || op === 229)) {
        const w = op === 228 ? 6 : 5;
        return Array.from({ length: rc - 1 }, (_, i) =>
          Array.from(new Float64Array(e.memory.buffer, end + i * w * 8, w)),
        );
      }
      if (rc > 0 && op === 230) {
        const v = new Float64Array(e.memory.buffer, end, 2 * (rc - 1));
        return [0, 1].map((j) =>
          Array.from({ length: rc - 1 }, (_, i) => v[2 * i + j]),
        );
      }
      if (rc > 0 && (op === 231 || op === 236))
        return Array.from(new Float64Array(e.memory.buffer, end, rc - 1));
      if (
        rc === 1 &&
        op === 234 &&
        Number.isNaN(new Float64Array(e.memory.buffer, end, 1)[0])
      )
        return null;
      if (rc === -1) throw new EmptySeriesError("empty series");
      if (((op >= 135 && op <= 138) || op === 202) && rc > 0)
        return Array.from(new Float64Array(e.memory.buffer, end, rc - 1));
      if ((op === 164 || op === 258) && rc > 0)
        return Array.from({ length: rc - 1 }, (_, i) =>
          Array.from(new Float64Array(e.memory.buffer, end + i * 56, 7)),
        );
      if ((op === 173 || op === 178) && rc > 0) {
        const w = op === 173 ? (rate >= 2 ? 6 : 5) : 3;
        return Array.from({ length: rc - 1 }, (_, i) =>
          Array.from(new Float64Array(e.memory.buffer, end + i * w * 8, w)),
        );
      }
      if (op >= 181 && op <= 184 && rc > 0)
        return Array.from({ length: rc - 1 }, (_, i) =>
          Array.from(new Float64Array(e.memory.buffer, end + i * 24, 3)),
        );
      if (rc !== 1) throw new RangeError("invalid arguments to " + name);
      const result = new Float64Array(e.memory.buffer, end, length);
      if (op === 132)
        return (
          ["robust", "stable", "moderate", "fragile", "very fragile"][
            result[0]
          ] ?? null
        );
      if (scalar) return result[0];
      if (width)
        return Array.from({ length: length / width }, (_, i) =>
          Array.from(result.subarray(i * width, i * width + width)),
        );
      return Array.from(result);
    } finally {
      e.blood_free(ptr, size);
    }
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
  let batchPtr = 0,
    capacity = 0;
  api.batchMetrics = (values, width = values.length) => batch(values, width, 0);
  api.packedReport = (values) => batch(values, values.length, -1);
  function batch(values, width, mode) {
    if (!values.length) throw new EmptySeriesError();
    if (!Number.isSafeInteger(width) || width <= 0 || values.length % width)
      throw new RangeError("invalid width");
    const n = values.length,
      len = mode === -1 ? Math.max(n, 24) : (mode ? 1 : 5) * (n / width),
      size = 8 * (n + len);
    if (!Number.isSafeInteger(size) || size <= 0 || size >= 2 ** 31)
      throw new RangeError("too large for wasm32");
    if (size > capacity) {
      if (batchPtr) e.blood_free(batchPtr, capacity);
      capacity = 0;
      batchPtr = e.blood_alloc(size, 16) >>> 0;
      if (!batchPtr) throw new RangeError("allocation failed");
      capacity = size;
    }
    const dst = new Float64Array(e.memory.buffer, batchPtr, n);
    if (values instanceof Float64Array) dst.set(values);
    else for (let i = 0; i < n; i++) {
      const v = values[i];
      if (mode === -1 && typeof v !== "number") return undefined;
      dst[i] = v ?? NaN;
    }
    const end = batchPtr + 8 * n;
    if (mode === -1) {
      const status = e.nq_report24(batchPtr, n, end, len);
      if (status === 0) return undefined;
      if (status !== 1) throw Error("Blood report failed");
      return new Float64Array(e.memory.buffer, end, 24).slice();
    }
    const rc = e.metrics(batchPtr, n, BigInt(width), mode, end, len);
    if (rc === -1) throw new EmptySeriesError();
    if (rc !== 1) throw new RangeError("batch failed");
    return new Float64Array(e.memory.buffer, end, len).slice();
  }
  return api;
}
