# NanuQuant across 24 metrics

The primary comparison runs all 24 metrics on one series and prepares the input once. Measurements use one core on the same host. [Method and limitations](README.md) · [Before and after](CHANGES.md) · [Interactive chart](charts.html) · [All comparisons](comparisons.csv) · [Raw samples](samples.jsonl)

## Numerical checks

All 1,344 metric, dataset, implementation and path combinations produced finite values in the preflight check. The largest error consumed 22.407% of the allowed tolerance (10000000 wasm_ready kurtosis). All 44,160 timed scalar results and 19,200 blocked control results passed. The separate positive-drift stress input gave infinity for comp, cagr, calmar on all four implementations. Those results are excluded from timings.

## Full suite with one preparation

Median elapsed milliseconds. A ratio above 1 favors Blood.

| Returns | Polars | Native | TS | WASM | Polars / native | TS / WASM | Polars / WASM |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1,000 | 1.643 | 0.115 | 0.685 | 0.132 | 14.28× | 5.20× | 12.46× |
| 5,000 | 1.691 | 0.301 | 1.473 | 0.527 | 5.62× | 2.79× | 3.21× |
| SPY 8,298 | 2.347 | 0.675 | 5.568 | 0.970 | 3.48× | 5.74× | 2.42× |
| 10,000 | 2.015 | 0.791 | 7.064 | 1.274 | 2.55× | 5.54× | 1.58× |
| 100,000 | 10.088 | 6.647 | 33.817 | 11.872 | 1.52× | 2.85× | 0.85× |
| 1,000,000 | 133.400 | 61.451 | 397.616 | 122.934 | 2.17× | 3.23× | 1.09× |
| 10,000,000 | 2,997.501 | 727.932 | 5,387.588 | 1,398.480 | 4.12× | 3.85× | 2.14× |

## Full suite after preparation

Median elapsed milliseconds. A ratio above 1 favors Blood.

| Returns | Polars | Native | TS | WASM | Polars / native | TS / WASM | Polars / WASM |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1,000 | 1.632 | 0.115 | 0.628 | 0.131 | 14.21× | 4.78× | 12.43× |
| 5,000 | 1.681 | 0.301 | 1.386 | 0.525 | 5.59× | 2.64× | 3.20× |
| SPY 8,298 | 2.334 | 0.674 | 5.310 | 0.969 | 3.46× | 5.48× | 2.41× |
| 10,000 | 2.005 | 0.791 | 6.809 | 1.272 | 2.54× | 5.35× | 1.58× |
| 100,000 | 10.071 | 6.647 | 31.837 | 11.822 | 1.52× | 2.69× | 0.85× |
| 1,000,000 | 133.372 | 61.450 | 377.186 | 122.348 | 2.17× | 3.08× | 1.09× |
| 10,000,000 | 2,997.468 | 727.931 | 5,123.688 | 1,392.783 | 4.12× | 3.68× | 2.15× |

## 24 independent calls with repeated preparation

Median elapsed milliseconds. A ratio above 1 favors Blood.

| Returns | Polars | Native | TS | WASM | Polars / native | TS / WASM | Polars / WASM |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1,000 | 1.979 | 0.193 | 2.281 | 0.162 | 10.25× | 14.09× | 12.23× |
| 5,000 | 1.720 | 0.459 | 6.926 | 0.593 | 3.75× | 11.67× | 2.90× |
| SPY 8,298 | 2.282 | 0.732 | 6.434 | 1.242 | 3.12× | 5.18× | 1.84× |
| 10,000 | 2.205 | 1.214 | 12.448 | 1.423 | 1.82× | 8.75× | 1.55× |
| 100,000 | 10.141 | 6.610 | 79.584 | 14.143 | 1.53× | 5.63× | 0.72× |
| 1,000,000 | 151.816 | 61.502 | 1,001.947 | 165.293 | 2.47× | 6.06× | 0.92× |
| 10,000,000 | 2,716.910 | 984.221 | 10,898.581 | 1,554.733 | 2.76× | 7.01× | 1.75× |

## Isolated metric wins

Counts compare each metric’s median. A win by one microsecond and a win by one second count equally. Use the elapsed suite measurements for workload decisions.

