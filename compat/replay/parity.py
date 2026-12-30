"""Compare installed Python and JS packages on the same explicit permutations."""

import hashlib
import json
import math
import re
import subprocess
from pathlib import Path

import numpy as np
import polars as pl

import nanuquant as nq

ROOT = Path(__file__).resolve().parents[2]
corpus = json.loads((ROOT / "tests/fixtures/risk_diagnostics_v1.json").read_text())
spy = pl.read_parquet(ROOT / ".work/py/tests/.data_cache/SPY_max.parquet")
assert len(spy) == corpus["spy"]["rows"]
raw = spy["returns"].to_numpy().astype("<f8").tobytes()
assert hashlib.sha256(raw).hexdigest() == corpus["spy"]["returns_sha256"]
profile = corpus["profile"]
move = corpus["placements"]
data = corpus["replays"][0]["returns"]
inputs = [(case["returns"], case["order"]) for case in corpus["replays"]]
for k in range(move["count"]):
    order = list(range(len(data)))
    order.insert(move["first"] + k * move["step"], order.pop(move["source"]))
    inputs.append((data, order))

# The working directory selects the installed consumer package, including for
# an independent host-only check outside the Blood source tree.
javascript = """
const {pathSensitivity} = require('nanuquant-ts');
const cases = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
process.stdout.write(JSON.stringify(cases.map(([r, order]) => pathSensitivity(r, order, {horizons: r.length >= 21 ? [1, 5, 10, 21] : [1, 2]}))));
"""
results = json.loads(
    subprocess.check_output(
        ["node", "-e", javascript], input=json.dumps(inputs), text=True
    )
)


def camel(name):
    return (
        "varMetric" if name == "var" else re.sub(r"_(.)", lambda m: m[1].upper(), name)
    )


def compare(actual, expected):
    assert list(expected) == [camel(k) for k in actual]
    np.testing.assert_allclose(
        list(actual.values()),
        list(expected.values()),
        rtol=profile["rtol"],
        atol=profile["atol"],
    )


for i, ((values, order), js) in enumerate(zip(inputs, results, strict=True)):
    horizons = [1, 5, 10, 21] if len(values) >= 21 else [1, 2]
    py = nq.path_sensitivity(pl.Series(values), order, horizons=horizons)
    assert [camel(k) for k in py.changed_metrics] == js["changedMetrics"]
    for side in ("before", "after"):
        path = getattr(py, side)
        assert list(path.metrics) == profile["metrics"]
        compare(path.metrics, js[side]["metrics"])
        for row, js_row in zip(path.horizons, js[side]["horizons"], strict=True):
            compare(row._asdict(), js_row)
            for field in [
                "horizon",
                "valid_windows",
                "skipped_windows",
                "worst_start",
                "worst_end",
            ]:
                assert getattr(row, field) == js_row[camel(field)]
        assert path.longest_underwater == js[side]["longestUnderwater"]
        episode = {camel(k): v for k, v in path.deepest._asdict().items()}
        expected = js[side]["deepest"]
        assert abs(episode.pop("depth") - expected.pop("depth")) <= profile["atol"]
        assert episode == expected
    k = i - len(corpus["replays"])
    if k >= 0:
        duration = move["initial_recovery"] + k * move["step"]
        assert not py.changed_metrics
        assert (
            py.after.deepest.recovery_periods == py.after.longest_underwater == duration
        )
print(
    f"Installed Python and JS reports, episodes and horizons matched on {len(inputs)} replays"
)

