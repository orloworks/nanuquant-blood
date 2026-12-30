"""Replay the 1% constant prefixes and two almost-flat Apple Silicon regressions."""

import json
from pathlib import Path
import platform
import subprocess
import sys

import numpy as np

cases = [[0.01] * n for n in range(1, 253)]
cases.extend([[0.01 + (i % 5 - 2) * 1e-13 for i in range(n)] for n in (252, 2520)])
path = Path(__file__).with_name("apple_sharpe.json")
if "--record" in sys.argv:
    import nanuquant
    import polars as pl

    if (platform.system(), platform.machine(), pl.__version__) != (
        "Darwin",
        "arm64",
        "1.37.1",
    ):
        raise RuntimeError("Record with the pinned macOS arm64 Polars wheel")
    path.write_text(
        json.dumps([nanuquant.sharpe(pl.Series(x)) for x in cases], indent=2) + "\n"
    )

sys.path.insert(0, str(Path("dist").resolve()))
import nanuquant_blood as nq  # noqa: E402

profile = json.loads(Path("dist/polars-profile.json").read_text())
assert profile == {"polars": "1.37.1", "profile": "apple-arm64"}
expected = json.loads(path.read_text())
native = []
for x in cases:
    result = nq._bridge.compute(x, [], 4, 252, 0, 0, {"capacity": len(x), "length": 1})
    assert result["status"] == 1
    native.append([nq.batch_metrics(x)[3], result["values"][0], nq.sharpe(x)])
wasm = json.loads(
    subprocess.check_output(
        ["node", "tests/sharpe.mjs"], input=json.dumps(cases), text=True
    )
)
for target, actual in (("native", native), ("wasm", wasm)):
    np.testing.assert_allclose(
        actual,
        np.repeat(np.asarray(expected)[:, None], 3, axis=1),
        rtol=1e-9,
        atol=1e-12,
        err_msg=target,
    )
    print(target, len(actual), "Apple Silicon reference series passed")
