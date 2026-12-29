"""Regenerate the report, machine-readable summaries and offline chart from raw records."""

import csv
import sys
import json
import statistics as st
from pathlib import Path

source = Path(__file__).resolve().parent
hybrid = "--hybrid" in sys.argv
root = source.parent / "hybrid" if hybrid else source


def load(f):
    return json.loads((root / f).read_text())


def lines(f):
    return [json.loads(l) for l in (root / f).read_text().splitlines()]


names = json.loads((source / "metrics.json").read_text())
env = load("environment.json")
values = load("values.json")
labels = [k for k in env["inputs"] if k != "stress"]
targets = ["py", "native", "ts", "wasm"]
titles = ["Python/Polars", "Native Blood", "TypeScript", "Blood WASM"]
raw = lines("samples.jsonl")
blocked = lines("blocked.jsonl")
assert len(names) == 24 and len(raw) == 56 and len(blocked) == 16
assert len(set(names)) == 24
worst = (0, "")


def validate():
    global worst
    for l in labels + ["stress"]:
        assert len(values[l]) == (4 if l == "stress" else 8)
        for key, row in values[l].items():
            assert len(row) == 24
            for k, x, y in zip(names, row, values[l]["py_ready"], strict=True):
                if isinstance(y, str):
                    assert l == "stress" and x == y
                else:
                    frac = abs(x - y) / (1e-12 + 1e-9 * abs(y))
                    assert frac <= 1
                    worst = max(worst, (frac, f"{l} {key} {k}"))


validate()


def summary(series):
    m = st.median(series)
    return [m, min(series), max(series), st.median(abs(v - m) for v in series)]


stats = {}
rows = []


def put(label, t, mode, metric, samples, rss):
    assert all(v > 0 for v in samples)
    key = (label, mode, metric, t)
    assert key not in stats
    result = summary(samples)
    stats[key] = result[0]
    rows.append(
        [label, env["inputs"][label]["n"], mode, metric, t, len(samples), *result, rss]
    )


for b in raw:
    l, t, m = b["label"], b["target"], b["mode"]
    assert len(b["ns"]) == {"100000": 20, "1000000": 7, "10000000": 3}.get(l, 50)
    assert all(len(a) == 26 and sum(a[:24]) <= a[24] <= a[25] for a in b["ns"])
    for i, name in enumerate(names + ["suite", "suite"]):
        if i == 25 and m == "caller":
            continue
        put(l, t, "once" if i == 25 else m, name, [r[i] for r in b["ns"]], b["rss_kib"])
for b in blocked:
    for k, series in zip(names, b["ns"], strict=True):
        assert len(series) == 50
        put(b["label"], b["target"], "blocked", k, series, "")


def data(l, m, k):
    return [stats[l, m, k, t] for t in targets]


def label(l):
    n = env["inputs"][l]["n"]
    return ("SPY " if l == "SPY" else "") + f"{n:,}"


with (root / "summary.csv").open("w") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(
        "dataset observations mode metric implementation samples median_ns min_ns max_ns mad_ns process_peak_kib".split()
    )
    w.writerows(rows)
chart = {}
with (root / "comparisons.csv").open("w") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(
        "dataset mode metric py_ms native_ms ts_ms wasm_ms py_over_native ts_over_wasm py_over_wasm py_over_ts".split()
    )
    for m in ("once", "ready", "caller", "blocked"):
        chart[m] = {}
        for k in (
            ["suite"] if m == "once" else names if m == "blocked" else ["suite", *names]
        ):
            chart[m][k] = {}
            for l in labels[:4] if m == "blocked" else labels:
                a, b, c, d = ms = [v / 1e6 for v in data(l, m, k)]
                chart[m][k][label(l)] = ms
                w.writerow([l, m, k, *ms, a / b, c / d, a / d, a / c])
