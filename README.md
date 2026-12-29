# NanuQuant Blood

## Four-way comparison across 24 metrics

See the [optimization results](scale24/CHANGES.md), [full suite results](scale24/RESULTS.md), [interactive chart](scale24/charts.html), [raw timings](scale24/samples.jsonl) and [adoption decisions](scale24/README.md). The size sweep goes through ten million returns. Run `./scale24/reproduce.sh` to reproduce it.

## Standalone rewrite status

The [standalone compatibility audit](pure/README.md) still reports failures in both bindings. Keep the current production packages. The numerical checks and timings below cover narrower workloads.

## Compatibility releases

The hybrid Python and TypeScript packages keep the upstream API and route eligible calls for all 24 benchmark metrics to native Blood or embedded WASM. Use these archives for migration trials. The standalone audit above covers a separate implementation.

See the [build and install instructions, test results and adoption decisions](compat/RESULTS.md), [dispatch rules](compat/README.md) and [100,000-point plateau sweep](compat/chart.html). The replacement packages retain upstream code for unsupported paths.

## Blood library

The [expanded native and WASM packages](library/README.md) have their own [verification inventory](library/coverage.json) and [benchmark](library/BENCHMARK.md). See the [interactive chart](library/charts.html) and [raw observations](library/timings.json). Use `./verify-library.sh` to rebuild and test them.

## Kickoff prompt

Decide whether native Blood earns a place alongside the original Python/Polars NanuQuant for research and whether Blood WASM earns a place in TypeScript applications. Build and run the comparison below. Give each target its own verdict. A slower result is useful evidence.

Start from the original NanuQuant benchmark harness and fixtures. Pin orloworks/nanuquant at dfafe08484468897f10c1bc613d7686d67aed42e and orloworks/nanuquant-ts at e840385a48a212bd727a957432acede842069764. Pin the Blood compiler too. Remeasure both baselines on the same host. Keep changes in this repo and production consumers untouched.

### 1. Prove numerical equivalence first

Implement annualized sample volatility, downside deviation, max drawdown, Sharpe and Sortino in Blood. Use daily fractional returns, 252 periods/year and zero risk-free rate and target. Match the original Python implementation's conventions for missing values, signs, starting capital and undefined results. Record the exact reference calls and any adapter logic. Use a reference formula built from NanuQuant primitives if a public function is missing. Report TypeScript differences separately.

Run the upstream applicable fixtures, a reproducible historical series with source and checksum, and 1,000 seeded series. Include empty, singleton, constant, all-positive, all-negative, first-day loss, near-zero variance and missing observations. Check every metric and every series. Require identical missing, nonfinite and error classifications and, for finite values, abs(actual - reference) <= 1e-12 + 1e-9 * abs(reference). Publish counts, worst errors and a minimal failing input. Any mismatch disqualifies the affected target. Never silently drop unsupported cases.

### 2. Measure the same work

Run Python/Polars, native Blood, TypeScript and Blood WASM on identical pre-generated float64 data. Use one series of 252, 2,520 and 100,000 returns, then batches of 100 and 1,000 independent series of 2,520 returns each. The primary workload is all five metrics for 1,000 × 2,520 returns. Also time each metric separately. Consume and verify every output.

Use release builds, one CPU thread per implementation, the same host and the same JS runtime for TS and WASM. Record hardware, OS, thread settings, versions, flags, seeds and input hashes. Rotate execution order. Run three independent sessions, each with at least 10 warmups and 50 timed samples per cell. Repeat tiny calls inside a sample to exceed 100 ms and normalize per call. Report per-session results and the median across sessions.

| Measure | Exact comparison |
| --- | --- |
| Warm latency | Median and p95 milliseconds per workload. Time from in-memory caller input to materialized results, including conversions, allocations and WASM copies. Exclude fixture generation and disk reads. |
| Throughput | Input returns per second for the complete five-metric call. Count each input once. Speedup equals baseline median time divided by candidate median time. |
| Integration cost | Repeat with inputs already in target memory. Show both timings. Use caller-inclusive results for decisions. Exercise the market-regimes measureStrategyRisk adapter separately against TS. |
| Cold start | Median and p95 of 30 fresh processes from launch through first result on 252 returns, including imports or WASM instantiation. |
| Memory | Peak process RSS in MiB in fresh isolated primary runs, including runtime and input. Report idle RSS alongside it. |
| Delivery | Raw and gzip bytes for native and WASM artifacts, JS glue and required runtime dependencies separately. Record clean build time, incremental check time and test time. |

### 3. Make the decision reproducible

Score native against Python/Polars and WASM against TypeScript. Also show both Blood targets against Python directly. Recommend a follow-up integration trial only if parity passes, primary throughput improves at least 2× in each session, primary peak RSS is at most 1.10× baseline and 252-return warm p95 is at most 1.10× baseline. Otherwise identify the missed thresholds and where each implementation wins. These are proposed adoption thresholds. Completing the experiment does not require a speedup.

Provide one documented command that reproduces parity checks, benchmarks and report from a clean checkout with listed prerequisites. Save raw samples, environment manifest, per-workload comparisons and verdicts in the repo. Return the command, exit status, report path and unverified items. If a target cannot run, preserve the smallest reproduction and exact error, mark it unverified and finish the other comparisons. Keep private datasets out of Git.

## Benchmark evidence

See the [decision report](REPORT.md), [comparison charts](results/charts.html), [raw timings](results/samples.csv) and [methodology](METHODS.md). Run `./reproduce.sh` on the documented Linux host to regenerate the evidence. Run `python3 report.py` to recompute the tables and verdicts from the published data alone.
