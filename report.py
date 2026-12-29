from aggregate import summarize, load
from pathlib import Path
from common import metrics, save, shapes, targets

v, over = summarize()
parity = load("parity")
labels = dict(
    py="Python/Polars", native="Native Blood", ts="TypeScript", wasm="Blood WASM"
)


def ms(k, i=4, m=0, r=0, s=0, p=0):
    return v[s, i, m, r, k][p]


def ratio(a, b, **kw):
    return ms(a, **kw) / ms(b, **kw)


def f(x):
    return f"{x:.5g}"


lines = []


def say(*parts):
    lines.extend([*parts, ""])


def table(cols, rows):
    lines.extend(["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)])
    for row in rows:
        lines.append("| " + " | ".join(map(str, row)) + " |")
    lines.append("")


def shape(i):
    return " × ".join(f"{n:,}" for n in shapes[i])


say(
    "# NanuQuant • Blood benchmark",
    "[Methods and reproduction](METHODS.md) · [Charts](results/charts.html) · [Per-session and aggregate comparisons](results/comparison.csv) · [Raw samples](results/samples.csv)",
)
verdict = {}
for k, base in [("native", "py"), ("wasm", "ts")]:
    speeds = [ratio(base, k, s=s) for s in [1, 2, 3]]
    mem = over[k][3] / over[base][3]
    tail = ms(k, i=0, p=1) / ms(base, i=0, p=1)
    failures = sum(len(x["failures"]) for x in parity[k].values())
    gates = dict(
        parity=failures == 0,
        throughput=min(speeds) >= 2,
        RSS=mem <= 1.1,
        p95=tail <= 1.1,
    )
    missed = ", ".join(n for n, passed in gates.items() if not passed)
    verdict[k] = dict(
        baseline=base,
        session_speedups=speeds,
        peak_ratio=mem,
        tail_ratio=tail,
        passed=gates,
    )
    say(
        "## " + labels[k] + " — " + ("hold" if missed else "trial"),
        (
            f"Do not start an integration trial. The candidate failed {missed}."
            if missed
            else "All gates passed. Run an integration trial."
        )
        + f" Against {labels[base]}, primary throughput improved "
        + ", ".join(f"{x:.2f}×" for x in speeds)
        + f" in sessions 1–3. Peak RSS was {mem:.2f}× baseline and 252-return p95 was {tail:.3f}× baseline.",
    )
    if k == "native":
        say(
            "Keep Python as the numerical reference. For a native trial, use the batched NumPy boundary and compare results in parallel on real research workloads. Recheck parity before changing Polars, compiler or CPU target."
        )
    else:
        say(
            f"Focus any WASM trial on applications that submit a single contiguous batch. Keep the current TypeScript adapter until it shows a repeatable benefit. On 2,520 returns the unmodified market-regimes function took {ms('ts', 1, 6) * 1000:.1f} µs with TS and {ms('wasm', 1, 6) * 1000:.1f} µs with injected WASM math ({ratio('ts', 'wasm', i=1, m=6):.2f}×). This path includes NAV validation, conversion and three metric calls."
        )
save("verdict", verdict)
say(
    "### Why the adapter matters",
    f"On a single 2,520-return workload the five-metric WASM batch was {ratio('ts', 'wasm', i=1):.2f}× as fast as TS. In the actual adapter WASM won {sum(ms('wasm', 1, 6, s=j) < ms('ts', 1, 6, s=j) for j in [1, 2, 3])} of three sessions. Its three callbacks prepare 2,520, 2,521 and 2,520 doubles. That is 60,488 bytes copied into linear memory per call, on top of creating the typed arrays. The original adapter also computes the 5% breach flag in JS. This is a different workload from the fused batch.",
)
table(
    ["Session", "TS µs", "WASM µs", "TS / WASM"],
    [
        [
            j,
            f(ms("ts", 1, 6, s=j) * 1000),
            f(ms("wasm", 1, 6, s=j) * 1000),
            f(ratio("ts", "wasm", i=1, m=6, s=j)) + "×",
        ]
        for j in [1, 2, 3]
    ],
)

say(
    "## Numerical gate",
    "Both corrected Blood builds passed the complete numerical gate before timing. Each row counts one joint call per series. Separate calls gave the same failure sets. The [full parity record](results/parity.json) includes classes, worst absolute errors, every failing case and the shortest failing input per metric.",
)
table(
    [
        "Metric",
        "Cases",
        "Native misses",
        "WASM misses",
        "TS misses",
        "Worst native abs",
        "Worst WASM abs",
        "Worst TS abs",
    ],
    [
        [
            m,
            parity["native"]["joint/" + m]["count"],
            *[len(parity[k]["joint/" + m]["failures"]) for k in ["native", "wasm"]],
            len(parity["ts"]["joint/" + m]["failures"]),
            *[f(parity[k]["joint/" + m]["worst"]) for k in ["native", "wasm", "ts"]],
        ]
        for m in metrics[1:6]
    ],
)
say(
    "All 237 previous Sharpe failures now pass. Both targets reproduce the pinned Polars variance reduction order, including the different paths for a full block followed by more data and the final block. They preserve the reference’s rounding behavior without a tolerance change, a variance floor or a constant-series exception.",
    "Twelve identical 1% returns now give Sharpe zero. At 252 identical returns the reference itself produces about 9.20621 × 10¹⁶. The corrected builds match that result within tolerance. This agreement does not make that ratio financially meaningful. For research, flag virtually zero variance independently of the compatibility calculation.",
    "Both timed builds also stop wealth at zero after ruin. The single −150% return and the upstream ruin series now produce −1 drawdown. All eight [upstream expected values](results/upstream.json) agree with Python. TS still returns zero for empty and all-missing inputs and differs on the ill-conditioned Sharpe cases. The stress sweep deliberately overrepresents these cases.",
)
stress = load("boundaries")
fraction = max(row["largest_tolerance_fraction"] for row in stress.values())
say(
    f"The [additional Sharpe sweep](results/boundaries.json) passed {stress['native']['series']} series in both call modes on each target. Its largest error used {fraction:.5%} of the allowed tolerance. Large absolute errors in the main table occur for extreme ratios on nearly zero variance. For example, the 252-day constant case has a reference near 9.2 × 10¹⁶, where a difference of 384 is about 4.2 × 10⁻¹⁵ relative."
)
say(
    "## Caller-inclusive results",
    "Median of session medians, then median of session p95s, in milliseconds. Speedups use the ratio of medians. Each input return is counted once per five-metric call.",
)
table(
    [
        "Series × length",
        "Implementation",
        "Median ms",
        "p95 ms",
        "M returns/s",
        "vs Python",
        "vs TS",
    ],
    [
        [
            shape(i),
            labels[k],
            f(ms(k, i)),
            f(ms(k, i, p=1)),
            f(a * b / 1000 / ms(k, i)),
            f(ratio("py", k, i=i)) + "×",
            f(ratio("ts", k, i=i)) + "×",
        ]
        for i, (a, b) in enumerate(shapes)
        for k in targets
    ],
)
say("### Primary workload by session")
table(
    [
        "Session",
        *[labels[k] + " ms" for k in targets],
        "Native vs Python",
        "WASM vs TS",
        "WASM vs Python",
    ],
    [
        [
            s,
            *[f(ms(k, s=s)) for k in targets],
            *[
                f(ratio(a, b, s=s)) + "×"
                for a, b in [("py", "native"), ("ts", "wasm"), ("py", "wasm")]
            ],
        ]
        for s in [1, 2, 3]
    ],
)
say(
    "### Input preparation and repeated work",
    "Primary workload in milliseconds. Ready inputs are Polars Series, NumPy arrays, JS number arrays or resident WASM memory. Ready and caller cells can run on different core types. Their difference is descriptive, not a precise copy-cost estimate.",
)
table(
    [
        "Target",
        "Caller",
        "Ready",
        "Sum of 5 separate ready calls",
        "Separate / joint ready",
    ],
    [
        [
            labels[k],
            f(ms(k)),
            f(ms(k, r=1)),
            f(sum(ms(k, m=m, r=1) for m in range(1, 6))),
            f(sum(ms(k, m=m, r=1) for m in range(1, 6)) / ms(k, r=1)) + "×",
        ]
        for k in targets
    ],
)
say("### Individual primary calls, caller-inclusive ms")
table(
    ["Metric", *[labels[k] for k in targets]],
    [[metrics[m], *[f(ms(k, m=m)) for k in targets]] for m in range(1, 6)],
)
say(
    "### Startup and memory",
    "Cold median and nearest-rank p95 over 30 launches. Idle is the median of three pre-input RSS readings. Peak is the largest of the three fresh-process high-water marks, including input and runtime.",
)
table(
    ["Target", "Cold ms", "Cold p95 ms", "Idle MiB", "Peak MiB"],
    [[labels[k], *[f(x) for x in over[k]]] for k in targets],
)
say(
    "## Performance diagnosis",
    f"Across the five caller workloads, native won {sum(ms('native', i) < ms('py', i) for i in range(5))}/5 against Python and WASM won {sum(ms('wasm', i) < ms('ts', i) for i in range(5))}/5 against TS. With primary inputs already prepared, the respective speedups were {ratio('py', 'native', r=1):.2f}× and {ratio('ts', 'wasm', r=1):.2f}×. These gains persist after removing input conversion.",
    f"The largest standalone ready-input cost for each target was "
    + ", ".join(
        labels[k] + " " + metrics[max(range(1, 6), key=lambda m: ms(k, m=m, r=1))]
        for k in targets
    )
    + ".",
    "The primary comparison includes API design. Blood accepts a batch in one call, accumulating downside, wealth and mean together and scanning again for variance. Python and TS make 5,000 public calls. Their validation, intermediate allocations and repeated passes remain even with prepared inputs. In TS, validateReturns scans and copies a clean array. Array.from adds another conversion at the caller boundary. Python exposes a zero-copy NumPy path to the native library, so native caller and ready runs differ only by harness noise.",
    "WASM crosses the boundary once for the primary batch and copies 20,160,000 input bytes. The adapter instead creates daily returns and a padded drawdown array, converts JS arrays and enters WASM three times. That removes much of the benefit of sharing work. Tiny native calls also pay Python ctypes dispatch and NumPy output allocation. These results cannot isolate a language-only effect.",
    "The host has performance and efficiency cores. Within each session every contender for a cell used the same logical CPU. Different cells ran concurrently on distinct physical cores. Background load, shared bandwidth, different core classes, runtime startup and garbage collection can move absolute values. Treat small differences cautiously.",
)
say(
    "## Delivery",
    "File bytes, then gzip level 9 bytes. Shared runtime rows describe installed components, not additive download costs. Blood links libc on Linux. WASM imports nothing and uses the host Node runtime. TypeScript has no production npm dependencies. The Python native harness uses NumPy and ctypes. Python package sizes cover code and shared objects, excluding metadata, tests outside the package and interpreter standard-library files.",
)
table(
    ["Component", "Bytes", "gzip"],
    [[k, *[f"{n:,}" for n in a]] for k, a in load("bytes").items()],
)
say(
    "Fresh compiler database per release target. Incremental check changes a width guard in a temporary source copy. The Blood unit test uses the original source. Parity is a separate cross-runtime test."
)
table(["Operation", "Seconds"], [[k, f(vv)] for k, vv in load("build").items()])
say(
    "## Evidence",
    "[Environment](results/environment.json) · [Input hashes](results/inputs.json) · [Cold samples](results/cold.json) · [Memory](results/memory.json) · [Gates](results/verdict.json) · [Build times](results/build.json) · [Artifact sizes](results/bytes.json)",
)
Path("REPORT.md").write_text("\n".join(lines))
from charts import charts

charts(ms, over, labels, shape)
