# Exact Sharpe decision model

[Sharpe.lean](Sharpe.lean) proves the comparison rules for daily, zero-rate
Sharpe and the accumulator invariant behind [Blood operation 278](../library/decisions.blood).
Lean 4.19.0 and the Mathlib revision are pinned in this directory.
The runtime packages have no dependency on either tool.

## Reproduce

With Elan installed, run from this directory.

```sh
elan toolchain install "$(cat lean-toolchain)"
lake exe cache get Mathlib.Data.Real.Sqrt Mathlib.Tactic.Linarith Mathlib.Tactic.FieldSimp Mathlib.Tactic.Ring Mathlib.Tactic.Positivity
./check.sh
```

The cache download supplies prebuilt dependencies. [check.sh](check.sh)
runs `lake build`, rejects proof placeholders and checks the output of
[Audit.lean](Audit.lean). The audited results depend only on `propext`,
`Classical.choice` and `Quot.sound`.

## What the theorems cover

Take `n > 1`, return sum `s`, sum of squared returns `q`, and
`d = n q − s² > 0`. The model uses mean `s/n`, sample variance
`d / (n(n − 1))` and annualization by the square root of 252.
The thresholds and moments in the model are real numbers.

| Result | Runtime correspondence |
| --- | --- |
| `signRule` | At threshold zero, strict and inclusive positive Sharpe tests reduce to the same comparisons on the sum. |
| `squareRule`, `compareSquares`, `thresholdRules` | [Python](../compat/replay/_exact.py) and [TypeScript](../compat/replay/exact.ts) compare signs, then compare `252(n−1)s²` with `ndt²` for threshold `t`. Negative pairs reverse the order. The inclusive rule is the negation of the reverse strict comparison. |
| `equalityRules` | At equality, strict comparison fails and inclusive comparison passes. |
| `addExact`, `sumExact`, `signedExact` | A successful addition in the two-limb model has the correct value below 2⁹⁶. Each accepted list sums exactly. Subtracting the two sign buckets recovers the signed integer sum. |
| `lowBound`, `limbOrder` | Low limbs stay below 2³². Comparing the high limbs, then breaking ties by low limbs, orders the mathematical sums. Swap the buckets to test the other direction. |

The model takes aligned nonnegative integer magnitudes as inputs to
`checkedAdd`. In Blood the effective exponent of a subnormal is the same
as that of the smallest normal. For each nonzero value the kernel shifts
its significand by the difference from the minimum effective exponent.
A shared positive scale preserves the sign of the sum. At shifts 0 through
31, the low 32 bits can be shifted in a 64-bit word. The high part is the
significand shifted right by `32 − shift`. Adding two low limbs produces
at most one carry. The kernel checks high-limb capacity before adding.
A larger shift or insufficient capacity requests exact host arithmetic on
the original sample.

The proofs assume the supplied moments, alignment and variance conditions.
They do not verify the binary64 decoder, machine instructions, compiler,
bindings, configuration or data quality. [Runtime checks](../tests/decisions.py)
compare native and WASM results with independently centered rational
moments. [Installed tests](../compat/replay/parity.py) also compare the
individual verdicts and final counts. The host excludes constant samples
from the defined verdicts and retains them in the out-of-sample denominator.
