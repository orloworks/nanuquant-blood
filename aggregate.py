import json
from pathlib import Path
from common import metrics, shapes, targets
from statistics import median
from math import ceil
import csv
from collections import defaultdict

root = Path("results")


def load(key):
    return json.loads((root / (key + ".json")).read_text())


def p95(v):
    return sorted(v)[ceil(len(v) * 0.95) - 1]


def consolidate():
    files = sorted((root / "raw").glob("*.txt"))
    if not files:
        return
    assert len(files) == 726, len(files)
    with (root / "samples.csv").open("w") as out:
        out.write(
            "session,cpu,impl,index,series,length,metric_id,ready,sample,calls,elapsed_ns\n"
        )
        for f in files:
            s, cpu, k, cell = f.stem.split("-")
            lines = f.read_text().splitlines()
            assert len(lines) == 60
            for j, line in enumerate(lines):
                code, i, n, t = line.split()
                assert (
                    int(i) == j and code == cell and int(t) >= 100000000 and int(n) > 0
                )
                out.write(f"{int(s) + 1},{cpu},{k},{code},{i},{n},{t}\n")


def summarize():
    consolidate()
    samples = defaultdict(list)
    cpus = defaultdict(set)
    with (root / "samples.csv").open() as inp:
        for row in list(csv.reader(inp))[1:]:
            s, cpu, k, idx, rows, width, m, r, i, n, t = row
            if int(i) < 10:
                continue
            key = int(s), int(idx), int(m), int(r)
            cpus[key].add(cpu)
            assert shapes[int(idx)] == (int(rows), int(width))
            samples[key + (k,)].append(int(t) / int(n) / 1e6)
    assert len(samples) == 726 and all(len(v) == 50 for v in samples.values())
    assert all(len(v) == 1 for v in cpus.values())
    vals = {k: (median(v), p95(v)) for k, v in samples.items()}
    cold = load("cold")
    mem = load("memory")
    overhead = {}
    for k in targets:
        ms = [v / 1e6 for name, i, v in cold if name == k]
        rss = [(idle / 2**20, peak / 2**20) for name, i, idle, peak in mem if name == k]
        assert len(ms) == 30 and len(rss) == 3
        overhead[k] = [
            median(ms),
            p95(ms),
            median(a for a, b in rss),
            max(b for a, b in rss),
        ]
    with (root / "comparison.csv").open("w") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "session",
                "cpu",
                "series",
                "length",
                "metric",
                "input",
                "target",
                "median_ms",
                "p95_ms",
                "returns_per_s",
                "vs_python",
                "vs_ts",
            ]
        )
        for i, (rows, w) in enumerate(shapes):
            for m in range(7):
                if m == 6 and i != 1:
                    continue
                for r in range(1 if m == 6 else 2):
                    for s in [1, 2, 3, 0]:
                        ks = targets[2:] if m == 6 else targets
                        if not s:
                            for k in ks:
                                vals[s, i, m, r, k] = tuple(
                                    map(
                                        median,
                                        zip(*(vals[j, i, m, r, k] for j in [1, 2, 3])),
                                    )
                                )
                        for k in ks:
                            med, p = vals[s, i, m, r, k]
                            writer.writerow(
                                [
                                    s or "median",
                                    next(iter(cpus[s, i, m, r])) if s else "",
                                    rows,
                                    w,
                                    metrics[m],
                                    "ready" if r else "caller",
                                    k,
                                    med,
                                    p,
                                    rows * w * 1000 / med if not m else "",
                                    vals[s, i, m, r, "py"][0] / med if m != 6 else "",
                                    vals[s, i, m, r, "ts"][0] / med,
                                ]
                            )
    return vals, overhead
