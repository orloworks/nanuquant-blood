"""Check every configuration before measuring repeated full sweeps."""

import os, sys, json, subprocess, hashlib, time, resource, platform
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path("dist").resolve()))
import nanuquant_blood as nq

cpu = min(os.sched_getaffinity(0))
os.sched_setaffinity(0, {cpu})
x = np.random.default_rng(42).normal(0.0003, 0.013, (4, 504)).tolist()
sweep = dict(
    methods=["equal_weight", "inverse_volatility"],
    lookbacks=list(range(12, 111)),
    frequencies=["weekly", "monthly", "quarterly", "semiannual", "annual"],
    maxWeights=[0.28, 0.31, 0.34, 0.37, 0.4, 0.43, 0.46, 0.49, 0.52, 0.55],
    driftThresholds=[i / 100 for i in range(10)],
    ewmaHalfLifes=[63],
    transactionCosts=[0, 5],
    maxGridPoints=100000,
)
p = Path(".work/sweep.json")
p.write_text(json.dumps(dict(x=x, sweep=sweep)))
out = dict(
    cpu=cpu,
    model=next(
        s.split(":")[1].strip()
        for s in open("/proc/cpuinfo")
        if s.startswith("model name")
    ),
    python=platform.python_version(),
    node=subprocess.check_output(["node", "-v"], text=True).strip(),
    sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
    sweep=sweep,
    samples=[],
)


def run(k):
    if k == "native":
        plans = json.loads(Path(".work/plans.json").read_text())
        t = time.perf_counter_ns()
        result = nq.run_plateau_sweep(x, plans)
        elapsed = (time.perf_counter_ns() - t) / 1e6
        return np.array(result), dict(
            ms=elapsed, rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        )
    timing = json.loads(
        subprocess.check_output(["node", "--single-threaded", "tests/sweep.mjs", k])
    )
    return np.fromfile(".work/" + k + ".sweep"), timing


keys = ["ts", "native", "wasm"]
for session in range(4):
    for k in keys:
        v, measurement = run(k)
        print(session, k, measurement, flush=True)
        if session == 0 and k == "ts":
            gold = v
            assert len(gold) == 400006
            out["summary"] = gold[-6:].tolist()
        np.testing.assert_allclose(v, gold, rtol=1e-9, atol=1e-12)
        out["samples"].append(
            dict(
                session=session,
                target=k,
                **measurement,
                maxAbs=float(np.max(np.abs(v - gold))),
            )
        )
    keys = keys[1:] + keys[:1]
Path("library/sweep.json").write_text(json.dumps(out, indent=2) + "\n")
