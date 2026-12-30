# NanuQuant Blood 0.1.0

This is an experimental port for Linux x86-64, macOS arm64 and WebAssembly. Blood implements the numerical kernels in this directory and [the fused risk kernel](../risk/lib.blood). Python and JavaScript handle buffers, host callbacks, calendar I/O and result formatting. Neither installed package needs the reference libraries.

**Use the five-metric batch API for integration trials.** Keep the upstream packages in production for now. The [original report](../REPORT.md) evaluates the three-session adoption thresholds. The [expanded build measurements](BENCHMARK.md) and [chart](charts.html) check that workload again in one session. No speed claim extends to optimizers, simulation, backtesting or reporting.

## Shared bindings

`library/build.sh` stages the checksum-pinned Blood Bridge adapter and the
compiler-generated C header. The build verifies the archive in `vendor/`.
Set `BLOOD_BRIDGE_SRC` to test a local checkout or `NQ_BUILD_PYTHON` to select
the CPython interpreter with NumPy and development headers. The default is
`.work/py/.venv/bin/python`. Packaged consumers need no separate Bridge install.

The generated adapter checks native signatures and Wasm export arities.
The registry, batch and fused report paths share the compiled CPython adapter.
Set `BLOOD_BRIDGE_DISABLE_FAST=1` before import to use ctypes. Optimizer callbacks
and simulation state remain specific to NanuQuant. The compatibility and
registry builds also produce a platform wheel without the CPython extension.
The [paired benchmark](../hybrid/bridge) covers the earlier implementation.

### Polars rounding and Sharpe

`./library/build.sh` and `build.py` select the Polars 1.37.1 reduction
order at build time. A macOS arm64 build uses `apple-arm64`. Other builds
default to `x86-64`, the original Linux target. To build for the other
reference, set `NQ_POLARS_PROFILE=apple-arm64` or `NQ_POLARS_PROFILE=x86-64`.
Both binaries in a pair use the same profile, recorded in
`dist/polars-profile.json`. A Wasm module keeps its build profile wherever
it runs. Direct compilation of the standalone `risk` package defaults to
x86-64. The profile changes only the reduction order. A rounded sample
deviation can be tiny and nonzero even for a constant series, so equivalent
Sharpe ratios across different profiles are not guaranteed.

After building, run `.work/py/.venv/bin/python boundaries.py --library` on
the matching host. It checks 686 series through raw native and Wasm exports
and both generated bindings. The [Apple Silicon regression](../tests/apple_sharpe.py)
also replays values recorded from the pinned upstream package on macOS
against an Apple-profile build on any host. The hybrid packages keep their
existing upstream fallback for unsupported reports.

## Reproduce

Start at the checkout root with the Linux prerequisites in [METHODS.md](../METHODS.md), Python 3.10+ for the packaging script and Chromium on PATH. Build tools include uv, npm, Clang and wasm-ld. The verification environment used Python 3.12.16, Node 26.14.0 and Blood 0.0.26.

```sh
./verify-library.sh
```

This fetches and checks out the pinned dependencies via [setup.sh](../setup.sh), builds the benchmark fixtures, builds both library targets, checks parity, installs both archives into temporary environments, type-checks a consumer, runs an offline Chromium smoke test and generates the measurements. From a prepared checkout with the original fixtures and gold files, use `./verify-library.sh --prepared`. Use `./verify-library.sh --from-samples` to rerun checks against existing packages and saved timings with the prepared inputs. To rebuild just the packages after setup run `./library/build.sh`. To redraw the expanded benchmark from saved data use `python3 library/charts.py`. The complete original three-session experiment remains available via `./reproduce.sh`.

## Use a local package

```sh
uv pip install dist/nanuquant_blood-0.1.0-cp*.whl
npm install ./dist/nanuquant-blood-0.1.0.tgz
```

```python
import nanuquant_blood as nq

r = [0.02, -0.01, 0.03]
print(nq.sharpe(r))
print(nq.batch_metrics(r))
print(nq.batch_metrics([r, r]))
print(nq.metrics_summary(r))
```

```js
import { batchMetrics, sharpe } from "nanuquant-blood"
const r = Float64Array.of(.02, -.01, .03)
console.log(sharpe(r), batchMetrics(r))
console.log(batchMetrics(Float64Array.from([...r, ...r]), 3))
```

For browser bundlers import `createNanuQuant` from `nanuquant-blood/browser` and pass the bytes of `nanuquant-blood/wasm` or a compiled WebAssembly.Module. The [browser test](../tests/browser.sh) demonstrates bundling everything locally. The Node entry point loads the packaged WASM once. A browser instance owns its memory and retains the largest batch buffer until the instance is discarded.

Batch inputs use daily decimal returns in row-major order. Pass a two-dimensional C-contiguous NumPy float64 array to borrow its data directly, or a flat typed array and the number of observations per series. Each consecutive group of five results holds annualized sample volatility, downside deviation, maximum drawdown, Sharpe and Sortino. The batch convention uses 252 periods and zero risk-free rate. Empty rows fail. The individual functions accept overrides through the ordinary kernels.

## API and evidence

The [operation registry](../bindings/operations.json) maps 239 names to an operation number and optional defaults for param, periods and rate. Some names share a kernel. [Examples](examples.json) supply runnable inputs, options and the upstream reference for each operation. The examples use the common interface below. Python also exposes named functions and Node exposes camelCase named exports.

