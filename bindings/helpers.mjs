// Host callbacks, validation and structured result assembly. Numerical operations
// delegate to the current WASM instance, including user-selected allocations.
export function install(api, config, defaults) {
  api.getConfig = () => ({ ...config });
  api.setConfig = (opts) => {
    if (opts.periodsPerYear !== undefined && !(opts.periodsPerYear > 0))
      throw new RangeError("periodsPerYear");
    Object.assign(config, defaults, opts);
  };
  api.resetConfig = () => Object.assign(config, defaults);
  api.isMissing = (x) => x == null || Number.isNaN(x);
  api.filter = (x, predicate) => Array.from(x).filter((v) => predicate(v));
  api.count = (x, predicate) => api.filter(x, predicate).length;
  api.getAnnualizationFactor = (periods, freq = "D") =>
    periods ?? { D: 252, W: 52, M: 12, H: 1638, min: 98280, s: 5896800 }[freq];
  api.validateMinLength = (data, n, metric = "") => {
    if (data.length < n)
      throw new RangeError(metric + " requires " + n + " observations");
  };
  api.validateBenchmarkMatch = (a, b) => {
    if (a.length !== b.length)
      throw new RangeError("benchmark length mismatch");
  };
  api.matCreate = (rows, cols, fill = 0) =>
    Array.from({ length: rows }, () => new Array(cols).fill(fill));
  api.monthlyReturnsMatrix = (x, dates, { compounded = true } = {}) => {
    const rows = api.monthlyReturns(x, dates, { param: Number(!compounded) });
    const unique = (i) =>
      [...new Set(rows.map((r) => r[i]))].sort((a, b) => a - b);
    return {
      months: unique(1),
      years: unique(0),
      data: new Map(rows.map(([y, m, v]) => [y + "-" + m, v])),
    };
  };
  api.runWalkForward = (
    x,
    allocator,
    {
      trainDays,
      testDays,
      stepDays = testDays,
      minTrainDays = 252,
      periodsPerYear = config.periodsPerYear,
    },
  ) => {
    if (
      !x.length ||
      x.some((row) => row.length !== x[0].length) ||
      trainDays < minTrainDays
    )
      throw new RangeError("invalid walk-forward data");
    const plan = api.walkForwardWindows([
      x[0].length,
      trainDays,
      testDays,
      stepDays,
      0,
      0,
    ]);
    if (!plan.length) throw new RangeError("no windows");
    const metrics = (r) => {
      const options = { periods: periodsPerYear };
      return {
        annualizedReturn: api.cagr(r, [], options),
        volatility: api.volatility(r, [], options),
        maxDrawdown: api.maxDrawdown(r),
        sharpe: api.sharpe(r, [], options),
        sortino: api.sortino(r, [], options),
        calmar: api.calmar(r, [], options),
        ulcerIndex: api.ulcerIndex(r),
      };
    };
    const windows = [],
      stitchedReturns = [],
      ins = [],
      legIndices = x.map((_, i) => i);
    for (const [trainStart, trainEnd, testStart, testEnd] of plan) {
      const trainReturns = x.map((row) => row.slice(trainStart, trainEnd));
      const weights = Array.from(allocator({ trainReturns, legIndices }));
      if (
        weights.length !== x.length ||
        weights.some((w) => !Number.isFinite(w) || w < -1e-6 || w > 1 + 1e-6) ||
        Math.abs(weights.reduce((s, v) => s + v, 0) - 1) > 1e-6
      )
        throw new RangeError("invalid allocation");
      const a = api.buyAndHoldReturns(trainReturns, weights);
      const b = api.buyAndHoldReturns(
        x.map((row) => row.slice(testStart, testEnd)),
        weights,
      );
      for (const v of a) ins.push(v);
      for (const v of b) stitchedReturns.push(v);
      windows.push({
        trainStart,
        trainEnd,
        testStart,
        testEnd,
        weights,
        trainMetrics: metrics(a),
        testMetrics: metrics(b),
      });
    }
    const oosMetrics = metrics(stitchedReturns);
    const finite = windows
      .map((w) => w.trainMetrics.sharpe)
      .filter(Number.isFinite);
    const sharpeDropRatio = finite.length
      ? api.safeDivide(oosMetrics.sharpe, [], { param: api.mean(finite) })
      : 0;
    const stitchedEquity = [
      1,
      ...api.cumProd(stitchedReturns.map((v) => (Number.isNaN(v) ? 0 : v))),
    ];
    return {
      windows,
      stitchedReturns,
      stitchedEquity,
      oosMetrics,
      inSampleStitchedMetrics: metrics(ins),
      overfitFlags: {
        sharpeDropRatio,
        isOverfitProne:
          Number.isFinite(sharpeDropRatio) && sharpeDropRatio < 0.7,
      },
    };
  };
}

