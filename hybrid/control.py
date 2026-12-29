"""Repeat the same suite through the standalone ABI to estimate integration costs."""

import json
import os
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
os.chdir(root)
manifest = json.loads(Path("hybrid/environment.json").read_text())
os.sched_setaffinity(0, {manifest["cpu"]})
env = os.environ.copy()
for key in (
    "POLARS_MAX_THREADS",
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
):
    env[key] = "1"
values = json.loads(Path("hybrid/values.json").read_text())
with Path("hybrid/control.jsonl").open("w") as out:
    for label, warm, reps in [("10000", 20, 50), ("1000000", 2, 7)]:
        for t in ("native", "wasm"):
            cmd = (
                [sys.executable, "scale24/worker.py"]
                if t == "native"
                else ["node", "scale24/worker.mjs"]
            )
            for path in ("public", "resident", "buffer"):
                if path == "public":
                    env["NQ_HYBRID"] = "1"
                else:
                    env.pop("NQ_HYBRID", None)
                mode = "caller" if path == "buffer" else "ready"
                result = json.loads(
                    subprocess.check_output(
                        [*cmd, t, label, mode, str(warm), str(reps)], env=env
                    )
                )
                ns = []
                for times, row in result["samples"]:
                    for v, ref in zip(row, values[label]["py_ready"], strict=True):
                        assert abs(v - ref) <= 1e-12 + 1e-9 * abs(ref)
                    ns.append(times)
                print(
                    json.dumps(
                        dict(label=label, target=t, path=path, warmups=warm, ns=ns),
                        separators=(",", ":"),
                    ),
                    file=out,
                    flush=True,
                )
