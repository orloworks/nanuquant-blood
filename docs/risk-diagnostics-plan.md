# NanuQuant implementation plan for risk diagnostics

**P0 through P6 implemented in source · 30 December 2026 · Python, TypeScript and Blood**

Deliver three opt-in capabilities that answer different questions about the same return history.

| Decision | User-visible result | Acceptance example |
| --- | --- | --- |
| Can a strategy look equally good on paper and recover much more slowly? | A replayable change in return order, the metrics it preserves and the resulting change in risk | All 24 headline figures match within tolerance. Recovery changes from 1 to 201 periods. |
| What weight on the stress history brings expected shortfall to my loss budget? | The full interval of stress weights meeting the budget, plus sensitivity to window placement | A mixture can reach the budget even when each endpoint falls short. |
| Can two implementations agree on a statistic and disagree on a rule? | An exact verdict for a zero-rate Sharpe comparison with a specified threshold | A balanced 132-day series fails the strict positive rule. A Sharpe of exactly 1 passes an inclusive cutoff of 1. |

**Start with shared fixtures and a replay the caller controls.** Replay compares time underwater and recovery even when all 24 daily metrics agree. Horizon risk now adds the loss distribution for each requested holding period. Preserve [report24](report24.md), its [field order](../scale24/metrics.json), existing CVaR conventions and automated reports.

In a local pilot on 76 SPY, QQQ and BND blocks of 252 sessions aligned to the last observation, delaying the best day up to 200 sessions extended the longest underwater spell in 14 blocks while preserving the headline report within tolerance. A five-session cap produced one such block. Ten-day ES also matched in 9 of the 14. Those are hypothetical reorderings. Use the explicit candidate budget to limit displacement and inspect the returned order. Exact Sharpe decisions now have a separate opt-in API.

### What works today