export function installIndicators(api) {
  const { compute, MetricsError } = api;
  function positive(value) {
    if (!Number.isInteger(value) || value < 1)
      throw new MetricsError("period must be a positive integer");
    return value;
  }
  for (const name of [
    "current_price",
    "ema",
    "rsi",
    "sma",
    "current_drawdown",
    "window_max_drawdown",
    "cumulative_return",
    "std_dev_return",
    "moving_average_return",
    "trend_clarity",
  ]) {
    const alias = name.replace(/_([a-z])/g, (_, c) => c.toUpperCase());
    api[alias] = (prices, period, options = {}) => {
      if (Array.isArray(period) || ArrayBuffer.isView(period))
        return compute(name, prices, period, options);
      const allTime = name === "current_drawdown" && period === undefined;
      const param = name === "current_price" || allTime ? 1 : positive(period);
      const periods = positive(options.periodsPerYear ?? 252);
      let rate =
        Number(!!options.percent) + 2 * Number(!!options.annualize || allTime);
      if (name === "ema") {
        if (
          !["first", "sma"].includes(options.seed ?? "first") ||
          (options.seed === "sma" && options.adjust)
        )
          throw new MetricsError("invalid EMA seed or adjust");
        rate = options.seed === "sma" ? 2 : Number(!!options.adjust);
      }
      if (name === "rsi") {
        rate = ["zero", "first_change", "sma"].indexOf(options.seed ?? "zero");
        if (rate < 0 || (options.method ?? "wilder") !== "wilder")
          throw new MetricsError("invalid RSI method or seed");
      }
      if (name === "trend_clarity" && param < 3)
        throw new MetricsError("period must be at least 3");
      if (!prices.length) return [];
      const clean = compute("current_price", prices, [], { rate: 1 });
      return name === "current_price"
        ? clean
        : compute(name, clean, [], { param, rate, periods });
    };
  }
}

export function installRandom(api, e) {
  const seed = (value) => {
    if (typeof value !== "bigint" && !Number.isSafeInteger(value))
      throw new TypeError("seed must be an int");
    return BigInt.asUintN(64, BigInt(value));
  };
  const mix = (base, index) =>
    BigInt.asUintN(64, e.nq_mix(seed(base), BigInt(index)));
  let scratch = 0;
  class Xoshiro128 {
    constructor(value) {
      const a = mix(value, 0),
        b = mix(value, 1);
      this.s0 = Number(a & 0xffffffffn);
      this.s1 = Number(a >> 32n);
      this.s2 = Number(b & 0xffffffffn);
      this.s3 = Number(b >> 32n);
    }
    get state() {
      return [this.s0, this.s1, this.s2, this.s3];
    }
    draw(bound) {
      if (!scratch) scratch = e.blood_alloc(32, 16) >>> 0;
      if (!scratch) throw new RangeError("allocation failed");
      const words = new BigUint64Array(e.memory.buffer, scratch, 4);
      words.set(this.state.map(BigInt));
      const value = e.nq_random(scratch, 4, BigInt(bound));
      [this.s0, this.s1, this.s2, this.s3] = Array.from(words, Number);
      return value;
    }
    next() {
      return this.draw(2 ** 32);
    }
    nextInt(bound) {
      if (!Number.isInteger(bound) || bound < 1 || bound > 0xffffffff)
        throw new api.MetricsError("bound must be in [1, 2^32)");
      return this.draw(bound);
    }
    nextDouble() {
      return this.draw(0);
    }
    shuffle(items) {
      for (let i = items.length - 1; i > 0; --i) {
        const j = this.nextInt(i + 1);
        [items[i], items[j]] = [items[j], items[i]];
      }
    }
  }
  Object.assign(api, { toSeed: seed, splitmix64: mix, Xoshiro128 });
}

