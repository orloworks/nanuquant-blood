# Hybrid packages across 24 metrics

The primary comparison runs all 24 metrics on one series and prepares the input once. Measurements use one core on the same host. [Method and limitations](README.md) · [Interactive chart](charts.html) · [All comparisons](comparisons.csv) · [Raw samples](samples.jsonl)

Native means the installed hybrid Python wheel. WASM means the installed hybrid npm package running in Node. All calls use public APIs including guard checks, conversions and fallbacks.

## Numerical checks

All 1,344 metric, dataset, implementation and path combinations produced finite values in the preflight check. The largest error consumed 22.407% of the allowed tolerance (10000000 wasm_ready kurtosis). All 44,160 timed scalar results and 19,200 blocked control results passed. The separate positive-drift stress input gave infinity for comp, cagr, calmar on all four implementations. Those results are excluded from timings.

## Full suite with one preparation

Median elapsed milliseconds. A ratio above 1 favors Blood.

| Returns | Polars | Native | TS | WASM | Polars / native | TS / WASM | Polars / WASM |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1,000 | 1.348 | 1.020 | 0.750 | 0.354 | 1.32× | 2.12× | 3.81× |
| 5,000 | 1.647 | 1.499 | 4.256 | 1.684 | 1.10× | 2.53× | 0.98× |
| SPY 8,298 | 1.862 | 1.674 | 5.742 | 2.448 | 1.11× | 2.35× | 0.76× |
| 10,000 | 1.980 | 1.863 | 6.253 | 2.872 | 1.06× | 2.18× | 0.69× |
| 100,000 | 9.102 | 11.583 | 32.855 | 29.043 | 0.79× | 1.13× | 0.31× |
| 1,000,000 | 128.739 | 119.732 | 364.659 | 305.459 | 1.08× | 1.19× | 0.42× |
| 10,000,000 | 1,935.488 | 2,106.049 | 4,393.366 | 3,110.703 | 0.92× | 1.41× | 0.62× |

## Full suite after preparation

Median elapsed milliseconds. A ratio above 1 favors Blood.

| Returns | Polars | Native | TS | WASM | Polars / native | TS / WASM | Polars / WASM |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1,000 | 1.339 | 1.014 | 0.726 | 0.319 | 1.32× | 2.28× | 4.20× |
| 5,000 | 1.636 | 1.491 | 4.174 | 1.598 | 1.10× | 2.61× | 1.02× |
| SPY 8,298 | 1.853 | 1.666 | 5.602 | 2.311 | 1.11× | 2.42× | 0.80× |
| 10,000 | 1.969 | 1.854 | 6.054 | 2.709 | 1.06× | 2.24× | 0.73× |
| 100,000 | 9.089 | 11.569 | 30.810 | 27.124 | 0.79× | 1.14× | 0.34× |
| 1,000,000 | 128.710 | 119.701 | 344.737 | 283.591 | 1.08× | 1.22× | 0.45× |
| 10,000,000 | 1,935.456 | 2,106.014 | 4,174.725 | 2,880.639 | 0.92× | 1.45× | 0.67× |

## 24 independent calls with repeated preparation

Median elapsed milliseconds. A ratio above 1 favors Blood.

| Returns | Polars | Native | TS | WASM | Polars / native | TS / WASM | Polars / WASM |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1,000 | 1.451 | 1.138 | 1.912 | 0.780 | 1.28× | 2.45× | 1.86× |
| 5,000 | 1.721 | 1.608 | 5.280 | 3.620 | 1.07× | 1.46× | 0.48× |
| SPY 8,298 | 1.946 | 1.766 | 5.540 | 5.545 | 1.10× | 1.00× | 0.35× |
| 10,000 | 2.043 | 1.942 | 10.298 | 6.627 | 1.05× | 1.55× | 0.31× |
| 100,000 | 9.105 | 11.510 | 66.516 | 67.846 | 0.79× | 0.98× | 0.13× |
| 1,000,000 | 124.325 | 139.199 | 840.886 | 904.380 | 0.89× | 0.93× | 0.14× |
| 10,000,000 | 2,026.983 | 2,117.925 | 9,237.444 | 8,633.414 | 0.96× | 1.07× | 0.23× |

## Isolated metric wins

Counts compare each metric’s median. A win by one microsecond and a win by one second count equally. Use the elapsed suite measurements for workload decisions.

