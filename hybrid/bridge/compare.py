from pathlib import Path
import ctypes as c
import importlib.util
import json
import os
import statistics
import sys
import time
import numpy as np
import polars as pl

base = Path(os.environ["BASELINE"])
B = Path("../blood-stats")
sys.path.insert(0, str(B.resolve()))
sys.path.insert(0, str(Path(".work/release-py").resolve()))
from bindings.blood_stats import Stats  # noqa: E402


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


ext = ".dylib" if sys.platform == "darwin" else ".so"
path = B / "build" / ("stats" + ext)
S = Stats(path)
old = load("old_s", base / "stats/bindings/blood_stats.py").Stats(path)
sys.path.insert(0, str(base / "nq/dist"))
oldn = load("old_n", base / "nq/dist/nanuquant_blood.py")
sys.path.insert(0, str(Path("dist").resolve()))
newn = load("new_n", Path("dist/nanuquant_blood.py"))
reports = []
for k, root, nq in [("old", base / "nq", oldn), ("new", Path("."), newn)]:
    m = load(k + "_r", root / ".work/release-py/nanuquant/_report24.py")
    m.backend = lambda lib=nq: lib
    reports.append(m.report24)
raw = c.CDLL(str(path.resolve()))
raw.variance_fast.argtypes = [c.c_void_p, c.c_size_t]
raw.variance_fast.restype = c.c_double


def measure(name, methods, reps):
    inputs = list(methods.items())
    pairs = {k: [] for k in methods}

    def convert(x):
        return np.array(list(x.values()) if isinstance(x, dict) else x)

    expected = convert(inputs[0][1]())
    for k, fn in inputs:
        np.testing.assert_allclose(convert(fn()), expected, rtol=1e-9, atol=1e-12)
    for i in range(18):
        j = i % len(inputs)
        for k, fn in inputs[j:] + inputs[:j]:
            start = time.perf_counter_ns()
            for _ in range(reps):
                value = fn()
            elapsed = (time.perf_counter_ns() - start) / reps / 1000
            np.testing.assert_allclose(convert(value), expected, rtol=1e-9, atol=1e-12)
            if i >= 3:
                pairs[k].append(elapsed)
    row = {
        "n": n,
        "method": name,
        "median_us": {k: statistics.median(v) for k, v in pairs.items()},
        "samples_us": pairs,
        "reps": reps,
    }
    results.append(row)
    print(n, name, {k: round(v, 3) for k, v in row["median_us"].items()}, flush=True)


results = []
for n in (252, 2520, 100000, 1000000):
    x = np.random.default_rng(72).normal(0, 0.01, n)
    x = np.expm1(x - x.mean() + 0.15 / n)
    x.tofile(".work/timing/" + str(n) + ".bin")
    series = pl.Series(x)
    ptr = x.ctypes.data
    reps = {252: 400, 2520: 120, 100000: 8, 1000000: 2}[n]
    measure(
        "variance",
        dict(
            old=lambda: old.variance(x),
            bridge=lambda: S.variance(x),
            raw=lambda: raw.variance_fast(ptr, n),
            numpy=lambda: np.var(x, ddof=1),
        ),
        reps,
    )
    measure(
        "median",
        dict(
            old=lambda: old.quantile(x, 0.5),
            bridge=lambda: S.quantile(x, 0.5),
            numpy=lambda: np.quantile(x, 0.5),
        ),
        max(1, reps // 6),
    )
    measure(
        "batch5",
        dict(old=lambda: oldn.batch_metrics(x), bridge=lambda: newn.batch_metrics(x)),
        reps,
    )
    for name in ("mean", "sharpe"):
        measure(
            name,
            dict(
                old=lambda: oldn.compute(name, x), bridge=lambda: newn.compute(name, x)
            ),
            reps,
        )
    measure(
        "cumulative",
        dict(
            old=lambda: oldn.compute("cumulative_returns", x),
            bridge=lambda: newn.compute("cumulative_returns", x),
        ),
        max(1, reps // 10),
    )
    assert all(
        m.try_report24(series) is not None
        for m in (sys.modules["old_r"], sys.modules["new_r"])
    )
    measure(
        "report24",
        dict(old=lambda: reports[0](series), bridge=lambda: reports[1](series)),
        max(1, reps // 3),
    )
Path(".work/timing/native.json").write_text(json.dumps(results, indent=2))