export function installStatistics(api) {
  const { compute, MetricsError } = api;
  const record = (fields, row) =>
    Object.fromEntries(fields.split(" ").map((key, i) => [key, row[i]]));
  function histogram(x, { bins = 50, density = false, range = [] } = {}) {
    if (!Number.isInteger(bins) || bins < 1)
      throw new MetricsError("bins must be a positive integer");
    if (
      range.length &&
      (range.length !== 2 ||
        !range.every(Number.isFinite) ||
        range[0] > range[1])
    )
      throw new MetricsError("invalid range");
    const rows = compute("histogram", x, range, {
      param: bins,
      rate: density ? 3 : 1,
    });
    return rows.map((r) =>
      record(
        "binStart binEnd binCenter count frequency" +
          (density ? " density" : ""),
        r,
      ),
    );
  }
  function summary(x, { bins } = {}) {
    const data = record(
      "mean std min max count median p5 p95 pctPositive skew kurtosis",
      compute("summary_stats", x),
    );
    if (bins !== undefined) data.histogram = histogram(x, { bins });
    return data;
  }
  function details(x) {
    return compute("drawdown_details", x, [], { param: -1 }).map((row) =>
      record(
        "peakIndex troughIndex recoveryIndex depth totalDuration drawdownDuration recoveryDuration",
        row,
      ),
    );
  }
  function distribution(x, { minDepth = 0, bins } = {}) {
    if (!(minDepth >= 0 && minDepth <= 1))
      throw new MetricsError("minDepth must be between 0 and 1");
    const rows = compute("drawdown_distribution", x, [], {
      param: minDepth,
      rawEpisodes: true,
    });
    const result = {
      episodes: rows.length / 4,
      unrecovered: rows.filter((v, i) => i % 4 === 2 && Number.isNaN(v)).length,
    };
    for (const [j, key] of [
      "depth",
      "timeToValley",
      "recoveryTime",
      "duration",
    ].entries()) {
      result[key] = summary(
        rows.filter((_, i) => i % 4 === j),
        { bins },
      );
    }
    return result;
  }
  function worst(x, window, { k = 5 } = {}) {
    for (const [key, v] of Object.entries({ window, k }))
      if (!Number.isInteger(v) || v < 1)
        throw new MetricsError(key + " must be a positive integer");
    return compute("worst_periods", x, [], { param: window, periods: k }).map(
      (row) => record("start end return", row),
    );
  }
  for (const [key, fn] of Object.entries({
    histogram,
    summaryStats: summary,
    drawdownDetails: details,
    drawdownDistribution: distribution,
    worstPeriods: worst,
    drawdownStats: (x) =>
      record(
        "maxDd maxDdDays longestDdDays avgDd avgDdDays currentDd currentDdDays episodes timeUnderwater avgUnderwater",
        compute("drawdown_stats", x),
      ),
  })) {
    const raw = api[key];
    api[key] = (x, y, opts) =>
      Array.isArray(y) || ArrayBuffer.isView(y)
        ? raw(x, y, opts)
        : fn(x, y, opts);
  }
}

