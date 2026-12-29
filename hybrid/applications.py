"""Measure existing consumer calls separately from the explicit report24 API."""

import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

root = Path(__file__).resolve().parent
os.chdir(root.parent)
env = json.loads((root / "environment.json").read_text())
os.sched_setaffinity(0, {env["cpu"]})
for key in (
    "POLARS_MAX_THREADS",
    "OPENBLAS_NUM_THREADS",
    "OMP_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
):
    os.environ[key] = "1"
fixture = Path(".work/scale24/100000.bin")
assert (
    hashlib.sha256(fixture.read_bytes()).hexdigest()
    == env["inputs"]["100000"]["sha256"]
)


def compare(a, b):
    if isinstance(b, dict):
        assert a.keys() == b.keys()
        for k in b:
            compare(a[k], b[k])
    elif isinstance(b, (float, int)):
        assert (
            a == b
            or (math.isnan(a) and math.isnan(b))
            or (math.isfinite(b) and abs(a - b) <= 1e-12 + 1e-9 * abs(b))
        ), (a, b)
    else:
        assert a == b


def worker(target, path, phase):
    from datetime import datetime

    if target == "upstream":
        sys.path.insert(0, str(Path(".work/py").resolve()))
    import numpy as np
    import polars as pl
    import nanuquant as nq
    from nanuquant.reports import metrics_summary, full_metrics, html

    assert hasattr(nq, "report24") == (target == "hybrid")

    # Freeze the timestamp so that the entire rendered string can be checked.
    class FixedDate(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 1, 1, tzinfo=tz)

    html.datetime = FixedDate
    x = pl.Series("returns", np.fromfile(fixture, dtype="<f8", count=2520))
    calls = [metrics_summary, full_metrics, html.generate_html_report]

    def materialize(result):
        return result.to_dict() if hasattr(result, "to_dict") else result

    if phase == "reference":
        path.write_text(json.dumps([materialize(fn(x)) for fn in calls]))
        return
    ref = json.loads(path.read_text())
    timings = {fn.__name__: [] for fn in calls}
    for i in range(-10, 50) if phase == "measure" else range(1):
        for j, fn in enumerate(calls):
            start = time.perf_counter_ns()
            result = fn(x)
            elapsed = time.perf_counter_ns() - start
            compare(materialize(result), ref[j])
            if i >= 0:
                timings[fn.__name__].append(elapsed)
    print(json.dumps(timings))


if __name__ == "__main__":
    if len(sys.argv) > 1:
        worker(sys.argv[1], Path(sys.argv[2]), sys.argv[3])
    else:
        result = {}
        with tempfile.TemporaryDirectory(dir=".work") as tmp:
            for lang, cmd in [
                ("Python", [sys.executable, __file__]),
                ("Node", ["node", "hybrid/applications.mjs"]),
            ]:
                path = Path(tmp) / lang
                subprocess.run([*cmd, "upstream", path, "reference"], check=True)
                subprocess.run(
                    [*cmd, "hybrid", path, "check"],
                    check=True,
                    stdout=subprocess.DEVNULL,
                )
                result[lang] = {}
                for target in (
                    ["upstream", "hybrid"]
                    if lang == "Python"
                    else ["hybrid", "upstream"]
                ):
                    data = json.loads(
                        subprocess.check_output([*cmd, target, path, "measure"])
                    )
                    assert all(len(row) == 50 and min(row) > 0 for row in data.values())
                    result[lang][target] = data
        (root / "applications.json").write_text(json.dumps(result, indent=2) + "\n")
