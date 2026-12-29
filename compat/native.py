"""Compare installed Python paths with the pinned originals in the same interpreter."""

import json
import os
from pathlib import Path
import statistics
import timeit

cpu = max(os.sched_getaffinity(0))
os.sched_setaffinity(0, {cpu})
import numpy as np
import polars as pl

os.environ["NANUQUANT_BLOOD_SHARPE"] = "1"
import nanuquant as nq
from nanuquant import indicators


def upstream(module):
    path = Path(".work/py/nanuquant") / module
    scope = {"__name__": "upstream", "__package__": "nanuquant." + path.parent.name}
    exec(compile(path.read_bytes(), str(path), "exec"), scope)
    return scope


baseline = upstream("core/performance.py")
signals = upstream("indicators/core.py")
out = {"cpu": cpu, "samples": []}
for n in (252, 2520, 100000):
    r = np.random.default_rng(42).normal(0.0003, 0.013, n)
    x = pl.Series(r)
    prices = pl.Series(np.cumprod(1 + r))
    for name, original, release, args in [
        ("sharpe", baseline["sharpe"], nq.sharpe, (x,)),
        ("drawdown", signals["max_drawdown"], indicators.max_drawdown, (prices, 63)),
    ]:
        np.testing.assert_allclose(
            original(*args), release(*args), rtol=1e-9, atol=1e-12
        )
        number = 3 if n == 100000 and name == "drawdown" else 30
        timings = {"upstream": [], "release": []}
        methods = [("upstream", original), ("release", release)]
        for i in range(5):
            for key, fn in methods:
                timings[key].append(
                    timeit.timeit(lambda: fn(*args), number=number) * 1000 / number
                )
            methods.reverse()
        print(name, n, [statistics.median(v) for v in timings.values()], flush=True)
        out["samples"].append(dict(name=name, n=n, number=number, ms=timings))
Path("compat/native.json").write_text(json.dumps(out, indent=2) + "\n")
