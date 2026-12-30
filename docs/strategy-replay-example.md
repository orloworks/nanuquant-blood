# Strategy-aware replay

SPY and QQQ · 2025-01-16 through 2026-01-16 · 252 sessions

The strategy goes long the previous session’s weaker ETF and short the stronger one. It starts at 50% of equity per leg and cuts each leg to 12.5% when drawdown reaches 1%. It resumes normal sizing within 0.5% of its own equity peak. Ties target cash.

The immediate-fill baseline returned +0.95%. Each row uses identical execution assumptions for both columns. The fixed column keeps the baseline sizing decisions. The rerun sizes from its own equity history.

| Execution | Fixed | Rerun | Rerun minus fixed | Changed decisions | First change |
| --- | ---: | ---: | ---: | ---: | --- |
| One session late | -5.49% | -3.31% | +2.18 pp | 32 | 2025-01-24 |
| Half fills | -0.28% | -0.30% | -0.02 pp | 12 | 2025-02-25 |
| One extra bp | -0.07% | -0.31% | -0.24 pp | 6 | 2025-04-10 |

## First change under delayed execution

- Baseline drawdown entering 2025-01-24 was 0.00%. The strategy requested 100% gross exposure.
- Delayed drawdown entering 2025-01-24 was -1.10%. The strategy requested 25% gross exposure.

Costs are 1 bp per traded dollar and 0.1 bp per session on short exposure before the indicated shock. Half fills execute half the required change on each leg and cancel the remainder. Delayed decisions execute one session later at then-current equity. Both paths use the same historical prices. The illustration assumes fills at the decision close in the baseline, zero cash interest and no margin constraints.
