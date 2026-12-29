"""Verify both installed report APIs before measuring either one."""

import json
import os
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
os.chdir(root.parent)
manifest = json.loads((root / "environment.json").read_text())
os.sched_setaffinity(0, {manifest["cpu"]})
for k in (
    "POLARS_MAX_THREADS",
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
):
    os.environ[k] = "1"
values = json.loads((root / "values.json").read_text())
names = json.loads(Path("scale24/metrics.json").read_text())
timing = "--time" in sys.argv
raw = root / "batch.jsonl"
gate = root / "batch_values.json"
checked = json.loads(gate.read_text()) if timing else {}


def verify(label, key, row):
    for k, v, ref in zip(names, row, values[label]["py_ready"], strict=True):
        if v != ref and (
            isinstance(v, str)
            or isinstance(ref, str)
            or not abs(v - ref) <= 1e-12 + 1e-9 * abs(ref)
        ):
            raise ValueError((label, key, k, v, ref))


if timing:
    for label in manifest["inputs"]:
        for key in ("native_once", "wasm_once", "native_buffer", "wasm_buffer"):
            verify(label, key, checked[label][key])
    raw.write_text("")
for i, label in enumerate(manifest["inputs"]):
    if timing and label == "stress":
        continue
    warm, reps = (
        {"100000": (5, 20), "1000000": (2, 7), "10000000": (1, 3)}.get(label, (20, 50))
        if timing
        else (0, 1)
    )
    for j, mode in enumerate(("once", "buffer")):
        for target in ["native", "wasm"] if (i + j) % 2 == 0 else ["wasm", "native"]:
            cmd = (
                [sys.executable, "hybrid/batch_worker.py"]
                if target == "native"
                else ["node", "hybrid/batch_worker.mjs"]
            )
            key = target + "_" + mode
            result = json.loads(
                subprocess.check_output([*cmd, label, mode, str(warm), str(reps)])
            )
            samples = []
            for times, row in result["samples"]:
                verify(label, key, row)
                samples.append(times)
            if timing:
                with raw.open("a") as f:
                    print(
                        json.dumps(
                            dict(
                                label=label,
                                target=target,
                                mode=mode,
                                warmups=warm,
                                rss_kib=result["rss"],
                                ns=samples,
                            )
                        ),
                        file=f,
                    )
            else:
                checked.setdefault(label, {})[key] = row
                gate.write_text(json.dumps(checked, indent=1) + "\n")
            print(label, key, "passed", flush=True)
