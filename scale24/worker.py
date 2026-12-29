import os
import ctypes as c, json, sys, time, resource
from pathlib import Path
import numpy as np

target, label, mode, warm, reps = sys.argv[1:6]
names = json.loads(Path("scale24/metrics.json").read_text())
a = np.fromfile(".work/scale24/" + label + ".bin", dtype="<f8")
n = len(a)
if target == "py" or os.getenv("NQ_HYBRID"):
    if os.getenv("NQ_HYBRID") and target == "py":
        sys.path.insert(0, str(Path(".work/py").resolve()))
    import polars as pl, nanuquant as nq

    if os.getenv("NQ_HYBRID"):
        assert ("site-packages" in Path(nq.__file__).parts) == (target == "native")
        if target == "native":
            assert nq.__version__ == "0.17.0+blood.3"
    funcs = [getattr(nq, k) for k in names]
    opts = [
        {"periods_per_year": 252}
        if k in ("cagr", "volatility", "sharpe", "sortino", "calmar")
        else {"confidence": 0.95}
        if k in ("var", "cvar")
        else {}
        for k in names
    ]

    def prepare():
        return pl.Series("returns", a)

    if mode == "ready":
        x = prepare()

    def call(i):
        return float(funcs[i](x if mode == "ready" else prepare(), **opts[i]))
else:
    sys.path.insert(0, str(Path("dist").resolve()))
    import nanuquant_blood as nq

    if mode == "ready":
        src = a.ctypes.data_as(nq._array)
        z = (c.c_double * n)()

        def bind(k):
            op, *params = nq.operations[k]
            if op <= 5:
                return nq._lib.metrics, (src, n, n, op, z, 1)
            return nq._lib.nq, (
                src,
                n,
                None,
                0,
                op,
                252,
                params[0] if params else 0,
                0,
                z,
                n,
            )

        bound = list(map(bind, names))

        def call(i):
            fn, args = bound[i]
            if fn(*args) != 1 or nq._lib.blood_last_trap_code():
                raise ValueError(names[i])
            return z[0]
    else:

        def call(i):
            return nq.compute(names[i], a)


def run():
    global x
    times = []
    values = []
    outer = time.perf_counter_ns()
    if mode == "ready" and (target == "py" or os.getenv("NQ_HYBRID")):
        x = prepare()
    start = time.perf_counter_ns()
    for i in range(24):
        t = time.perf_counter_ns()
        v = call(i)
        times.append(time.perf_counter_ns() - t)
        values.append(v)
    elapsed = time.perf_counter_ns() - start
    return times + [elapsed, time.perf_counter_ns() - outer], [
        v if np.isfinite(v) else str(v) for v in values
    ]


if "--blocked" in sys.argv:
    results = []
    for i in range(24):
        for _ in range(int(warm)):
            call(i)
        samples = []
        for _ in range(int(reps)):
            t = time.perf_counter_ns()
            v = call(i)
            samples.append((time.perf_counter_ns() - t, v))
        results.append(samples)
    print(json.dumps(results))
    sys.exit()

for _ in range(int(warm)):
    run()
samples = [run() for _ in range(int(reps))]
print(
    json.dumps(
        dict(samples=samples, rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    )
)