export function installCash(api) {
  const { compute, MetricsError } = api;
  function dietz(start, end, flows, days, period) {
    for (const [name, value] of Object.entries({
      startValue: start,
      endValue: end,
    }))
      if (!Number.isFinite(value))
        throw new MetricsError(name + " must be finite");
    if (!flows.every(Number.isFinite))
      throw new MetricsError("flows must be finite");
    if (days !== undefined) {
      if (flows.length !== days.length)
        throw new MetricsError("flows and flowDays differ in length");
      if (!Number.isFinite(period) || period <= 0)
        throw new MetricsError("periodDays must be positive");
      if (!days.every((d) => d >= 0 && d <= period))
        throw new MetricsError("flowDays must lie in the period");
    }
    return compute(
      days === undefined ? "simple_dietz" : "modified_dietz",
      flows,
      days ?? [],
      { param: start, rate: end, periods: period ?? 1 },
    );
  }
  for (const [alias, name] of [
    ["simpleDietz", "simple_dietz"],
    ["modifiedDietz", "modified_dietz"],
  ]) {
    api[alias] = (x, y, ...args) =>
      typeof x === "number"
        ? dietz(x, y, ...args)
        : compute(name, x, y, args[0]);
  }
  api.annualize = (x, y, year = 365.25) => {
    if (typeof y !== "number")
      return compute("annualize", x, y, typeof year === "object" ? year : {});
    if (!(y > 0 && year > 0))
      throw new MetricsError("days and daysPerYear must be positive");
    return compute("annualize", x, [], { param: y, periods: year });
  };
  api.mwr = (flows, y, opts) => {
    if (Array.isArray(y) || ArrayBuffer.isView(y))
      return compute("mwr", flows, y, opts);
    const days = flows.map((f) => {
      if (!(f.date instanceof Date) || !Number.isFinite(+f.date))
        throw new TypeError("dates must be valid Date values");
      if (!Number.isFinite(f.amount))
        throw new MetricsError("amounts must be finite");
      return +f.date / 86400000;
    });
    return compute(
      "mwr",
      flows.map((f) => f.amount),
      days,
    );
  };
  for (const [alias, name] of [
    ["twr", "twr"],
    ["twrWithDiagnostics", "twr_with_diagnostics"],
  ]) {
    api[alias] = (entries, y, opts) => {
      if (y !== undefined || (entries.length && typeof entries[0] !== "object"))
        return compute(name, entries, y, opts);
      const x = entries.map((v) => v.value),
        flows = entries.map((v) => v.transferAmount ?? 0);
      if (name === "twr") {
        if (flows.some((v) => Math.abs(v) === Infinity))
          throw new MetricsError("transfers must be finite or missing");
        return compute(name, x, flows);
      }
      const [value, validPeriods, totalPeriods, status, ...rows] = compute(
        name,
        x,
        flows,
        { param: 1 },
      );
      const skippedPeriods = [];
      const reasons = [
        "non_finite_current",
        "non_positive_prev",
        "non_finite_adjusted",
        "non_positive_adjusted",
      ];
      for (let j = 0; j < rows.length; j += 3) {
        const index = rows[j];
        skippedPeriods.push({
          index,
          reason: reasons[rows[j + 2]],
          denominatorAtSkip: rows[j + 1],
          currentValue: x[index],
          transfer: flows[index],
        });
      }
      const count = skippedPeriods.length;
      const quality =
        status === 0 ? "exact" : status === 5 ? "degraded" : "insufficient";
      const reason = [
        undefined,
        "Need at least 2 entries to compute TWR",
        "Invalid starting value: " + x[0],
        "Computation produced non-finite result",
        `All ${totalPeriods} periods were skipped`,
        count > totalPeriods / 5
          ? `${count}/${totalPeriods} periods skipped (${((100 * count) / totalPeriods).toFixed(0)}%)`
          : `${count} period(s) skipped`,
      ][status];
      return {
        value,
        diagnostics: {
          validPeriods,
          totalPeriods,
          skippedPeriods,
          quality,
          reason,
        },
      };
    };
  }
}

