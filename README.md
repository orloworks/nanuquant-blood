# NanuQuant Blood

[NanuQuant for Python](https://github.com/orloworks/nanuquant) · [NanuQuant TS](https://github.com/orloworks/nanuquant-ts) · [Install](#install) · [Build from source](docs/quickstart.md) · [Benchmark data](hybrid/RESULTS.md)

Compute 24 return, risk and performance statistics in one call. NanuQuant Blood keeps the Python and TypeScript APIs, shares calculations in [Blood](https://github.com/anomalyco/blood) and falls back to the original implementations for unsupported cases.

> **Experimental** · The pinned Blood compiler is pre-alpha. Review [production risks and rollback](#production-status-and-blood-before-10) before deployment.

## Install

The published packages can coexist with the original libraries. Both include the compiled Blood code. You can call `report24` without installing a compiler.

### Python · [nanuquant-blood on PyPI](https://pypi.org/project/nanuquant-blood/)

Version 0.4.0 requires Python 3.10+ on Linux x86-64 with glibc 2.36 or later.

```sh
python -m pip install nanuquant-blood
```

```python
import nanuquant_blood as nq
import polars as pl

returns = pl.Series("returns", [0.01, -0.02, 0.015, 0.004])
report = nq.report24(returns)
print(report["sharpe"], report["max_drawdown"])
```

### TypeScript · [nanuquant-blood-ts on npm](https://www.npmjs.com/package/nanuquant-blood-ts)

The npm package includes WebAssembly and supports ES modules and CommonJS.

```sh
npm install nanuquant-blood-ts
```

```ts
import { report24 } from "nanuquant-blood-ts";

const returns = [0.01, -0.02, 0.015, 0.004];
const report = report24(returns);
console.log(report.sharpe, report.maxDrawdown);
```

**In development** · [Strategy-aware replay](docs/strategy-replay.md) gives
each algorithm its own fills, equity and drawdown history. The
[SPY/QQQ rerun](docs/strategy-replay-example.md) shows how changed sizing
affects the result under delayed trades, partial fills and higher fees.

The [Strategy Fragility Report](docs/strategy-fragility.md)
uses bar-by-bar long/short targets or realized net returns and fill volume.
It estimates the extra execution cost that would erase a gain and replays a
one-bar delay with new trades, fees and borrow. The [example](docs/strategy-fragility-example.md)
uses two ETFs that switch sides during the sample.

[Path replay and the risk diagnostics plan](docs/risk-diagnostics-plan.md)
show how a strategy can recover in 1 or 201 sessions with the same 24 headline
metrics. Ten-period expected shortfall changes from 0.19% to 2.34% in the same
example. [Bounded search](docs/risk-diagnostics-plan.md#p5--bounded-search)
finds that move automatically and returns the order for replay.
The [offline scenario experiment](experiments/README.md) tests model proposals
against bounded search and saves each order with its verified risk changes.
Local builds include replay, [holding-period risk](library/README.md#holding-period-risk)
and [reverse stress testing](library/README.md#reverse-stress). The latter finds
all mixtures of two histories that reach a loss budget, even when each history
alone falls short. [Exact Sharpe decisions](docs/risk-diagnostics-plan.md#p4--verified-decisions)
compare a cutoff directly from the returns and count passing windows.
The [Lean proof](proofs/README.md) covers the comparison rules and checked
integer accumulation. Published versions predate these additions.

## Current source bindings

The Python and Wasm bindings use the [Blood Bridge](https://github.com/orloworks/blood-bridge)
source snapshot pinned in `vendor/`. CPython wheels include a generated native
adapter. Set `BLOOD_BRIDGE_DISABLE_FAST=1` before import to use ctypes.
The historical [binding benchmark](hybrid/bridge) predates this change. The
release measurements below describe the original blood.4 build.

## blood.4 benchmarks

<!-- benchmark:start -->
At **10,000,000 returns**, one `report24` call was **9.29×** as fast as 24 calls in NanuQuant Python and **8.94×** as fast as 24 calls in NanuQuant TS. Both sides prepare the input once.

![Native and WASM report24 speedup across seven datasets](hybrid/speedup.svg)

### Median time per report (ms)

| Returns | Python | Native report24 | Speedup | TypeScript | WASM report24 | Speedup |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,000 | 1.372 | 0.024 | **57.67×** | 0.566 | 0.066 | **8.52×** |
| 5,000 | 1.660 | 0.074 | **22.40×** | 4.076 | 0.176 | **23.13×** |
| SPY · 8,298 | 1.904 | 0.168 | **11.32×** | 5.644 | 0.343 | **16.47×** |
| 10,000 | 1.987 | 0.195 | **10.19×** | 6.241 | 0.400 | **15.62×** |
| 100,000 | 9.123 | 1.894 | **4.82×** | 32.5 | 4.278 | **7.61×** |
| 1,000,000 | 85.9 | 19.3 | **4.46×** | 351.7 | 45.5 | **7.74×** |
| 10,000,000 | 1,977.9 | 212.8 | **9.29×** | 4,454.9 | 498.3 | **8.94×** |

**What changes without a new call?** At 10,000,000 returns, 24 separate calls in the hybrid packages took 1,195.8 ms in Python and 3,084.7 ms in Node. The larger gains above require sharing work across metrics.

Warm medians on one logical CPU (13th Gen Intel(R) Core(TM) i9-13900HK, Linux x86-64, Python 3.12.16, Node v26.14.0). The largest case has 3 measured samples. SPY is historical. The other series are synthetic.

### Existing APIs with no caller changes

Each row times the same function with the original package and with blood.4. Python uses 2,520 returns. Node uses four assets with 2,520 returns each. Times are medians over 50 calls on prepared inputs.

| Existing call | Upstream (ms) | blood.4 (ms) | Speedup |
| --- | ---: | ---: | ---: |
| Python · `metrics_summary` | 0.433 | 0.092 | 4.69× |
| Python · `full_metrics` | 4.719 | 3.926 | 1.20× |
| Python · `generate_html_report` | 4.901 | 4.092 | 1.20× |
| Node · `runWalkForward` | 2.094 | 1.897 | 1.10× |
| Node · `generateEfficientFrontier` | 56.8 | 59.4 | 0.96× |

Ratios below 1 mean the hybrid took longer. [Workload details](hybrid/README.md#existing-api-workloads) · [Raw observations](hybrid/applications.json)
<!-- benchmark:end -->

[All measurements](hybrid/RESULTS.md) · [Raw batch samples](hybrid/batch.jsonl) · [Per-metric CSV](hybrid/comparisons.csv) · [Methodology](hybrid/README.md) · [Performance analysis](docs/performance.md)

### Which version should I use?

| Package | GitHub source | Execution |
| --- | --- | --- |
| NanuQuant 0.17.0 | [Python reference](https://github.com/orloworks/nanuquant/tree/v0.17.0) | Polars, NumPy and SciPy |
| nanuquant-ts 3.2.0 | [TypeScript reference](https://github.com/orloworks/nanuquant-ts/tree/v3.2.0) | JavaScript with no runtime dependencies |
| nanuquant 0.17.0+blood.4 | [Python integration](compat/report24.py) | Linux x86-64 shared library |
| nanuquant-ts 3.2.0-blood.4 | [TypeScript integration](compat/report24.ts) | Embedded WebAssembly |

Use [`report24`](docs/report24.md) for the full set of daily metrics. Existing scalar functions keep their signatures. Eligible Python summaries, full reports and HTML reports use the fused path automatically in blood.4. TypeScript walk-forward and efficient-frontier calculations use it for portfolio statistics. For a single metric, check the [individual results](hybrid/comparisons.csv). On ten million prepared returns, Sharpe took 49.0 ms versus 16.2 ms upstream in Python and 205.3 ms versus 165.5 ms in Node.

## Production status and Blood before 1.0

**Experimental. Use a staged rollout with an upstream rollback path.** [Blood v0.0.26](https://github.com/anomalyco/blood/releases/tag/v0.0.26) is early pre-alpha. The project offers no backward compatibility guarantee before 1.0 and [documents gaps in its ownership checker](https://github.com/anomalyco/blood#readme). The pinned release includes changes that can alter program behavior without a compile error. Preserving the Python and TypeScript APIs does not guarantee stable compiler behavior.

- **Pin the toolchain and artifacts.** [Setup](setup.sh) verifies the compiler archive by SHA-256. Keep the native library and WASM module with their matching bindings. A compiler upgrade can require source changes. Rebuild both targets and rerun upstream tests, numerical parity, memory checks and benchmarks before promoting an upgrade.
- **Validate on the destination.** We tested Linux x86-64 and Node. Browser performance, other operating systems and sustained concurrent production workloads remain unverified. The [standalone rewrite](pure/README.md) still fails compatibility tests. Only the hybrid packages are candidates for integration.
- **Keep the original packages available.** Fallbacks cover recognized unsupported inputs and runtime availability. They cannot catch a silent numerical error or recover from a native process crash. Compare representative outputs against the pinned upstream versions in a separate process before switching traffic. On divergence, stop the rollout and restore the previous packages. [Rollout and rollback](docs/production.md).

## Compatibility checks

The [compatibility checks](compat/RESULTS.md) matched 183 Python public names and inspectable signatures, 253 JavaScript exports and their TypeScript declarations. Both packages add report24. They observed all 24 benchmark metrics reaching Blood on eligible inputs. The installed Python wheel passed 1,861 upstream tests with one skip. The staged TypeScript source passed 1,856 with five skips. Installed ESM and CommonJS packages also passed dispatch and fallback checks.

## Reproduce the measurements

With the [Linux build prerequisites and upstream access](docs/quickstart.md), run from the checkout root.

```sh
./hybrid/reproduce.sh
```

The script fetches pinned sources and Blood 0.0.26, builds both packages, verifies compatibility and numerical agreement, then runs the benchmark and regenerates the report. It updates the generated benchmark section above and overwrites the local measurements in [hybrid/](hybrid/). For an offline review, regenerate the report and charts from published samples with no external dependencies.

```sh
python3 scale24/report.py --hybrid
python3 hybrid/chart.py
```

## Repository guide

| Question | Where to look |
| --- | --- |
| Which public API calls benefit? | [Hybrid benchmark](hybrid/README.md) and [per-metric CSV](hybrid/comparisons.csv) |
| How are the packages assembled? | [Build script](compat/build.py), [Python dispatch](compat/dispatch.py) and [TypeScript dispatch](compat/metric.ts) |
| How fast are the standalone kernels? | [24-metric study](scale24/README.md) and [quantile and reduction optimizations](scale24/CHANGES.md) |
| Which calculations exist in Blood? | [Library and bindings](library/README.md) and [verification inventory](library/coverage.json) |
| Can the original API layer be removed? | [Standalone compatibility audit](pure/README.md) |
| How did the project start? | [Original five-metric specification](docs/original-benchmark.md), [methods](METHODS.md) and [decision report](REPORT.md) |

## License

See the [MIT license](LICENSE), [TypeScript license](LICENSE-ts) and [third-party notices](NOTICE), including [gs-quant](LICENSE-gs-quant) and [SciPy](LICENSE-scipy).
