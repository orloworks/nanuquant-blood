# NanuQuant • Blood benchmark
[Methods and reproduction](METHODS.md) · [Charts](results/charts.html) · [Per-session and aggregate comparisons](results/comparison.csv) · [Raw samples](results/samples.csv)

## Native Blood — trial
All gates passed. Run an integration trial. Against Python/Polars, primary throughput improved 21.94×, 13.30×, 15.09× in sessions 1–3. Peak RSS was 0.32× baseline and 252-return p95 was 0.022× baseline.

Keep Python as the numerical reference. For a native trial, use the batched NumPy boundary and compare results in parallel on real research workloads. Recheck parity before changing Polars, compiler or CPU target.

## Blood WASM — trial
All gates passed. Run an integration trial. Against TypeScript, primary throughput improved 4.14×, 8.17×, 5.50× in sessions 1–3. Peak RSS was 0.57× baseline and 252-return p95 was 0.138× baseline.

Focus any WASM trial on applications that submit a single contiguous batch. Keep the current TypeScript adapter until it shows a repeatable benefit. On 2,520 returns the unmodified market-regimes function took 61.0 µs with TS and 73.0 µs with injected WASM math (0.84×). This path includes NAV validation, conversion and three metric calls.

### Why the adapter matters
On a single 2,520-return workload the five-metric WASM batch was 5.95× as fast as TS. In the actual adapter WASM won 0 of three sessions. Its three callbacks prepare 2,520, 2,521 and 2,520 doubles. That is 60,488 bytes copied into linear memory per call, on top of creating the typed arrays. The original adapter also computes the 5% breach flag in JS. This is a different workload from the fused batch.

| Session | TS µs | WASM µs | TS / WASM |
|---|---|---|---|
| 1 | 69.188 | 87.86 | 0.78748× |
| 2 | 57.969 | 73.033 | 0.79375× |
| 3 | 61.045 | 70.334 | 0.86793× |

## Numerical gate
Both corrected Blood builds passed the complete numerical gate before timing. Each row counts one joint call per series. Separate calls gave the same failure sets. The [full parity record](results/parity.json) includes classes, worst absolute errors, every failing case and the shortest failing input per metric.

| Metric | Cases | Native misses | WASM misses | TS misses | Worst native abs | Worst WASM abs | Worst TS abs |
|---|---|---|---|---|---|---|---|
| volatility | 1324 | 0 | 0 | 2 | 8.8818e-16 | 8.8818e-16 | 1.249e-15 |
| downside | 1324 | 0 | 0 | 2 | 1.9429e-16 | 1.9429e-16 | 1.9429e-16 |
| drawdown | 1324 | 0 | 0 | 2 | 0 | 0 | 0 |
| Sharpe | 1324 | 0 | 0 | 239 | 384 | 384 | 2.1671e+17 |
| Sortino | 1324 | 0 | 0 | 2 | 4.885e-15 | 4.885e-15 | 4.885e-15 |

All 237 previous Sharpe failures now pass. Both targets reproduce the pinned Polars variance reduction order, including the different paths for a full block followed by more data and the final block. They preserve the reference’s rounding behavior without a tolerance change, a variance floor or a constant-series exception.
Twelve identical 1% returns now give Sharpe zero. At 252 identical returns the reference itself produces about 9.20621 × 10¹⁶. The corrected builds match that result within tolerance. This agreement does not make that ratio financially meaningful. For research, flag virtually zero variance independently of the compatibility calculation.
Both timed builds also stop wealth at zero after ruin. The single −150% return and the upstream ruin series now produce −1 drawdown. All eight [upstream expected values](results/upstream.json) agree with Python. TS still returns zero for empty and all-missing inputs and differs on the ill-conditioned Sharpe cases. The stress sweep deliberately overrepresents these cases.