# Compare the selected move and coverage exactly. Require each package's
# comparison to match a fresh public replay of its own winning order.
javascript = """
const assert = require('node:assert/strict');
const {counterexampleSearch, pathSensitivity} = require('nanuquant-ts');
const [inputs, cases] = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
process.stdout.write(JSON.stringify(cases.map(c => {
  const x = inputs[c.replay].returns;
  const horizons = x.length >= 10 ? [10, 1] : [2, 1];
  const result = counterexampleSearch(x, {horizons, moveIndex: c.move_index ?? undefined, maxCandidates: c.budget});
  const {comparison, ...counts} = result;
  assert.deepEqual(comparison, result.order ? pathSensitivity(x, result.order, {horizons}) : null);
  return counts;
})));
"""
cases = corpus["search_cases"]
results = json.loads(
    subprocess.check_output(
        ["node", "-e", javascript],
        input=json.dumps([corpus["replays"], cases]),
        text=True,
    )
)
for case, js in zip(cases, results, strict=True):
    x = pl.Series(corpus["replays"][case["replay"]]["returns"])
    horizons = [10, 1] if len(x) >= 10 else [2, 1]
    result = nq.counterexample_search(
        x,
        horizons=horizons,
        max_candidates=case["budget"],
        move_index=case["move_index"],
    )
    fields = {camel(k): v for k, v in result._asdict().items() if k != "comparison"}
    assert json.loads(json.dumps(fields)) == js
    assert result.status == case["status"] and result.accepted == case["accepted"]
    if case["destination"] is None:
        assert result.move is result.order is result.comparison is None
    else:
        assert result.move == (case["source"], case["destination"])
        assert result.comparison == nq.path_sensitivity(
            x, result.order, horizons=horizons
        )
        assert result.comparison.after.longest_underwater == case["longest"]
        assert not result.comparison.changed_metrics
print(
    f"Installed Python and JS matched on {len(cases)} searches and replayed each winner"
)

# Slice years before constructing windows. No sample straddles New Year's Day.
historical = corpus["spy"]
samples = [historical["stress"], *historical["baselines"]]
years = [
    spy.filter(pl.col("Date").dt.year() == sample["year"])["returns"]
    for sample in samples
]
javascript = """
const {horizonRisk} = require('nanuquant-ts');
const {returns, horizon, confidence} = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
process.stdout.write(JSON.stringify(returns.map(data => horizonRisk(data, {horizons: [horizon], confidence})[0])));
"""
request = {
    "returns": [data.to_list() for data in years],
    "horizon": historical["horizon"],
    "confidence": historical["confidence"],
}
results = json.loads(
    subprocess.check_output(
        ["node", "-e", javascript], input=json.dumps(request), text=True
    )
)
for sample, data, js in zip(samples, years, results, strict=True):
    (row,) = nq.horizon_risk(
        data, horizons=[request["horizon"]], confidence=request["confidence"]
    )
    compare(row._asdict(), js)
    assert row.valid_windows == sample["windows"] and row.skipped_windows == 0
    target = (
        historical["baselines"][0]["endpoint_es"][1]
        if sample is historical["stress"]
        else sample["endpoint_es"][0]
    )
    assert abs(row.expected_shortfall - target) <= profile["atol"]
print(
    "Installed Python and JS ten-period ES matched independent SPY endpoints for four years"
)

# Compare each offset by original start, including all three historical
# thresholds. Evaluate ES independently by consuming the worst mass directly.
javascript = """
const {reverseStressTest} = require('nanuquant-ts');
const {returns, horizon, confidence, lossBudget} = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
process.stdout.write(JSON.stringify(returns.slice(1).map(base =>
  reverseStressTest(base, returns[0], {horizon, confidence, lossBudget, offsets: true}))));
"""
request["lossBudget"] = historical["budget"]
results = json.loads(
    subprocess.check_output(
        ["node", "-e", javascript], input=json.dumps(request), text=True
    )
)


def check_stress_row(py, js, case):
    assert tuple(js["interval"]) == py.interval
    assert js["firstWeight"] == py.first_weight == py.interval[0]
    assert (js["baselineWindows"], js["stressWindows"]) == (
        py.baseline_windows,
        py.stress_windows,
    )
    assert (
        js["baselineSkipped"]
        == py.baseline_skipped
        == js["stressSkipped"]
        == py.stress_skipped
        == 0
    )
    np.testing.assert_allclose(py.interval, case["interval"], rtol=0, atol=1e-12)
    for es in ([py.baseline_es, py.stress_es], [js["baselineEs"], js["stressEs"]]):
        np.testing.assert_allclose(es, case["endpoint_es"], rtol=0, atol=1e-12)