export function installSimulation(api, e) {
  const { compute, MetricsError, InsufficientDataError } = api;
  const methods = ["stationary", "circular", "iid"];
  const settings = { chunkElements: 1 << 22 };
  api.RESAMPLING_INTERNALS = settings;
  function check(key, v) {
    if (!Number.isSafeInteger(v)) throw new TypeError(key + " must be an int");
    if (v <= 0) throw new MetricsError(key + " must be positive");
    return v;
  }
  api.resampleIndices = (
    streams,
    length,
    pool,
    method,
    block,
    seed,
    first = 0,
  ) => {
    check("streams", streams);
    check("length", length);
    check("pool", pool);
    const chunk = Math.max(
      1,
      Math.min(
        streams,
        Math.floor(check("chunkElements", settings.chunkElements) / length),
      ),
    );
    const output = new Int32Array(streams * length);
    const size = chunk * length * 4;
    if (size >= 2 ** 31) throw new RangeError("too large for wasm32");
    const ptr = e.blood_alloc(size, 16) >>> 0;
    if (!ptr) throw new RangeError("allocation failed");
    try {
      for (let i = 0; i < streams; i += chunk) {
        const count = Math.min(streams - i, chunk) * length;
        const rc = e.nq_indices(
          api.toSeed(seed),
          BigInt(first + i),
          BigInt(length),
          BigInt(pool),
          methods.indexOf(method),
          block,
          ptr,
          count,
        );
        if (rc !== 1) throw new MetricsError("invalid sampling request");
        output.set(new Int32Array(e.memory.buffer, ptr, count), i * length);
      }
      return output;
    } finally {
      e.blood_free(ptr, size);
    }
  };
  const format = (q) =>
    q > 0 && q < 0.0001
      ? q
          .toExponential(5)
          .replace(/\.?0+e/, "e")
          .replace(/e-(\d)$/, "e-0$1")
      : Number(q.toPrecision(6)).toString();
  const records = {
    bootstrap_mean_difference:
      "pValue meanDifference annualizedDifference ciLower ciUpper n blockLength",
    slice_growth_bootstrap: "pValue growth ciLower ciUpper nResamples",
    path_permutation_drawdown: "pValue maxDrawdown nPermutations",
    optimal_block_length: "stationary circular",
  };
  for (const name of [...Object.keys(records), "monte_carlo"]) {
    const alias = name.replace(/_([a-z])/g, (_, c) => c.toUpperCase());
    const raw = api[alias];
    api[alias] = (values, other, options) => {
      if (
        options &&
        ("param" in options || "rate" in options || "periods" in options)
      )
        return raw(values, other, options);
      const mc = name === "monte_carlo",
        optimal = name === "optimal_block_length",
        paired = name === "bootstrap_mean_difference",
        slice = !mc && !optimal && !paired;
      const opts = (mc || optimal ? other : options) ?? {};
      const x = [],
        y = [];
      if ((paired || slice) && values.length !== other.length) {
        if (paired)
          throw new api.BenchmarkMismatchError(values.length, other.length);
        throw new MetricsError("lengths must match");
      }
      for (let i = 0; i < values.length; i++) {
        const a = values[i],
          b = other?.[i];
        if (!slice && (api.isMissing(a) || (paired && api.isMissing(b))))
          continue;
        if (slice && (!Number.isFinite(a) || a <= -1))
          throw new MetricsError("growths must be above -1");
        if (slice && !Number.isInteger(b))
          throw new MetricsError("lengths must be a whole number");
        if (slice && b < 1) throw new MetricsError("length must be at least 1");
        if (!Number.isFinite(a) || ((slice || paired) && !Number.isFinite(b)))
          throw new MetricsError("values must be finite");
        if (slice && (a <= -1 || b <= 0))
          throw new MetricsError(
            "growths must be above -1 and lengths positive",
          );
        x.push(a);
        if (paired || slice) y.push(b);
      }
      if (!x.length && !slice) throw new api.EmptySeriesError();
      const method = methods.indexOf(opts.method ?? "stationary");
      if (method < 0) throw new MetricsError("invalid method");
      const block = method === 2 ? 1 : opts.blockLength;
      if (block != null && typeof block !== "number")
        throw new TypeError("blockLength must be a number");
      if (block != null && !(block > 0))
        throw new MetricsError("blockLength must be positive");
      const minimum = optimal || (!slice && block == null) ? 11 : mc ? 1 : 2;
      if (x.length < minimum)
        throw new InsufficientDataError(minimum, x.length, alias);
      const key = mc
        ? "nSims"
        : name === "path_permutation_drawdown"
          ? "nPermutations"
          : "nResamples";
      const sims = check(
        key,
        opts[key] ?? (mc ? 10000 : key === "nPermutations" ? 1000 : 2000),
      );
      const h = check("horizon", opts.horizon ?? x.length);
      const periods = check("periodsPerYear", opts.periodsPerYear ?? 252);
      const confidence = opts.confidence ?? 0.95;
      if (!(confidence > 0 && confidence < 1))
        throw new MetricsError("invalid confidence");
      const seed = api.toSeed(opts.seed === undefined ? 42 : opts.seed);
      const levels = mc ? (opts.percentiles ?? [5, 25, 50, 75, 95]) : [];
      if (!levels.every((v) => Number.isFinite(v) && v >= 0 && v <= 100))
        throw new MetricsError("percentiles must be within [0, 100]");
      const labels = levels.map((q) => "p" + format(q));
      if (new Set(labels).size !== levels.length)
        throw new MetricsError("percentiles must be distinct");
      if (!optimal)
        y.push(
          Number(seed & 0xffffffffn),
          Number(seed >> 32n),
          method,
          block ?? 0,
          h,
          confidence,
          ...levels,
        );
      const data = compute(name, x, y, {
        param: optimal ? 1 : sims,
        periods,
        rate: 0,
      });
      if (!mc)
        return Object.fromEntries(
          records[name].split(" ").map((k, i) => [k, data[i]]),
        );
      const column = (k) =>
        Array.from({ length: sims }, (_, i) => data[i * (h + 5) + h + k]);
      const bands = { day: Array.from({ length: h + 1 }, (_, i) => i) };
      for (const [j, label] of labels.entries()) {
        const offset = sims * (h + 5) + j * (h + 1);
        bands[label] = data.slice(offset, offset + h + 1);
      }
      return {
        finalReturns: column(1),
        maxDrawdowns: column(2),
        maxDrawdownDurations: column(3),
        returnToVol: column(4),
        bands,
        paths: opts.returnPaths
          ? Array.from({ length: sims }, (_, i) =>
              data.slice(i * (h + 5), i * (h + 5) + h + 1),
            )
          : null,
        blockLength: data.at(-1),
      };
    };
  }
}