The [additional Sharpe sweep](results/boundaries.json) passed 684 series in both call modes on each target. Its largest error used 0.00453% of the allowed tolerance. Large absolute errors in the main table occur for extreme ratios on nearly zero variance. For example, the 252-day constant case has a reference near 9.2 × 10¹⁶, where a difference of 384 is about 4.2 × 10⁻¹⁵ relative.

## Caller-inclusive results
Median of session medians, then median of session p95s, in milliseconds. Speedups use the ratio of medians. Each input return is counted once per five-metric call.

| Series × length | Implementation | Median ms | p95 ms | M returns/s | vs Python | vs TS |
|---|---|---|---|---|---|---|
| 1 × 252 | Python/Polars | 0.47491 | 0.51876 | 0.53063 | 1× | 0.058317× |
| 1 × 252 | Native Blood | 0.011133 | 0.011623 | 22.635 | 42.657× | 2.4876× |
| 1 × 252 | TypeScript | 0.027695 | 0.028988 | 9.099 | 17.148× | 1× |
| 1 × 252 | Blood WASM | 0.0037232 | 0.0039867 | 67.683 | 127.55× | 7.4385× |
| 1 × 2,520 | Python/Polars | 0.60957 | 0.67515 | 4.1341 | 1× | 0.36796× |
| 1 × 2,520 | Native Blood | 0.031924 | 0.03305 | 78.936 | 19.094× | 7.0258× |
| 1 × 2,520 | TypeScript | 0.2243 | 0.24992 | 11.235 | 2.7177× | 1× |
| 1 × 2,520 | Blood WASM | 0.037727 | 0.040967 | 66.796 | 16.157× | 5.9453× |
| 1 × 100,000 | Python/Polars | 3.1775 | 4.6286 | 31.471 | 1× | 3.2551× |
| 1 × 100,000 | Native Blood | 0.83488 | 0.87368 | 119.78 | 3.806× | 12.389× |
| 1 × 100,000 | TypeScript | 10.343 | 11.756 | 9.6683 | 0.30721× | 1× |
| 1 × 100,000 | Blood WASM | 1.2503 | 1.8625 | 79.981 | 2.5414× | 8.2725× |
| 100 × 2,520 | Python/Polars | 29.098 | 34.428 | 8.6604 | 1× | 0.6135× |
| 100 × 2,520 | Native Blood | 1.6995 | 1.8236 | 148.28 | 17.121× | 10.504× |
| 100 × 2,520 | TypeScript | 17.852 | 19.253 | 14.116 | 1.63× | 1× |
| 100 × 2,520 | Blood WASM | 3.4314 | 3.9349 | 73.439 | 8.4798× | 5.2024× |
| 1,000 × 2,520 | Python/Polars | 280.34 | 369.27 | 8.9892 | 1× | 0.70011× |
| 1,000 × 2,520 | Native Blood | 18.025 | 20.748 | 139.8 | 15.552× | 10.888× |
| 1,000 × 2,520 | TypeScript | 196.27 | 265.84 | 12.84 | 1.4283× | 1× |
| 1,000 × 2,520 | Blood WASM | 34.259 | 42.603 | 73.558 | 8.1829× | 5.7289× |

### Primary workload by session

| Session | Python/Polars ms | Native Blood ms | TypeScript ms | Blood WASM ms | Native vs Python | WASM vs TS | WASM vs Python |
|---|---|---|---|---|---|---|---|
| 1 | 381.75 | 17.398 | 196.27 | 47.416 | 21.942× | 4.1392× | 8.0511× |
| 2 | 280.34 | 21.082 | 279.8 | 34.259 | 13.297× | 8.1673× | 8.1829× |
| 3 | 272.06 | 18.025 | 178.17 | 32.415 | 15.093× | 5.4966× | 8.393× |

### Input preparation and repeated work
Primary workload in milliseconds. Ready inputs are Polars Series, NumPy arrays, JS number arrays or resident WASM memory. Ready and caller cells can run on different core types. Their difference is descriptive, not a precise copy-cost estimate.

