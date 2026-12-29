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
