# NanuQuant across 24 metrics

The primary comparison runs all 24 metrics on one series and prepares the input once. Measurements use one core on the same host. [Method and limitations](README.md) · [Interactive chart](charts.html) · [All comparisons](comparisons.csv) · [Raw samples](samples.jsonl)

## Numerical checks

All 1,344 metric, dataset, implementation and path combinations produced finite values in the preflight check. The largest error consumed 22.407% of the allowed tolerance (10000000 wasm_ready kurtosis). All 44,160 timed scalar results and 19,200 blocked control results passed. The separate positive-drift stress input gave infinity for comp, cagr, calmar on all four implementations. Those results are excluded from timings.

## Full suite with one preparation

Median elapsed milliseconds. A ratio above 1 favors Blood.

| Returns | Polars | Native | TS | WASM | Polars / native | TS / WASM | Polars / WASM |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1,000 | 1.633 | 0.410 | 0.771 | 0.365 | 3.98× | 2.12× | 4.48× |
| 5,000 | 1.652 | 1.822 | 4.899 | 2.266 | 0.91× | 2.16× | 0.73× |
| SPY 8,298 | 2.376 | 3.033 | 6.126 | 5.043 | 0.78× | 1.21× | 0.47× |
| 10,000 | 2.049 | 3.770 | 6.751 | 4.676 | 0.54× | 1.44× | 0.44× |
| 100,000 | 10.122 | 43.245 | 35.800 | 58.121 | 0.23× | 0.62× | 0.17× |
| 1,000,000 | 130.283 | 518.633 | 375.164 | 716.568 | 0.25× | 0.52× | 0.18× |
| 10,000,000 | 2,101.891 | 6,274.855 | 4,700.932 | 7,267.378 | 0.33× | 0.65× | 0.29× |

## Full suite after preparation

Median elapsed milliseconds. A ratio above 1 favors Blood.

| Returns | Polars | Native | TS | WASM | Polars / native | TS / WASM | Polars / WASM |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1,000 | 1.623 | 0.410 | 0.742 | 0.364 | 3.96× | 2.04× | 4.46× |
| 5,000 | 1.642 | 1.822 | 4.802 | 2.265 | 0.90× | 2.12× | 0.73× |
| SPY 8,298 | 2.363 | 3.033 | 5.896 | 5.039 | 0.78× | 1.17× | 0.47× |
| 10,000 | 2.039 | 3.769 | 6.466 | 4.674 | 0.54× | 1.38× | 0.44× |
| 100,000 | 10.106 | 43.245 | 33.122 | 58.048 | 0.23× | 0.57× | 0.17× |
| 1,000,000 | 130.257 | 518.632 | 344.000 | 715.564 | 0.25× | 0.48× | 0.18× |
| 10,000,000 | 2,101.859 | 6,274.854 | 4,473.709 | 7,261.831 | 0.33× | 0.62× | 0.29× |

## 24 independent calls with repeated preparation

Median elapsed milliseconds. A ratio above 1 favors Blood.

| Returns | Polars | Native | TS | WASM | Polars / native | TS / WASM | Polars / WASM |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1,000 | 1.719 | 0.465 | 0.862 | 0.440 | 3.69× | 1.96× | 3.91× |
| 5,000 | 1.724 | 1.898 | 5.110 | 2.269 | 0.91× | 2.25× | 0.76× |
| SPY 8,298 | 2.015 | 3.215 | 8.204 | 3.918 | 0.63× | 2.09× | 0.51× |
| 10,000 | 3.028 | 4.601 | 11.348 | 5.918 | 0.66× | 1.92× | 0.51× |
| 100,000 | 14.469 | 51.464 | 78.714 | 61.553 | 0.28× | 1.28× | 0.24× |
| 1,000,000 | 172.626 | 568.988 | 1,015.144 | 699.428 | 0.30× | 1.45× | 0.25× |
| 10,000,000 | 2,082.710 | 6,962.564 | 10,177.882 | 8,168.122 | 0.30× | 1.25× | 0.25× |

## Isolated metric wins

Counts compare each metric’s median. A win by one microsecond and a win by one second count equally. Use the elapsed suite measurements for workload decisions.

