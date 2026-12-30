import json
import sys
import subprocess as sp
from pathlib import Path
from common import cmd, digest, metrics, save, shapes, spec, targets
import numpy as np
import csv
import math

rng = np.random.default_rng(42)
data = {}
for i, s in enumerate(shapes):
    p = f".work/{i}.bin"
    vals = rng.normal(0.0004, 0.015, s).astype("<f8")
    if "--supplement" in sys.argv:
        assert vals.tobytes() == Path(p).read_bytes()
    else:
        vals.tofile(p)
    data[p] = digest(p)
apple = ".work/apple.csv"
data[apple] = digest(apple)
prices = np.array([float(r["AAPL.Adjusted"]) for r in csv.DictReader(open(apple))])
cases = {
    "empty": [],
    "missing": [None],
    "zero": [0.0],
    "single": [0.01],
    "loss": [-0.25],
    "first": [-0.2, 0.1, -0.1],
    "flat": [0.01] * 252,
    "flat3": [0.1] * 3,
    "zeros": [0.0] * 10,
    "positive": [0.01, 0.02, 0.03],
    "negative": [-0.01, -0.02, -0.03],
    "near": [0.01 + v * 1e-12 for v in [-1, 0, 1]],
    "gaps": [None, 0.04, None, -0.02],
    "history": list(prices[1:] / prices[:-1] - 1),
}
for f in [
    "py/tests/fixtures/reference.json",
    "ts/tests/fixtures/inputs.json",
    "py/tests/fixtures/ts_wave_d.json",
]:
    p = ".work/" + f
    data[p] = digest(p)
    d = json.load(open(p))
    for key in ["returns", "benchmark"]:
        if key in d:
            cases[f + key] = d[key]
    for j, x in enumerate(d.get("returns_series", [])):
        cases[f + str(j)] = x
from fixtures import upstream

upstream(cases, data)
for seed in range(1000):
    g = np.random.default_rng(seed)
    x = g.normal(0.0004, 0.015, int(g.integers(1, 2521))).tolist()
    if seed % 3 == 0:
        x[::37] = [None] * len(x[::37])
    cases[str(seed)] = x
p = Path(".work/cases.json")
p.write_text(json.dumps(list(cases.values())))
data[str(p)] = digest(p)
if "--fixtures-only" in sys.argv:
    sp.run(cmd("py", "gold", *[spec(i) for i in range(len(shapes))]), check=True)
    sys.exit(0)
save("inputs", data)


def norm(x):
    if isinstance(x, float) and not math.isfinite(x):
        return "NaN" if math.isnan(x) else ("Infinity" if x > 0 else "-Infinity")
    return x


report = {}
for k in targets:
    rows = json.loads(sp.check_output(cmd(k, "cases")))
    assert len(rows) == len(cases) and all(len(r) == 10 for r in rows)
    if k == "py":
        ref = rows
        continue
    stats = {}
    for j in range(10):
        failures = []
        worst = 0
        classes = {}
        for name, row, base in zip(cases, rows, ref):
            a, b = norm(row[j]), norm(base[j])
            key = b if isinstance(b, str) else "finite"
            classes[key] = classes.get(key, 0) + 1
            if isinstance(b, (float, int)) and isinstance(a, (float, int)):
                err = abs(a - b)
                worst = max(err, worst)
                if err <= 1e-12 + 1e-9 * abs(b):
                    continue
            elif a == b:
                continue
            failures.append([name, a, b])
        failures.sort(key=lambda z: len(cases[z[0]]))
        stats[("joint/" if j < 5 else "single/") + metrics[j % 5 + 1]] = dict(
            count=len(rows),
            classes=classes,
            worst=worst,
            failures=failures,
            smallest=cases[failures[0][0]] if failures else None,
        )
    report[k] = stats
    print(
        k,
        [
            (m, len(v["failures"]), v["failures"][:3])
            for m, v in stats.items()
            if v["failures"]
        ],
        flush=True,
    )
save("parity", report)
if "--supplement" not in sys.argv:
    sp.run(cmd("py", "gold", *[spec(i) for i in range(5)]), check=True)
save("case-index", {name: len(x) for name, x in cases.items()})
# Cross-check the pinned TS fixture expectations against the Python reference.
checks = {}
for source, name in [
    ("risk", "ts/tests/fixtures/inputs.jsonreturns"),
    ("performance", "ts/tests/fixtures/inputs.jsonreturns"),
    ("gaps", "gapsreturns"),
]:
    d = json.load(open(f".work/ts/tests/fixtures/expected/{source}.json"))
    for j, key in enumerate(
        ["volatility", "downsideDeviation", "maxDrawdown", "sharpe", "sortino"]
    ):
        if key not in d:
            continue
        val = ref[list(cases).index(name)][j]
        checks[source + "/" + key] = [
            d[key],
            val,
            abs(val - d[key]) <= 1e-12 + 1e-9 * abs(val),
        ]
save("upstream", checks)
if any(v["failures"] for k in ("native","wasm") for v in report[k].values()):
    raise SystemExit("Blood parity failed. Timing aborted.")
