"""Compare the public convenience and fused bindings, including input copies."""

from pathlib import Path
import json, os, sys, subprocess, time
import numpy as np

sys.path.insert(0, str(Path("dist").resolve()))
import nanuquant_blood as nq

cpu = max(os.sched_getaffinity(0))
os.sched_setaffinity(0, {cpu})
rows = json.loads(subprocess.check_output(["node", "tests/adapters.mjs"]))
for i in [1, 2]:
    x = np.fromfile(f".work/{i}.bin")
    gold = np.fromfile(f".work/{i}.gold")
    methods = {
        "separate": lambda: [
            nq.volatility(x),
            nq.downside_deviation(x),
            nq.max_drawdown(x),
            nq.sharpe(x),
            nq.sortino(x),
        ],
        "batch": lambda: nq.batch_metrics(x),
    }
    for j in range(60):
        for key in ["batch", "separate"] if j % 2 else ["separate", "batch"]:
            fn = methods[key]
            t = time.perf_counter_ns()
            result = fn()
            elapsed = time.perf_counter_ns() - t
            np.testing.assert_allclose(result, gold, atol=1e-12, rtol=1e-9)
            rows.append(["native", len(x), key, j, elapsed])
Path("library/adapters.json").write_text(
    json.dumps(dict(cpu=cpu, samples=rows), indent=1) + "\n"
)
