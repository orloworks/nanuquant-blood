# NanuQuant • Blood benchmark
[Methods and reproduction](METHODS.md) · [Charts](results/charts.html) · [Per-session and aggregate comparisons](results/comparison.csv) · [Raw samples](results/samples.csv)

## Native Blood — hold
Do not start an integration trial. The candidate failed parity. Against Python/Polars, primary throughput improved 23.32×, 25.55×, 24.64× in sessions 1–3. Peak RSS was 0.33× baseline and 252-return p95 was 0.020× baseline.

Retain Python as the research reference. Resolve the near-zero variance policy before investing in integration. Re-run parity after any change to the reference or reduction algorithm.

## Blood WASM — hold
Do not start an integration trial. The candidate failed parity. Against TypeScript, primary throughput improved 6.77×, 6.82×, 6.91× in sessions 1–3. Peak RSS was 0.57× baseline and 252-return p95 was 0.084× baseline.

Keep the TypeScript adapter. On 2,520 returns the unmodified market-regimes function took 67.6 µs with TS and 69.6 µs with injected WASM math (0.97×). This path includes NAV validation, conversion and three metric calls.

### Why the adapter matters
On a single 2,520-return workload the five-metric WASM batch was 8.22× as fast as TS. In the actual adapter WASM won 1 of three sessions. Its three callbacks prepare 2,520, 2,521 and 2,520 doubles. That is 60,488 bytes copied into linear memory per call, on top of creating the typed arrays. The original adapter also computes the 5% breach flag in JS. This is a different workload from the fused batch.

| Session | TS µs | WASM µs | TS / WASM |
|---|---|---|---|
| 1 | 64.648 | 75.417 | 0.85721× |
| 2 | 69.446 | 68.295 | 1.0168× |
| 3 | 67.554 | 69.639 | 0.97006× |

## Numerical gate
Both Blood builds failed. Timing results below describe verified benchmark inputs only. Each row counts one joint call per series. Separate calls gave the same failure sets. The [full parity record](results/parity.json) includes classes, worst absolute errors, every failing case and the shortest failing input per metric.

| Metric | Cases | Native misses | WASM misses | TS misses | Worst native abs | Worst WASM abs | Worst TS abs |
|---|---|---|---|---|---|---|---|
| volatility | 1324 | 0 | 0 | 2 | 1.249e-15 | 1.249e-15 | 1.249e-15 |
| downside | 1324 | 0 | 0 | 2 | 1.9429e-16 | 1.9429e-16 | 1.9429e-16 |
| drawdown | 1324 | 2 | 2 | 2 | 0.5729 | 0.5729 | 0 |
| Sharpe | 1324 | 237 | 237 | 239 | 2.1671e+17 | 2.1671e+17 | 2.1671e+17 |
| Sortino | 1324 | 0 | 0 | 2 | 4.885e-15 | 4.885e-15 | 4.885e-15 |

Twelve identical 0.01 returns are sufficient. Python gives Sharpe 0. Both Blood builds and TS give 8.76144 × 10¹⁶. Shorter prefixes pass. A sequential sum divided by 12 differs from 0.01 by one floating-point step, creating a tiny nonzero sample deviation. Division magnifies it. Polars uses a different reduction order. With 252 identical observations even Python gives a huge finite ratio (9.20621 × 10¹⁶). The reference is authoritative for this test, even where its financial interpretation is questionable.
The original 1,021-series screen found one failing Blood series. An expanded stress test found 235 failing lengths among 1–252 constant series, plus near-constant series at lengths 252 and 2,520. The latter rules out an exact-constant shortcut. All 1,000 random series and the historical inputs passed for both builds. TS also returned zero for every metric on empty and all-missing input, where Python raises EmptySeriesError. The stress sweep deliberately overrepresents ill-conditioned inputs. Failure counts do not estimate production incidence.

The upstream resampling ruin case exposed another difference. On a single −150% return the timed code reports −1.5 drawdown. Python and TS stop at −1.0. A [one-line correction](followup/ruin.patch) held wealth at zero after ruin. Both [rebuilt targets](results/postfix.json) then passed every drawdown case, with the same 237 Sharpe failures. The corrected binaries were not timed. All eight [upstream expected values](results/upstream.json) agreed with the live Python reference.

