# Previous hybrid scalar benchmark (blood.2)

Archived summary from commit `498a27e`. See the [current report](RESULTS.md) for blood.3.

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
