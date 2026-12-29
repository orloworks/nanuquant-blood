# Hybrid packages across 24 metrics

The primary comparison runs all 24 metrics on one series and prepares the input once. Measurements use one core on the same host. [Method and limitations](README.md) · [Interactive chart](charts.html) · [All comparisons](comparisons.csv) · [Raw samples](samples.jsonl)

Native means the installed hybrid Python wheel. WASM means the installed hybrid npm package running in Node. All calls use public APIs including guard checks, conversions and fallbacks.

## One report24 call versus 24 public calls

Median milliseconds including one input preparation. Python receives a Polars Series and Node receives a number array. Each speedup divides the original upstream time by the fused time. The hybrid scalar columns use 24 independent calls in the same package version.

| Returns | Python | Hybrid scalar | Python report24 | Speedup | TS | Hybrid scalar | TS report24 | Speedup |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1,000 | 1.351 | 1.145 | 0.024 | 56.09× | 0.709 | 0.332 | 0.060 | 11.78× |
| 5,000 | 1.644 | 1.579 | 0.075 | 21.87× | 3.959 | 1.610 | 0.181 | 21.91× |
| SPY 8,298 | 1.884 | 1.730 | 0.169 | 11.15× | 5.569 | 2.426 | 0.359 | 15.52× |
| 10,000 | 1.965 | 1.885 | 0.198 | 9.95× | 6.124 | 2.880 | 0.414 | 14.79× |
| 100,000 | 8.995 | 10.243 | 1.897 | 4.74× | 32.711 | 28.678 | 4.262 | 7.68× |
| 1,000,000 | 115.057 | 93.388 | 18.849 | 6.10× | 367.438 | 312.512 | 45.890 | 8.01× |
| 10,000,000 | 1,729.802 | 1,206.176 | 213.037 | 8.12× | 4,413.602 | 3,124.226 | 494.265 | 8.93× |

All 22,080 timed batch outputs passed. The largest preflight error used 22.407% of tolerance. Preflight instrumentation observed one successful fused call on each timed input and a fallback on the overflow stress series. [Preflight](batch_values.json) · [Raw timings](batch.jsonl) · [Ratios](batch.csv)

### Fused timings by input type

Ready excludes public input preparation. Buffer takes NumPy or Float64Array directly. Min, max and peak RSS cover the one-preparation worker. The public API materializes the complete result inside every timing.

| Returns | Package | Ready ms | Buffer ms | Min ms | Max ms | Peak MiB |
|---|---|---:|---:|---:|---:|---:|
| 1,000 | native | 0.022 | 0.024 | 0.022 | 0.031 | 121.4 |
| 1,000 | wasm | 0.019 | 0.017 | 0.034 | 1.241 | 79.8 |
| 5,000 | native | 0.073 | 0.073 | 0.071 | 0.087 | 121.6 |
| 5,000 | wasm | 0.100 | 0.089 | 0.168 | 2.507 | 79.6 |
| SPY 8,298 | native | 0.167 | 0.171 | 0.166 | 0.189 | 121.6 |
| SPY 8,298 | wasm | 0.214 | 0.189 | 0.320 | 2.899 | 80.5 |
| 10,000 | native | 0.195 | 0.199 | 0.192 | 0.219 | 121.8 |
| 10,000 | wasm | 0.254 | 0.248 | 0.390 | 0.947 | 80.6 |
| 100,000 | native | 1.893 | 1.905 | 1.879 | 1.944 | 123.0 |
| 100,000 | wasm | 2.315 | 2.220 | 3.753 | 9.452 | 98.4 |
| 1,000,000 | native | 18.827 | 18.856 | 18.732 | 18.915 | 136.7 |
| 1,000,000 | wasm | 22.786 | 22.104 | 43.122 | 53.988 | 266.2 |
| 10,000,000 | native | 213.012 | 212.797 | 212.995 | 213.965 | 274.1 |
| 10,000,000 | wasm | 256.127 | 244.595 | 490.358 | 499.131 | 620.9 |

## Individual API calls

## Numerical checks

All 1,344 metric, dataset, implementation and path combinations produced finite values in the preflight check. The largest error consumed 22.407% of the allowed tolerance (10000000 wasm_ready kurtosis). All 44,160 timed scalar results and 19,200 blocked control results passed. The separate positive-drift stress input gave infinity for comp, cagr, calmar on all four implementations. Those results are excluded from timings.

## Full suite with one preparation

Median elapsed milliseconds. A ratio above 1 favors Blood.