## Caller-inclusive results
Median of session medians, then median of session p95s, in milliseconds. Speedups use the ratio of medians. Each input return is counted once per five-metric call.

| Series × length | Implementation | Median ms | p95 ms | M returns/s | vs Python | vs TS |
|---|---|---|---|---|---|---|
| 1 × 252 | Python/Polars | 0.4993 | 0.5579 | 0.50471 | 1× | 0.055817× |
| 1 × 252 | Native Blood | 0.01085 | 0.01112 | 23.226 | 46.019× | 2.5686× |
| 1 × 252 | TypeScript | 0.027869 | 0.030426 | 9.0423 | 17.916× | 1× |
| 1 × 252 | Blood WASM | 0.0024824 | 0.0025609 | 101.52 | 201.14× | 11.227× |
| 1 × 2,520 | Python/Polars | 0.64792 | 0.70277 | 3.8894 | 1× | 0.40378× |
| 1 × 2,520 | Native Blood | 0.034462 | 0.035286 | 73.124 | 18.801× | 7.5914× |
| 1 × 2,520 | TypeScript | 0.26162 | 0.28705 | 9.6324 | 2.4766× | 1× |
| 1 × 2,520 | Blood WASM | 0.03184 | 0.033287 | 79.145 | 20.349× | 8.2166× |
| 1 × 100,000 | Python/Polars | 2.9913 | 4.2535 | 33.43 | 1× | 2.6465× |
| 1 × 100,000 | Native Blood | 0.60998 | 0.64488 | 163.94 | 4.9039× | 12.978× |
| 1 × 100,000 | TypeScript | 7.9165 | 8.7933 | 12.632 | 0.37785× | 1× |
| 1 × 100,000 | Blood WASM | 1.0069 | 1.2233 | 99.318 | 2.9709× | 7.8625× |
| 100 × 2,520 | Python/Polars | 31.935 | 39.321 | 7.8909 | 1× | 0.6219× |
| 100 × 2,520 | Native Blood | 1.158 | 1.5534 | 217.61 | 27.578× | 17.151× |
| 100 × 2,520 | TypeScript | 19.861 | 24.293 | 12.688 | 1.608× | 1× |
| 100 × 2,520 | Blood WASM | 2.9287 | 3.3876 | 86.046 | 10.904× | 6.7814× |
| 1,000 × 2,520 | Python/Polars | 304.31 | 355.99 | 8.2811 | 1× | 0.62945× |
| 1,000 × 2,520 | Native Blood | 12.16 | 13.314 | 207.24 | 25.026× | 15.752× |
| 1,000 × 2,520 | TypeScript | 191.55 | 211.52 | 13.156 | 1.5887× | 1× |
| 1,000 × 2,520 | Blood WASM | 28.083 | 29.604 | 89.734 | 10.836× | 6.8207× |

### Primary workload by session

| Session | Python/Polars ms | Native Blood ms | TypeScript ms | Blood WASM ms | Native vs Python | WASM vs TS | WASM vs Python |
|---|---|---|---|---|---|---|---|
| 1 | 283.61 | 12.16 | 180.53 | 26.681 | 23.324× | 6.7664× | 10.63× |
| 2 | 304.31 | 11.911 | 191.55 | 28.083 | 25.549× | 6.8207× | 10.836× |
| 3 | 309.23 | 12.549 | 194.77 | 28.191 | 24.641× | 6.909× | 10.969× |

### Input preparation and repeated work
Primary workload in milliseconds. Ready inputs are Polars Series, NumPy arrays, JS number arrays or resident WASM memory. Ready and caller cells can run on different core types. Their difference is descriptive, not a precise copy-cost estimate.

| Target | Caller | Ready | Sum of 5 separate ready calls | Separate / joint ready |
|---|---|---|---|---|
| Python/Polars | 304.31 | 296.59 | 507.62 | 1.7115× |
| Native Blood | 12.16 | 11.883 | 58.393 | 4.9139× |
| TypeScript | 191.55 | 114.1 | 142.65 | 1.2502× |
| Blood WASM | 28.083 | 23.871 | 71.919 | 3.0128× |

### Individual primary calls, caller-inclusive ms

