# Strategy-aware replay

A delayed fill can change whether a drawdown stop fires, which positions the
strategy holds, and what it orders next. Replay evaluates that chain of
decisions at the frequency of the input bars. The
[SPY/QQQ example](strategy-replay-example.md) compares a strategy's original
sizing decisions with the ones it makes after observing a different equity
path.

## Start with a stop

The following strategy stops trading after a 4% drawdown. The immediate
baseline loses 5% on its first bar and requests liquidation. The late run
starts flat and misses that loss. Its first decision change occurs at bar
1. With the same one-bar delay, the original decisions earn 6% and the
adaptive decisions earn about 7.02% over these five synthetic bars.

### Python

```python
import polars as pl
import nanuquant_blood as nq

def make_strategy():
    stopped = False

    def decide(state: nq.ReplayState):
        nonlocal stopped
        stopped |= state.drawdown <= -0.04
        return [0.0, 0.0] if stopped else [0.5, -0.5]

    return decide

moves = pl.DataFrame({
    "A": [-0.06, 0.08, 0.02, -0.01, 0.04],
    "B": [0.04, -0.04, -0.02, 0.03, 0.02],
})
result = nq.strategy_replay(
    moves, make_strategy, horizons=[1, 2], initial_equity=1000, trace=True,
    scenarios=[
        nq.ExecutionScenario("late", delay_bars=1),
        nq.ExecutionScenario("thin", fill_fraction=0.5, extra_cost_bps=2),
    ],
)
late = result.scenarios[0]
print(late.fixed.total_return, late.replayed.risk.total_return, late.first_changed_bar)
```

### TypeScript

```ts
import { strategyReplay, type ReplayState } from 'nanuquant-blood-ts';

function makeStrategy() {
  let stopped = false;
  return (state: ReplayState) => {
    stopped ||= state.drawdown <= -0.04;
    return stopped ? [0, 0] : [0.5, -0.5];
  };
}

const moves = [
  [-0.06, 0.04], [0.08, -0.04], [0.02, -0.02], [-0.01, 0.03], [0.04, 0.02],
];
const result = strategyReplay(moves, makeStrategy, {
  horizons: [1, 2], initialEquity: 1000, trace: true,
  scenarios: [
    { name: 'late', delayBars: 1 },
    { name: 'thin', fillFraction: 0.5, extraCostBps: 2 },
  ],
});
const late = result.scenarios[0];
console.log(late.fixed.totalReturn, late.replayed.risk.totalReturn, late.firstChangedBar);
```

The examples use locally built registry packages. For upstream and hybrid
packages use `nanuquant` and `nanuquant-ts`. Published releases predate
this API.

## What happens each bar

1. The host creates a fresh callback from the factory for the baseline and
   each scenario. Keep state and any seeded random generator inside that
   factory. The baseline starts flat with immediate full fills. By default
   the only stress is a one-bar delay. Pass an empty scenario list to run
   the baseline alone.
2. Before any trade the callback receives an immutable snapshot of opening
   equity, its running peak, signed drawdown, drifted weights, the bar index
   and the previous completed record. The first record is absent. Only the
   previous record exposes realized asset returns. Align any outside data
   to information available when deciding.
3. The callback returns signed target weights in asset order. Zero weights
   request liquidation. `None` or `null` submits nothing. This lets a strategy
   skip a rebalance and keep the drifted position. Earlier submissions still
   execute on schedule.
4. A decision submitted at bar `t` is due at `t + delay`. The due target
   uses current opening NAV. For each asset, the signed fill is the
   participation fraction times the difference between its due target and
   current weight. Specify a scalar in [0, 1] or a bar-by-asset matrix of
   fractions. Rows correspond to execution time. Python also matches column
   names. A zero fraction rejects that leg. Any remaining quantity expires.
5. Subtract fees on absolute fills and borrow on short exposure from the
   post-fill position's market return. Update equity and drift weights using
   the closing NAV. The next callback observes these results. Any target
   due after the final bar expires. There is no automatic closing trade.

### Options and outputs

| Python | TypeScript | Meaning |
| --- | --- | --- |
| `horizons`, `confidence` | `horizons`, `confidence` | Distinct holding periods in bars and ES confidence, default 95%. |
| `initial_equity` | `initialEquity` | Positive opening capital, default 1. |
| `cost_bps` | `costBps` | Baseline cost per absolute traded dollar in basis points. |
| `short_borrow_bps_per_bar` | `shortBorrowBpsPerBar` | Basis points charged each bar on the absolute short weight. Both base costs default to zero. |
| `delay_bars`, `extra_cost_bps`, `fill_fraction` | `delayBars`, `extraCostBps`, `fillFraction` | Per-scenario execution settings, individually defaulting to 0, 0 and 1. |
| `trace` | `trace` | Retain all completed records in `bars`. The previous bar remains available to callbacks when this is off. |
| `first_changed_bar`, `changed_decisions` | `firstChangedBar`, `changedDecisions` | First differing decision index and count of different submissions through the end of the rerun. |
| `feedback_return_delta` | `feedbackReturnDelta` | Rerun compounded return minus the return from the baseline decisions executed with identical scenario settings. |

Each comparison contains `fixed` risk and a `replayed` path with its own
`risk`, `positions`, net returns and turnover. The baseline and each
rerun expose full net and traded-notional series for the
[Strategy Fragility Report](strategy-fragility.md). Its extra-cost and
winning-bar tests apply to the supplied return path. To evaluate behavioral
changes under fees use a new execution scenario.

In the trace, `target` is the new decision. `due_target` / `dueTarget`
and `source_bar` / `sourceBar` identify the instruction arriving now.
`fills`, `held` and costs are in fractions of opening equity. `equity` is
the closing account value. A hypothetical loss of at least 100% stops that
path and records the ruin bar. Full-path risk and the return delta are then
unavailable. Baseline insolvency raises an error because a complete reference
schedule is required.

The execution model holds market prices fixed. It assumes zero interest
on cash and accepts user-defined leverage. It does not implement a limit
order book, intrabar matching, margin liquidation or market impact.

## Reproduce the historical comparison

After building and checking the local hybrid packages, run

```sh
.work/release-venv/bin/python experiments/strategy_replay.py
```

The [script](../experiments/strategy_replay.py) uses the existing pinned,
offline history. Python and TypeScript execute their own callbacks. Blood
handles eligible horizon calculations. The [package checks](../compat/replay/strategy.py)
compare decisions, fills, holdings, fees, equity and risk for both the
historical strategy and a [small synthetic case](../tests/fixtures/strategy_replay_v1.json)
with native and WebAssembly dispatch enabled and disabled.
