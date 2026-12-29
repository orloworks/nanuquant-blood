# Standalone Blood compatibility audit

**The standalone packages are experimental. Keep both production implementations.** The [hybrid packages](../compat/README.md) retain upstream fallback code. Their test results do not establish compatibility of the standalone builds.

The standalone wheel and npm archive contain the Blood shared library or WASM module and host bindings. Neither loads an upstream NanuQuant implementation. Python still uses Polars and NumPy. Host code handles validation, missing-value filtering, date alignment, trade event scheduling, result records and callbacks. Removing all non-Blood application logic remains open.

## Reproduce

From the repository root on Linux x86-64, use the prerequisites and pinned revisions in the [project README](../README.md).

```sh
./verify-library.sh
python3 pure/audit.py
```

The first command builds both targets, checks packed numerical cases, installs the packages, exercises browser and Node entry points, measures the fused batch and verifies hashes. The [extra kernel tests](../tests/institutional.py) cover operations 261 through 275 directly on both binaries. The [batch timings](../library/timings.json) describe the five main metrics only.

The second command returns a nonzero status while compatibility failures remain. It extracts the wheel under the upstream Python import name in a separate directory and runs the pinned tests in an environment synced without the reference project. It extracts the npm archive and generates re-exports at upstream source paths so Vitest can exercise the packaged Node entry point. These aliases test behavior. They do not verify upstream package names, package subpaths, TypeScript declarations or browser parity. The normal installation checks use the standalone package names.

Use `python3 pure/audit.py --indicators` for a narrower run that preserves the full summary. Each run replaces local logs and JUnit XML under `.work/pure-audit/{py,ts}/`. The [summary](audit.json) and failure counts by [Python test class](py-failures.json) and [TypeScript suite](ts-failures.json) are committed. Counts include collected tests only. A collection error can hide additional cases. The [initial audit](baseline.json) predates the added bindings and collected fewer tests.

## Latest full run

| Binding | Passed | Failed | Collection errors | Skipped |
|---|---:|---:|---:|---:|
| Python | 1,667 | 184 | 1 | 1 |
| TypeScript | 1,328 | 511 | 0 | 5 |

The 239 registered operations each pass five packed examples per target. Those examples compare selected outputs. The upstream suites exercise different calling conventions, options, validation, record fields, and numerical edge cases.

## Remaining work

- Python needs the remaining module and documentation surface. Collection stops for the doctest module at the missing `core.performance` import. Add real examples to the implemented modules. The doctests require at least one example per module.
- Resolve numerical mismatches alongside API failures. The Python failures include missing observations, risk-free series, rolling metrics, covariance, event studies, outliers, pandas compatibility and reporting. Diagnose each against the pinned reference before widening dispatch.
- TypeScript still needs portfolio rebalance and tilt pipelines, cash overlays, sampled plateau sweeps, covariance options, period summaries, validation and records for several statistics. Test each option through the public API and check its declaration.
- GARCH currently offers variance targeting with fixed coefficients and a warning. Maximum-likelihood fitting remains open. Monte Carlo still materializes paths internally. Large sweeps do not establish memory safety for arbitrarily large simulations.
- The new execution, ledger and institutional kernels compile for both targets. The Python adapter exposes their structured interfaces. Direct WASM tests exercise the packed ABI. Equivalent public JavaScript coverage remains incomplete.
- Before replacing either package, run the unmodified consumer imports, type checks, full upstream tests and browser tests for that target. Investigate every skip and verify production workloads independently of the fused batch benchmark.