def independent_losses(series):
    data = series.to_list()
    h = request["horizon"]
    return [
        1 - math.prod(1 + r for r in data[i : i + h]) for i in range(len(data) - h + 1)
    ]


def check_tail(x, y, row):
    pooled = sorted(
        [(loss, False) for loss in x] + [(loss, True) for loss in y], reverse=True
    )
    lo, hi = row.interval
    for w in [i / 100 for i in range(101)] + [lo - 1e-8, lo, lo + 1e-8, hi - 1e-8]:
        remaining, loss = 1 - request["confidence"], 0.0
        for value, is_stress in pooled:
            weight = w / len(y) if is_stress else (1 - w) / len(x)
            take = min(remaining, weight)
            loss += take * value
            remaining -= take
            if remaining <= 0:
                break
        es = loss / (1 - request["confidence"])
        if w == lo:
            assert abs(es - request["lossBudget"]) < 1e-12
        else:
            assert (es >= request["lossBudget"]) == (lo <= w <= hi)


for case, base, js in zip(samples[1:], years[1:], results, strict=True):
    result = nq.reverse_stress_test(
        base,
        years[0],
        horizon=request["horizon"],
        loss_budget=request["lossBudget"],
        confidence=request["confidence"],
        offsets=True,
    )
    check_stress_row(result, js, case)
    assert tuple(js["offsetRange"]) == result.offset_range
    x, y = independent_losses(base), independent_losses(years[0])
    check_tail(x, y, result)
    for part, item, expected in zip(
        result.offsets, js["offsets"], case["offsets"], strict=True
    ):
        check_stress_row(part, item, expected)
        assert part.offset == item["offset"] == expected["offset"]
        assert part.baseline_windows == expected["baseline_windows"]
        assert part.stress_windows == expected["stress_windows"]
        check_tail(
            x[part.offset :: result.horizon], y[part.offset :: result.horizon], part
        )
print(
    "Installed reverse stress matched three SPY mixtures, 30 offsets and independent tail grids"
)

# Compare actual windows, including the 132-day balance and a constant sample.
# Execution methods can differ. All count, comparison and convention fields must match.
windows = [c["returns"] for c in corpus["sharpe"] + corpus["decision_edges"]]
windows += [years[0].to_list(), [1.0, -1.0, 2.0**-60] * 60]
rules = [(t, rule) for t in (-1.0, 0.0, 1.0) for rule in ("gt", "gte")]
javascript = """
const {oosSharpeDecisions} = require('nanuquant-ts');
const [windows, rules] = JSON.parse(require('node:fs').readFileSync(0,'utf8'));
const rows = rules.map(([threshold,comparison]) =>
  oosSharpeDecisions(windows,{threshold,comparison}));
process.stdout.write(JSON.stringify(rows));
"""
results = json.loads(
    subprocess.check_output(
        ["node", "-e", javascript], input=json.dumps([windows, rules]), text=True
    )
)
for (threshold, comparison), js in zip(rules, results, strict=True):
    py = nq.oos_sharpe_decisions(
        [pl.Series(x) for x in windows], threshold=threshold, comparison=comparison
    )
    for a, b in zip(py.decisions, js["decisions"], strict=True):
        for key, value in a._asdict().items():
            if key != "method":
                assert b[camel(key)] == value, (key, a, b)
    assert py.total == js["total"] == len(windows)
    assert (
        py.passed_count
        == js["passedCount"]
        == sum(d.passed is True for d in py.decisions)
    )
    assert py.undefined_count == js["undefinedCount"] == 2
    assert py.consistency == js["consistency"] == py.passed_count / py.total
print("Exact Sharpe decisions and counts matched on 14 windows and six rules")