| Target | Caller | Ready | Sum of 5 separate ready calls | Separate / joint ready |
|---|---|---|---|---|
| Python/Polars | 280.34 | 278.2 | 517.83 | 1.8614× |
| Native Blood | 18.025 | 17.026 | 61.935 | 3.6378× |
| TypeScript | 196.27 | 113.41 | 130.5 | 1.1507× |
| Blood WASM | 34.259 | 31.154 | 89.549 | 2.8744× |

### Individual primary calls, caller-inclusive ms

| Metric | Python/Polars | Native Blood | TypeScript | Blood WASM |
|---|---|---|---|---|
| volatility | 8.8174 | 13.508 | 123.32 | 12.865 |
| downside | 109.02 | 13.031 | 158.36 | 25.885 |
| drawdown | 304.16 | 14.307 | 154.25 | 22.241 |
| Sharpe | 38.539 | 20.69 | 176.68 | 24.539 |
| Sortino | 102.12 | 7.4733 | 103.29 | 23.705 |

### Startup and memory
Cold median and nearest-rank p95 over 30 launches. Idle is the median of three pre-input RSS readings. Peak is the largest of the three fresh-process high-water marks, including input and runtime.

| Target | Cold ms | Cold p95 ms | Idle MiB | Peak MiB |
|---|---|---|---|---|
| Python/Polars | 589.18 | 748.13 | 115.99 | 149.71 |
| Native Blood | 58.465 | 68.357 | 29.074 | 48.645 |
| TypeScript | 45.742 | 51.4 | 53.914 | 172.93 |
| Blood WASM | 39.402 | 46.376 | 53.418 | 98.129 |

## Performance diagnosis
Across the five caller workloads, native won 5/5 against Python and WASM won 5/5 against TS. With primary inputs already prepared, the respective speedups were 16.34× and 3.64×. These gains persist after removing input conversion.
The largest standalone ready-input cost for each target was Python/Polars drawdown, Native Blood Sharpe, TypeScript Sharpe, Blood WASM downside.
The primary comparison includes API design. Blood accepts a batch in one call, accumulating downside, wealth and mean together and scanning again for variance. Python and TS make 5,000 public calls. Their validation, intermediate allocations and repeated passes remain even with prepared inputs. In TS, validateReturns scans and copies a clean array. Array.from adds another conversion at the caller boundary. Python exposes a zero-copy NumPy path to the native library, so native caller and ready runs differ only by harness noise.
WASM crosses the boundary once for the primary batch and copies 20,160,000 input bytes. The adapter instead creates daily returns and a padded drawdown array, converts JS arrays and enters WASM three times. That removes much of the benefit of sharing work. Tiny native calls also pay Python ctypes dispatch and NumPy output allocation. These results cannot isolate a language-only effect.
The host has performance and efficiency cores. Within each session every contender for a cell used the same logical CPU. Different cells ran concurrently on distinct physical cores. Background load, shared bandwidth, different core classes, runtime startup and garbage collection can move absolute values. Treat small differences cautiously.

## Delivery
File bytes, then gzip level 9 bytes. Shared runtime rows describe installed components, not additive download costs. Blood links libc on Linux. WASM imports nothing and uses the host Node runtime. TypeScript has no production npm dependencies. The Python native harness uses NumPy and ctypes. Python package sizes cover code and shared objects, excluding metadata, tests outside the package and interpreter standard-library files.

| Component | Bytes | gzip |
|---|---|---|
| .work/risk.so | 80,480 | 39,933 |
| .work/risk.wasm | 7,539 | 3,449 |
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
| so_clean | 1.4248 |
| so_initial | 0.030347 |
| so_incremental | 0.01899 |
| so_test | 0.4654 |
| wasm_clean | 6.8777 |

## Evidence
[Environment](results/environment.json) · [Input hashes](results/inputs.json) · [Cold samples](results/cold.json) · [Memory](results/memory.json) · [Gates](results/verdict.json) · [Build times](results/build.json) · [Artifact sizes](results/bytes.json)
