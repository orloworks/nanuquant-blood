import os
import sys
import json
import hashlib
from pathlib import Path

os.environ.update(
    POLARS_MAX_THREADS="1",
    OPENBLAS_NUM_THREADS="1",
    OMP_NUM_THREADS="1",
    MKL_NUM_THREADS="1",
    NUMEXPR_NUM_THREADS="1",
)
shapes = [(1, 252), (1, 2520), (1, 100000), (100, 2520), (1000, 2520)]
targets = ["py", "native", "ts", "wasm"]
metrics = ["all", "volatility", "downside", "drawdown", "Sharpe", "Sortino", "adapter"]


def cmd(k, task, *args):
    return (
        [sys.executable, "worker.py"]
        if k in targets[:2]
        else ["node", "--single-threaded", "worker.mjs"]
    ) + [k, task, *args]


def spec(i, m=0, r=0):
    return ",".join(map(str, [i, *shapes[i], m, r]))


def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def save(name, d):
    Path("results/" + name + ".json").write_text(
        json.dumps(d, indent=2, allow_nan=False)
    )
