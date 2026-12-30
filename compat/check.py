"""Verify that the installed distribution really dispatches to native Blood."""

import importlib
import json
import math
import os
import struct
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch, Mock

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
assert len(_blood._bridge._fast) == 3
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
for added in [
    "strategy_replay", "ExecutionScenario", "ReplayBar", "ReplayComparison",
    "ReplayRun", "ReplayState", "StrategyReplay",
    "strategy_fragility_report", "FragilityScenario", "PositionSummary",
    "StrategyFragilityReport", "StrategyPositions", "TradingActivity",
    "counterexample_search", "CounterexampleResult", "sharpe_decision", "oos_sharpe_decisions", "SharpeDecision", "OosSharpeDecisions", "reverse_stress_test", "ReverseStressResult", "StressOffset", "horizon_risk", "HorizonRisk", "report24", "path_sensitivity", "PathEpisode", "PathSummary", "PathSensitivity"]:
    assert candidate.pop(added)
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
fn = _blood._bridge._fast["report24"]
corpus = json.loads(Path("tests/fixtures/risk_diagnostics_v1.json").read_text())
with patch.object(_blood, "compute", wraps=_blood.compute) as compute:
    sample = pl.Series(corpus["replays"][0]["returns"])
    winner = nq.counterexample_search(sample, horizons=[10], max_candidates=200)
    assert winner.move == (25, 225) and winner.attempts == winner.accepted == 200
    assert not winner.complete and not winner.comparison.changed_metrics
    assert sum(c.args[0] == "move_drawdowns" for c in compute.call_args_list) == 1
    compute.reset_mock()
    with patch.dict(os.environ, NANUQUANT_BLOOD="0"):
        host = nq.counterexample_search(sample, horizons=[10], max_candidates=200)
        assert host[:-1] == winner[:-1]
    with np.testing.assert_raises(nq.MetricsError):
        nq.counterexample_search(sample, horizons=[10], max_candidates=0)
    near = pl.Series([0.001, -0.0001, 0.0015, -5e-13, 0.001, -0.00005])
    assert nq.counterexample_search(near, horizons=[2], max_candidates=1).accepted == 0
    compute.assert_not_called()
print("Search dispatch, scalar checks and disabled backend passed")
# A full long/short replay should reuse accelerated window and mixture kernels.
case = json.loads(Path("tests/fixtures/strategy_fragility_v1.json").read_text())["positions"]


def frame(key):
    return pl.DataFrame(case[key] * 42, orient="row", strict=False)


book = nq.StrategyPositions(
    frame("weights"), frame("assetReturns"), case["costBps"], case["shortBorrowBpsPerBar"]
)
args = dict(horizons=[3], stress_returns=pl.Series([-0.03, 0.01] * 80), loss_budget=0.03)
with patch.object(_blood, "compute", wraps=_blood.compute) as compute:
    fast = nq.strategy_fragility_report(book, **args)
    assert fast.positions.side_flips == 84 and fast.positions.mean_net == 0
    assert [c.args[0] for c in compute.call_args_list] == ["horizon_risk"] * 4 + ["stress_interval"]
    compute.reset_mock()
    with patch.dict(os.environ, NANUQUANT_BLOOD="0"):
        slow = nq.strategy_fragility_report(book, **args)
    compute.assert_not_called()
    assert fast.trading.break_even_extra_bps == slow.trading.break_even_extra_bps
    assert fast.reverse_stress[0].interval == slow.reverse_stress[0].interval
    for a, b in zip((fast.baseline, fast.delayed, fast.without_best, fast.trading.at_extra_cost),
                    (slow.baseline, slow.delayed, slow.without_best, slow.trading.at_extra_cost)):
        np.testing.assert_allclose(a.horizons[0], b.horizons[0], rtol=1e-9, atol=1e-12)
print("Strategy fragility report, native dispatch and disabled backend passed")
# One native risk pass per distinct path, including the fixed-decision control.
def replay_factory():
    return lambda s: [0, 0] if s.drawdown < -0.04 else [0.5, -0.5]