| Mode | Returns | Polars over TS | Native over Polars | WASM over TS | WASM over Polars |
|---|---|---:|---:|---:|---:|
| blocked | 1,000 | 2/24 | 24/24 | 18/24 | 24/24 |
| blocked | 5,000 | 17/24 | 17/24 | 18/24 | 11/24 |
| blocked | SPY 8,298 | 19/24 | 15/24 | 17/24 | 10/24 |
| blocked | 10,000 | 19/24 | 12/24 | 19/24 | 9/24 |
| ready | 1,000 | 6/24 | 24/24 | 23/24 | 24/24 |
| ready | 5,000 | 16/24 | 20/24 | 24/24 | 15/24 |
| ready | SPY 8,298 | 17/24 | 17/24 | 24/24 | 12/24 |
| ready | 10,000 | 19/24 | 14/24 | 24/24 | 10/24 |
| ready | 100,000 | 21/24 | 9/24 | 24/24 | 6/24 |
| ready | 1,000,000 | 21/24 | 12/24 | 24/24 | 6/24 |
| ready | 10,000,000 | 21/24 | 15/24 | 24/24 | 6/24 |
| caller | 1,000 | 15/24 | 23/24 | 24/24 | 24/24 |
| caller | 5,000 | 21/24 | 18/24 | 24/24 | 16/24 |
| caller | SPY 8,298 | 21/24 | 18/24 | 24/24 | 11/24 |
| caller | 10,000 | 21/24 | 11/24 | 24/24 | 10/24 |
| caller | 100,000 | 24/24 | 9/24 | 24/24 | 6/24 |
| caller | 1,000,000 | 24/24 | 12/24 | 24/24 | 5/24 |
| caller | 10,000,000 | 22/24 | 15/24 | 24/24 | 6/24 |

## Ten million returns by metric

Preloaded median milliseconds. Three measured suites per implementation.

| Metric | Polars | Native | TS | WASM | Fastest |
|---|---:|---:|---:|---:|---|
| comp | 22.690 | 15.280 | 92.392 | 15.294 | Native Blood |
| cagr | 26.363 | 15.816 | 197.286 | 15.741 | Blood WASM |
| avg_return | 10.891 | 7.313 | 104.284 | 11.952 | Native Blood |
| avg_win | 14.539 | 14.095 | 161.691 | 79.051 | Native Blood |
| avg_loss | 15.654 | 11.840 | 142.009 | 66.827 | Native Blood |
| best | 8.610 | 12.883 | 123.247 | 10.005 | Python/Polars |
| worst | 8.452 | 12.150 | 107.858 | 9.775 | Python/Polars |
| win_rate | 11.188 | 13.593 | 194.245 | 67.031 | Python/Polars |
| profit_factor | 27.618 | 11.099 | 163.464 | 69.702 | Native Blood |
| payoff_ratio | 34.538 | 11.420 | 316.546 | 75.706 | Native Blood |
| volatility | 11.142 | 30.146 | 79.969 | 42.744 | Python/Polars |
| var | 14.866 | 34.679 | 96.015 | 48.761 | Python/Polars |
| cvar | 25.420 | 54.087 | 186.901 | 58.328 | Python/Polars |
| max_drawdown | 159.639 | 33.959 | 125.819 | 23.052 | Blood WASM |
| sharpe | 23.526 | 31.667 | 180.519 | 31.689 | Python/Polars |
| sortino | 30.007 | 15.176 | 223.096 | 51.540 | Native Blood |
| calmar | 180.714 | 32.772 | 316.657 | 22.494 | Blood WASM |
| omega | 34.500 | 13.752 | 235.667 | 81.611 | Native Blood |
| gain_to_pain_ratio | 20.901 | 13.420 | 143.807 | 78.209 | Native Blood |
| tail_ratio | 87.021 | 138.792 | 359.954 | 136.242 | Python/Polars |
| common_sense_ratio | 126.933 | 142.820 | 540.188 | 212.996 | Python/Polars |
| kelly_criterion | 50.307 | 11.212 | 500.070 | 67.666 | Native Blood |
| skewness | 878.778 | 42.919 | 101.104 | 50.871 | Native Blood |
| kurtosis | 1,055.101 | 21.440 | 112.372 | 26.250 | Native Blood |

## Timing spread and memory at ten million returns

Times include one preparation. Peak RSS is the process high-water mark, including runtime, inputs, scratch space and warmup.

| Implementation | Min ms | Median ms | Max ms | Peak MiB | Time in two tail metrics |
|---|---:|---:|---:|---:|---:|
| Python/Polars | 2,537.3 | 2,997.5 | 3,482.2 | 779.4 | 7.5% |
| Native Blood | 711.3 | 727.9 | 767.9 | 207.5 | 38.3% |
| TypeScript | 4,875.5 | 5,387.6 | 5,424.4 | 1302.6 | 18.2% |
| Blood WASM | 1,300.5 | 1,398.5 | 1,456.4 | 288.6 | 25.3% |