- **P0** · The [versioned fixture](../tests/fixtures/risk_diagnostics_v1.json) and [source manifest](../tests/fixtures/risk_diagnostics_v1.manifest.json) cover four replays, invalid permutations, strict and inclusive Sharpe boundaries, fractional tail weights, an interior-only stress interval and three historical SPY comparisons. Python generates these cases independently of the production functions. Ten horizon cases and twelve stress cases test the public results. Twelve decision samples check strict and inclusive cutoffs. Nine search cases cover winners, ties, partial coverage, rejected moves and matches without improvement.
- **P1** · Both host libraries expose replay. The local Blood hybrid and separately named registry builds reuse the same host code with two fused daily reports when eligible. Native and WASM dispatch and disabled-backend paths are tested. Published packages still predate replay.
- **P2** · Python, TS and Blood now compute holding-period losses and fractional expected shortfall (ES). In the replay below, 95% ES over ten observations rises from 0.189580% to 2.340942%. Each ordering has 243 valid windows, the same worst loss of 2.854879% and the same 24 daily metrics within tolerance.
- **P3** · [Reverse stress](#p3--reverse-historical-stress) finds the full closed interval of weights where ES reaches a loss budget. Python, TS and the Blood packages match on three SPY comparisons and 30 non-overlapping alignments. In the synthetic example both histories fall short of the budget, yet mixtures between about 93.75% and 99.31% stress qualify.
- **P4** · [Exact Sharpe comparisons](#p4--verified-decisions) support any finite cutoff, with optional counting across raw out-of-sample windows. The [Lean project](../proofs/README.md) verifies the mathematical rules and bounded accumulation.
- **P5** · [Bounded search](#p5--bounded-search) finds a delayed rebound, reports how many destinations it tried and returns a replayable permutation with the full comparison.
- **P6** · [Offline scenario exploration](#p6--ai-assisted-exploration) scores saved proposals and a local model against P5. Every proposed order goes through the existing replay and horizon APIs.

The first example moves the observation at zero-based position 25 to final position 225. All other observations retain their relative order.

```python
import nanuquant as nq
import polars as pl

returns = pl.Series([-0.001, 0.0011] * 12 + [-0.03, 0.032] + [0.0011, -0.001] * 113)
order = list(range(len(returns)))
order.insert(225, order.pop(25))
result = nq.path_sensitivity(returns, order, horizons=[10])
print(result.before.horizons[0].expected_shortfall, result.after.horizons[0].expected_shortfall)
assert result.changed_metrics == ()
assert (result.before.longest_underwater, result.after.longest_underwater) == (1, 201)
```

```ts
import { pathSensitivity } from 'nanuquant-ts';

const returns = [
  ...Array(12).fill([-0.001, 0.0011]).flat(),
  -0.03, 0.032,
  ...Array(113).fill([0.0011, -0.001]).flat(),
];
const order = returns.map((_, i) => i);
const [rebound] = order.splice(25, 1);
order.splice(225, 0, rebound);
const result = pathSensitivity(returns, order, { horizons: [10] });
console.log(result.before.horizons[0].expectedShortfall, result.after.horizons[0].expectedShortfall);
console.log(result.changedMetrics, result.before.longestUnderwater, result.after.longestUnderwater);
// [] 1 201
```

The local registry builds use the imports `nanuquant_blood` and `nanuquant-blood-ts`. The [standalone Blood interface](../library/README.md#holding-period-risk) returns one packed horizon row per call.

## 1. Integration map

| Repository | Implementation and ownership | Checks and documentation |
| --- | --- | --- |
| [NanuQuant Python](https://github.com/orloworks/nanuquant) | Replay, horizon risk, reverse stress, decisions and search live under `nanuquant/advanced/` in `paths.py`, `horizon.py`, `stress.py`, `decisions.py` and `search.py`. Use Polars Series, existing validation and exceptions, and typed result records. Export through `advanced/__init__.py` and `nanuquant/__init__.py`. | Add focused pytest modules and offline fixtures. Update `docs/api/advanced.md`, `docs/mathematics.md`, examples and changelog. |
| [NanuQuant TS](https://github.com/orloworks/nanuquant-ts) | Replay, horizon risk, reverse stress, decisions and search live under `src/core/` in `paths.ts`, `horizon.ts`, `stress.ts`, `decisions.ts` and `search.ts`. Use typed options and result interfaces. Re-export functions and types in `src/index.ts`. Keep zero runtime dependencies. | Add Vitest suites, test installed ESM and CommonJS with declarations, update `API.md`, README and changelog. |
| [NanuQuant Blood](../README.md) | Pin both new upstream commits in [setup.sh](../setup.sh). First inherit the working host APIs through [compat](../compat/build.py). Add measured kernels under [library](../library/README.md), native and WASM bindings, then guarded dispatch in [compat/install.py](../compat/install.py). | Exercise raw exports, installed hybrids and independent registry packages. Extend parity, boundary, browser, memory and benchmark checks. Keep proof sources and cross-runtime checks here. |

**Baseline.** Python `66793be`, TS `95bfc80` and Blood `9c1a801` with Blood Bridge. The initial experiments used Blood `70586b5`. Changes in raw rounding signs across implementations are diagnostic evidence. The expected exact decisions stay fixed.

The upstream libraries expose the individual metrics. Blood adds the fused report during packaging. Keep the host APIs usable without Blood, a model service, network access or Lean. Do not edit generated files in `.work/` or `dist/`. Keep versioned fixtures inside each repository so a clean clone can run tests independently.

## 2. Public contract and planned extensions

All six rows are available locally. Python uses snake case and keyword-only options. TypeScript uses camel case and options objects. Blood hybrids and registry packages inherit those signatures.

| Python | TypeScript | Result contract |
| --- | --- | --- |
| `path_sensitivity(returns, order, *, horizons=None, confidence=0.95)` | `pathSensitivity(returns, order, { horizons, confidence }?)` | Before and after reports, deepest episode, longest underwater run, daily deltas and changed fields. Optional horizon rows on each summary. |
| `horizon_risk(returns, *, horizons, confidence=0.95)` | `horizonRisk(returns, { horizons, confidence })` | One row per horizon with valid and skipped window counts, ES, cutoff loss, tail mass and worst window bounds |
| `reverse_stress_test(baseline, stress, *, horizon, loss_budget, confidence=0.95, offsets=False)` | `reverseStressTest(baseline, stress, { horizon, lossBudget, confidence, offsets })` | Base and stress ES, qualifying interval or null, first qualifying weight, window counts and optional rows by offset |
| `sharpe_decision(returns, *, threshold=0, comparison="gt")` | `sharpeDecision(returns, { threshold, comparison })` | Relation to threshold (−1, 0 or 1), passed, reason, observations, threshold, comparison and calculation method |
| `oos_sharpe_decisions(windows, *, threshold=0, comparison="gt")` | `oosSharpeDecisions(windows, { threshold, comparison }?)` | Per-window decisions, total windows, passes, undefined count and consistency |
| `counterexample_search(returns, *, horizons, max_candidates, move_index=None, confidence=0.95)` | `counterexampleSearch(returns, { horizons, maxCandidates, moveIndex, confidence })` | Status, attempts, accepted count, coverage of the search, winning order, move and verified comparison if found |

Return recovery details within the path summaries. Reuse existing drawdown functions instead of introducing a duplicate recovery API. Keep the weighted tail calculation private until there is a separate use case for arbitrary scenario weights.

### Input and output rules

- Accept chronological simple returns as decimal fractions. Horizons count observations. Require a nonempty list of distinct positive integer horizons, retain caller order and require finite confidence strictly between 0 and 1. Require a finite nonnegative loss budget, finite Sharpe threshold and positive integer search budget. Apply the same checks before backend dispatch.
- Use zero-based indices and half-open window bounds `[start, end)`. A permutation specifies `candidate[j] = returns[order[j]]`. Check length, range and uniqueness. Preserve the caller's data. Episode indices refer to the path being summarized. Horizon window indices retain the original gaps.
- Preserve gaps before forming windows with Python `drop_nulls=False` and TS `dropNaN: false`. Skip every window containing a missing observation and report its count. Never compact time or substitute a zero. Reject infinities. Reject gaps for exact decisions and return reordering in v1 so the compared samples are explicit.
- For compounded windows allow a return of −1 as a complete loss in that window. Reject values below −1. Replay and search require returns strictly above −1 and a finite comparison profile. The sign decision uses finite excess returns and does not compound them. Detect numerical overflow or underflow rather than reporting a fabricated recovery or loss.
- Use the existing empty-series, insufficient-data and metric error classes. A required horizon with no valid windows raises insufficient data. An unavailable optional offset gets a reason and null fields. No qualifying mixture, exhausted search and undefined Sharpe are valid result states. Encode absent values as Python `None` and TS `null`.
- Loss measures use positive numbers for losses. A tail consisting entirely of gains may have negative ES. Preserve the existing signed drawdown and CVaR outputs. Keep units, horizon, confidence and comparison rule visible in results.

## 3. Implementation by capability

### P0 · Shared corpus

Run `uv run python scripts/generate_risk_diagnostics.py --check` in Python, `npm test -- tests/paths.test.ts` in TS and `python3 compat/replay/check.py` in Blood. The commands work offline with dependencies installed. With all three repositories side by side, run `python3 compat/replay/check.py ..` in Blood to compare all files. The generator uses the versioned SPY cache. Return fingerprints use consecutive little-endian binary64 values. Sharpe threshold strings show the 64 bits in most-significant-byte-first hex.

The matching host implementations are [Python at f27b036](https://github.com/orloworks/nanuquant/commit/f27b0368279f71f405edde20c296322f4ecae860) and [TypeScript at 6760141](https://github.com/orloworks/nanuquant-ts/commit/67601414a84bfc4ded07299291dc3fe0155b5737).

**Temporary packaging.** Blood still pins Python `dfafe08` and TS `e840385`. The [replay backport](../compat/replay) contains byte-identical copies of the host replay, horizon, reverse stress, decision and search modules. Packaging supplies the private daily profile through `report24` and inserts guarded calls to Blood for eligible horizons, stress intervals, forward drawdown scans and zero-threshold decisions. After both upstream changes land, update the pins, remove the copies and retain the report adapter and parity checks. The build stops if the incoming pins already contain replay, horizon risk, reverse stress, decisions or search. Keep existing release numbers for local testing only.

### P1 · Caller-supplied replay

**Comparison profile.** Use the 24 scalar names in [the existing manifest](../scale24/metrics.json) with the TS name mapping, including `varMetric`. In upstream code, keep a private ordered profile and use the scalar functions. In Blood, try the fused path on eligible data. Check the same daily settings (252, zero risk-free rate, sample deviation and 95% confidence). Reject incompatible defaults for the profile rather than mutating global configuration. Expose actual field deltas. Reject nonfinite comparisons for v1.

**Recovery semantics.** Both implementations reuse the existing drawdown series and select the earliest deepest trough and its most recent preceding peak. Use starting wealth 1 and count recovery at the first return to or above the prior peak. Return trough-to-recovery periods, open status and longest consecutive run strictly underwater separately. An open recovery has null duration. A path with no drawdown has zero underwater periods and no episode. Normalize native inception and missing-index sentinels at the API boundary.

**Inputs and output.** Require at least four complete daily observations for the 24 metrics. Compare using `abs(after − before) > 1e-12 + 1e-9 × abs(before)`. Report signed deltas for every field and list only the fields over tolerance in profile order. A nonfinite field raises a metric error, including infinite profit factor on an all-gain series. The underlying recovery calculation still handles drawdown-free paths.

**Acceptance.** Check all 114 pair-boundary placements in the example above. Both paths retain a 3% maximum drawdown and the delayed rebound takes 201 periods to recover. Grouping the losses in the second fixture changes maximum drawdown and Calmar. Also check all 243 five-period paths over `[-0.125, 0, 0.125]` against direct enumeration of legal peak–trough pairs starting from wealth 1.

### P2 · Shared holding-period losses and tail weights

For each complete window of length `h`, calculate `L = 1 − product(1 + r[i])`. Define the one-period case directly as `−r[i]`. Use a simple left-to-right product as the reference for longer windows. A faster rolling algorithm must also handle gaps, zero gross returns and extreme magnitudes. Compute each input year's windows separately in the historical tests.

Sort losses from largest to smallest and consume probability mass `q = 1 − confidence`. Include only the required fraction of the boundary group, allocate it proportionally within ties, then divide weighted losses by `q`. At 95% confidence, 243 equally weighted windows contribute 12 full observations and 15% of the next. Treat mathematically full tail counts consistently at rounding boundaries. Return the cutoff and effective mass so a user can audit the result.

Test equal losses, ties on the cutoff, all gains, fewer than one expected tail observation, one valid window, overlapping gaps, ruin and permutations of equal-weight observations. Check against a small independent weighted-sort reference. The current [daily CVaR calculation](../library/report24.blood) uses a Gaussian cutoff. The TS historical CVaR includes all observations at its sample threshold. Neither definition changes.

**Implementation.** Each horizon row reports confidence, valid and skipped counts, ES, cutoff loss, tail probability, equivalent window count, worst loss and the earliest tied window's original half-open bounds. The public API gives each complete window equal weight. The private helper also accepts unequal scenario weights. P3 uses the same equal-weight helper for its two endpoint summaries and solves the whole mixture analytically. The optional `horizons` collection on each path summary is empty by default. The 24-field daily comparison and its settings remain independent of these rows.

**Blood.** [Operation 276](../library/horizon.blood) uses caller-owned scratch for all valid window losses, selects the cutoff rank and sums strict exceedances plus the required cutoff mass. It uses the existing compute entry point. Left-to-right products require O((n − h + 1) × h) work per horizon and O(n) scratch. Host and Blood calculations reject overflow and subnormal products in complete windows without a zero factor.

**Dispatch.** Two local timing runs compared full calls with acceleration enabled and disabled at 252, 2,520 and 100,000 observations. Python uses native code through horizon 10, and through horizon 21 for up to 2,520 observations. JS uses WASM for horizons 2–10 from 252 observations and 1–21 from 1,024 observations. Other sizes use the host calculation. These are local routing choices. Recheck cold starts and throughput on the deployment hardware before release.

**Checks.** [Direct enumeration](../tests/horizon.py) checks 4,120 cases per target, including gaps, ruin, ties and extreme products. [Installed parity](../compat/replay/parity.py) compares 118 replays and four years of SPY endpoint ES. The delayed rebound has a larger average loss across the worst 12.15 windows even though the worst single window is unchanged. Ten overlapping loss windows can reflect one market shock.

### P3 · Reverse historical stress

The public API takes two chronological histories of simple returns. For example, the following calls use a one-day horizon, a budget of 8.5% and the default 95% confidence.

```python
import nanuquant as nq
import polars as pl

result = nq.reverse_stress_test(
    pl.Series([-0.04]), pl.Series([-0.10] + [0.0] * 24),
    horizon=1, loss_budget=0.085,
)
print(result.first_weight, result.interval)  # about 0.9375, (0.9375, 0.993056)
```

```ts
import { reverseStressTest } from 'nanuquant-ts';

const result = reverseStressTest([-0.04], [-0.10, ...Array(24).fill(0)], {
  horizon: 1, lossBudget: 0.085,
});
console.log(result.firstWeight, result.interval); // about 0.9375, [0.9375, 0.993056]
```

At 98% stress weight, the 10% shock accounts for 3.92% of the mixture. The remaining 1.08% of the worst 5% comes from baseline losses of 4%. That gives 8.704% ES. At 100% stress weight, zeros fill the rest of the tail and ES falls to 8%.

Assign total mass `1 − w` to the baseline windows and `w` to stress windows, uniform within each group. For each distinct pooled loss `t`, let `A(t)` and `B(t)` be the respective means of `max(L − t, 0)`. Use the [Rockafellar–Uryasev representation](https://sites.math.washington.edu/~rtr/papers/rtr187-CVaR2.pdf).

```text
ES(w) = min over t of { t + ((1 − w) A(t) + w B(t)) / q }
qualifying weights = [0, 1] intersected with every interval where
                     t + ((1 − w) A(t) + w B(t)) / q >= loss_budget
```

Each constraint is affine in the weight. Scan sorted distinct losses once with counts and sums above each threshold, processing ties together. This targets O(m log m) time and O(m) memory for m pooled windows. Handle constant constraints, both slope signs, endpoints and singleton intervals. Monotonic binary search can miss an interior interval. Return the first weight and the full closed interval, including `[0, 1]` when every weight qualifies. Use null for an empty interval.

For each reported boundary, independently evaluate the weighted tail. For ambiguous near-zero slopes or near-equal interval bounds, resolve the inequalities with the exact host reference over represented inputs. Keep status decisions separate from floating-point display tolerance. For optional offset checks, take every h-th window starting at offsets 0 through h−1 in each series, keeping the original positions. Report the range and sample counts as sampling sensitivity. These weights describe hypothetical mixtures and do not estimate crisis probabilities.

**Acceptance.** Use a base loss fixed at 4% and a stress sample with one 10% loss and 24 zeros. At 95% confidence and an 8.5% budget, standalone ES values are 4% and 8%. The qualifying interval is approximately `[15/16, 143/144]`. Also test identical regimes, swapped inputs mapping `[a,b]` to `[1−b,1−a]`, unequal lengths, ties, no qualifying weight, a singleton, and an already exhausted budget.

**Boundary decisions.** Both hosts intersect the constraints using exact integer ratios for the binary64 window losses, budget and confidence. Only the returned bounds are rounded. The two ES summaries retain the P2 conventions, including its rounding at whole-window tail counts. Use the interval to decide whether a mixture exists. A test with a single qualifying weight of 0.5 becomes empty when the budget increases by one binary64 step.

**Offsets.** Set `offsets=True` in Python or `offsets: true` in TS. Each row has independent valid and skipped counts, endpoint ES, interval and first weight. If either history has no complete window at an offset, the row keeps its counts and reports `no_complete_windows` with null estimates. A valid sample with no match has a null reason. The range spans only the available first weights, or is null if there are none.

**Blood.** [Operation 277](../library/README.md#reverse-stress) proposes cutoffs on sorted complete losses. Both bindings also evaluate the exact endpoint cutoffs. An empty intersection of even this subset proves there is no solution. For a proposed crossing, check that the mass strictly above the cutoff is at most `q` and the mass at or above it is at least `q`. If a binding cutoff fails this check or a sum overflows, run the full exact scan. Small samples stay on the host. The tentative routing threshold is 256 complete windows across both histories, applied separately to each offset. Two local timing runs compared full calls on unequal histories from 25 to 100,000 observations at horizons 1, 5, 10 and 21.

**Checks.** The [standalone oracle](../tests/stress.py) fills weighted tails between changes in membership and checks 716 cases on each target. [Installed parity](../compat/replay/parity.py) compares all three historical intervals and 30 offsets to direct weighted tails on a 101-point grid and around each interior boundary.

Replay the pinned SPY fixture with a ten-day horizon, 95% confidence, a 5% budget and 2008 stress. The values below are rounded for review. Store full precision with the fixture version. Keep raw market data in the existing Python cache.

| Base year | Overlapping windows | First stress weight | Range across ten non-overlapping offsets |
| --- | ---: | ---: | ---: |
| 2017 | 242 | 8.500168% | 7.0880%–11.7216% |
| 2019 | 243 | 3.582796% | 2.1533%–7.7577% |
| 2023 | 241 | 2.670169% | 0.6991%–7.9497% |

The 2008 sample has 244 overlapping windows. Each offset leaves only 24 or 25 windows per year. Include counts with estimates and explain the instability this creates.

### P4 · Verified decisions

**Implemented locally.** A balanced nonconstant sample has Sharpe exactly zero. For the same 132 returns the ordinary Python and TS metrics rounded to opposite sides of zero. A second sample with 251 zeros and one return of 1/32 has annualized Sharpe exactly 1. Both metrics returned 0.9999999999999999 locally. The new functions decide the rule from the original observations and preserve both existing metrics.

```python
import nanuquant as nq
import polars as pl

balanced = pl.Series(([-0.01] * 3 + [0.01] * 3) * 22)
unit = pl.Series([0.0] * 251 + [1 / 32])
assert nq.sharpe_decision(balanced).relation == 0
assert nq.sharpe_decision(unit, threshold=1).passed is False
assert nq.sharpe_decision(unit, threshold=1, comparison="gte").passed is True
windows = [balanced, unit, -unit, pl.Series([0.0, 0.0])]
assert nq.oos_sharpe_decisions(windows).passed_count == 1
assert nq.oos_sharpe_decisions(windows, comparison="gte").passed_count == 2
```

```ts
import { sharpeDecision, oosSharpeDecisions } from 'nanuquant-ts';

const balanced = Array(22).fill([-0.01, -0.01, -0.01, 0.01, 0.01, 0.01]).flat();
const unit = [...Array(251).fill(0), 1 / 32];
console.log(sharpeDecision(balanced).relation); // 0
console.log(sharpeDecision(unit, { threshold: 1 }).passed); // false
console.log(sharpeDecision(unit, { threshold: 1, comparison: 'gte' }).passed); // true
const windows = [balanced, unit, unit.map(x => -x), [0, 0]];
console.log(oosSharpeDecisions(windows).passedCount); // 1
console.log(oosSharpeDecisions(windows, { comparison: 'gte' }).passedCount); // 2
```

**Contract.** Require two or more finite returns, no gaps and a finite threshold. The default rule is `gt` against zero. A decision reports `relation` (−1, 0 or 1), `passed`, `reason`, observations, threshold, comparison, method and fixed settings of zero risk-free rate, 252 periods and sample variance. The settings are independent of global configuration. Constant samples have null relation and verdict with reason `zero_variance`. An exactly balanced nonconstant sample has relation zero at zero.

**Out of sample.** The new functions accept a nonempty collection of raw return windows. Each decision uses the same rule. Report total, passes, undefined count and consistency (passes divided by all windows), plus the decisions in input order. In the example above the strict rule passes one of four windows and the inclusive rule passes two. The constant window stays in the denominator. The original aggregators continue to accept precomputed Sharpe values, which can lose boundary information.

**Arithmetic.** Represent each supplied binary64 return as an integer multiple of 2⁻¹⁰⁷⁴. At zero compare the exact sum with zero. For a nonzero threshold `t`, define `S = sum(r)`, `Q = sum(r²)` and `D = nQ − S²`. With positive D, handle opposite signs and zero directly. For matching nonzero signs, compare `252(n−1)S²` with `nDt²`. Reverse the ordering for two negatives. The common return scale cancels. Python integers and TS BigInt keep all intermediate values exact, including the threshold. Methods are `constant`, `exact_sum`, `exact_moments` or `blood_sum`.

**Blood.** [Operation 278](../library/README.md#exact-sharpe-comparisons) aligns nonzero significands and adds positive and negative magnitudes separately in checked 96-bit accumulators. A shift over 31 bits or an overflowing addition requests the original sample on the host. Only zero comparisons on samples of at least 32 observations are routed to Blood by the hybrid. Two local timing runs on 2 to 100,000 observations supported that warm-call threshold. First calls include backend startup. Nonzero comparisons stay on host integers.

**Proof and tests.** The [Lean project](../proofs/README.md) verifies the mathematical comparison rules, equality and bounded-sum invariants. Floating-point decoding, compilation, bindings and counts have independent runtime checks. [Standalone checks](../tests/decisions.py) cover 1,041 rational reference cases on native and WASM, including both fallback causes. [Installed parity](../compat/replay/parity.py) compares 14 windows under six rules. Fixtures include adjacent representable values around zero and ±1, a one-step change to a balanced sample, signed zeros, constants, subnormals and extreme cancellation.

### P5 · Bounded search

Use the 252 returns from the [first example](#what-works-today). Let the search choose the rebound and its destination.

```python
search = nq.counterexample_search(returns, horizons=[10, 1], max_candidates=200)
assert search.move == (25, 225)
assert (search.eligible, search.attempts, search.accepted) == (226, 200, 200)
assert search.status == "found" and not search.complete
assert search.comparison == nq.path_sensitivity(returns, search.order, horizons=[10, 1])
```

```ts
import { counterexampleSearch } from 'nanuquant-ts';

const search = counterexampleSearch(returns, { horizons: [10, 1], maxCandidates: 200 });
console.log(search.move, search.complete); // [25, 225] false
console.log(search.comparison?.after.longestUnderwater); // 201
```

**What the example shows.** All 200 attempts preserved all 24 daily metrics within tolerance. The best move among those tested increased the longest underwater run and trough-to-recovery time from 1 to 201 periods. Ten-period ES rose from 0.189580% to 2.340942%. Another 26 destinations remain untested. These results describe a hypothetical ordering of the same data.

**Selection.** Use the earliest largest positive return by default. An explicit zero-based index can select any observation. Reinsert it at successive later final positions in ascending order, preserving the relative order of the remaining observations. Require the P1 daily profile and a positive integer budget. Screen on maximum drawdown and then require every scalar metric to satisfy `abs(candidate − original) <= 1e-12 + 1e-9 × abs(original)`. Count each matching profile as accepted, even when the longest underwater spell ties or decreases. Only a strictly longer spell wins. Choose the earliest destination on ties for the longest spell. Compute the requested horizon summaries during final replay. They have no influence on ranking.

**Reading the result.** The result records the chosen source, budget, eligible destinations, attempts and accepted count. `complete` means every later destination for that source was tried. A final-position source has zero attempts and is complete.

| Status | Meaning |
| --- | --- |
| `found` | The best improvement within the attempted moves. Includes the source and destination, the full permutation and the verified P1 comparison. Check `complete` separately. |
| `budget_exhausted` | No improvement among the attempted moves. Later destinations remain. |
| `no_match` | No improvement anywhere in this source's forward moves. Other sources and arbitrary permutations are outside this search. |

Without a winner, `move`, `order` and `comparison` are null. A candidate that passes the drawdown screen can still fail a different field, such as Calmar. The search reuses one work buffer and retains only the best destination. It constructs the winning permutation once and checks the public replay for unchanged metrics and the selected duration before returning it.

**Blood and verification.** The hybrid and registry builds use [operation 279](../library/README.md#forward-move-drawdowns) for batches of at least two moves when supported. Ranking uses the host scalar profile even with acceleration enabled. The final comparison uses the normal replay API. In local trials with 200 attempts, batching helped most when drawdown excluded many paths. A single move stays on the host. [Installed parity checks](../compat/replay/parity.py) compare nine searches and replay each winner. Both host suites also compare every ordering and source on a four-observation sample against full replay. The [kernel tests](../tests/search.py) compare 3,732 moved paths with direct enumeration on native and WASM.

**Timing check.** Two local runs compared complete calls at 252, 2,520 and 100,000 observations with horizons 1, 5, 10 and 21. Each run tried budgets of 1 and 200 with acceleration on and off. On a 100,000-observation path where drawdown rejected all 200 moves, warm median times were 60–109 ms with native Blood and 537–757 ms with Python alone. For TS the corresponding times were 94–100 ms with WASM and 572–897 ms with TS alone. The input began with `[-0.15, 0.2, -0.1]` followed by alternating `0.00101` and `-0.001`. On the 252-observation rebound example every move required a full profile. The accelerated Python package was slower in both runs on that case.

**Historical check.** Standalone Python and TypeScript and their Blood builds agreed on orders, counts and durations for two ways of dividing the cached histories into non-overlapping 252-session blocks. Every winner replayed successfully. Use the default source and confidence, horizon 10 and budgets 5 and 200. The histories end on 16 January 2026 and include 8,298 SPY, 6,756 QQQ and 4,724 BND returns.

| How to form 76 complete blocks | Longer spell within 5 moves | Longer spell within 200 moves | Of those, unchanged ten-period ES |
| --- | --- | --- | --- |
| Drop the partial block at the beginning, as in the original pilot | 1 | 14 | 9 |
| Drop the partial block at the end | 1 | 17 | 10 |

The choice of starting date changes the count. These samples overlap across the two rows. Use the counts to check sensitivity to ordering and block boundaries. They do not estimate the probability of a future drawdown.

### P6 · AI-assisted exploration

[Run the offline experiment](../experiments/README.md) to compare saved model proposals with P5. The runners live outside the published libraries. They accept a caller-controlled [case](../experiments/example.json) and a separate [model response](../experiments/proposals.json). No model service or new Blood operation is required.

**Protocol.** Freeze returns, horizons, confidence and both limits before asking for orders. Each proposal carries a short rationale and a zero-based permutation. Every index must stay within the displacement limit. Reject a malformed batch before scoring. Both groups have the same maximum number of proposals. P5 tries consecutive forward moves of the largest gain, so its effective budget also stops at the displacement limit or the last observation. Report actual attempts. For comparisons at equal effort, use only cases with matching counts.

**Verification.** Replay every order with P1 and P2. Reconcile the baseline's matching count and best order with the public P5 result. Count a distinct resulting path once when all 24 daily metrics match and the longest underwater run strictly increases. Resolve ties by submission order. Each report stores the original returns, their binary64 fingerprint and the common before summary. Every candidate links to the input and records the order, rationale, measured deltas and after summary. The model supplies no numerical verdicts.

**Two proposal sources.** The [saved Codex response](../experiments/witness.json) demonstrates a general permutation exchange. In the eight-return example the two P5 moves keep the original duration of one. The proposed paths last three and five observations underwater. The [optional local model](../experiments/propose.py) fits a table of hit rates on 2,187 synthetic seven-observation paths with 14,580 possible delays of one to five positions. Its training target is a longer underwater run with unchanged maximum drawdown. It uses the role of a gain in the original path to choose a source, then tries consecutive delays. The verifier checks the full daily profile independently.

**Historical pilot.** Use the 76 end-aligned blocks from P5 and cap both attempts and displacement at five. Two blocks had only four available P5 moves. The other 74 gave both methods 370 attempts. Standalone Python, standalone TS and both Blood builds agreed on all orders and counts. The [pilot script](../experiments/history.py) prints one report per block and checks the cached data fingerprints.

| Method | Orders preserving the daily profile | Distinct improvements within blocks | Blocks with an improvement |
| --- | ---: | ---: | ---: |
| P5, delay the largest gain | 283 | 5 | 1 of 74 |
| Local model, choose a gain by its role | 364 | 180 | 36 of 74 |

**What did training add?** After the pilot, we tested a simple rule on the same 74 blocks. Find the first occurrence of the longest underwater spell and delay the observation that ends it by one through five sessions. If the spell is still open or fewer than five later positions are available, use P5. This found 175 qualifying orders in 35 blocks. The trained selector found an improvement in just one additional block, QQQ starting 8 January 2007. Choosing which recovery to stress explains most of the gain over P5 in this sample. A new sample would be needed to assess the benefit of training independently.

In the SPY block starting 4 January 1994, delaying observation 165 by one place postponed recovery until observation 207. The longest underwater spell grew from 143 to 185 sessions. Ten-session ES stayed at 4.3273% within tolerance. The [installed package checks](../experiments/check.py) replay that case and the saved synthetic response with acceleration enabled and disabled.

The five delays within a block are closely related. Count blocks when assessing how broadly the result occurred. Both methods see the entire historical block and can move different observations. This measures the ability to construct counterexamples under stated constraints. It gives no estimate of future loss probability or trading performance.

## 4. Delivery sequence

Each row is an independently demonstrable milestone. Split each cross-repository row into one change per repository. Start each implementation change by reproducing the failing example, then make it pass. Land the tests with the change that satisfies them.

| Priority | Depends on | Deliverable | Evidence to advance |
| --- | --- | --- | --- |
| P0 · Shared fixtures | Existing metrics | Version a common corpus covering replay, Sharpe boundaries, fractional ES, interior stress and SPY provenance. | All three repositories can check their copies offline. Independent references reproduce the examples. |
| P1 · Counterexample replay | P0 | Accept a caller-supplied permutation in Python and TS. Package both with Blood and exercise fused and fallback reports. | Recover in 1 versus 201 sessions. Test all 114 placements, changed reports, ties, open episodes, input safety and invalid orders. |
| P2 · Horizon risk and weighted ES | P0, P1 | Add the shared window and tail helpers and optional horizon summaries. | Ties, gaps, counts, original positions and fractional weights reconcile. Replay shows both recovery and ES. |
| P3 · Reverse stress | P2 | Solve for every qualifying scenario weight, including offset analysis. | Independent weighted sorting agrees at 101 weights per base year and on both sides of each boundary. Pass the interior-only case. |
| P4 · Exact decisions and proof | P0 | Implement sign, threshold comparisons and an opt-in path into out-of-sample counts. Prove the narrow decision invariant in Lean. | Pass zero, ±1, adjacent-cutoff and overflow checks. Verify the final count as well as the comparison. |
| P5 · Automated counterexamples | P1, P2 | Build bounded search with explicit movement constraints and deterministic selection. | Replay the winning move, report search coverage and repeat the 200-candidate test. |
| P6 · AI-assisted exploration | P5 | Let a model propose additional scenarios outside the library. Validate every order deterministically. | Save reproducible, independently checked witnesses. Normal package use stays offline. |

Integrate the host implementations into Blood at every priority. Benchmark candidate kernels against the host path before enabling acceleration. Run the release checklist for each candidate independently.

### Shared fixtures and independent checks

- Keep the generated corpus identical across the three repositories. Blood verifies the digest against each source pin that contains the fixture. Generate from compact recipes and explicit expected cases so private scratch files are unnecessary.
- Use integer strings or binary64 bit patterns for exact boundary inputs. Map public field names to one fixture schema. Include named options, expected error categories, expected discrete results and full-precision numerical values. Store the SPY return digest from the [benchmark manifest](../hybrid/environment.json), dates and expected results. Use the existing cache in Python and integrated Blood CI. Use synthetic fixtures for standalone TS CI and run the SPY comparison against the actual JS package in Blood CI.
- Compare indices, search winners, counts, nulls, error categories, statuses and verdicts exactly. Compare finite metrics with the existing absolute-plus-relative tolerance. Reject unexpected nonfinite values. Exercise each test twice with identical input and again after mutating an input between calls. Test with native/WASM dispatch enabled and forced off.
- Keep at least one independent oracle per claim. Use exact fractions for sign, direct peak–trough enumeration for drawdown, explicit per-window products for rolling losses, sorted probability consumption for ES and exhaustive small permutations for search. Verify that every returned order is replayable. Record the smallest failing example as a new regression case.

### Blood integration and performance gates

1. Keep host code responsible for options, validation, exact fallback, record construction and permutation verification. Implement window products and drawdown scans first, then grouped tail sums and interval constraints. Batch candidate evaluation only if boundary crossings dominate measured time. Pass explicit sizes and bounded scratch space. Avoid allocating a paths-by-observations matrix.
2. Use the existing [operation registry](../bindings/operations.json) and generic compute path where the layout fits. Add explicit, versioned layouts for structured results. Update [Python bindings](../bindings/nanuquant_blood.py), [JS bindings](../bindings/index.mjs), package exports, declarations, examples and coverage checks together. If a dedicated export is required, update the Bridge definition and its pinned source together. Never patch generated bindings. Exercise standalone array-oriented operations separately from full host compatibility.
3. Guard each new dispatch independently. Missing runtime, unsupported input, insufficient scratch and checked arithmetic overflow must have explicit outcomes. Route unsupported cases back to the original host calculation. Surface unexpected ABI or kernel failures. Verify both native wheel variants, the compiled Bridge and ctypes, both reduction profiles, and Node and browser WASM. Trace actual dispatch so a fallback cannot silently pass a kernel test.
4. Time complete public calls, including conversions and result construction, on 252, 2,520 and 100,000 observations. Include horizons 1, 5, 10 and 21, search budgets 1 and 200 where feasible, and unequal stress samples. Measure cold start, warm median, p95, scratch capacity, peak memory and fallback frequency. Compare with the same inputs, hardware and compiler profile. Repeat runs to separate gain from timing noise. Keep a route on the host when it is slower or ambiguous. Recheck the original 24-field report separately.

## 5. Release checklist

Run each repository's existing checks from its root. The new tests must be wired into the default gates. The proof command checks the pinned Lean project separately from the runtime builds.

| Scope | Commands and checks |
| --- | --- |
| Python | `sh scripts/ci.sh` runs Ruff, strict mypy, non-benchmark tests and the build. Install the wheel outside the source tree and replay the fixture suite. |
| TypeScript | `npm ci` then `npm run ci`. Retain coverage thresholds. Pack locally and type-check and run both module formats as consumers. |
| Blood kernels | `./verify-library.sh` from a clean benchmark environment, including compiler checks, native, WASM, package and browser checks. Run `.work/py/.venv/bin/python boundaries.py --library` on the matching profile. Reproduce the Apple-profile check separately on the Bridge baseline. |
| Blood hybrids | `./setup.sh --hybrid`, `./library/build.sh`, `python3 compat/build.py`, `./compat/check.sh`. Add the new parity tests to the Bridge workflow and run `./hybrid/reproduce.sh --prepared` in a measurement checkout because it rewrites benchmark artifacts. |
| Offline scenarios | Run the [experiment examples](../experiments/README.md). The compatibility and registry checks compare the saved witness and SPY case in Python, Node, native and WASM. |
| Registry candidates and proof | `python3 registry/build.py` then `./registry/check.sh` for independent installation and coexistence. Run `./proofs/check.sh` for the build and axiom audit. Record the proof revision and the tested runtime matrix separately. |

- [ ] Update the exact host pins, version assertions and artifact names across setup, compatibility, registry, release and benchmark scripts together. Use new release versions. Preserve published blood.4 results as historical measurements.
- [ ] Run all examples against normal upstream installations, the hybrid wheel and npm archive, and the registry packages `nanuquant_blood` and `nanuquant-blood-ts`. Check import order and existing Polars namespaces.
- [ ] Confirm all original exports, signatures, report keys, scalar conventions and fallback behavior. Keep automatic trade execution, model calls, live data fetching and a new default report outside this release.
- [ ] Archive the fixture digest, source pins, compiler and platform profiles, tests, proof statement, benchmark samples and package checksums. Follow the [existing rollout guide](production.md). Disable Blood in Python with `NANUQUANT_BLOOD=0` or restore the last known-good packages and JS bundle. If the error is in a host algorithm, roll back the affected host release as well.

**Definition of done for the complete roadmap.** A user can reproduce a counterexample, obtain a consistent zero-Sharpe verdict and identify every qualifying stress weight in Python, TypeScript and both Blood targets. Each answer includes enough information to interpret its assumptions and rerun the calculation. The release notes distinguish formally proved properties, measured agreement and illustrative historical results.
