# Four implementations, 24 NanuQuant metrics

[Results](RESULTS.md) · [Before and after](CHANGES.md) · [Build comparisons](changes.csv) · [Interactive chart](charts.html) · [Median comparisons](comparisons.csv) · [Sample counts, spread and RSS](summary.csv)

## Engineering decision

**Native Blood.** Trial the optimized 24-metric report on representative research jobs. With one preparation at ten million returns, native Blood took 728 ms against 2,998 ms for Python/Polars. The full report benefits especially from faster skewness, kurtosis, drawdown and Calmar. Check the workload mix before routing individual calls. For example, Polars still led on volatility and Sharpe at that size.

**Blood WASM.** Trial the WASM implementation for large reports in Node with reusable linear memory. The same workload took 1,398 ms against 5,388 ms for TypeScript. Recheck the intended browser and the cost of transfers from its actual data source before deploying. The browser smoke test is a correctness check.

Both recommendations concern these metrics and datasets. Keep upstream implementations for unsupported behavior. See the [standalone compatibility audit](../pure/README.md). No result here establishes language-wide performance or full API parity.

## What changed

- [Quantile selection](../library/selection.blood) partitions a compact, NaN-free scratch buffer instead of fully sorting it. A rank-aware pivot narrows the search. A scan finds the adjacent order statistic for linear interpolation. For the 95th percentile, the algorithm can skip a prefix already partitioned for the 5th percentile. An eight-input-length scan budget per selection bounds the partition work before fallback to the original sort. The two tail metrics are still independent calls.
- [Scalar reductions](../library/returns.blood) choose the scan before iterating. For example, extrema no longer accumulate wealth, drawdown and variance. Variance-dependent metrics keep the existing block reduction for numerical agreement. The native and WASM bindings no longer reserve input-sized output storage for operations 6 through 39.
- The [before/after tables](CHANGES.md) compare this run with commit `5859dfe`. The [original observations](baseline/samples.jsonl) and [original environment](baseline/environment.json) are archived. This is a comparison of separate runs on the same hardware. The two optimizations shipped together, so their individual contributions cannot be completely separated.
- The previous builds spent 69% of native time and 63% of WASM time in the two tail metrics. The corresponding shares fell to 38% and 25%. Native tail ratio went from about 2,162 ms to 139 ms. Native best and worst each went from about 96 ms to 12–13 ms. These are preloaded medians at ten million returns.
- The unchanged Python reference varied especially in [SciPy skewness and kurtosis](https://github.com/orloworks/nanuquant/blob/dfafe08484468897f10c1bc613d7686d67aed42e/nanuquant/core/distribution.py). The conclusions at the largest size hold even against the previous, faster baseline medians. Both current Blood medians are below the previous Polars 2.10 s and TypeScript 4.70 s. Only three samples were measured at this size.

## Checking apparent regressions

Every one of the 560 comparisons covering the 20 changed metrics across seven datasets, two input modes and both Blood builds improved in this run. Some timings for the other four metrics went backwards. For example, the preloaded WASM volatility median rose from 30.9 to 42.7 ms at ten million returns. Volatility, Sharpe, Sortino and maximum drawdown go through a separate [metrics export](../risk/lib.blood) with unchanged source.

The [paired control](control.py) compared those exports directly on the same ten-million-return buffer. It alternated old-first and new-first order, rotated the metric order, discarded four warmup pairs and measured twenty pairs per metric on each target. [Raw nanosecond pairs](control.json) always store the previous build first. Median previous/current latency ratios were 0.997–1.014. The large difference between standalone runs did not recur in this control. The control covers resident inputs only.

| Metric | Native paired ratio | WASM paired ratio |
|---|---:|---:|
| Volatility | 1.001 | 0.997 |
| Max drawdown | 1.004 | 1.000 |
| Sharpe | 1.014 | 0.999 |
| Sortino | 1.001 | 1.002 |

## Reproduce

From the project root with the [Linux prerequisites](../METHODS.md), run

```sh
./scale24/reproduce.sh
```

Use `./scale24/reproduce.sh --prepared` with the existing pinned checkouts, virtual environment, built TS module and release artifacts. Regenerate the tables and chart with `python3 scale24/report.py && python3 scale24/changes.py`. The [environment](environment.json) records input and binary hashes, host and versions. The build uses Blood 0.0.26 with release optimizations. Input buffers stay under the ignored work directory.

The [metric order](metrics.json) follows the [Python benchmark](https://github.com/orloworks/nanuquant/blob/dfafe08484468897f10c1bc613d7686d67aed42e/benchmarks/run_benchmarks.py) and [Node benchmark](https://github.com/orloworks/nanuquant-ts/blob/e840385a48a212bd727a957432acede842069764/bench/bench.mjs). Both workers invoke the 24 operations separately. The annualization factor is 252 and VaR and CVaR use 95% confidence. Blood uses the packed equivalents with registry defaults. No five-metric fusion is used.

For additional regression tests use `.work/py/.venv/bin/python tests/selection.py`. It compares both targets with a full-sort oracle. The optional `tests/scalar_regression.py` takes the path to the original native shared library from commit `5859dfe` and verifies its hash before comparing all 55 scalar operation codes. Save the old `libnanuquant.so` and `nanuquant.wasm` together outside `dist` before rebuilding. To repeat the paired control after the main run, pass their directory to `.work/py/.venv/bin/python scale24/control.py /path/to/previous`. The baseline directory in this repository contains timings and hashes only. These historical controls are separate from the main reproduction command.

### Inputs and verification

- Python creates little-endian float64 buffers shared unchanged across all targets. The synthetic sequences restart NumPy default_rng with seed 42, standard deviation 0.015 and mean 0.0004 through one million returns. The original 1,000, 5,000 and 10,000 series use the exact repository generator parameters. The fourth original dataset is 8,298 SPY returns from the pinned Python repository’s cached parquet file.
- At ten million returns, positive drift overflows the cumulative product. The original generator remains a separate preloaded correctness stress case in [values.json](values.json). Matching infinities do not establish useful numerical accuracy. The finite ten-million series uses mean 0.0001125, approximately half the variance, to reduce expected log growth. This changes the distribution at the final point. Comparisons within each size use identical data.
- Before timing, the runner checks every timed dataset, target and path against the preloaded Python value using absolute error at most `1e-12 + 1e-9 * abs(reference)`. It checks every measured output again before saving times. The stress case is reported separately. This tests the stated datasets, not every edge case.

### Measurement boundaries

All workers run sequentially on the same logical CPU. The parent sets Polars, OpenBLAS, MKL, OpenMP and NumExpr thread limits to one. The target order rotates by dataset and mode. Imports, file reads, process startup, WASM instantiation and initial workspace reservation are outside the timers. Python uses perf_counter_ns and Node uses hrtime.bigint. Suite timings include inner clock reads and result collection. The median of suite times can differ from the sum of individual medians.

- **once** measures one preparation followed by all 24 calls. Polars wraps the NumPy buffer, TypeScript builds a number array, native Blood borrows contiguous input, and WASM copies to reserved linear memory. Blood uses prebound ABI calls and reusable scratch space. This is a reusable-buffer integration scenario.
- **ready** times the same suite after that preparation. The two timings are nested in the same observation. Individual metric times in this mode exclude input preparation.
- **caller** starts each call from the original in-memory buffer. It uses the Python or TS reference function after input conversion, or the public Blood compute wrapper including its allocation and copy policy. It incurs 24 separate preparations. This measures independent calls.
- **blocked** is an additional control on the four original datasets. It prepares input once and runs each metric consecutively with 20 warmups and 50 measured calls before moving to the next metric, closer to the original repositories’ execution order. This control supplies no combined suite measurement.

One fresh worker runs per dataset, mode and target. Each workload through 10,000 returns has 20 warmups and 50 measured suites. At 100,000, one million and ten million, the counts are 5/20, 2/7 and 1/3 respectively. Large cases are exploratory single-session medians. Do not interpret small gaps or individual short-call times as stable thresholds. The original three-session five-metric adoption test remains separate.

[Raw suite records](samples.jsonl) use one JSON line per worker. Each nanosecond row has 24 metric times in the order of metrics.json followed by the inner and outer elapsed times. In caller mode the inner elapsed time already includes every conversion. Peak RSS is in KiB. [Blocked records](blocked.jsonl) contain 24 groups of 50 nanosecond observations. The CSV summaries include min, max and median absolute deviation.
