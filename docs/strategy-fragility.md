# Strategy Fragility Report

**How much execution cost or delay can a strategy absorb?** The report
compares a baseline with independently stressed paths. It also identifies
dependence on a handful of winning bars, time underwater, and exposure to
an alternate return history. All horizons count observations at the input
frequency. Use the same horizons and stress assumptions to compare algorithms.

See the [reproducible SPY/QQQ example](strategy-fragility-example.md).
The sample has zero net exposure every session, 100% gross exposure and
frequent reversals. The one-session delay matters more in this sample than
setting the single best return to zero.

## Choose the path you actually have

**Net P&L from an execution engine.** Pass simple returns after existing
fees, spread, financing and borrow. Optional per-bar traded notional is the
sum of absolute fill values divided by opening net asset value (NAV).
Buying and selling the same $50,000 position in a $100,000 account counts as
1.0 even when both end-of-bar snapshots show zero. Preserve flat bars. A
per-trade return stream with overlapping positions cannot be compounded as
account returns.

```python
import nanuquant_blood as nq
import polars as pl

realized = nq.strategy_fragility_report(
    pl.Series([0.002, -0.001, 0.002, 0.0, -0.002]),
    traded_notional=pl.Series([2.0, 3.0, 1.0, 4.0, 0.0]),
    horizons=[1, 2], extra_cost_bps=2,
)
print(realized.trading.break_even_extra_bps)
```

```ts
import { strategyFragilityReport } from 'nanuquant-blood-ts';

const realized = strategyFragilityReport([0.002, -0.001, 0.002, 0, -0.002], {
  horizons: [1, 2], tradedNotional: [2, 3, 1, 4, 0], extraCostBps: 2,
});
console.log(realized.trading?.breakEvenExtraBps);
```

**Signed targets from a strategy.** Pass two aligned bar-by-asset matrices
with a consistent column order. Python also checks the column names.
Row `t` is the exposure decided before the price move in row `t`. Shift
signals to the first bar where they can actually be traded. The library
never rescales signed weights. A 100% long and 100% short pair has 200%
gross exposure and zero net exposure.

```python
weights = pl.DataFrame({"A": [1.0, -1.0, 0.0, 0.5], "B": [-1.0, 1.0, 0.0, -0.5]})
returns = pl.DataFrame({"A": [0.02, 0.015, -0.03, 0.01], "B": [0.01, 0.01, 0.02, -0.01]})
book = nq.StrategyPositions(weights, returns, cost_bps=5, short_borrow_bps_per_bar=0.1)
report = nq.strategy_fragility_report(
    book, horizons=[1, 3], stress_returns=pl.Series([-0.08, 0.01, -0.05, 0.02]),
    loss_budget=0.04,
)
print(report.positions, report.baseline.total_return, report.delayed.total_return)
```

```ts
const report = strategyFragilityReport({
  weights: [[1, -1], [-1, 1], [0, 0], [0.5, -0.5]],
  assetReturns: [[0.02, 0.01], [0.015, 0.01], [-0.03, 0.02], [0.01, -0.01]],
  costBps: 5, shortBorrowBpsPerBar: 0.1,
}, {
  horizons: [1, 3], stressReturns: [-0.08, 0.01, -0.05, 0.02], lossBudget: 0.04,
});
console.log(report.positions, report.baseline.totalReturn, report.delayed?.totalReturn);
```

### Accounting and timing

Each target is a fraction of NAV immediately before trading. Start flat.
Pay for entry and all subsequent trades. No terminal liquidation is assumed.
For each asset the next pre-trade fraction is the current weight multiplied
by its gross price return and divided by the strategy's gross NAV return,
including trading costs. Repeated targets therefore trade away drift.
In the absence of drift a +1 to −1 reversal trades 2.

- Execution fees apply to the full sum of absolute changes. Short carry is
  charged on the positive magnitude of short weights, in basis points **per
  bar**. Idle cash earns zero. Long and short contributions less summed costs
  reconcile to the arithmetic sum of bar returns. Total return compounds.
- The delay starts flat and applies the prior row's targets to current
  market moves. The last target drops out. Trades, fees and borrow change.
  For strategies that react to account state, use [strategy-aware replay](strategy-replay.md)
  to regenerate decisions from the updated positions, fills and equity.
- Extra fill cost holds observed or modeled turnover fixed. For net return
  `r[t]`, turnover `v[t]` and additional basis points `b`, the stressed bar
  earns `r[t] - v[t] * b / 10000`. The default is one extra basis point.
  Break-even is the smallest nonnegative added cost that removes compounded
  profit, estimated by bisection. It is zero when already unprofitable and
  unavailable when there are no trades.
- Complete finite data are required. An insolvent baseline raises an error.
  A stressed bar losing at least 100% records the first zero-based
  `ruin_bar` / `ruinBar` and leaves full-path statistics unavailable.

### Read the other tests

| Question | Python / TypeScript | Interpretation |
| --- | --- | --- |
| What if the best bars contributed nothing? | `without_best` / `withoutBest` | Zero up to `remove_best` / `removeBest` positive observations, default one. Earliest ties win. All other bars and positions in time stay fixed. |
| How deep and how long? | `deepest` and `longest_underwater` / `longestUnderwater` | The deepest episode can differ from the longest spell. Start from unit capital and include open runs. |
| Which holding periods are exposed? | `horizons` | Compound overlapping windows and report worst bounds and expected shortfall (ES). Confidence defaults to 95%. |
| When would a different history push ES to the budget? | `reverse_stress` / `reverseStress` | Supply the same strategy's alternate net returns at the same frequency plus a loss budget. Read the full qualifying mixture interval per horizon. Weights are hypothetical. |
| Can the same daily metrics hide a longer recovery? | `daily_search` / `dailySearch` | Set `daily_search_budget` / `dailySearchBudget` on default daily data only. Try delaying the first recovery after a longest spell when the full budget fits. Otherwise try the largest gain. Inspect coverage and the verified move. |

### Reproduce locally

Use the local hybrid builds from `python3 compat/build.py` and
`./compat/check.sh` with a prepared Blood checkout. They retain the import
names `nanuquant` and `nanuquant-ts`. The code above uses the separately
named local registry builds. Published versions predate this report.

```sh
.work/release-venv/bin/python experiments/strategy_fragility.py
```

The [example script](../experiments/strategy_fragility.py) checks the cached
histories, aligns prices by date and shifts the signal before use. The
[installed package check](../compat/replay/strategy.py) compares the full
results across Python and JS with Blood enabled and disabled. Hosts perform
strategy accounting and build the report. Eligible horizon, reverse stress
and search calculations reuse existing native and WebAssembly kernels.
