"""Measure the installed ESM entry point against the previously verified sweep."""

import json
import hashlib
import os
from pathlib import Path
import subprocess
import numpy as np

prior = json.loads(Path("library/sweep.json").read_text())
assert (
    hashlib.sha256(Path(".work/sweep.json").read_bytes()).hexdigest() == prior["sha256"]
)
os.sched_setaffinity(0, {prior["cpu"]})
gold = np.fromfile(".work/ts.sweep")
assert gold.shape == (400006,)
samples = []
for session in range(4):
    result = json.loads(
        subprocess.check_output(
            ["node", "--single-threaded", "tests/sweep.mjs", "release"]
        )
    )
    values = np.fromfile(".work/release.sweep")
    np.testing.assert_allclose(values, gold, rtol=1e-9, atol=1e-12, equal_nan=False)
    samples.append(
        dict(session=session, **result, maxAbs=float(abs(values - gold).max()))
    )
    print(samples[-1], flush=True)
Path("compat/sweep.json").write_text(
    json.dumps(dict(sha256=prior["sha256"], samples=samples), indent=2) + "\n"
)