export function installInference(api) {
  const { compute, MetricsError, InsufficientDataError } = api;
  const array = (v) => Array.isArray(v) || ArrayBuffer.isView(v);
  function count(v, key) {
    if (!Number.isSafeInteger(v)) throw new TypeError(key + " must be an int");
    if (v <= 0) throw new MetricsError(key + " must be positive");
    return v;
  }
  function words(opts) {
    const seed = api.toSeed(opts.seed === undefined ? 42 : opts.seed);
    if (opts.blockLength != null && !(opts.blockLength > 0))
      throw new MetricsError("blockLength must be positive");
    return [Number(seed & 0xffffffffn), Number(seed >> 32n)];
  }
  for (const [alias, name] of Object.entries({
    realityCheck: "reality_check",
    spaTest: "spa_test",
    romanoWolf: "romano_wolf",
  })) {
    api[alias] = (x, opts = {}, raw) => {
      if (array(opts)) return compute(name, x, opts, raw);
      if (!x.length || !array(x[0]))
        throw new MetricsError("expected a 2-D matrix");
      if (x.some((row) => row.length !== x[0].length))
        throw new MetricsError("rows must have the same length");
      const keep = Array.from(x[0], (_, i) =>
        x.every((row) => !api.isMissing(row[i])),
      );
      const rows = x.map((row) => Array.from(row).filter((_, i) => keep[i]));
      const n = rows[0].length;
      if (n < 3) {
        const empty = x.flatMap((row, i) =>
          row.every(api.isMissing) ? [i] : [],
        );
        throw new InsufficientDataError(
          3,
          n,
          empty.length
            ? `candidates [${empty}] have no values`
            : `after dropping ${keep.length - n} periods`,
        );
      }
      if (rows.some((row) => !row.every(Number.isFinite)))
        throw new MetricsError("excess returns must be finite");
      const constant = rows.flatMap((row, i) =>
        row.every((v) => v === row[0]) ? [i] : [],
      );
      if (constant.length && name !== "reality_check")
        throw new MetricsError(
          `candidates [${constant}] have constant excess returns`,
        );
      if (opts.blockLength == null && n < 11)
        throw new InsufficientDataError(11, n, name);
      const nResamples = count(opts.nResamples ?? 1000, "nResamples");
      const z = compute(name, rows, [...words(opts), opts.blockLength ?? 0], {
        param: nResamples,
        rate: 0,
      });
      const blockLength = z.at(-1);
      if (name === "romano_wolf")
        return {
          pValues: z.slice(0, rows.length),
          statistics: z.slice(rows.length, -2),
          nResamples,
          blockLength,
        };
      return {
        pValue: z[0],
        statistic: z.at(-3),
        nResamples,
        blockLength,
        ...(name === "spa_test" ? { pLower: z[1], pUpper: z[2] } : {}),
      };
    };
  }
  function plan(opts) {
    const { train, test, step = test, embargo = 0, mode = "rolling" } = opts;
    if (
      !["rolling", "expanding"].includes(mode) ||
      !Number.isInteger(embargo) ||
      embargo < 0
    )
      throw new MetricsError("invalid mode or embargo");
    for (const [key, v] of Object.entries({ train, test, step })) count(v, key);
    return [train, test, step, embargo, Number(mode === "expanding")];
  }
  const record = (keys, values) =>
    Object.fromEntries(keys.split(" ").map((k, i) => [k, values[i]]));
  api.oosAggregate = (x, y, dd) => {
    if (dd != null && !array(dd)) return compute("oos_aggregate", x, y, dd);
    const values = compute("oos_aggregate", x);
    if (y?.length) [values[6], values[7]] = compute("oos_aggregate", y);
    if (dd?.length) values[8] = compute("oos_aggregate", dd)[2];
    return record(
      "sharpeP10 sharpeP50 sharpeP90 sharpeIqr sharpeStripped consistency returnP10 returnP50 maxDdP90",
      values,
    );
  };
  api.walkForwardDecay = (x, y, raw) => {
    if (raw) return compute("walk_forward_decay", x, y, raw);
    if (x.length !== y.length) throw new MetricsError("lengths must match");
    const clean = (a) => a.map((v) => (Number.isFinite(v) ? v : NaN));
    return record(
      "meanDecay medianDecay pctNegative slope rSquared",
      compute("walk_forward_decay", clean(x), clean(y)),
    );
  };
  api.purgedKfold = (n, k, opts = {}) => {
    if (array(n)) return compute("purged_kfold", n, k, opts);
    const embargo = opts.embargo ?? 0;
    if (
      ![n, k, embargo].every(Number.isSafeInteger) ||
      k < 2 ||
      n < 0 ||
      embargo < 0
    )
      throw new MetricsError("invalid split");
    const range = (a, b) => Array.from({ length: b - a }, (_, i) => a + i);
    return compute("purged_kfold", [n, k, embargo]).map(
      ([left, right, a, b]) => [
        range(0, left).concat(range(right, n)),
        range(a, b),
      ],
    );
  };
  const windows = api.walkForwardWindows;
  api.walkForwardWindows = (x, o, ...args) =>
    typeof x === "number"
      ? compute("walk_forward_windows", [x, ...plan(o)])
      : windows(x, o, ...args);
  api.monteCarloCalibration = (values, opts, raw) => {
    if (array(opts))
      return compute("monte_carlo_calibration", values, opts, raw);
    const x = values.filter((v) => !api.isMissing(v));
    if (!x.every(Number.isFinite))
      throw new MetricsError("returns must be finite");
    const header = plan(opts);
    const method = ["stationary", "circular", "iid"].indexOf(
      opts.method ?? "stationary",
    );
    if (method < 0) throw new MetricsError("unknown method");
    const required = header[0] + header[1] + header[3];
    if (required > x.length)
      throw new InsufficientDataError(
        required,
        x.length,
        "no walk-forward window fits",
      );
    if (header[0] < 11 && opts.blockLength == null && method !== 2)
      throw new InsufficientDataError(11, header[0]);
    const z = compute(
      "monte_carlo_calibration",
      x,
      [...header, ...words(opts), method, opts.blockLength ?? 0],
      { param: count(opts.nSims ?? 2000, "nSims"), rate: 0 },
    );
    const [coverage50, coverage90, meanPit, ksStatistic] = z.slice(-4);
    const rows = Array.from({ length: (z.length - 4) / 8 }, (_, i) =>
      z.slice(i * 8, i * 8 + 8),
    );
    return {
      windows: rows.map((r) => r.slice(0, 4)),
      realized: rows.map((r) => r[4]),
      simulatedMedian: rows.map((r) => r[5]),
      pit: rows.map((r) => r[6]),
      blockLengths: rows.map((r) => r[7]),
      coverage50,
      coverage90,
      meanPit,
      ksStatistic,
    };
  };
}
