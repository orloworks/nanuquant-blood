"""Time one installed report call from an existing buffer or public Series."""

import json
import sys
import time
import resource
import numpy as np
import polars as pl
import nanuquant as nq

label, mode, warm, reps = sys.argv[1:]
a = np.fromfile(f".work/scale24/{label}.bin", dtype="<f8")
assert nq.__version__ == "0.17.0+blood.3"

if int(warm) == 0:
    from nanuquant import _blood

    fn = _blood._lib.nq_report24
    fn.argtypes = [_blood._array, _blood.c.c_size_t, _blood._array, _blood.c.c_size_t]
    statuses = []

    def trace(*args):
        status = fn(*args)
        statuses.append(status)
        return status

    _blood._lib.nq_report24 = trace


def run():
    start = time.perf_counter_ns()
    x = pl.Series("returns", a) if mode == "once" else a
    prepared = time.perf_counter_ns()
    report = nq.report24(x)
    end = time.perf_counter_ns()
    return [end - prepared, end - start], [
        v if np.isfinite(v) else str(v) for v in report.values()
    ]


for _ in range(int(warm)):
    run()
samples = [run() for _ in range(int(reps))]
if int(warm) == 0:
    assert statuses == [0 if label == "stress" else 1], statuses
print(
    json.dumps(
        dict(samples=samples, rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    )
)
