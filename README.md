# NanuQuant Blood

NanuQuant Blood tests whether financial statistics written in [Blood](https://github.com/anomalyco/blood) can speed up existing Python and TypeScript applications. The hybrid packages keep the original NanuQuant imports, validation and return types. Eligible calculations run in a native library on Linux or in WebAssembly from JavaScript. Unsupported cases use the upstream implementation.

## Production status and Blood before 1.0

**Experimental. Use a staged rollout with an upstream rollback path.** [Blood v0.0.26](https://github.com/anomalyco/blood/releases/tag/v0.0.26) is early pre-alpha. The project offers no backward compatibility guarantee before 1.0 and [documents gaps in its ownership checker](https://github.com/anomalyco/blood#readme). The pinned release includes changes that can alter program behavior without a compile error. Preserving the Python and TypeScript APIs does not guarantee stable compiler behavior.

- **Pin the toolchain and artifacts.** [Setup](setup.sh) verifies the compiler archive by SHA-256. Keep the native library and WASM module with their matching bindings. A compiler upgrade can require source changes. Rebuild both targets and rerun upstream tests, numerical parity, memory checks and benchmarks before promoting an upgrade.
- **Validate on the destination.** We tested Linux x86-64 and Node. Browser performance, other operating systems and sustained concurrent production workloads remain unverified. The [standalone rewrite](pure/README.md) still fails compatibility tests. Only the hybrid packages are candidates for integration.
- **Keep the original packages available.** Fallbacks cover recognized unsupported inputs and runtime availability. They cannot catch a silent numerical error or recover from a native process crash. Compare representative outputs against the pinned upstream versions in a separate process before switching traffic. On divergence, stop the rollout and restore the previous packages. [Rollout and rollback](docs/production.md).

[Build and try the packages](docs/quickstart.md) · [Benchmark report](hybrid/RESULTS.md) · [Methods and raw data](hybrid/README.md) · [Dispatch rules](compat/README.md) · [Performance analysis](docs/performance.md)

## What changed for callers?

The hybrid packages add [report24](docs/report24.md), which computes a full daily report in one Blood call. Existing scalar functions keep their signatures. In blood.4, eligible Python summaries, full reports and HTML reports use the fused path automatically. TypeScript walk-forward and efficient-frontier calculations reuse it for portfolio statistics. The benchmark below covers explicit report24 calls. It does not measure whole portfolio simulations.

In the blood.3 benchmark at ten million returns, one report took **213 ms in Python** and **494 ms in Node**, including input preparation. Each speedup compares the report with 24 calls in the original upstream package.

| Package | Upstream | Hybrid scalar calls | Hybrid report24 | Speedup | Peak RSS, upstream → report24 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Python with native Blood | 1,730 ms | 1,206 ms | 213 ms | 8.12× | 785 → 274 MiB |
| TypeScript with Blood WASM | 4,414 ms | 3,124 ms | 494 ms | 8.93× | 1,533 → 621 MiB |

The largest speedups require switching to `report24`. The hybrid packages also improved the complete set of independent calls at this size, by 1.43× in Python and 1.41× in Node. With a Float64Array supplied directly, the Node report took 245 ms. That timing skips JS array preparation and is a separate comparison.

![report24 speedup across seven return series](hybrid/speedup.svg)

For individual metrics, use the [per-metric results](hybrid/comparisons.csv). At ten million returns, Python Sharpe still took 50.8 ms through the hybrid scalar API against 17.6 ms upstream. In Node, Kelly criterion took 128 ms through the hybrid API against 459 ms upstream. Batch speedups apply to the complete report.

These are warm medians from one Linux host with one logical CPU per worker. The largest case has three timed samples. The benchmark includes six synthetic sizes from 1,000 to ten million returns and an 8,298-return SPY series. The [full results](hybrid/RESULTS.md) include independent-call timings, per-metric comparisons and memory measurements. Browser performance remains unverified.

## Try it

[Build and install in an isolated environment](docs/quickstart.md). Both examples request a full report and read annualized Sharpe and signed maximum drawdown.

```python
import nanuquant as nq
import polars as pl

returns = pl.Series("returns", [0.01, -0.02, 0.015, 0.004])
report = nq.report24(returns)
print(report["sharpe"], report["max_drawdown"])
```

```ts
import { report24 } from "nanuquant-ts";

const returns = [0.01, -0.02, 0.015, 0.004];
const report = report24(returns);
console.log(report.sharpe, report.maxDrawdown);
```

The [compatibility checks](compat/RESULTS.md) matched 183 Python public names and inspectable signatures, 253 JavaScript exports and their TypeScript declarations. Both packages add report24. They observed all 24 benchmark metrics reaching Blood on eligible inputs. The installed Python wheel passed 1,861 upstream tests with one skip. The staged TypeScript source passed 1,856 with five skips. Installed ESM and CommonJS packages also passed dispatch and fallback checks.

## Reproduce the measurements

With the [Linux build prerequisites and upstream access](docs/quickstart.md), run from the checkout root.

```sh
./hybrid/reproduce.sh
```

The script fetches pinned sources and Blood 0.0.26, builds both packages, verifies compatibility and numerical agreement, then runs the benchmark and regenerates the report. It overwrites the local measurements in [hybrid/](hybrid/). For an offline review, regenerate the report and charts from published samples with no external dependencies.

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