# Pair the two Blood builds on the same metric and timing boundary.
# Keep charts useful on a new host even if the archived build was run elsewhere.
baseline_env = None if hybrid else load("baseline/environment.json")
if (
    not hybrid
    and env["inputs"] == baseline_env["inputs"]
    and all(
        env[k] == baseline_env[k]
        for k in ("cpu", "os", "model", "node", "python", "numpy", "polars")
    )
):
    original = {
        (b["label"], b["target"]): b
        for b in lines("baseline/samples.jsonl")
        if b["mode"] == "ready"
    }
    chart["change"] = {}
    for k in ["suite", *names]:
        mode = "once" if k == "suite" else "ready"
        idx = 25 if k == "suite" else names.index(k)
        chart["change"][k] = {}
        for l in labels:
            values_ms = []
            for t in ("native", "wasm"):
                old = st.median(r[idx] for r in original[l, t]["ns"])
                values_ms.extend([old / 1e6, stats[l, mode, k, t] / 1e6])
            chart["change"][k][label(l)] = values_ms
template = (source / "template.html").read_text()
if hybrid:
    from batch_report import summarize

    assert env["suite"] == "hybrid"
    fused = summarize(root, labels, names, chart, label, values)
    titles = ["Python/Polars", "Hybrid Python", "TypeScript", "Hybrid TS"]
    template = (
        template.replace("Native Blood", "Hybrid Python")
        .replace("Blood WASM", "Hybrid TS")
        .replace(
            '<option value="once">Prepare once per suite',
            '<option value="batch">report24 vs upstream</option><option value="buffer">Typed buffer vs hybrid scalar</option><option value="once">24 calls · prepare once',
        )
        .replace(
            "({change:",
            "({batch:'Upstream scalar calls vs one fused report. Includes one input preparation.',buffer:'Hybrid scalar calls with one preparation vs a direct typed buffer report.',change:",
        )
        .replace(
            "const names=m==='change'?",
            "const names=m==='batch'?['Python/Polars','Python report24','TypeScript','TS report24']:m==='buffer'?['Python scalar','NumPy report24','TS scalar','Float64Array report24']:m==='change'?",
        )
        .replace("24 metrics · median", "Public APIs · median")
        .replace(
            "Inputs already in target memory.",
            "Prepared Polars Series or JS array. Includes internal conversions.",
        )
    )
