import sys
import time
import json
import resource
import numpy as np

impl, task, *args = sys.argv[1:]
if impl == "py":
    import nanuquant as nq
    import polars as pl

    funcs = [
        nq.volatility,
        nq.downside_deviation,
        nq.max_drawdown,
        nq.sharpe,
        nq.sortino,
    ]

    def prepare(a):
        return [pl.Series("returns", r) for r in a]

    def call(a, m):
        fs = funcs[m - 1 : m] if m else funcs
        return np.array([f(r) for r in a for f in fs])
else:
    import ctypes as c

    lib = c.CDLL(".work/risk.so")
    lib.metrics.argtypes = [
        c.c_void_p,
        c.c_size_t,
        c.c_uint64,
        c.c_uint32,
        c.c_void_p,
        c.c_size_t,
    ]

    def prepare(a):
        return a

    def call(a, m):
        out = np.empty(len(a) * (1 if m else 5))
        status = lib.metrics(
            a.ctypes.data, a.size, a.shape[1], m, out.ctypes.data, out.size
        )
        if status == -1:
            raise ValueError("EmptySeriesError")
        if status != 1 or lib.blood_last_trap_code():
            raise RuntimeError("Blood trap")
        return out


def cases():
    for x in json.load(open(".work/cases.json")):
        a = np.array([x], dtype=float)
        r = [pl.Series(x, dtype=pl.Float64)] if impl == "py" else a

        def one(m):
            try:
                return call(r, m).tolist()
            except Exception as e:
                s = str(e) if impl != "py" else type(e).__name__
                return [s] * (1 if m else 5)

        yield one(0) + [one(i)[0] for i in range(1, 6)]


if task == "cases":
    print(json.dumps(list(cases())))
    quit()


def rss():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss


if task == "rss":
    idle = int(open("/proc/self/statm").read().split()[1]) * 4096
for spec in args:
    idx, rows, w, m, ready = map(int, spec.split(","))
    a = np.fromfile(f".work/{idx}.bin").reshape(rows, w)
    if task == "gold":
        call(prepare(a), 0).tofile(f".work/{idx}.gold")
        continue
    if ready:
        b = prepare(a)

    def run():
        return call(b if ready else prepare(a), m)

    if task == "cold":
        print(json.dumps(run().tolist()), flush=True)
        quit()
    if task == "rss":
        answer = run()
        print(json.dumps([idle, rss() * 1024, answer.tolist()]))
        quit()
    want = np.fromfile(f".work/{idx}.gold").reshape(rows, 5)
    want = want[:, m - 1] if m else want.ravel()

    def verify(outputs):
        v = np.asarray(outputs)
        if not np.all(abs(v - want) <= 1e-12 + 1e-9 * abs(want)):
            raise ValueError(spec)

    count = 1
    for i in range(60):
        elapsed = n = 0
        while elapsed < 100_000_000:
            t = time.perf_counter_ns()
            outputs = [run() for _ in range(count)]
            elapsed += time.perf_counter_ns() - t
            n += count
            verify(outputs)
            count = max(
                1,
                min(
                    8192,
                    int(
                        (
                            110_000_000 - elapsed
                            if elapsed < 100_000_000
                            else 110_000_000
                        )
                        * n
                        / elapsed
                    ),
                ),
            )
        print(spec, i, n, elapsed, flush=True)
