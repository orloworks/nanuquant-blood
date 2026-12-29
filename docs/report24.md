# Compute 24 metrics with one call

The hybrid packages add `report24` alongside the existing functions. Use it for a daily report at the default settings. For a single metric, keep the individual call. Calling 24 functions separately still runs 24 calls. The packages never cache results by array identity, so changes to an input between calls are visible.

Follow the [build and installation guide](quickstart.md) to install the blood.3 candidates.

## Python

```python
import numpy as np
import nanuquant as nq

returns = np.array([0.01, -0.02, 0.015, 0.004], dtype=np.float64)
report = nq.report24(returns)
print(report["sharpe"], report["max_drawdown"])
```

Both one-dimensional NumPy arrays and Polars Series work. A contiguous, aligned Float64 Series without nulls can expose the original read-only buffer to the native library. This includes a single Arrow-backed Polars chunk. Conversion may allocate for multiple chunks, strided data or other layouts. Keep the input unchanged until the call returns. The library only mutates its own quantile scratch space. Each Python thread retains a workspace sized for its largest eligible call, approximately 80 MB for ten million observations.

## TypeScript and JavaScript

```ts
import { report24 } from "nanuquant-ts";

const returns = new Float64Array([0.01, -0.02, 0.015, 0.004]);
const report = report24(returns);
console.log(report.sharpe, report.maxDrawdown);
```

An ordinary number array is also supported. Both forms copy the data into WASM memory once per eligible report. A Float64Array avoids constructing an intermediate JS array. The module reuses its allocation across calls, with room for input and scratch (approximately 160 MB at ten million observations). The returned object is independent of that allocation.

## Results

The Python dictionary and JS object use the respective public function names. Values are daily fractional returns or ratios with the same conventions as those functions. The [ordered list](../scale24/metrics.json) also specifies the native result layout.

| Group | Python keys | JS keys |
| --- | --- | --- |
| Growth | comp, cagr | comp, cagr |
| Returns | avg_return, avg_win, avg_loss, best, worst | avgReturn, avgWin, avgLoss, best, worst |
| Trade outcomes | win_rate, profit_factor, payoff_ratio, kelly_criterion | winRate, profitFactor, payoffRatio, kellyCriterion |
| Risk | volatility, var, cvar, max_drawdown | volatility, varMetric, cvar, maxDrawdown |
| Performance | sharpe, sortino, calmar, omega, gain_to_pain_ratio | sharpe, sortino, calmar, omega, gainToPainRatio |
| Tails and moments | tail_ratio, common_sense_ratio, skewness, kurtosis | tailRatio, commonSenseRatio, skewness, kurtosis |

## Eligibility and fallbacks

The [Blood kernel](../library/report24.blood) shares one gain/loss and wealth reduction, one sample deviation, one pass for moments and conditional losses, and a pair of interpolated quantiles. One invocation still performs multiple memory passes. Defaults are 252 periods per year, zero risk-free rate, sample deviation and 95% confidence.

The fused path handles at least four finite observations with both gains and losses, spread above 1e-8, each return above −1 and a representable compounded result. Other inputs, unavailable runtimes and nonstandard annualization, risk-free rate or ddof settings use the existing scalar APIs. Scalar calls can still dispatch individually. Missing values, undefined metrics and empty-series errors then follow the respective host API. Use scalar calls for custom thresholds or per-metric options.

Python respects `NANUQUANT_BLOOD=0` for complete rollback. Setting `NANUQUANT_BLOOD_SHARPE=0` also disables fusion, preserving the caller's choice for Sharpe.
