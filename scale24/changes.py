"""Compare matched cases from the two measured builds, preserving each timing boundary."""

import csv
import json
from pathlib import Path
from statistics import median

root = Path(__file__).resolve().parent
baseline = root / "baseline"
original = json.loads((baseline / "environment.json").read_text())
current = json.loads((root / "environment.json").read_text())
for key in ("inputs", "commits"):
    if original[key] != current[key]:
        raise ValueError(f"Cannot compare unpaired {key}")
if (
    original["hashes"][".work/ts/dist/index.mjs"]
    != current["hashes"][".work/ts/dist/index.mjs"]
):
    raise ValueError("TypeScript baseline differs")
same_machine = all(
    original[k] == current[k]
    for k in ("cpu", "model", "os", "node", "python", "polars", "numpy")
)
metrics = json.loads((root / "metrics.json").read_text())


def read(folder):
    rows = {}
    for line in (folder / "samples.jsonl").read_text().splitlines():
        row = json.loads(line)
        key = (row["label"], row["mode"], row["target"])
        assert key not in rows
        rows[key] = row
    return rows


old, new = read(baseline), read(root)
assert len(old) == 56 and old.keys() == new.keys()
data = {}
for key in old:
    previous, latest = old[key], new[key]
    assert previous["warmups"] == latest["warmups"] and len(previous["ns"]) == len(
        latest["ns"]
    )
    l, m, t = key
    for i, metric in enumerate(metrics + ["suite", "suite"]):
        if i == 25 and m == "caller":
            continue
        a, b = [
            median(sample[i] for sample in run["ns"]) / 1e6
            for run in (previous, latest)
        ]
        data[l, "once" if i == 25 else m, metric, t] = (a, b, a / b)
with (root / "changes.csv").open("w") as f:
    writer = csv.writer(f, lineterminator="\n")
    writer.writerow(
        [
            "dataset",
            "mode",
            "metric",
            "target",
            "previous_ms",
            "current_ms",
            "previous_over_current",
        ]
    )
    for k, v in data.items():
        writer.writerow([*k, *v])
lines = [
    "# Effect of the Blood optimizations",
    "",
    "Each ratio divides the previous median by the new median. A value above 1 means the new run was faster. [All timings and changes](changes.csv) · [Original observations](baseline/samples.jsonl) · [New observations](samples.jsonl)",
    "",
    "The two runs used identical input hashes and pinned reference commits. They ran sequentially in separate sessions. Differences in the unchanged baselines illustrate run-to-run variation."
    if same_machine
    else "The builds were measured in different environments. Treat the ratios as descriptive only.",
    "",
    "## Entire suite with one input preparation",
    "",
    "| Returns | Native before, ms | Native after, ms | Speedup | WASM before, ms | WASM after, ms | Speedup |",
    "|---|---:|---:|---:|---:|---:|---:|",
]


def fmt(l, m, k, t):
    a, b, r = data[l, m, k, t]
    return f"{a:,.3f} | {b:,.3f} | {r:.2f}×"


for l, meta in current["inputs"].items():
    if l == "stress":
        continue
    label = ("SPY " if l == "SPY" else "") + format(meta["n"], ",")
    lines.append(
        f"| {label} | {fmt(l, 'once', 'suite', 'native')} | {fmt(l, 'once', 'suite', 'wasm')} |"
    )
lines += [
    "",
    "## Ten million returns with input already prepared",
    "",
    "| Metric | Native before, ms | Native after, ms | Speedup | WASM before, ms | WASM after, ms | Speedup |",
    "|---|---:|---:|---:|---:|---:|---:|",
]
for k in metrics:
    lines.append(
        f"| {k} | {fmt('10000000', 'ready', k, 'native')} | {fmt('10000000', 'ready', k, 'wasm')} |"
    )
lines += [
    "",
    "## Ten million returns across all four implementations",
    "",
    "Times include one preparation. The last column measures the median share of each suite spent on tail ratio and common-sense ratio together.",
    "",
    "| Implementation | Before, ms | After, ms | Ratio | Tail share before → after |",
    "|---|---:|---:|---:|---:|",
]
for t, name in zip(
    ["py", "native", "ts", "wasm"],
    ["Python/Polars", "Native Blood", "TypeScript", "Blood WASM"],
):
    u, v = [
        median((s[19] + s[20]) / s[25] for s in source["10000000", "ready", t]["ns"])
        for source in (old, new)
    ]
    lines.append(
        f"| {name} | {fmt('10000000', 'once', 'suite', t)} | {u:.1%} → {v:.1%} |"
    )
(root / "CHANGES.md").write_text("\n".join(lines) + "\n")