| Metric | Python/Polars | Native Blood | TypeScript | Blood WASM |
|---|---|---|---|---|
| volatility | 9.6497 | 8.6717 | 88.759 | 8.5664 |
| downside | 110.8 | 14.003 | 163.69 | 27.024 |
| drawdown | 306.07 | 11.928 | 161.2 | 22.694 |
| Sharpe | 38.469 | 21.493 | 188.09 | 14.074 |
| Sortino | 59.243 | 5.2106 | 112.84 | 20.717 |

### Startup and memory
Cold median and nearest-rank p95 over 30 launches. Idle is the median of three pre-input RSS readings. Peak is the largest of the three fresh-process high-water marks, including input and runtime.

| Target | Cold ms | Cold p95 ms | Idle MiB | Peak MiB |
|---|---|---|---|---|
| Python/Polars | 570.57 | 589.4 | 116.02 | 147.98 |
| Native Blood | 55.621 | 56.965 | 28.996 | 48.469 |
| TypeScript | 42.963 | 45.249 | 54.133 | 171.3 |
| Blood WASM | 37.325 | 40.056 | 53.387 | 97.137 |

## Performance diagnosis
Across the five caller workloads, native won 5/5 against Python and WASM won 5/5 against TS. With primary inputs already prepared, the respective speedups were 24.96× and 4.78×. These gains persist after removing input conversion.
The largest standalone ready-input cost for each target was Python/Polars drawdown, Native Blood Sharpe, TypeScript Sharpe, Blood WASM downside.
The primary comparison includes API design. Blood accepts a batch in one call, accumulating downside, wealth and mean together and scanning again for variance. Python and TS make 5,000 public calls. Their validation, intermediate allocations and repeated passes remain even with prepared inputs. In TS, validateReturns scans and copies a clean array. Array.from adds another conversion at the caller boundary. Python exposes a zero-copy NumPy path to the native library, so native caller and ready runs differ only by harness noise.
WASM crosses the boundary once for the primary batch and copies 20,160,000 input bytes. The adapter instead creates daily returns and a padded drawdown array, converts JS arrays and enters WASM three times. That removes much of the benefit of sharing work. Tiny native calls also pay Python ctypes dispatch and NumPy output allocation. These results cannot isolate a language-only effect.
The host has performance and efficiency cores. Within each session every contender for a cell used the same logical CPU. Different cells ran concurrently on distinct physical cores. Background load, shared bandwidth, different core classes, runtime startup and garbage collection can move absolute values. Treat small differences cautiously.

## Delivery
File bytes, then gzip level 9 bytes. Shared runtime rows describe installed components, not additive download costs. Blood links libc on Linux. WASM imports nothing and uses the host Node runtime. TypeScript has no production npm dependencies. The Python native harness uses NumPy and ctypes. Python package sizes cover code and shared objects, excluding metadata, tests outside the package and interpreter standard-library files.

| Component | Bytes | gzip |
|---|---|---|
| .work/risk.so | 77,920 | 38,491 |
| .work/risk.wasm | 4,893 | 2,353 |
| glue.mjs | 705 | 423 |
| .work/ts/dist/index.mjs | 382,642 | 70,016 |
| /lib/x86_64-linux-gnu/libc.so.6 | 1,995,216 | 891,574 |
| Node executable | 152,852,192 | 50,162,635 |
| CPython executable | 31,062,600 | 11,730,170 |
| numpy | 52,237,424 | 15,094,692 |
| scipy | 103,245,183 | 30,890,989 |
| polars | 3,875,392 | 744,286 |
| polars-runtime-32 | 169,350,037 | 44,854,007 |
| nanuquant | 580,225 | 158,803 |

Fresh compiler database per release target. Incremental check changes a width guard in a temporary source copy. The Blood unit test uses the original source. Parity is a separate cross-runtime test.

| Operation | Seconds |
|---|---|
| so_clean | 5.4474 |
| so_initial | 0.050108 |
| so_incremental | 0.045027 |
| so_test | 1.105 |
| wasm_clean | 29.616 |

## Evidence
[Environment](results/environment.json) · [Input hashes](results/inputs.json) · [Cold samples](results/cold.json) · [Memory](results/memory.json) · [Gates](results/verdict.json) · [Build times](results/build.json) · [Artifact sizes](results/bytes.json)
