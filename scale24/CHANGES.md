# Effect of the Blood optimizations

Each ratio divides the previous median by the new median. A value above 1 means the new run was faster. [All timings and changes](changes.csv) · [Original observations](baseline/samples.jsonl) · [New observations](samples.jsonl)

The two runs used identical input hashes and pinned reference commits. They ran sequentially in separate sessions. Differences in the unchanged baselines illustrate run-to-run variation.

## Entire suite with one input preparation

| Returns | Native before, ms | Native after, ms | Speedup | WASM before, ms | WASM after, ms | Speedup |
|---|---:|---:|---:|---:|---:|---:|
| 1,000 | 0.410 | 0.115 | 3.56× | 0.365 | 0.132 | 2.77× |
| 5,000 | 1.822 | 0.301 | 6.06× | 2.266 | 0.527 | 4.30× |
| SPY 8,298 | 3.033 | 0.675 | 4.49× | 5.043 | 0.970 | 5.20× |
| 10,000 | 3.770 | 0.791 | 4.77× | 4.676 | 1.274 | 3.67× |
| 100,000 | 43.245 | 6.647 | 6.51× | 58.121 | 11.872 | 4.90× |
| 1,000,000 | 518.633 | 61.451 | 8.44× | 716.568 | 122.934 | 5.83× |
| 10,000,000 | 6,274.855 | 727.932 | 8.62× | 7,267.378 | 1,398.480 | 5.20× |

## Ten million returns with input already prepared

| Metric | Native before, ms | Native after, ms | Speedup | WASM before, ms | WASM after, ms | Speedup |
|---|---:|---:|---:|---:|---:|---:|
| comp | 96.362 | 15.280 | 6.31× | 131.682 | 15.294 | 8.61× |
| cagr | 96.455 | 15.816 | 6.10× | 131.254 | 15.741 | 8.34× |
| avg_return | 97.379 | 7.313 | 13.32× | 135.562 | 11.952 | 11.34× |
| avg_win | 115.380 | 14.095 | 8.19× | 158.669 | 79.051 | 2.01× |
| avg_loss | 96.268 | 11.840 | 8.13× | 135.293 | 66.827 | 2.02× |
| best | 96.109 | 12.883 | 7.46× | 131.914 | 10.005 | 13.18× |
| worst | 96.711 | 12.150 | 7.96× | 133.046 | 9.775 | 13.61× |
| win_rate | 96.760 | 13.593 | 7.12× | 133.044 | 67.031 | 1.98× |
| profit_factor | 122.220 | 11.099 | 11.01× | 131.872 | 69.702 | 1.89× |
| payoff_ratio | 96.358 | 11.420 | 8.44× | 131.510 | 75.706 | 1.74× |
| volatility | 25.969 | 30.146 | 0.86× | 30.868 | 42.744 | 0.72× |
| var | 95.935 | 34.679 | 2.77× | 136.165 | 48.761 | 2.79× |
| cvar | 110.801 | 54.087 | 2.05× | 171.285 | 58.328 | 2.94× |
| max_drawdown | 29.321 | 33.959 | 0.86× | 22.676 | 23.052 | 0.98× |
| sharpe | 26.003 | 31.667 | 0.82× | 31.316 | 31.689 | 0.99× |
| sortino | 14.319 | 15.176 | 0.94× | 48.334 | 51.540 | 0.94× |
| calmar | 96.646 | 32.772 | 2.95× | 130.852 | 22.494 | 5.82× |
| omega | 105.199 | 13.752 | 7.65× | 137.786 | 81.611 | 1.69× |
| gain_to_pain_ratio | 96.486 | 13.420 | 7.19× | 131.546 | 78.209 | 1.68× |
| tail_ratio | 2,162.033 | 138.792 | 15.58× | 2,281.952 | 136.242 | 16.75× |
| common_sense_ratio | 2,158.994 | 142.820 | 15.12× | 2,274.750 | 212.996 | 10.68× |
| kelly_criterion | 96.639 | 11.212 | 8.62× | 142.406 | 67.666 | 2.10× |
| skewness | 103.583 | 42.919 | 2.41× | 139.601 | 50.871 | 2.74× |
| kurtosis | 103.936 | 21.440 | 4.85× | 141.116 | 26.250 | 5.38× |

## Ten million returns across all four implementations

Times include one preparation. The last column measures the median share of each suite spent on tail ratio and common-sense ratio together.

| Implementation | Before, ms | After, ms | Ratio | Tail share before → after |
|---|---:|---:|---:|---:|
| Python/Polars | 2,101.891 | 2,997.501 | 0.70× | 9.9% → 7.5% |
| Native Blood | 6,274.855 | 727.932 | 8.62× | 68.9% → 38.3% |
| TypeScript | 4,700.932 | 5,387.588 | 0.87× | 18.6% → 18.2% |
| Blood WASM | 7,267.378 | 1,398.480 | 5.20× | 62.7% → 25.3% |
