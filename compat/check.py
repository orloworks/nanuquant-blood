"""Verify that the installed distribution really dispatches to native Blood."""

import json
import math
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import nanuquant as nq
import numpy as np
import polars as pl
from nanuquant import _blood, indicators

assert "site-packages" in Path(nq.__file__).parts
assert nq.__version__ == "0.17.0+blood.2"
prices = pl.Series("close", [100.0, 90.0, 110.0, 88.0])
with patch.object(_blood, "compute", wraps=_blood.compute) as compute:
    assert abs(nq.sharpe(pl.Series([0.01, 0.0, -0.01]))) < 1e-12
    out = (
        prices.to_frame()
        .lazy()
        .select(indicators.max_drawdown(pl.col("close"), 2))
        .collect()
    )
    assert out.to_series().to_list() == [None, 0.1, 0.0, 0.2]
    assert {call.args[0] for call in compute.call_args_list} == {
        "sharpe",
        "window_max_drawdown",
    }
    compute.reset_mock()
    assert nq.sharpe(pl.Series([0.0, 0.0])) == 0
    assert compute.call_count == 0
print("Installed native dispatch and constant-series fallback passed")

# Compare against the public API in a separate process to isolate registration.
snapshot = """
import inspect,json,re,nanuquant as nq
def signature(obj):
    if not callable(obj): return None
    try: return re.sub(r'0x[0-9a-f]+', '0x...', str(inspect.signature(obj)))
    except (TypeError,ValueError): return type(obj).__name__
print(json.dumps({k:signature(getattr(nq,k)) for k in nq.__all__},sort_keys=True))
"""


def surface(path):
    return subprocess.check_output([sys.executable, "-I", "-c", path + snapshot])


assert surface("") == surface("import sys; sys.path.insert(0,'.work/py')\n")
names = json.loads(Path("scale24/metrics.json").read_text())
values = json.loads(Path("scale24/values.json").read_text())["10000"]["py_ready"]
x = pl.Series(np.random.default_rng(42).normal(0.0004, 0.015, 10000))
with patch.object(_blood, "compute", wraps=_blood.compute) as compute:
    for name, expected in zip(names, values, strict=True):
        compute.reset_mock()
        actual = getattr(nq, name)(x)
        assert [c.args[0] for c in compute.call_args_list] == [name], name
        assert math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-12), (
            name,
            actual,
            expected,
        )
    compute.reset_mock()
    with patch.dict(os.environ, NANUQUANT_BLOOD="0"):
        for name, expected in zip(names, values, strict=True):
            assert math.isclose(
                getattr(nq, name)(x), expected, rel_tol=1e-9, abs_tol=1e-12
            ), name
    compute.assert_not_called()
print(
    len(nq.__all__),
    "public names and signatures matched, 24 native metrics and rollback passed",
)

for values in (
    [0.01],
    [0.0, 0.0],
    [-0.1, 0.1],
    [-1.0, 0.1],
    [0.01, 0.01],
    [0.01, -0.01, 0.0, 0.02, -0.05],
):
    series = pl.Series(values)
    for name in names:
        fn = getattr(nq, name)
        with patch.dict(os.environ, NANUQUANT_BLOOD="0"):
            expected = fn(series)
        np.testing.assert_allclose(
            fn(series), expected, rtol=1e-9, atol=1e-12, err_msg=name
        )

# Exercise a first import on a host whose dynamic loader rejects the library.
subprocess.run(
    [
        sys.executable,
        "-I",
        "-c",
        """
import nanuquant as nq
import polars as pl
from unittest.mock import patch
with patch("ctypes.CDLL", side_effect=OSError("unsupported host")) as loader:
    assert nq.best(pl.Series([0.02, -0.01])) == 0.02
    assert loader.called
""",
    ],
    check=True,
)
