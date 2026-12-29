"""Control for interleaving, allocation and VM warmup on the four original datasets."""

import os, sys, json, subprocess
from pathlib import Path

os.chdir(Path(__file__).resolve().parents[1])
root = Path("hybrid" if os.getenv("NQ_HYBRID") else "scale24")
cpu = json.loads((root / "environment.json").read_text())["cpu"]
os.sched_setaffinity(0, {cpu})
for k in (
    "POLARS_MAX_THREADS",
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
):
    os.environ[k] = "1"
values = json.loads((root / "values.json").read_text())
targets = ["py", "native", "ts", "wasm"]
with (root / "blocked.jsonl").open("w") as f:
    for i, l in enumerate(["1000", "5000", "SPY", "10000"]):
        for t in targets[i:] + targets[:i]:
            cmd = (
                [sys.executable, "scale24/worker.py"]
                if t in targets[:2]
                else ["node", "scale24/worker.mjs"]
            )
            result = json.loads(
                subprocess.check_output(cmd + [t, l, "ready", "20", "50", "--blocked"])
            )
            for group, ref in zip(result, values[l]["py_ready"], strict=True):
                assert len(group) == 50 and all(
                    abs(v - ref) <= 1e-12 + 1e-9 * abs(ref) for _, v in group
                )
            print(
                json.dumps(
                    dict(label=l, target=t, ns=[[v[0] for v in g] for g in result]),
                    separators=(",", ":"),
                ),
                file=f,
                flush=True,
            )
