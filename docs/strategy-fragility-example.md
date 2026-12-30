# Strategy Fragility Report

SPY and QQQ · 2025-01-16 through 2026-01-16 · 252 sessions

Each close, put 50% of NAV long the weaker ETF and 50% short the stronger ETF for the following session. Stay flat on ties. The baseline assumes an immediate close fill, 1 bp per traded dollar and 0.1 bp per session on short exposure.

Mean gross exposure was 100% and mean net exposure was 0%. The two legs reversed direction 276 times in total. The book traded 277.89 times NAV. An additional 1.358 bp per traded dollar would erase the compounded gain.

| Scenario | Return | Max drawdown | Longest underwater | 10-session ES (95%) |
| --- | ---: | ---: | ---: | ---: |
| Baseline | +3.84% | -2.27% | 150 sessions | 1.10% |
| Set the 2025-04-09 return to zero | +3.09% | -2.27% | 150 sessions | 1.10% |
| Add 1 bp per traded dollar | +1.00% | -3.06% | 189 sessions | 1.16% |
| Delay targets one session | -9.97% | -9.97% | 251 sessions | 1.62% |

## Mixing in the previous 252 sessions

| Horizon | Baseline ES | Prior ES | Mixture weights reaching 2% ES |
| --- | ---: | ---: | --- |
| 1 | 0.40% | 0.53% | None |
| 5 | 0.90% | 1.00% | None |
| 10 | 1.10% | 1.51% | None |
| 21 | 1.35% | 2.51% | 32.97% to 100.00% |

## Reordering the same P&L

Moving the return on 2025-11-20 to the slot for 2025-11-21 raises the longest underwater spell from 150 to 152 sessions. The 24 daily metrics stay within replay tolerance. The search tried 5 placements.

This historical illustration assumes liquid fills, zero cash interest and no margin constraints. Only the target delay recalculates trading. The cost shock holds turnover fixed. Mixture weights describe historical windows and carry no forecast probability.
