# Hybrid packages across 24 metrics

The primary comparison runs all 24 metrics on one series and prepares the input once. Measurements use one core on the same host. [Method and limitations](README.md) · [Interactive chart](charts.html) · [All comparisons](comparisons.csv) · [Raw samples](samples.jsonl) · [Existing API timings](../README.md#existing-apis-with-no-caller-changes) · [Application samples](applications.json)

Native means the installed hybrid Python wheel. WASM means the installed hybrid npm package running in Node. All calls use public APIs including guard checks, conversions and fallbacks.

## One report24 call versus 24 public calls

Median milliseconds including one input preparation. Python receives a Polars Series and Node receives a number array. Each speedup divides the original upstream time by the fused time. The hybrid scalar columns use 24 independent calls in the same package version.

| Returns | Python | Hybrid scalar | Python report24 | Speedup | TS | Hybrid scalar | TS report24 | Speedup |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1,000 | 1.372 | 1.166 | 0.024 | 57.67× | 0.566 | 0.319 | 0.066 | 8.52× |
| 5,000 | 1.660 | 1.553 | 0.074 | 22.40× | 4.076 | 1.623 | 0.176 | 23.13× |
| SPY 8,298 | 1.904 | 1.734 | 0.168 | 11.32× | 5.644 | 2.439 | 0.343 | 16.47× |
| 10,000 | 1.987 | 1.896 | 0.195 | 10.19× | 6.241 | 2.876 | 0.400 | 15.62× |
| 100,000 | 9.123 | 10.289 | 1.894 | 4.82× | 32.543 | 28.630 | 4.278 | 7.61× |
| 1,000,000 | 85.876 | 92.813 | 19.272 | 4.46× | 351.677 | 301.113 | 45.452 | 7.74× |
| 10,000,000 | 1,977.886 | 1,195.796 | 212.820 | 9.29× | 4,454.899 | 3,084.677 | 498.287 | 8.94× |

All 22,080 timed batch outputs passed. The largest preflight error used 22.407% of tolerance. Preflight instrumentation observed one successful fused call on each timed input and a fallback on the overflow stress series. [Preflight](batch_values.json) · [Raw timings](batch.jsonl) · [Ratios](batch.csv)

### Fused timings by input type

Ready excludes public input preparation. Buffer takes NumPy or Float64Array directly. Min, max and peak RSS cover the one-preparation worker. The public API materializes the complete result inside every timing.

| Returns | Package | Ready ms | Buffer ms | Min ms | Max ms | Peak MiB |
|---|---|---:|---:|---:|---:|---:|
| 1,000 | native | 0.022 | 0.024 | 0.022 | 0.073 | 127.4 |
| 1,000 | wasm | 0.025 | 0.023 | 0.040 | 0.212 | 81.4 |
| 5,000 | native | 0.072 | 0.075 | 0.071 | 0.141 | 127.2 |
| 5,000 | wasm | 0.094 | 0.087 | 0.160 | 2.469 | 81.3 |
| SPY 8,298 | native | 0.166 | 0.169 | 0.165 | 0.232 | 127.5 |
| SPY 8,298 | wasm | 0.211 | 0.194 | 0.315 | 2.783 | 82.4 |
| 10,000 | native | 0.193 | 0.197 | 0.191 | 0.264 | 127.8 |
| 10,000 | wasm | 0.241 | 0.237 | 0.378 | 0.752 | 80.2 |
| 100,000 | native | 1.889 | 1.899 | 1.874 | 1.910 | 128.8 |
| 100,000 | wasm | 2.360 | 2.208 | 3.799 | 11.608 | 100.4 |
| 1,000,000 | native | 19.257 | 18.857 | 18.723 | 19.473 | 142.7 |
| 1,000,000 | wasm | 22.655 | 21.746 | 42.709 | 54.291 | 268.3 |
| 10,000,000 | native | 212.798 | 212.369 | 212.456 | 213.214 | 279.9 |
| 10,000,000 | wasm | 255.255 | 243.948 | 497.949 | 503.694 | 621.1 |

## Individual API calls

## Numerical checks

All 1,344 metric, dataset, implementation and path combinations produced finite values in the preflight check. The largest error consumed 22.407% of the allowed tolerance (10000000 wasm_ready kurtosis). All 44,160 timed scalar results and 19,200 blocked control results passed. The separate positive-drift stress input gave infinity for comp, cagr, calmar on all four implementations. Those results are excluded from timings.

## Full suite with one preparation

Median elapsed milliseconds. A ratio above 1 favors Blood.

| Returns | Polars | Native | TS | WASM | Polars / native | TS / WASM | Polars / WASM |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1,000 | 1.372 | 1.166 | 0.566 | 0.319 | 1.18× | 1.78× | 4.30× |
| 5,000 | 1.660 | 1.553 | 4.076 | 1.623 | 1.07× | 2.51× | 1.02× |
| SPY 8,298 | 1.904 | 1.734 | 5.644 | 2.439 | 1.10× | 2.31× | 0.78× |
| 10,000 | 1.987 | 1.896 | 6.241 | 2.876 | 1.05× | 2.17× | 0.69× |
| 100,000 | 9.123 | 10.289 | 32.543 | 28.630 | 0.89× | 1.14× | 0.32× |
| 1,000,000 | 85.876 | 92.813 | 351.677 | 301.113 | 0.93× | 1.17× | 0.29× |
| 10,000,000 | 1,977.886 | 1,195.796 | 4,454.899 | 3,084.677 | 1.65× | 1.44× | 0.64× |

## Full suite after preparation

Median elapsed milliseconds. A ratio above 1 favors Blood.

| Returns | Polars | Native | TS | WASM | Polars / native | TS / WASM | Polars / WASM |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1,000 | 1.363 | 1.159 | 0.544 | 0.299 | 1.18× | 1.82× | 4.56× |
| 5,000 | 1.651 | 1.545 | 3.988 | 1.537 | 1.07× | 2.59× | 1.07× |
| SPY 8,298 | 1.895 | 1.725 | 5.483 | 2.295 | 1.10× | 2.39× | 0.83× |
| 10,000 | 1.978 | 1.888 | 6.068 | 2.713 | 1.05× | 2.24× | 0.73× |
| 100,000 | 9.111 | 10.279 | 30.619 | 26.559 | 0.89× | 1.15× | 0.34× |
| 1,000,000 | 85.848 | 92.793 | 328.664 | 278.001 | 0.93× | 1.18× | 0.31× |
| 10,000,000 | 1,977.857 | 1,195.766 | 4,227.217 | 2,842.304 | 1.65× | 1.49× | 0.70× |

## 24 independent calls with repeated preparation

Median elapsed milliseconds. A ratio above 1 favors Blood.

| Returns | Polars | Native | TS | WASM | Polars / native | TS / WASM | Polars / WASM |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1,000 | 1.436 | 1.270 | 0.710 | 0.798 | 1.13× | 0.89× | 1.80× |
| 5,000 | 1.718 | 1.669 | 3.216 | 3.519 | 1.03× | 0.91× | 0.49× |
| SPY 8,298 | 1.937 | 1.848 | 9.051 | 5.512 | 1.05× | 1.64× | 0.35× |
| 10,000 | 2.051 | 1.984 | 10.231 | 6.633 | 1.03× | 1.54× | 0.31× |
| 100,000 | 9.178 | 10.422 | 66.104 | 67.850 | 0.88× | 0.97× | 0.14× |
| 1,000,000 | 86.032 | 92.907 | 869.533 | 899.546 | 0.93× | 0.97× | 0.10× |
| 10,000,000 | 2,039.288 | 1,190.315 | 9,361.514 | 8,772.271 | 1.71× | 1.07× | 0.23× |

## Isolated metric wins

Counts compare each metric’s median. A win by one microsecond and a win by one second count equally. Use the elapsed suite measurements for workload decisions.

| Mode | Returns | Polars over TS | Native over Polars | WASM over TS | WASM over Polars |
|---|---|---:|---:|---:|---:|
| blocked | 1,000 | 8/24 | 4/24 | 7/24 | 12/24 |
| blocked | 5,000 | 15/24 | 3/24 | 3/24 | 5/24 |
| blocked | SPY 8,298 | 18/24 | 4/24 | 7/24 | 4/24 |
| blocked | 10,000 | 18/24 | 4/24 | 8/24 | 4/24 |
| ready | 1,000 | 6/24 | 6/24 | 8/24 | 17/24 |
| ready | 5,000 | 17/24 | 5/24 | 7/24 | 5/24 |
| ready | SPY 8,298 | 19/24 | 6/24 | 9/24 | 5/24 |
| ready | 10,000 | 19/24 | 4/24 | 9/24 | 4/24 |
| ready | 100,000 | 21/24 | 4/24 | 9/24 | 4/24 |
| ready | 1,000,000 | 22/24 | 4/24 | 14/24 | 4/24 |
| ready | 10,000,000 | 21/24 | 8/24 | 17/24 | 4/24 |
| caller | 1,000 | 14/24 | 6/24 | 3/24 | 8/24 |
| caller | 5,000 | 20/24 | 5/24 | 4/24 | 3/24 |
| caller | SPY 8,298 | 21/24 | 4/24 | 12/24 | 4/24 |
| caller | 10,000 | 21/24 | 4/24 | 10/24 | 4/24 |
| caller | 100,000 | 24/24 | 4/24 | 6/24 | 0/24 |
| caller | 1,000,000 | 24/24 | 5/24 | 7/24 | 0/24 |
| caller | 10,000,000 | 22/24 | 8/24 | 13/24 | 2/24 |

## Ten million returns by metric

Preloaded median milliseconds. Three measured suites per implementation.

| Metric | Polars | Native | TS | WASM | Fastest |
|---|---:|---:|---:|---:|---|
| comp | 22.561 | 26.077 | 69.372 | 73.211 | Python/Polars |
| cagr | 24.853 | 29.577 | 123.815 | 67.680 | Python/Polars |
| avg_return | 9.562 | 18.817 | 95.910 | 62.983 | Python/Polars |
| avg_win | 13.430 | 22.720 | 128.811 | 120.832 | Python/Polars |
| avg_loss | 13.708 | 22.517 | 120.764 | 120.650 | Python/Polars |
| best | 6.765 | 23.026 | 87.921 | 64.544 | Python/Polars |
| worst | 6.704 | 23.044 | 83.829 | 65.004 | Python/Polars |
| win_rate | 9.591 | 22.312 | 127.429 | 125.124 | Python/Polars |
| profit_factor | 23.611 | 22.365 | 131.879 | 120.981 | Hybrid Python |
| payoff_ratio | 29.819 | 22.402 | 309.443 | 120.644 | Hybrid Python |
| volatility | 9.673 | 45.432 | 71.223 | 82.504 | Python/Polars |
| var | 12.920 | 82.093 | 78.545 | 95.140 | Python/Polars |
| cvar | 21.980 | 100.562 | 170.202 | 106.649 | Python/Polars |
| max_drawdown | 145.360 | 42.461 | 83.312 | 72.977 | Hybrid Python |
| sharpe | 16.154 | 48.985 | 165.465 | 205.272 | Python/Polars |
| sortino | 23.325 | 30.050 | 213.998 | 204.383 | Python/Polars |
| calmar | 172.163 | 45.691 | 281.822 | 80.638 | Hybrid Python |
| omega | 27.628 | 27.031 | 217.440 | 219.953 | Hybrid Python |
| gain_to_pain_ratio | 16.587 | 25.432 | 117.685 | 121.665 | Python/Polars |
| tail_ratio | 81.421 | 164.090 | 329.809 | 185.590 | Python/Polars |
| common_sense_ratio | 108.960 | 168.011 | 490.706 | 244.644 | Python/Polars |
| kelly_criterion | 45.720 | 22.929 | 463.124 | 120.626 | Hybrid Python |
| skewness | 574.755 | 91.173 | 88.583 | 103.395 | TypeScript |
| kurtosis | 547.958 | 70.762 | 91.274 | 79.673 | Hybrid Python |

## Timing spread and memory at ten million returns

Times include one preparation. Peak RSS is the process high-water mark, including runtime, inputs, scratch space and warmup.

| Implementation | Min ms | Median ms | Max ms | Peak MiB | Time in two tail metrics |
|---|---:|---:|---:|---:|---:|
| Python/Polars | 1,923.9 | 1,977.9 | 2,042.8 | 780.5 | 9.7% |
| Hybrid Python | 1,193.6 | 1,195.8 | 1,222.4 | 284.1 | 27.7% |
| TypeScript | 4,387.0 | 4,454.9 | 4,457.7 | 1532.9 | 19.0% |
| Hybrid TS | 3,057.0 | 3,084.7 | 3,209.9 | 1175.7 | 13.9% |

## Integration control

Median milliseconds for 24 calls on prepared inputs. Public uses the hybrid package. Buffer uses the standalone binding with a typed buffer. Resident calls the kernel on data already in target memory. These are separate runs. [Control samples](control.jsonl)

| Returns | Target | Public | Buffer | Resident | Public / resident |
|---|---|---:|---:|---:|---:|
| 10,000 | Native | 1.895 | 0.766 | 0.652 | 2.91× |
| 10,000 | WASM | 2.723 | 1.249 | 1.217 | 2.24× |
| 1,000,000 | Native | 92.992 | 60.768 | 59.067 | 1.57× |
| 1,000,000 | WASM | 276.539 | 127.717 | 116.104 | 2.38× |
