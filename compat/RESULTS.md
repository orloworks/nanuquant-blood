# Compatibility and release decision

The hybrid candidates are nanuquant 0.17.0+blood.4 and nanuquant-ts 3.2.0-blood.4. They keep the pinned API layer and enable Blood for eligible calls across all 24 benchmark metrics. Unsupported operations retain their original implementation. No consumer or registry was changed.

See the [installed package benchmark](../hybrid/RESULTS.md) before a staged consumer trial. Use report24 for a complete report. If only Sharpe is needed, NANUQUANT_BLOOD_SHARPE=0 keeps it on Polars and disables report fusion. The earlier candidate measured a slowdown there. The strongest existing use cases are rolling price drawdown on Linux and eligible plateau sweeps in WASM. The standalone kernel timings do not measure the validation and conversion costs of these packages.

## Reproduce from the repository root

Use Linux x86-64 with the prerequisites listed in the root README. The setup script pins both upstream commits and the compiler. Run in a clean checkout.

```sh
./setup.sh
./library/build.sh
python3 compat/build.py
./compat/check.sh
.work/py/.venv/bin/python tests/sweep.py
.work/py/.venv/bin/python compat/measure.py
python3 compat/chart.py
POLARS_MAX_THREADS=1 OPENBLAS_NUM_THREADS=1 .work/release-venv/bin/python compat/native.py
```

The build stages copies in .work and rejects changes to the pinned upstream sources. Install one replacement per isolated environment.

```sh
uv venv .work/demo --python 3.12
uv pip install --python .work/demo/bin/python dist/compat/nanuquant-0.17.0+blood.4-*.whl
npm install --prefix .work/demo-js "$PWD"/dist/compat/nanuquant-ts-3.2.0-blood.4.tgz
```

The [dispatch rules](README.md) explain which operations use Blood. The native installation has the original Python dependencies. The npm bundle embeds the WASM bytes and instantiates them lazily. Its ESM entry grew to about 819 KiB uncompressed. No browser or non-Linux deployment was tested.

## Compatibility evidence

The installed wheel passed 1,861 tests, including market fixtures and eager and lazy Polars indicators. One period-one sample deviation test skips an undefined quantity. TypeScript type checking passed. The staged TypeScript sources passed 1,856 tests. Five external Composer validation tests skipped without credentials. Installed npm smoke tests compare public exports and structured results with the pinned reference, check ESM and CommonJS WASM activation and cover HRP fallback. The installed wheel test observes actual native calls and the constant-series fallback. These totals include upstream implementations.

The wheel adds report24 and matches 183 public Python names and their inspectable signatures. The installed ESM and CommonJS modules each expose the 253 upstream runtime names plus report24. Both declaration files preserve the upstream declarations, with an additional report24 function and associated types. The checks intercept native calls and WASM exports for all [24 metrics](../scale24/metrics.json), compare values, exercise edge cases, and simulate unavailable runtimes. Python checks also rerun all 24 with Blood disabled. Sharpe and Sortino use upstream risk-free alignment before dispatch so explicit excess returns take the same numerical path.

The installed npm package matched the upstream sweep on 2,000 sampled points from 1,002,500,000 possible configurations. This checks the sampled planner and results. It does not time a billion evaluations.

Installed reports are checked against a separate pinned Python process and the original TypeScript module. Tests trace native dispatch through summaries, full reports and HTML generation, plus WASM dispatch through walk-forward and efficient-frontier calculations. Nondefault settings are checked separately.

## Historical performance measurements

The timings below were collected with the blood.1 candidates. Repeating the measurement commands above uses the newly built packages. Run the checks first and keep the historical data separate when comparing versions.

### Plateau stress test

[Comparison chart](chart.html) · [Reference and packed measurements](../library/sweep.json) · [Installed npm measurements](sweep.json)

The TypeScript API supports exhaustive grids and seeded sampling. The Python upstream has no equivalent plateau API. The exhaustive run used four synthetic series of 504 daily returns, NumPy seed 42, 1,000 equal-weight and 99,000 inverse-volatility plans. It varied lookback, rebalancing frequency, weight cap, drift and fees. Each target completed a verification run before three measured runs on CPU 2 of the same i9-13900HK. The first three targets rotated order. The installed API was measured separately after packaging. Session zero is excluded. This is a stress diagnostic separate from the README's four-way metrics benchmark.

| Entry point | Median seconds |
|---|---:|
| Upstream TypeScript | 38.590 |
| Installed TypeScript with Blood WASM | 14.153 |
| Packed WASM | 13.721 |
| Packed native | 12.029 |

The two public APIs build the grid and compute ranking and sensitivity. The packed calls take prepared plans and return arrays. Input generation, imports, file I/O and post-call verification are outside the timer. Each Node process starts fresh. The installed call includes lazy WASM initialization. Peak RSS is process-wide in KiB and includes preparation, so avoid attributing it to any one kernel.

For every run, all four scores per point, winning index 2,238 and five robustness statistics matched within absolute 1e-12 plus relative 1e-9. Maximum absolute difference was 3.45e-15 rounded upward. No failures or sampling occurred. The small public API comparison also checks sensitivity and parameters. A separate test compared 2,000 seeded points from a 1,002,500,000-point space, including the complete structured analysis. Use sampling for larger searches. Performance beyond 100,000 exhaustive points is unverified.

Blood batches the scoring loop instead of constructing a detailed backtest result for each point. The difference between packed and public WASM medians was about 0.43 seconds. Most elapsed time remains in scoring. The public API speedup is 2.73× for this workload and does not predict HRP or other fallback performance.

### Native call overhead

[Raw paired timings](native.json) use CPU 19 and five alternating pairs after parity checks. The driver loads original function definitions alongside the installed wheel, using the same dependencies and data. Numbers are median milliseconds per call. Drawdown uses 63 prices per window. Sharpe uses the optional native route.

| Returns | Polars Sharpe | Blood Sharpe | Upstream drawdown | Blood drawdown |
|---:|---:|---:|---:|---:|
| 252 | 0.0205 | 0.1332 | 1.666 | 1.169 |
| 2,520 | 0.0265 | 0.1591 | 12.978 | 3.900 |
| 100,000 | 0.2460 | 1.2745 | 391.913 | 121.527 |

Single Sharpe calls incur extra finite and spread scans, buffer conversion and a foreign call. Polars already computes mean and deviation efficiently. The observed 5.2–6.5× slowdown motivated the opt-in switch. The drawdown kernel avoids allocating the reference's blocks of sliding windows and peak matrices. These measurements include the adapters and do not isolate individual costs.
