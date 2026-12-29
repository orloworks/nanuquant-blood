# NanuQuant Blood release candidates

These hybrid builds preserve upstream import names. Install in an isolated environment. The Python wheel replaces nanuquant 0.17.0 on Linux x86-64. The private npm archive replaces nanuquant-ts 3.2.0 and includes ESM, CommonJS, type declarations and embedded WASM. Neither package requires a Blood compiler at runtime.

- Python uses native Blood for trailing maximum drawdown on complete, finite, positive price windows. Polars handles input cleaning, lazy expressions, units, nulls and names. Other indicator modes, including RSI seeds, retain their upstream implementation.
- Sharpe stays on Polars by default. To experiment, set NANUQUANT_BLOOD_SHARPE=1 before importing nanuquant. The native path accepts validated Float64 excess returns with sample deviation, annualization 252 and sufficient spread. The checks and conversion make this slower for individual calls.
- TypeScript uses Blood WASM to score eligible equal-weight and inverse-volatility plateau grids with default metric settings, finite rectangular data and up to 100,000 configurations. TypeScript handles sampling, ranking, sensitivity and result objects. Additional backtest series, unsupported methods, nonstandard settings and unavailable WASM use the original engine. The upstream default grid budget remains 2,000.
- All other public operations retain upstream code. The separate low-level Blood packages have a broader numerical API with different signatures. Passing compatibility tests does not establish a complete Blood rewrite.

For rollback, reinstall the original pinned packages in place of these candidates.