| Returns | Polars | Native | TS | WASM | Polars / native | TS / WASM | Polars / WASM |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1,000 | 1.351 | 1.145 | 0.709 | 0.332 | 1.18× | 2.14× | 4.07× |
| 5,000 | 1.644 | 1.579 | 3.959 | 1.610 | 1.04× | 2.46× | 1.02× |
| SPY 8,298 | 1.884 | 1.730 | 5.569 | 2.426 | 1.09× | 2.30× | 0.78× |
| 10,000 | 1.965 | 1.885 | 6.124 | 2.880 | 1.04× | 2.13× | 0.68× |
| 100,000 | 8.995 | 10.243 | 32.711 | 28.678 | 0.88× | 1.14× | 0.31× |
| 1,000,000 | 115.057 | 93.388 | 367.438 | 312.512 | 1.23× | 1.18× | 0.37× |
| 10,000,000 | 1,729.802 | 1,206.176 | 4,413.602 | 3,124.226 | 1.43× | 1.41× | 0.55× |

## Full suite after preparation

Median elapsed milliseconds. A ratio above 1 favors Blood.

| Returns | Polars | Native | TS | WASM | Polars / native | TS / WASM | Polars / WASM |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1,000 | 1.342 | 1.137 | 0.689 | 0.312 | 1.18× | 2.21× | 4.30× |
| 5,000 | 1.634 | 1.571 | 3.871 | 1.525 | 1.04× | 2.54× | 1.07× |
| SPY 8,298 | 1.875 | 1.721 | 5.412 | 2.288 | 1.09× | 2.37× | 0.82× |
| 10,000 | 1.954 | 1.877 | 5.939 | 2.720 | 1.04× | 2.18× | 0.72× |
| 100,000 | 8.983 | 10.232 | 30.747 | 26.675 | 0.88× | 1.15× | 0.34× |
| 1,000,000 | 115.029 | 93.364 | 344.627 | 288.381 | 1.23× | 1.20× | 0.40× |
| 10,000,000 | 1,729.773 | 1,206.142 | 4,195.448 | 2,895.921 | 1.43× | 1.45× | 0.60× |

## 24 independent calls with repeated preparation

Median elapsed milliseconds. A ratio above 1 favors Blood.

| Returns | Polars | Native | TS | WASM | Polars / native | TS / WASM | Polars / WASM |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1,000 | 1.432 | 1.264 | 0.718 | 0.782 | 1.13× | 0.92× | 1.83× |
| 5,000 | 1.715 | 1.686 | 3.235 | 3.504 | 1.02× | 0.92× | 0.49× |
| SPY 8,298 | 1.927 | 1.813 | 5.288 | 5.596 | 1.06× | 0.95× | 0.34× |
| 10,000 | 2.040 | 2.003 | 6.263 | 6.653 | 1.02× | 0.94× | 0.31× |
| 100,000 | 9.319 | 10.439 | 67.818 | 67.788 | 0.89× | 1.00× | 0.14× |
| 1,000,000 | 108.729 | 92.930 | 859.172 | 905.213 | 1.17× | 0.95× | 0.12× |
| 10,000,000 | 1,639.341 | 1,199.038 | 9,512.940 | 8,737.513 | 1.37× | 1.09× | 0.19× |

## Isolated metric wins

Counts compare each metric’s median. A win by one microsecond and a win by one second count equally. Use the elapsed suite measurements for workload decisions.

| Mode | Returns | Polars over TS | Native over Polars | WASM over TS | WASM over Polars |
|---|---|---:|---:|---:|---:|
| blocked | 1,000 | 7/24 | 4/24 | 6/24 | 13/24 |
| blocked | 5,000 | 16/24 | 3/24 | 5/24 | 5/24 |
| blocked | SPY 8,298 | 17/24 | 4/24 | 7/24 | 4/24 |
| blocked | 10,000 | 18/24 | 4/24 | 8/24 | 4/24 |
| ready | 1,000 | 7/24 | 6/24 | 8/24 | 18/24 |
| ready | 5,000 | 17/24 | 5/24 | 7/24 | 6/24 |
| ready | SPY 8,298 | 19/24 | 6/24 | 9/24 | 5/24 |
| ready | 10,000 | 19/24 | 4/24 | 9/24 | 4/24 |
| ready | 100,000 | 21/24 | 4/24 | 9/24 | 4/24 |
| ready | 1,000,000 | 21/24 | 5/24 | 12/24 | 4/24 |
| ready | 10,000,000 | 21/24 | 8/24 | 17/24 | 4/24 |
| caller | 1,000 | 15/24 | 6/24 | 4/24 | 8/24 |
| caller | 5,000 | 20/24 | 5/24 | 5/24 | 3/24 |
| caller | SPY 8,298 | 21/24 | 4/24 | 4/24 | 4/24 |
| caller | 10,000 | 21/24 | 4/24 | 6/24 | 4/24 |
| caller | 100,000 | 24/24 | 4/24 | 6/24 | 0/24 |
| caller | 1,000,000 | 24/24 | 4/24 | 7/24 | 0/24 |
| caller | 10,000,000 | 22/24 | 8/24 | 13/24 | 2/24 |

