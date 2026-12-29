# Benchmarking the installed packages

This benchmark measures two ways to migrate. Existing callers can replace the package and keep 24 scalar calls. A report caller can switch to one [report24 call](../docs/report24.md) and share computation. Both comparisons use the same original Python and TypeScript baselines.

[Results](RESULTS.md) · [Interactive chart](charts.html) · [Batch comparisons](batch.csv) · [Per-metric comparisons](comparisons.csv) · [Timing distributions](summary.csv) · [Machine and input hashes](environment.json)

## Reproduce

The current run uses the blood.4 wheel and npm archive. The [previous blood.3 results](https://github.com/orloworks/nanuquant-blood/blob/7245bb3/hybrid/RESULTS.md) are available for historical comparison. Remeasured baselines can vary between sessions.

From a clean checkout with the [build prerequisites](../docs/quickstart.md), run the following command. It writes to this directory, so save any earlier measurements first.

```sh
./hybrid/reproduce.sh
```

Use `./hybrid/reproduce.sh --prepared` after the build and installation checks in the quickstart. To validate and regenerate the summaries and charts from the checked-in observations, use only Python 3.12 and the standard library.

```sh
python3 scale24/report.py --hybrid
python3 hybrid/chart.py
```

Open the downloaded [interactive chart](charts.html) locally to switch between metrics and timing boundaries. The static chart below compares the original APIs with report24, including one input preparation for both. Each ratio divides the corresponding upstream time by the hybrid time. A ratio of 2 means the hybrid took half as long.

![Speedup for each package and dataset](speedup.svg)

## What runs

| Raw ID | Implementation | Input to each public function |
| --- | --- | --- |
| py | Pinned upstream Python source | Polars Float64 Series |
| native | Installed nanuquant 0.17.0+blood.4 | Polars Float64 Series |
| ts | Pinned upstream TypeScript ESM build | JavaScript number array |
| wasm | Installed nanuquant-ts 3.2.0-blood.4 ESM | JavaScript number array |

Both Python workers use the same interpreter and dependencies. The upstream worker prepends the pinned source checkout to its import path. Both JS workers use the same Node executable. Each run uses a fresh process pinned to the same logical CPU. Polars, OpenMP, OpenBLAS, MKL and NumExpr thread limits are one. The runner rotates target order and alternates which input mode runs first. Processes run serially. Runtime housekeeping, JIT and garbage collection remain possible.

The [metric order](../scale24/metrics.json) is fixed. Calls use 252 periods per year, zero risk-free rate, 95% confidence for VaR and CVaR and otherwise the upstream defaults. Native dispatch and native Sharpe are enabled. Both packages retain the [standard guards and fallbacks](../compat/README.md). For example, the 1,000 and 5,000 point inputs have negative CAGR. The hybrid checks its computed result and falls back to the upstream path for negative CAGR and Calmar. That extra work stays in the timing.

## Inputs and numerical checks

Each worker reads the same little-endian Float64 file before the clock starts. NumPy default_rng restarts with seed 42 per synthetic dataset. Daily returns follow a normal distribution with standard deviation 0.015 and mean 0.0004 up to one million rows. SPY uses the 8,298 returns in the pinned Python repository's tests/.data_cache/SPY_max.parquet. This repository includes hashes and metric outputs only.

At ten million points the original drift overflows compounded wealth. The finite timing dataset uses mean 0.0001125 to keep expected log growth near zero. A separate stress check keeps the original drift. All four implementations must agree on the nonfinite classification in that check. Matching infinity tells us nothing about the accuracy of the lost magnitude.

The runner records [preflight values](values.json) for every implementation, input and mode. Timing requires finite output on every timed dataset and agreement with prepared Python within `1e-12 + 1e-9 * abs(reference)`. Each measured result is checked again. The [package checks](../compat/RESULTS.md) separately trace native and WASM dispatch, compare API surfaces and exercise fallbacks.

## Fused reports

The [batch runner](batch.py) checks every result against the prepared Python baseline. Before timing, the workers trace the native or WASM export and require exactly one successful fused call on every timed dataset. On the overflow stress input they require one rejected call followed by matching scalar results. The trace is absent from timed workers. [Batch preflight values](batch_values.json) include all 24 results in both input modes.

The primary comparison starts from the same raw buffer on each side. It prepares a Polars Series or JS array once and measures 24 upstream scalar calls against one hybrid report. Creating the returned dictionary or object is timed. The additional **buffer** path gives the hybrid package a NumPy array or Float64Array directly. Compare the **once** medians when deciding whether to change code that already uses the public container types.

[Batch samples](batch.jsonl) store two nanosecond values per repetition, first the report alone and then the report including preparation. The same warmup counts and sample counts apply to all modes. The 28 batch workers run separately from the scalar workers. Comparisons are same-host session medians, not interleaved pairs.

Run `python3 hybrid/check_speed.py` after generating the report to check that fusion beats 24 hybrid scalar calls on both large inputs for both packages. Set `--minimum` to try a stricter speedup threshold. This optional check is independent of correctness and compares calls within each package version.

## Existing API workloads

The [Python runner](applications.py) and [Node worker](applications.mjs) exercise functions that route eligible calculations through the fused kernel in blood.4. For these calls the application supplies a prepared input. The Python functions use the first 2,520 values of the synthetic 100,000-point series. Node uses four contiguous blocks of 2,520 values from that same file. Each original and hybrid package runs in a separate process pinned to the same CPU.

- Python runs the summary, full metrics and HTML generation in sequence. The report clock is fixed to make the HTML comparable byte for byte.
- Node runs a walk-forward simulation with equal weights, 252 training days and 63 test days, then an eight-point efficient frontier with sample covariance and seed 17. Each timing includes all window or optimizer work.
- The runner first compares each hybrid result with the upstream output. It then verifies every output outside the timer in ten warmup rounds and 50 measured rounds. The checks cover nested numeric fields, weights, classifications and rendered HTML. [Raw observations](applications.json) are elapsed nanoseconds by runtime, package and function. Each comparison is a single session, so small differences are inconclusive.

To repeat these cases after preparing the main benchmark inputs, run `.work/release-venv/bin/python hybrid/applications.py` and then `python3 hybrid/chart.py`. The chart script updates the generated benchmark section in the repository README as well as the SVG.

## Reading the scalar observations

- **once** measures one conversion from NumPy or Float64Array to a public input followed by 24 calls. This is the scalar comparison for the fused report. It includes every internal copy, validation and fallback.
- **ready** uses the same observations starting immediately after that conversion. Each metric still receives a Polars Series or JS array. WASM data movement is inside the clock.
- **caller** repeats the public input conversion before every metric. This models 24 independent calls. Application code can avoid some of this cost by reusing an array.
- **blocked** runs 20 warmups and 50 samples of each individual metric consecutively on each of the four smallest datasets. It measures sensitivity to call order and supplies no suite total.

| Returns | Warmup suites | Measured suites per worker |
| --- | ---: | ---: |
| 1,000 through 10,000 including SPY | 20 | 50 |
| 100,000 | 5 | 20 |
| 1,000,000 | 2 | 7 |
| 10,000,000 | 1 | 3 |

Each [raw scalar worker record](samples.jsonl) stores nanoseconds for 24 calls, the entire loop and the entire loop including preparation. Suite medians come from observed elapsed times. Peak RSS includes runtime, inputs, scratch and warmups. [Blocked records](blocked.jsonl) store one sample array per metric. The [summary](summary.csv) reports sample counts, medians, ranges and median absolute deviations.

The [integration control](control.py) repeats 10,000 and one million returns in three fresh processes per target. Public starts with a prepared Series or JS array. Buffer passes NumPy or Float64Array directly to the standalone binding on each call. Resident uses prebound native pointers or preloaded WASM memory. Compare column 25 (one-based) in the [raw control](control.jsonl) for the 24-call loop. The paths differ in validation, conversion, allocation and dispatch. The differences do not isolate any single operation.

This is one warm session per cell on Linux and Node. Large-input medians are exploratory. Small timing gaps may reverse. Cold starts, browsers, multi-user contention, rolling indicators and portfolio sweeps are outside this report. The [earlier five-metric study](../REPORT.md) has a different workload and adoption criteria.