(root / "charts.html").write_text(
    template.replace("/*DATA*/", json.dumps(chart, separators=(",", ":")))
)
report = [
    "# Hybrid packages across 24 metrics"
    if hybrid
    else "# NanuQuant across 24 metrics",
    "",
    "The primary comparison runs all 24 metrics on one series and prepares the input once. Measurements use one core on the same host. [Method and limitations](README.md) · [Before and after](CHANGES.md) · [Interactive chart](charts.html) · [All comparisons](comparisons.csv) · [Raw samples](samples.jsonl)",
    "",
    "## Numerical checks",
    "",
    f"All 1,344 metric, dataset, implementation and path combinations produced finite values in the preflight check. The largest error consumed {worst[0]:.3%} of the allowed tolerance ({worst[1]}). All {sum(len(b['ns']) * 24 for b in raw):,} timed scalar results and 19,200 blocked control results passed. The separate positive-drift stress input gave infinity for "
    + ", ".join(
        k for k, v in zip(names, values["stress"]["py_ready"]) if isinstance(v, str)
    )
    + " on all four implementations. Those results are excluded from timings.",
    "",
]
for mode, title in [
    ("once", "Full suite with one preparation"),
    ("ready", "Full suite after preparation"),
    ("caller", "24 independent calls with repeated preparation"),
]:
    report += [
        "## " + title,
        "",
        "Median elapsed milliseconds. A ratio above 1 favors Blood.",
        "",
        "| Returns | Polars | Native | TS | WASM | Polars / native | TS / WASM | Polars / WASM |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for l in labels:
        a, b, c, d = [v / 1e6 for v in data(l, mode, "suite")]
        report.append(
            f"| {label(l)} | {a:,.3f} | {b:,.3f} | {c:,.3f} | {d:,.3f} | {a / b:.2f}× | {c / d:.2f}× | {a / d:.2f}× |"
        )
    report += [""]
report += [
    "## Isolated metric wins",
    "",
    "Counts compare each metric’s median. A win by one microsecond and a win by one second count equally. Use the elapsed suite measurements for workload decisions.",
    "",
    "| Mode | Returns | Polars over TS | Native over Polars | WASM over TS | WASM over Polars |",
    "|---|---|---:|---:|---:|---:|",
]
for m in ("blocked", "ready", "caller"):
    for l in labels[:4] if m == "blocked" else labels:
        r = [data(l, m, k) for k in names]
        report.append(
            f"| {m} | {label(l)} | "
            + " | ".join(
                str(sum(a[i] < a[j] for a in r)) + "/24"
                for i, j in [(0, 2), (1, 0), (3, 2), (3, 0)]
            )
            + " |"
        )
report += [
    "",
    "## Ten million returns by metric",
    "",
    "Preloaded median milliseconds. Three measured suites per implementation.",
    "",
    "| Metric | Polars | Native | TS | WASM | Fastest |",
    "|---|---:|---:|---:|---:|---|",
]
for k in names:
    a = data(labels[-1], "ready", k)
    report.append(
        "| "
        + k
        + " | "
        + " | ".join(f"{v / 1e6:,.3f}" for v in a)
        + " | "
        + titles[a.index(min(a))]
        + " |"
    )
report += [
    "",
    "## Timing spread and memory at ten million returns",
    "",
    "Times include one preparation. Peak RSS is the process high-water mark, including runtime, inputs, scratch space and warmup.",
    "",
    "| Implementation | Min ms | Median ms | Max ms | Peak MiB | Time in two tail metrics |",
    "|---|---:|---:|---:|---:|---:|",
]
for t, title in zip(targets, titles):
    b = next(
        b
        for b in raw
        if b["mode"] == "ready" and b["target"] == t and b["label"] == labels[-1]
    )
    med, lo, hi, _ = summary([r[25] / 1e6 for r in b["ns"]])
    share = st.median((r[19] + r[20]) / r[25] for r in b["ns"])
    report.append(
        f"| {title} | {lo:,.1f} | {med:,.1f} | {hi:,.1f} | {b['rss_kib'] / 1024:.1f} | {share:.1%} |"
    )
if hybrid:
    report[4:4] = fused
    report[2] += " · [Existing API timings](../README.md#existing-apis-with-no-caller-changes) · [Application samples](applications.json)"
    controls = lines("control.jsonl")
    assert len(controls) == 12
    report.extend(
        [
            "",
            "## Integration control",
            "",
            "Median milliseconds for 24 calls on prepared inputs. Public uses the hybrid package. Buffer uses the standalone binding with a typed buffer. Resident calls the kernel on data already in target memory. These are separate runs. [Control samples](control.jsonl)",
            "",
            "| Returns | Target | Public | Buffer | Resident | Public / resident |",
            "|---|---|---:|---:|---:|---:|",
        ]
    )
    for dataset, count in [("10000", 50), ("1000000", 7)]:
        for target, title in [("native", "Native"), ("wasm", "WASM")]:
            paths = {}
            for b in controls:
                if b["label"] != dataset or b["target"] != target:
                    continue
                assert len(b["ns"]) == count
                assert all(
                    len(r) == 26 and sum(r[:24]) <= r[24] <= r[25] for r in b["ns"]
                )
                paths[b["path"]] = st.median(r[24] for r in b["ns"]) / 1e6
            public, buffer, resident = (
                paths[k] for k in ("public", "buffer", "resident")
            )
            report.append(
                f"| {label(dataset)} | {title} | {public:.3f} | {buffer:.3f} | {resident:.3f} | {public / resident:.2f}× |"
            )
    report[2] = report[2].replace(" · [Before and after](CHANGES.md)", "")
    report.insert(
        3,
        "\nNative means the installed hybrid Python wheel. WASM means the installed hybrid npm package running in Node. All calls use public APIs including guard checks, conversions and fallbacks.",
    )
(root / "RESULTS.md").write_text("\n".join(report) + "\n")
print("Validated", len(rows), "summary rows and", len(raw), "worker runs")