moves = pl.DataFrame({"x": [-0.06] + [0.005] * 251, "y": [0.04] + [0.0] * 251})
with patch.object(_blood, "compute", wraps=_blood.compute) as compute:
    replay = nq.strategy_replay(moves, replay_factory, horizons=[3])
    assert replay.scenarios[0].changed_decisions == 251
    assert [c.args[0] for c in compute.call_args_list] == ["horizon_risk"] * 3
    compute.reset_mock()
    with patch.dict(os.environ, NANUQUANT_BLOOD="0"):
        fallback = nq.strategy_replay(moves, replay_factory, horizons=[3])
    compute.assert_not_called()
    assert replay.scenarios[0].feedback_return_delta == fallback.scenarios[0].feedback_return_delta
print("Strategy replay used native horizon risk for all three paths and matched fallback")
windows = [pl.Series(c["returns"]) for c in corpus["sharpe"]] + [pl.Series([0., 0.])]
for case in corpus["sharpe"] + corpus["decision_edges"]:
    sample = pl.Series(case["returns"])
    for expected in case["decisions"]:
        threshold = struct.unpack(">d", bytes.fromhex(expected["threshold_bits"]))[0]
        for comparison in ("gt", "gte"):
            row = nq.sharpe_decision(sample, threshold=threshold, comparison=comparison)
            assert row.relation == expected["relation"] and row.passed is expected[comparison]
            assert row.reason == ("zero_variance" if row.relation is None else None)
with patch.object(_blood, "compute", wraps=_blood.compute) as compute:
    counts = nq.oos_sharpe_decisions(windows)
    assert [c.args[0] for c in compute.call_args_list] == ["sharpe_relation"] * 3
    assert counts.decisions[0].method == "blood_sum"
    assert (counts.passed_count, counts.undefined_count, counts.consistency) == (1, 1, 0.25)
    extreme = pl.Series([1., -1., 2.**-60] * 60)
    assert nq.sharpe_decision(extreme).method == "exact_sum"
    assert compute.call_count == 4
    compute.reset_mock()
    with patch.dict(os.environ, NANUQUANT_BLOOD="0"):
        host = nq.oos_sharpe_decisions(windows)
        for fast, slow in zip(counts.decisions, host.decisions, strict=True):
            assert fast._replace(method=slow.method) == slow
    assert nq.oos_sharpe_decisions(windows, threshold=1, comparison="gte").passed_count == 1
    assert nq.sharpe_decision(pl.Series([0., 1.])).method == "exact_sum"
    with np.testing.assert_raises(nq.MetricsError):
        nq.sharpe_decision(windows[0], threshold=math.inf)
    compute.assert_not_called()
print("Exact Sharpe boundaries, OOS counts, native dispatch and fallback passed")
for case in corpus["stress_cases"]:
    a, b = [pl.Series(case[k], dtype=pl.Float64) for k in ("baseline", "stress")]
    opts = {k: case[k] for k in ("horizon", "confidence", "loss_budget")}
    row = nq.reverse_stress_test(a, b, **opts)
    if case["interval"] is None:
        assert row.interval is None and row.first_weight is None
    else:
        np.testing.assert_allclose(row.interval, case["interval"], atol=1e-14, rtol=0)
        assert row.first_weight == row.interval[0]
a = pl.Series([-.04] * 128)
b = pl.Series(([-.1] + [0.] * 24) * 6)
with patch.object(_blood, "compute", wraps=_blood.compute) as compute:
    fast = nq.reverse_stress_test(a, b, horizon=1, loss_budget=.085)
    assert [c.args[0] for c in compute.call_args_list] == ["stress_interval"]
    compute.reset_mock()
    with patch.dict(os.environ, NANUQUANT_BLOOD="0"):
        host = nq.reverse_stress_test(a, b, horizon=1, loss_budget=.085)
    assert fast == host
    np.testing.assert_allclose(host.interval, [15/16, 143/144], rtol=0, atol=1e-14)
    with np.testing.assert_raises(nq.MetricsError):
        nq.reverse_stress_test(a, b, horizon=1, loss_budget=-1)
    compute.assert_not_called()