| Mode | Returns | Polars over TS | Native over Polars | WASM over TS | WASM over Polars |
|---|---|---:|---:|---:|---:|
| blocked | 1,000 | 5/24 | 4/24 | 7/24 | 13/24 |
| blocked | 5,000 | 14/24 | 3/24 | 6/24 | 5/24 |
| blocked | SPY 8,298 | 17/24 | 4/24 | 7/24 | 4/24 |
| blocked | 10,000 | 18/24 | 4/24 | 9/24 | 4/24 |
| ready | 1,000 | 7/24 | 6/24 | 8/24 | 17/24 |
| ready | 5,000 | 17/24 | 5/24 | 7/24 | 5/24 |
| ready | SPY 8,298 | 19/24 | 6/24 | 9/24 | 4/24 |
| ready | 10,000 | 19/24 | 4/24 | 9/24 | 4/24 |
| ready | 100,000 | 21/24 | 4/24 | 9/24 | 4/24 |
| ready | 1,000,000 | 21/24 | 4/24 | 14/24 | 4/24 |
| ready | 10,000,000 | 21/24 | 4/24 | 17/24 | 4/24 |
| caller | 1,000 | 15/24 | 6/24 | 8/24 | 8/24 |
| caller | 5,000 | 20/24 | 5/24 | 5/24 | 3/24 |
| caller | SPY 8,298 | 21/24 | 6/24 | 6/24 | 4/24 |
| caller | 10,000 | 21/24 | 5/24 | 10/24 | 4/24 |
| caller | 100,000 | 24/24 | 4/24 | 6/24 | 0/24 |
| caller | 1,000,000 | 23/24 | 4/24 | 7/24 | 1/24 |
| caller | 10,000,000 | 22/24 | 4/24 | 14/24 | 2/24 |

## Ten million returns by metric

Preloaded median milliseconds. Three measured suites per implementation.

| Metric | Polars | Native | TS | WASM | Fastest |
|---|---:|---:|---:|---:|---|
| comp | 22.278 | 64.211 | 69.670 | 68.180 | Python/Polars |
| cagr | 24.942 | 67.353 | 123.796 | 68.478 | Python/Polars |
| avg_return | 9.889 | 56.634 | 95.195 | 62.925 | Python/Polars |
| avg_win | 14.238 | 59.767 | 128.500 | 121.012 | Python/Polars |
| avg_loss | 14.321 | 60.019 | 120.225 | 120.774 | Python/Polars |
| best | 7.448 | 60.507 | 87.902 | 63.708 | Python/Polars |
| worst | 7.264 | 60.149 | 83.665 | 63.495 | Python/Polars |
| win_rate | 10.084 | 59.726 | 126.979 | 120.596 | Python/Polars |
| profit_factor | 24.905 | 59.622 | 131.346 | 120.943 | Python/Polars |
| payoff_ratio | 30.824 | 60.162 | 304.422 | 120.760 | Python/Polars |
| volatility | 10.389 | 83.717 | 65.125 | 82.552 | Python/Polars |
| var | 13.508 | 120.020 | 72.737 | 95.169 | Python/Polars |
| cvar | 22.858 | 137.882 | 162.542 | 106.593 | Python/Polars |
| max_drawdown | 143.310 | 79.275 | 82.028 | 73.320 | Hybrid TS |
| sharpe | 17.186 | 87.300 | 164.213 | 203.259 | Python/Polars |
| sortino | 24.680 | 67.216 | 220.165 | 223.209 | Python/Polars |
| calmar | 170.869 | 83.113 | 261.874 | 80.791 | Hybrid TS |
| omega | 28.333 | 64.389 | 234.257 | 226.401 | Python/Polars |
| gain_to_pain_ratio | 17.643 | 60.171 | 116.177 | 121.675 | Python/Polars |
| tail_ratio | 81.985 | 200.899 | 327.135 | 186.912 | Python/Polars |
| common_sense_ratio | 110.722 | 205.216 | 486.310 | 244.968 | Python/Polars |
| kelly_criterion | 48.047 | 60.232 | 459.821 | 121.298 | Python/Polars |
| skewness | 551.648 | 129.529 | 87.314 | 104.080 | TypeScript |
| kurtosis | 541.390 | 111.219 | 89.799 | 80.264 | Hybrid TS |

## Timing spread and memory at ten million returns

Times include one preparation. Peak RSS is the process high-water mark, including runtime, inputs, scratch space and warmup.

| Implementation | Min ms | Median ms | Max ms | Peak MiB | Time in two tail metrics |
|---|---:|---:|---:|---:|---:|
| Python/Polars | 1,906.3 | 1,935.5 | 1,953.3 | 784.3 | 9.9% |
| Hybrid Python | 2,094.4 | 2,106.0 | 2,108.2 | 360.2 | 19.4% |
| TypeScript | 4,324.8 | 4,393.4 | 4,436.8 | 1700.1 | 19.0% |
| Hybrid TS | 3,053.1 | 3,110.7 | 3,256.6 | 1157.2 | 13.9% |

## Integration control

Median milliseconds for 24 calls on prepared inputs. Public uses the hybrid package. Buffer uses the standalone binding with a typed buffer. Resident calls the kernel on data already in target memory. These are separate runs. [Control samples](control.jsonl)

| Returns | Target | Public | Buffer | Resident | Public / resident |
|---|---|---:|---:|---:|---:|
| 10,000 | Native | 1.905 | 0.779 | 0.661 | 2.88× |
| 10,000 | WASM | 2.780 | 1.242 | 1.189 | 2.34× |
| 1,000,000 | Native | 139.264 | 60.146 | 58.150 | 2.39× |
| 1,000,000 | WASM | 287.526 | 127.465 | 116.212 | 2.47× |
