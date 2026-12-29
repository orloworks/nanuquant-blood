from pathlib import Path
import sys, subprocess, json
import numpy as np
import polars as pl
import nanuquant as ref

sys.path.insert(0, str(Path("dist").resolve()))
import nanuquant_blood as lib

rng = np.random.default_rng(94)
x, y = rng.normal(0.001, 0.02, (2, 252)).tolist()
cases = [dict(x=x, y=b, rate=r) for b in (None, y) for r in (0, 0.03)]
node = json.loads(
    subprocess.check_output(
        ["node", "tests/integration.mjs"], input=json.dumps(cases).encode()
    )
)


def compare(a, b, key=""):
    if isinstance(b, dict):
        assert a.keys() == b.keys(), (key, a.keys() ^ b.keys())
        for name, v in b.items():
            compare(a[name], v, key + "." + name)
    elif isinstance(b, list):
        np.testing.assert_allclose(
            np.asarray(a, float),
            np.asarray(b, float),
            atol=1e-12,
            rtol=1e-9,
            err_msg=key,
        )
    elif b is None:
        assert a is None
    else:
        np.testing.assert_allclose(float(a), b, atol=1e-12, rtol=1e-9, err_msg=key)


from datetime import date

for result in (node["distribution"], lib.distribution(x)):
    compare(result, ref.distribution(pl.Series(x)))
for i, name in enumerate(["fomc_calendar", "earnings_calendar"]):
    opts = dict(start=date(2020, 1, 1), end=date(2022, 1, 1))
    if i:
        opts["symbols"] = ["aapl", "GOOG"]

    def events(module):
        return [
            [e.date.isoformat(), e.label, e.symbol, e.after_close, e.source_url]
            for e in getattr(module, name)(**opts).events
        ]

    assert events(ref) == events(lib) == node["calendars"][i]
for c, outputs in zip(cases, node["reports"], strict=True):
    b = c["y"]
    for name, out in zip(["full_metrics", "metrics_summary"], outputs, strict=True):
        expected = getattr(ref, name)(
            pl.Series(x), pl.Series(b) if b else None, risk_free_rate=c["rate"]
        )
        if name == "full_metrics":
            expected = vars(expected)
        compare(getattr(lib, name)(x, b, risk_free_rate=c["rate"]), expected, name)
        compare(out, expected, name)
assert "&lt;script&gt;" in lib.generate_html_report(x, title="<script>")
with np.testing.assert_raises(ValueError):
    lib.risk_parity([[1], [2, 3]])
gold = json.loads(subprocess.check_output([sys.executable, "worker.py", "py", "cases"]))
data = json.load(open(".work/cases.json"))


def one(name, x):
    try:
        return lib.compute(name, x)
    except lib.EmptySeriesError:
        return "EmptySeriesError"


for i, (series, row, expected) in enumerate(zip(data, node["rows"], gold, strict=True)):
    for name, w, v in zip(list(lib.operations)[:5], row, expected[5:], strict=True):
        for a in [w, one(name, series)]:
            if isinstance(v, str):
                assert a == v, (i, name, a, v)
            else:
                compare(a, v, str(i) + name)
print(len(data), "series, five metrics, both targets and report checks passed")

for i, width in enumerate([252, 2520, 100000, 2520, 2520]):
    values = np.fromfile(f".work/{i}.bin").reshape(-1, width)
    expected = np.fromfile(f".work/{i}.gold")
    np.testing.assert_allclose(
        lib.batch_metrics(values), expected, atol=1e-12, rtol=1e-9
    )
with np.testing.assert_raises(ValueError):
    lib.batch_metrics([1, 2], 3)
lib.set_config(lib.MetricsConfig(periods_per_year=52, risk_free_rate=0.04))
compare(
    lib.sharpe(x), ref.sharpe(pl.Series(x), periods_per_year=52, risk_free_rate=0.04)
)
lib.reset_config()
compare(lib.Prices([100.0, 110.0]).returns(), [0.1])
assert lib.full_metrics(x).risk_metrics["volatility"] == lib.volatility(x)
assert len(lib.monte_carlo(x, n_sims=7, return_paths=True).paths) == 7
assert len(lib.romano_wolf([x, y], n_resamples=20).p_values) == 2
assert len(lib.monte_carlo_calibration(x, train=100, test=50, n_sims=30).windows) == 3
assert lib.walk_forward_windows(20, train=10, test=10) == [[0, 10, 10, 20]]
expr = lib.MetricsNamespace(pl.col("x")).sharpe()
compare(pl.DataFrame({"x": x}).select(expr).item(), lib.sharpe(x))
print("native batch and structured APIs passed")
for module in [None, "indicators", "stats"]:
    baseline = ref if module is None else getattr(ref, module)
    port = lib if module is None else getattr(lib, module)
    assert all(hasattr(port, name) for name in baseline.__all__)
assert lib.stats.ror(x) == lib.risk_of_ruin(x)
prices = np.asarray(x) + 100
np.testing.assert_allclose(
    lib.indicators.max_drawdown(prices, 14),
    ref.indicators.max_drawdown(pl.Series(prices), 14).to_numpy(),
    atol=1e-12,
    rtol=1e-9,
    equal_nan=True,
)