print("Stress intervals, validated native dispatch and exact fallback passed")
for case in corpus["horizon_cases"]:
    series = pl.Series(case["returns"], dtype=pl.Float64)
    options = {"horizons": case["horizons"], "confidence": case["confidence"]}
    with patch.object(_blood, "compute", wraps=_blood.compute) as compute:
        accelerated = nq.horizon_risk(series, **options)
        assert [c.args[0] for c in compute.call_args_list] == ["horizon_risk"] * len(accelerated)
        compute.reset_mock()
        with patch.dict(os.environ, NANUQUANT_BLOOD="0"):
            fallback = nq.horizon_risk(series, **options)
        compute.assert_not_called()
    for native, host, expected in zip(accelerated, fallback, case["rows"], strict=True):
        for field, value in expected.items():
            for actual in [getattr(native, field), getattr(host, field)]:
                if field in {"horizon", "valid_windows", "skipped_windows", "worst_start", "worst_end"}:
                    assert type(actual) is int and actual == value
                else:
                    assert math.isclose(actual, value, rel_tol=1e-12, abs_tol=1e-25)
with patch.object(_blood, "compute", side_effect=AssertionError("unexpected dispatch")):
    with np.testing.assert_raises(nq.MetricsError):
        nq.horizon_risk(series, horizons=[1, 1])
    nq.horizon_risk(pl.Series([0.01] * 100), horizons=[50])
with np.testing.assert_raises(nq.InsufficientDataError):
    nq.horizon_risk(pl.Series([None, None], dtype=pl.Float64), horizons=[2])
with np.testing.assert_raises(nq.MetricsError):
    nq.horizon_risk(pl.Series([1e308] * 2), horizons=[2])
print("Horizon rows, native dispatch, unsupported horizons and forced fallback passed")

for case in corpus["replays"]:
    series = pl.Series(case["returns"])
    order = case["order"]
    with patch.dict(_blood._bridge._fast, report24=(invoke := Mock(wraps=fn))):
        replay = nq.path_sensitivity(series, order)
        assert invoke.call_count == 2
        with patch.dict(os.environ, NANUQUANT_BLOOD="0"):
            fallback = nq.path_sensitivity(series, order)
        assert invoke.call_count == 2
    assert list(replay.changed_metrics) == list(fallback.changed_metrics) == case["changed_metrics"]
    for side in ["before", "after"]:
        path, host = getattr(replay, side), getattr(fallback, side)
        assert path.longest_underwater == host.longest_underwater == case[side]["longest_underwater"]
        assert path.deepest == host.deepest
        expected = case[side]["deepest"]
        assert path.deepest._asdict() == dict(expected, depth=path.deepest.depth)
        assert abs(path.deepest.depth - expected["depth"]) <= 1e-12
        assert list(path.metrics) == list(host.metrics) == names
        np.testing.assert_allclose(
            list(path.metrics.values()), list(host.metrics.values()), rtol=1e-9, atol=1e-12
        )
with patch.dict(_blood._bridge._fast, report24=Mock(side_effect=AssertionError("invalid order"))):
    for invalid in corpus["invalid_orders"]:
        with np.testing.assert_raises(nq.MetricsError):
            nq.path_sensitivity(pl.Series([-0.5, 1.0] * 2), invalid)
print("Installed path replay, two fused reports, invalid orders and forced fallback passed")

with patch.dict(_blood._bridge._fast, report24=(invoke := Mock(wraps=fn))):
    with patch.object(_blood, "compute", side_effect=AssertionError("scalar dispatch")):
        result = nq.report24(x)
        invoke.assert_called_once()
        assert (
            invoke.call_args.args[0].ctypes.data == x.to_numpy().ctypes.data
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
    _blood._bridge, "report24", side_effect=AssertionError("unexpected fusion")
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
        with patch.dict(_blood._bridge._fast, report24=(invoke := Mock(wraps=fn))):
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

with patch.dict(_blood._bridge._fast, report24=(invoke := Mock(wraps=fn))):
    assert "<html" in generate_html_report(sample)
    invoke.assert_called_once()
print("Pinned Python reports matched and HTML dispatch passed")