| Mode | Returns | Polars over TS | Native over Polars | WASM over TS | WASM over Polars |
|---|---|---:|---:|---:|---:|
| blocked | 1,000 | 7/24 | 12/24 | 7/24 | 10/24 |
| blocked | 5,000 | 17/24 | 5/24 | 5/24 | 5/24 |
| blocked | SPY 8,298 | 17/24 | 5/24 | 5/24 | 5/24 |
| blocked | 10,000 | 18/24 | 5/24 | 4/24 | 5/24 |
| ready | 1,000 | 7/24 | 17/24 | 10/24 | 15/24 |
| ready | 5,000 | 17/24 | 8/24 | 10/24 | 7/24 |
| ready | SPY 8,298 | 19/24 | 7/24 | 9/24 | 5/24 |
| ready | 10,000 | 19/24 | 6/24 | 10/24 | 5/24 |
| ready | 100,000 | 21/24 | 5/24 | 10/24 | 4/24 |
| ready | 1,000,000 | 21/24 | 5/24 | 7/24 | 4/24 |
| ready | 10,000,000 | 21/24 | 5/24 | 10/24 | 4/24 |
| caller | 1,000 | 15/24 | 16/24 | 22/24 | 16/24 |
| caller | 5,000 | 21/24 | 8/24 | 22/24 | 7/24 |
| caller | SPY 8,298 | 21/24 | 7/24 | 22/24 | 6/24 |
| caller | 10,000 | 21/24 | 7/24 | 22/24 | 6/24 |
| caller | 100,000 | 23/24 | 5/24 | 22/24 | 4/24 |
| caller | 1,000,000 | 22/24 | 5/24 | 22/24 | 4/24 |
| caller | 10,000,000 | 22/24 | 5/24 | 22/24 | 4/24 |

## Ten million returns by metric

Preloaded median milliseconds. Three measured suites per implementation.

| Metric | Polars | Native | TS | WASM | Fastest |
|---|---:|---:|---:|---:|---|
| comp | 22.436 | 96.362 | 69.976 | 131.682 | Python/Polars |
| cagr | 25.745 | 96.455 | 126.930 | 131.254 | Python/Polars |
| avg_return | 10.535 | 97.379 | 111.301 | 135.562 | Python/Polars |
| avg_win | 14.819 | 115.380 | 151.543 | 158.669 | Python/Polars |
| avg_loss | 14.859 | 96.268 | 130.883 | 135.293 | Python/Polars |
| best | 7.815 | 96.109 | 100.026 | 131.914 | Python/Polars |
| worst | 7.619 | 96.711 | 85.786 | 133.046 | Python/Polars |
| win_rate | 10.626 | 96.760 | 128.183 | 133.044 | Python/Polars |
| profit_factor | 25.835 | 122.220 | 134.847 | 131.872 | Python/Polars |
| payoff_ratio | 32.110 | 96.358 | 308.774 | 131.510 | Python/Polars |
| volatility | 10.997 | 25.969 | 69.570 | 30.868 | Python/Polars |
| var | 14.451 | 95.935 | 76.330 | 136.165 | Python/Polars |
| cvar | 24.440 | 110.801 | 171.111 | 171.285 | Python/Polars |
| max_drawdown | 148.152 | 29.321 | 82.801 | 22.676 | Blood WASM |
| sharpe | 18.640 | 26.003 | 189.311 | 31.316 | Python/Polars |
| sortino | 25.922 | 14.319 | 215.673 | 48.334 | Native Blood |
| calmar | 177.381 | 96.646 | 305.541 | 130.852 | Native Blood |
| omega | 30.669 | 105.199 | 218.382 | 137.786 | Python/Polars |
| gain_to_pain_ratio | 18.623 | 96.486 | 140.526 | 131.546 | Python/Polars |
| tail_ratio | 90.167 | 2,162.033 | 350.419 | 2,281.952 | Python/Polars |
| common_sense_ratio | 120.903 | 2,158.994 | 516.839 | 2,274.750 | Python/Polars |
| kelly_criterion | 53.499 | 96.639 | 467.904 | 142.406 | Python/Polars |
| skewness | 593.714 | 103.583 | 99.351 | 139.601 | TypeScript |
| kurtosis | 581.171 | 103.936 | 105.244 | 141.116 | Native Blood |

## Timing spread and memory at ten million returns

Times include one preparation. Peak RSS is the process high-water mark, including runtime, inputs, scratch space and warmup.

| Implementation | Min ms | Median ms | Max ms | Peak MiB | Time in two tail metrics |
|---|---:|---:|---:|---:|---:|
| Python/Polars | 2,072.1 | 2,101.9 | 2,106.5 | 781.6 | 9.9% |
| Native Blood | 6,262.2 | 6,274.9 | 6,275.1 | 209.6 | 68.9% |
| TypeScript | 4,571.2 | 4,700.9 | 4,761.8 | 1531.0 | 18.6% |
| Blood WASM | 7,236.0 | 7,267.4 | 7,291.2 | 288.2 | 62.7% |
