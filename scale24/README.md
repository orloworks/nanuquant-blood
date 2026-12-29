# Four implementations, 24 NanuQuant metrics

[Results](RESULTS.md) · [Interactive chart](charts.html) · [Median comparisons](comparisons.csv) · [Sample counts, spread and RSS](summary.csv)

## Engineering decision

At 1,000 returns the two Blood builds led the full suite. Polars led at every larger tested size when preparing the input once. The first two synthetic sizes bracket the observed change in ranking. They do not establish an exact crossover point.

**Native Blood.** Keep Python/Polars for the full suite on large series. At ten million returns, Python took 2.10 s and native Blood took 6.27 s including one preparation. Native Blood still merits targeted integration for the [separate fused five-metric kernel](../library/BENCHMARK.md) and selected calculations such as maximum drawdown. Its 29 ms preloaded drawdown beat Python’s 148 ms. The gross suite slowdown makes a wholesale migration unattractive.

**Blood WASM.** Keep TypeScript for the full suite when the caller can reuse a number array. At ten million returns, TypeScript took 4.70 s with one preparation and WASM took 7.27 s. WASM’s 23 ms preloaded drawdown beat TypeScript’s 83 ms. Measure the real input representation before adopting WASM for individual operations. With 24 independent input preparations, the result reversed. TypeScript took 10.18 s and WASM took 8.17 s. Check whether the caller can prepare once before treating this as a WASM advantage.

The original-style consecutive-call control found Polars faster than TypeScript on 18 of 24 metrics at 10,000 returns. At ten million, the interleaved preloaded run favored Polars over TypeScript on 21 of 24. The other three were maximum drawdown, skewness and kurtosis.

Neither result establishes production API compatibility. See the [standalone audit](../pure/README.md). These measurements describe the current implementations and integration choices. They do not isolate language speed.

## Why the result changed

1. **Two full sorts dominate Blood.** Tail ratio and common-sense ratio together consumed 69% of native and 63% of WASM suite time at ten million returns, measured as the median share within each sample. Both calls reach [the same Shell sort](../library/extra.blood) on separate scratch buffers or separate passes over the same workspace. Both need only two interpolated percentiles. The [TypeScript implementation](https://github.com/orloworks/nanuquant-ts/blob/e840385a48a212bd727a957432acede842069764/src/core/utils.ts) selects order statistics on finite data. The [Python implementation](https://github.com/orloworks/nanuquant/blob/dfafe08484468897f10c1bc613d7686d67aed42e/nanuquant/core/performance.py) uses Polars quantiles. Test exact selection and shared quantiles first. The time shares include the rest of each metric, so they are upper bounds on savings from sorting changes.
2. **Simple reductions still perform broad scans.** The [general Blood scalar path](../library/returns.blood) fills scratch storage and maintains multiple statistics even for simple extrema. Native best and worst each took about 96 ms versus 8 ms for Polars. Specialize simple reductions before extrapolating from the fused kernel.
3. **The Python baseline has its own bottleneck.** [Skewness and kurtosis](https://github.com/orloworks/nanuquant/blob/dfafe08484468897f10c1bc613d7686d67aed42e/nanuquant/core/distribution.py) call SciPy. Their preloaded medians were 594 and 581 ms respectively. Native Blood was around 104 ms each. Mixing these with the inexpensive Polars primitives makes counting wins a poor substitute for timing a suite.
4. **Array conversion changes the ranking.** The TypeScript reference expects a JavaScript number array. Converting the same Float64Array per call is avoidable when computing a report. The primary comparison pays once. The independent-call comparison includes conversion every time. Allocation, garbage collection, VM optimization and separate processes can all affect the gap. It is not a pure copy-bandwidth benchmark.

## Reproduce

From the project root with the [Linux prerequisites](../METHODS.md), run

```sh
./scale24/reproduce.sh
```

Use `./scale24/reproduce.sh --prepared` with the existing pinned checkouts, virtual environment, built TS module and release artifacts. Regenerate just the tables and chart with `python3 scale24/report.py`. The [environment](environment.json) records input and binary hashes, host and versions. The build uses Blood 0.0.26 with release optimizations. Input buffers stay under the ignored work directory.

The [metric order](metrics.json) follows the [Python benchmark](https://github.com/orloworks/nanuquant/blob/dfafe08484468897f10c1bc613d7686d67aed42e/benchmarks/run_benchmarks.py) and [Node benchmark](https://github.com/orloworks/nanuquant-ts/blob/e840385a48a212bd727a957432acede842069764/bench/bench.mjs). Both workers invoke the 24 operations separately. The annualization factor is 252 and VaR and CVaR use 95% confidence. Blood uses the packed equivalents with registry defaults. No five-metric fusion is used.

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
