"""Verify that the installed distribution really dispatches to native Blood."""

import importlib
import json
import math
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import numpy as np
import polars as pl

registry = "--registry" in sys.argv
package = "nanuquant_blood" if registry else "nanuquant"
nq = importlib.import_module(package)
_blood = importlib.import_module(package + "._blood")
indicators = importlib.import_module(package + ".indicators")
reports = importlib.import_module(package + ".reports")
full_metrics = reports.full_metrics
metrics_summary = reports.metrics_summary
generate_html_report = reports.generate_html_report

assert "site-packages" in Path(nq.__file__).parts
assert nq.__version__ == ("0.4.0" if registry else "0.17.0+blood.4")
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
import importlib,inspect,json,re,sys
nq = importlib.import_module(sys.argv[1])
def signature(obj):
    if not callable(obj): return None
    try: return re.sub(r'0x[0-9a-f]+', '0x...', str(inspect.signature(obj)))
    except (TypeError,ValueError): return type(obj).__name__
print(json.dumps({k:signature(getattr(nq,k)) for k in nq.__all__},sort_keys=True))
"""


def surface(path):
    return subprocess.check_output(
        [sys.executable, "-I", "-c", path + snapshot, "nanuquant" if path else package]
    )


candidate = json.loads(surface(""))
assert candidate.pop("report24")
assert candidate == json.loads(surface("import sys; sys.path.insert(0,'.work/py')\n"))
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
    len(candidate),
    "public names and signatures matched, 24 native metrics and rollback passed",
)

for edge in (
    [0.01],
    [0.0, 0.0],
    [-0.1, 0.1],
    [-1.0, 0.1],
    [0.01, 0.01],
    [0.01, -0.01, 0.0, 0.02, -0.05],
):
    series = pl.Series(edge)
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
import importlib, sys
nq = importlib.import_module(sys.argv[1])
import polars as pl
from unittest.mock import patch
with patch("ctypes.CDLL", side_effect=OSError("unsupported host")) as loader:
    assert nq.best(pl.Series([0.02, -0.01])) == 0.02
    assert loader.called
""",
        package,
    ],
    check=True,
)

# One native invocation, borrowed read-only storage and no stale results.
fn = _blood._lib.nq_report24
with patch.object(_blood._lib, "nq_report24", wraps=fn) as invoke:
    fn.argtypes = [_blood._array, _blood.c.c_size_t, _blood._array, _blood.c.c_size_t]
    with patch.object(_blood, "compute", side_effect=AssertionError("scalar dispatch")):
        result = nq.report24(x)
        invoke.assert_called_once()
        assert (
            _blood.c.addressof(invoke.call_args.args[0].contents)
            == x.to_numpy().ctypes.data
        )
        assert list(result) == names
        np.testing.assert_allclose(list(result.values()), values, rtol=1e-9, atol=1e-12)
for n in [4, 5, 17, 127, 128, 129, 1024]:
    a = np.random.default_rng(n).normal(0, 0.01, n)
    a[::4] = 0
    for data in [a, a[::-1], np.zeros(n), np.abs(a), -np.abs(a)]:
        series = pl.Series(data)
        with patch.dict(os.environ, NANUQUANT_BLOOD="0"):
            expected = [getattr(nq, name)(series) for name in names]
        np.testing.assert_allclose(
            list(nq.report24(data).values()),
            expected,
            rtol=1e-9,
            atol=1e-12,
            equal_nan=True,
        )
print("Fused native report and fallback checks passed")

# Retaining scratch space must never retain results from a prior input.
mutable = np.array([0.03, -0.015, 0.01, -0.01, 0.005])
first = nq.report24(mutable)
mutable[0] = 0.07
second = nq.report24(mutable)
assert first["best"] == 0.03 and second["best"] == 0.07
with patch.dict(os.environ, NANUQUANT_BLOOD="0"):
    reference = nq.report24(mutable)
np.testing.assert_allclose(
    list(second.values()), list(reference.values()), rtol=1e-9, atol=1e-12
)
with patch.object(
    _blood._lib, "nq_report24", side_effect=AssertionError("unexpected fusion")
):
    with patch.dict(os.environ, NANUQUANT_BLOOD_SHARPE="0"):
        nq.report24(mutable)
    missing = pl.Series([0.03, None, -0.015, 0.01, -0.01])
    assert nq.report24(missing)["best"] == 0.03

# Existing consumer calls must use the fused result without changing report shape.


def compare_report(actual, expected):
    if isinstance(expected, dict):
        assert list(actual) == list(expected)
        for key in expected:
            compare_report(actual[key], expected[key])
    elif expected is None:
        assert actual is None
    else:
        np.testing.assert_allclose(
            actual, expected, rtol=1e-9, atol=1e-12, equal_nan=True
        )


sample = x.head(504)
for report in (metrics_summary, full_metrics):
    for settings in ({}, {"periods_per_year": 52}, {"risk_free_rate": 0.02}):
        with patch.dict(os.environ, NANUQUANT_BLOOD="0"):
            expected = report(sample, sample.reverse(), **settings)
        with patch.object(_blood._lib, "nq_report24", wraps=fn) as invoke:
            actual = report(sample, sample.reverse(), **settings)
            assert invoke.call_count == (0 if settings else 1)
        if report is full_metrics:
            actual, expected = actual.to_dict(), expected.to_dict()
        compare_report(actual, expected)
print(
    "Existing full reports and summaries matched, including benchmark and custom settings"
)

# A separate interpreter ensures a real upstream import and independent report assembly.
original = subprocess.check_output(
    [
        sys.executable,
        "-I",
        "-c",
        """
import sys,json,numpy as np,polars as pl
sys.path.insert(0,'.work/py')
from nanuquant.reports import full_metrics,metrics_summary
x=pl.Series(np.random.default_rng(42).normal(.0004,.015,504))
print(json.dumps([full_metrics(x).to_dict(),metrics_summary(x)]))
""",
    ],
    text=True,
)
expected_full, expected_summary = json.loads(original)
compare_report(full_metrics(sample).to_dict(), expected_full)
compare_report(metrics_summary(sample), expected_summary)

with patch.object(_blood._lib, "nq_report24", wraps=fn) as invoke:
    assert "<html" in generate_html_report(sample)
    invoke.assert_called_once()
print("Pinned Python reports matched and HTML dispatch passed")