```python
import json
import nanuquant_blood as nq

examples = json.load(open("library/examples.json"))
case = examples["cash_aware_hrp"]
print(nq.compute("cash_aware_hrp", case["x"], case["y"], **case["options"]))
```

```js
import { compute } from "nanuquant-blood"
console.log(compute("walk_forward_windows", [20, 10, 5, 5, 0, 0]))
```

The [inventory](coverage.json) compares names only. All 183 top-level Python exports and 253 TypeScript runtime exports have names in the corresponding binding, including classes and constants. That count cannot establish equivalent signatures or behavior.

- [Numerical checks](../tests/check.py) run five deterministic cases for every operation on both targets. Each operation uses one reference, chosen from the two pinned packages. The harness normalizes shapes, selects fields from structured results and tests matching nonfinite values separately from finite tolerance. It does not compare every operation against both baselines.
- [Per-operation evidence](parity.json) records 1,195 cases per target, 129,709 finite comparisons, 2,983 nonfinite comparisons and five labels. All passed. The largest finite error used 3.83% or less of the allowed error, on PPO. The bound is `1e-12 + 1e-9 * abs(reference)`.
- [Integration tests](../tests/integration.py) repeat the five primary metrics over 1,324 original series, including constant and nearly constant Sharpe regressions. They also check reports with and without benchmarks, calendar filters, distribution summaries, the five batch shapes and selected wrappers. [WASM integration](../tests/interfaces.mjs) covers walk-forward results, matrices and configuration. [Optimizer tests](../tests/optimizer.py) check callback results and convergence against TypeScript.
- [Raw benchmark observations](timings.json) store target, workload specification, block number, repetitions and elapsed nanoseconds. Workload fields give dataset index, series count, width, metric and preloaded flag. [Public binding timings](adapters.json) store target, width, call style, sample number and nanoseconds. These are distinct experiments with different CPUs and invocation patterns.

See the [standalone audit](../pure/README.md) for the broader upstream suites and the remaining failures. The Python wheel depends on NumPy and Polars.

## Important compatibility limits

The packages expose an array-oriented interface. Migrating an application requires adapting calls and checking output records. In particular the following differences remain.

| Area | Supported contract and limits |
|---|---|
| Time series | Use aligned arrays. Missing observations use NaN or null. Calendar aggregations expect sorted UTC epoch days from day 4000 onward, or Python dates and JavaScript Date values. Undated series start on 2020-01-01. A monthly result has year, month and return columns. Seasonal decomposition takes an explicit cycle length. |
| Statistics | Summary records often use ordered numeric fields. The stats and indicators namespaces expose a subset of upstream calling conventions. The Polars namespace helpers cover scalar metrics and single-series indicators. The pandas extension is opt-in and deliberately avoids overwriting existing methods. Full DataFrame, expression, price-detection and configuration semantics remain unverified. |
| Cash flows | Trade input uses entry price, exit price, signed quantity and fees. The packed trade-level calculation skips open trades. The Python trades module also constructs daily ledgers with position marks, prices and fees. TWR diagnostics return the value, counts and skipped indices. |
| Events | Input rows contain return, epoch day and benchmark. Supply ordered event days. Output rows contain event day, center day, observation day, offset, abnormal return and cumulative abnormal return. Calendar metadata remains separate. The bundled snapshot is pinned. Live refresh was not exercised. |
| Simulation | Default stationary bootstrap uses the portable upstream generator. Python named functions expose selected records. The raw Monte Carlo output contains paths, four terminal statistics per path, percentile bands and block length. Named adapters accept custom horizons, percentiles and stationary, circular or IID sampling. The kernel materializes all paths internally. |
| Portfolios | Covariance inputs use one row per asset. Some results retain only the matrix or weights. Basic HRP, cash-aware HRP, risk parity and live tilts are separate operations. Frontier outputs retain target volatility and weights. The optimizer accepts a user callback. Constraints use upstream penalty semantics. |
| Backtests | Rebalance plans contain method, minimum weight, maximum weight, drift threshold, lookback, interval, cost in basis points and initial capital. Methods 0, 1 and 2 denote equal weight, inverse volatility and custom targets. Append target weights for method 2. Standalone rebalance also takes current weights. Results omit the upstream event log. Cash overlay tests retain the two equity paths per profile. Plateau sweeps cover the first two allocation methods, a deterministic grid and summary scores. Relative tilts, all covariance choices, sampled grids, sensitivity tables and full backtest diagnostics remain open. |
| Distribution | Registry wheels target Linux x86-64. Local native builds and wheels were also tested on macOS arm64. Node and Chromium were exercised. Other browsers, concurrent use, large memory limits and untrusted raw FFI callers have not been qualified. |

## What affected performance

The first [Python boundary measurement](adapters-before.json) spent about 100 ms on five separate 100,000-return calls. It constructed Python floats from a NumPy vector and copied them back to C on each call. Borrowing contiguous buffers [reduced that to about 11 ms](adapters-buffers.json). The general scalar routine still computed unrelated statistics. Dispatching default calls to specialized modes of the fused export removed most of that work. The batch interface also avoids four repeated scans or crossings. See the [final adapter comparison](BENCHMARK.md). The two intermediate snapshots document development builds and are not regenerated by the final verification command.

The [native decision](../REPORT.md#native-blood--trial) is to trial contiguous batches in research jobs while keeping Python as the reference. The [WASM decision](../REPORT.md#blood-wasm--trial) is to trial callers that can submit whole batches. Retain TypeScript on the market-regimes path, where the prior end-to-end adapter experiment lost time. Neither decision authorizes a production migration.
