# NanuQuant Blood

NanuQuant Blood tests whether financial statistics written in [Blood](https://github.com/anomalyco/blood) can speed up existing Python and TypeScript applications. The hybrid packages keep the original NanuQuant imports, validation and return types. Eligible calculations run in a native library on Linux or in WebAssembly from JavaScript. Unsupported cases use the upstream implementation.

**Release status** — experimental, locally built candidates. The standalone rewrite still has [compatibility failures](pure/README.md). Use the hybrid builds for evaluation.

[Build and try the packages](docs/quickstart.md) · [Benchmark report](hybrid/RESULTS.md) · [Methods and raw data](hybrid/README.md) · [Dispatch rules](compat/README.md) · [Performance analysis](docs/performance.md)

## What changed for callers?

We timed 24 public metric calls on the same returns, including input preparation once per report. At ten million returns, the hybrid Node package cut median elapsed time by **29%**. The hybrid Python wheel took **9% longer** than Python/Polars.

| Package | Upstream | Hybrid | Speedup | Peak RSS, upstream → hybrid |
| --- | ---: | ---: | ---: | ---: |
| Python with native Blood | 1,935 ms | 2,106 ms | 0.92× | 784 → 360 MiB |
| TypeScript with Blood WASM | 4,393 ms | 3,111 ms | 1.41× | 1,700 → 1,157 MiB |

![Hybrid speedup across seven return series](hybrid/speedup.svg)

**Python** — Keep Polars as the default for a mixed report. Trial native Blood for skewness, kurtosis, maximum drawdown and Calmar if those dominate a workload. At ten million returns, skewness fell from 552 to 130 ms, while Sharpe rose from 17 to 87 ms. Lower peak memory may be worth the extra time in memory-constrained jobs.

**TypeScript** — Trial the hybrid package in Node for reports that reuse a single array. Kelly criterion dropped from 460 to 121 ms and Calmar from 262 to 81 ms at ten million returns. Sharpe took longer. Test a representative workload before rolling it out, especially if each metric gets a freshly converted array. With conversion repeated for each call, the ten-million-return gain shrank to 1.07×.

These are warm medians from one Linux host with one logical CPU per worker. The largest case has three timed samples. The benchmark includes six synthetic sizes from 1,000 to ten million returns and an 8,298-return SPY series. The [full results](hybrid/RESULTS.md) include independent-call timings, per-metric comparisons and memory measurements. Browser performance remains unverified.

## Try it

[Build and install in an isolated environment](docs/quickstart.md). Both examples calculate annualized Sharpe and signed maximum drawdown from daily fractional returns.

```python
import nanuquant as nq
import polars as pl

returns = pl.Series("returns", [0.01, -0.02, 0.015, 0.004])
print(nq.sharpe(returns), nq.max_drawdown(returns))
```

```ts
import { sharpe, maxDrawdown } from "nanuquant-ts";

const returns = [0.01, -0.02, 0.015, 0.004];
console.log(sharpe(returns), maxDrawdown(returns));
```

The [compatibility checks](compat/RESULTS.md) matched 183 Python public names and inspectable signatures, 253 JavaScript exports and both TypeScript declaration files. They observed all 24 benchmark metrics reaching Blood on eligible inputs. The installed Python wheel passed 1,861 upstream tests with one skip. The staged TypeScript source passed 1,856 with five skips. Installed ESM and CommonJS packages also passed dispatch and fallback checks.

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