## Ten million returns by metric

Preloaded median milliseconds. Three measured suites per implementation.

| Metric | Polars | Native | TS | WASM | Fastest |
|---|---:|---:|---:|---:|---|
| comp | 22.172 | 26.808 | 70.660 | 67.615 | Python/Polars |
| cagr | 25.202 | 30.734 | 126.226 | 67.559 | Python/Polars |
| avg_return | 10.305 | 19.823 | 97.089 | 62.521 | Python/Polars |
| avg_win | 14.397 | 23.365 | 130.388 | 120.668 | Python/Polars |
| avg_loss | 14.320 | 23.264 | 121.319 | 120.916 | Python/Polars |
| best | 7.596 | 23.858 | 87.459 | 63.555 | Python/Polars |
| worst | 7.490 | 23.889 | 83.617 | 63.642 | Python/Polars |
| win_rate | 10.278 | 23.345 | 125.980 | 120.808 | Python/Polars |
| profit_factor | 26.285 | 23.257 | 131.201 | 120.983 | Hybrid Python |
| payoff_ratio | 31.562 | 23.209 | 298.963 | 120.720 | Hybrid Python |
| volatility | 10.784 | 47.351 | 72.003 | 82.356 | Python/Polars |
| var | 13.929 | 81.243 | 78.025 | 95.153 | Python/Polars |
| cvar | 23.504 | 98.692 | 164.654 | 106.389 | Python/Polars |
| max_drawdown | 142.947 | 42.709 | 82.750 | 73.470 | Hybrid Python |
| sharpe | 17.605 | 50.796 | 164.129 | 206.931 | Python/Polars |
| sortino | 24.508 | 30.589 | 213.454 | 222.885 | Python/Polars |
| calmar | 172.796 | 46.317 | 276.856 | 80.712 | Hybrid Python |
| omega | 28.673 | 27.879 | 216.152 | 228.370 | Hybrid Python |
| gain_to_pain_ratio | 17.705 | 23.969 | 116.597 | 125.363 | Python/Polars |
| tail_ratio | 82.068 | 161.684 | 325.448 | 189.534 | Python/Polars |
| common_sense_ratio | 110.260 | 167.063 | 486.746 | 253.369 | Python/Polars |
| kelly_criterion | 48.918 | 23.752 | 459.116 | 128.242 | Hybrid Python |
| skewness | 439.538 | 89.514 | 86.895 | 107.953 | TypeScript |
| kurtosis | 429.333 | 70.221 | 90.425 | 80.881 | Hybrid Python |

## Timing spread and memory at ten million returns

Times include one preparation. Peak RSS is the process high-water mark, including runtime, inputs, scratch space and warmup.

| Implementation | Min ms | Median ms | Max ms | Peak MiB | Time in two tail metrics |
|---|---:|---:|---:|---:|---:|
| Python/Polars | 1,665.8 | 1,729.8 | 1,798.8 | 784.6 | 11.4% |
| Hybrid Python | 1,203.8 | 1,206.2 | 1,206.8 | 284.2 | 27.4% |
| TypeScript | 4,333.9 | 4,413.6 | 4,426.2 | 1533.4 | 19.0% |
| Hybrid TS | 3,115.1 | 3,124.2 | 3,260.0 | 1158.3 | 13.9% |

## Integration control

Median milliseconds for 24 calls on prepared inputs. Public uses the hybrid package. Buffer uses the standalone binding with a typed buffer. Resident calls the kernel on data already in target memory. These are separate runs. [Control samples](control.jsonl)

| Returns | Target | Public | Buffer | Resident | Public / resident |
|---|---|---:|---:|---:|---:|
| 10,000 | Native | 1.914 | 0.764 | 0.651 | 2.94× |
| 10,000 | WASM | 2.692 | 1.242 | 1.199 | 2.25× |
| 1,000,000 | Native | 93.192 | 60.778 | 58.368 | 1.60× |
| 1,000,000 | WASM | 287.709 | 128.774 | 116.663 | 2.47× |
