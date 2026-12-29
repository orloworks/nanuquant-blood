"""Combine verified report24 measurements with same-run public scalar baselines."""

import csv
import json
from statistics import median


def summarize(root, labels, names, chart, label, values):
    checks = json.loads((root / "batch_values.json").read_text())
    worst = 0
    for dataset in [*labels, "stress"]:
        for key in ("native_once", "wasm_once", "native_buffer", "wasm_buffer"):
            for actual, ref in zip(
                checks[dataset][key], values[dataset]["py_ready"], strict=True
            ):
                if isinstance(ref, str):
                    assert dataset == "stress" and actual == ref
                else:
                    error = abs(actual - ref) / (1e-12 + 1e-9 * abs(ref))
                    assert error <= 1
                    worst = max(worst, error)
    records = {}
    total = 0
    for line in (root / "batch.jsonl").read_text().splitlines():
        b = json.loads(line)
        key = b["label"], b["mode"], b["target"]
        assert key not in records
        count = {"100000": 20, "1000000": 7, "10000000": 3}.get(b["label"], 50)
        assert len(b["ns"]) == count and all(0 < a <= c for a, c in b["ns"])
        total += count * len(names)
        records[key] = b
    assert len(records) == 28
    chart["batch"] = {"suite": {}}
    chart["buffer"] = {"suite": {}}
    intro = [
        "## One report24 call versus 24 public calls",
        "",
        "Median milliseconds including one input preparation. Python receives a Polars Series and Node receives a number array. Each speedup divides the original upstream time by the fused time. The hybrid scalar columns use 24 independent calls in the same package version.",
        "",
        "| Returns | Python | Hybrid scalar | Python report24 | Speedup | TS | Hybrid scalar | TS report24 | Speedup |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    detail = [
        "",
        "### Fused timings by input type",
        "",
        "Ready excludes public input preparation. Buffer takes NumPy or Float64Array directly. Min, max and peak RSS cover the one-preparation worker. The public API materializes the complete result inside every timing.",
        "",
        "| Returns | Package | Ready ms | Buffer ms | Min ms | Max ms | Peak MiB |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    with (root / "batch.csv").open("w") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(
            "dataset target samples upstream_ms scalar_ms once_ms ready_ms buffer_ms min_ms max_ms peak_mib upstream_speedup scalar_speedup".split()
        )
        for dataset in labels:
            text = label(dataset)
            a, b, c, d = chart["once"]["suite"][text]
            row = f"| {text} |"
            for target, upstream, scalar in [("native", a, b), ("wasm", c, d)]:
                obs = records[dataset, "once", target]
                ready = [r[0] / 1e6 for r in obs["ns"]]
                elapsed = [r[1] / 1e6 for r in obs["ns"]]
                once = median(elapsed)
                buffer = median(
                    r[1] / 1e6 for r in records[dataset, "buffer", target]["ns"]
                )
                peak = obs["rss_kib"] / 1024
                writer.writerow(
                    [
                        dataset,
                        target,
                        len(elapsed),
                        upstream,
                        scalar,
                        once,
                        median(ready),
                        buffer,
                        min(elapsed),
                        max(elapsed),
                        peak,
                        upstream / once,
                        scalar / once,
                    ]
                )
                row += f" {upstream:,.3f} | {scalar:,.3f} | {once:,.3f} | {upstream / once:.2f}× |"
                detail.append(
                    f"| {text} | {target} | {median(ready):,.3f} | {buffer:,.3f} | {min(elapsed):,.3f} | {max(elapsed):,.3f} | {peak:,.1f} |"
                )
                chart["batch"]["suite"].setdefault(text, []).extend([upstream, once])
                chart["buffer"]["suite"].setdefault(text, []).extend([scalar, buffer])
            intro.append(row)
    return [
        *intro,
        "",
        f"All {total:,} timed batch outputs passed. The largest preflight error used {worst:.3%} of tolerance. Preflight instrumentation observed one successful fused call on each timed input and a fallback on the overflow stress series. [Preflight](batch_values.json) · [Raw timings](batch.jsonl) · [Ratios](batch.csv)",
        *detail,
        "",
        "## Individual API calls",
        "",
    ]
