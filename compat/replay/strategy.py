"""Match the entire installed strategy report across native, WASM and host paths."""

import importlib
import json
import math
import os
import re
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import polars as pl

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiments"))
historical = importlib.import_module("strategy_fragility")
adaptive = importlib.import_module("strategy_replay")

registry = "--registry" in sys.argv
nq = importlib.import_module("nanuquant_blood" if registry else "nanuquant")
js_package = "nanuquant-blood-ts" if registry else "nanuquant-ts"
fixture = json.loads((ROOT / "tests/fixtures/strategy_fragility_v1.json").read_text())


def compare(a, b, path="report"):
    if hasattr(a, "_asdict"):
        a = a._asdict()
    if isinstance(a, dict):
        fields = {
            "varMetric" if k == "var" else re.sub(r"_(.)", lambda m: m[1].upper(), k): v
            for k, v in a.items()
        }
        assert fields.keys() == b.keys(), path
        for k, v in fields.items():
            compare(v, b[k], f"{path}.{k}")
    elif isinstance(a, tuple):
        for i, (v, w) in enumerate(zip(a, b, strict=True)):
            compare(v, w, f"{path}[{i}]")
    elif isinstance(a, float):
        assert math.isfinite(a) and abs(a - b) <= 1e-12 + 1e-9 * abs(a), (path, a, b)
    else:
        assert a == b, (path, a, b)


def replay_case():
    def stop_factory():
        stopped = False

        def decide(state):
            nonlocal stopped
            stopped |= state.drawdown <= test["stopDrawdown"]
            return [0, 0] if stopped else test["target"]

        return decide

    def scenario(c):
        fill = c.get("fillFraction", 1)
        if isinstance(fill, list):
            fill = pl.DataFrame(fill, orient="row")
        return nq.ExecutionScenario(
            c["name"], c.get("delayBars", 0), c.get("extraCostBps", 0), fill
        )

    return nq.strategy_replay(
        pl.DataFrame(test["assetReturns"], orient="row"),
        stop_factory,
        horizons=test["horizons"],
        initial_equity=test["initialEquity"],
        scenarios=[scenario(c) for c in test["scenarios"]],
        trace=True,
    )


def run():
    c, o, f = fixture["positions"], fixture["options"], fixture["fills"]
    targets = nq.StrategyPositions(
        pl.DataFrame(c["weights"] * 42, orient="row", strict=False),
        pl.DataFrame(c["assetReturns"] * 42, orient="row"),
        c["costBps"],
        c["shortBorrowBpsPerBar"],
    )
    book = nq.strategy_fragility_report(
        targets,
        horizons=o["horizons"],
        confidence=o["confidence"],
        extra_cost_bps=o["extraCostBps"],
        stress_returns=pl.Series(o["stressReturns"] * 40),
        loss_budget=o["lossBudget"],
    )
    fills = nq.strategy_fragility_report(
        pl.Series(f["netReturns"]),
        horizons=[1, 2],
        traded_notional=pl.Series(f["tradedNotional"]),
        extra_cost_bps=f["extraCostBps"],
    )
    daily = nq.strategy_fragility_report(sample, horizons=[10], daily_search_budget=5)
    assert book.baseline.total_return > 0 > book.trading.at_extra_cost.total_return
    assert fills.trading.total_traded_notional == 10
    assert daily.daily_search.move == (165, 166)
    assert daily.baseline.longest_underwater == 143
    assert daily.daily_search.comparison.after.longest_underwater == 185
    pair = historical.evaluate(nq, rotation)
    assert pair.positions.side_flips == 276 and pair.positions.mean_net == 0
    assert 0 < pair.trading.at_extra_cost.total_return < pair.baseline.total_return
    assert pair.delayed.total_return < 0 and pair.daily_search.move == (213, 214)
    assert (
        historical.markdown(rotation, pair) + "\n"
        == (ROOT / "docs/strategy-fragility-example.md").read_text()
    )
    feedback = adaptive.evaluate(nq, rotation)
    assert (
        adaptive.markdown(rotation, feedback) + "\n"
        == (ROOT / "docs/strategy-replay-example.md").read_text()
    )
    return book, fills, daily, pair, feedback, replay_case()


test = json.loads((ROOT / "tests/fixtures/strategy_replay_v1.json").read_text())
rotation = historical.example()
spy = pl.read_parquet(ROOT / ".work/py/tests/.data_cache/SPY_max.parquet")
sample = spy["returns"].slice(len(spy) % 252, 252)
javascript = """
if (process.argv[2] === "off") globalThis.WebAssembly = undefined;
const {strategyFragilityReport: report, strategyReplay} = require(process.argv[1]);
const [{positions: c, options: o, fills: f}, sample, rotation, test] =
  JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
const repeat = rows => Array(42).fill(rows).flat();
const book = report({...c, weights: repeat(c.weights), assetReturns: repeat(c.assetReturns)},
                    {...o, stressReturns: Array(40).fill(o.stressReturns).flat()});
const fills = report(f.netReturns, {horizons: [1,2], tradedNotional: f.tradedNotional,
                                    extraCostBps: f.extraCostBps});
const daily = report(sample, {horizons: [10], dailySearchBudget: 5});
const stressReturns = report(rotation.stress, {horizons:[1]}).netReturns;
const pair = report(rotation.book, {...rotation.options, stressReturns});
const feedback = strategyReplay(rotation.book.assetReturns, () => {
  let reduced = false;
  return s => {
    if (s.drawdown <= -0.01) reduced = true;
    else if (s.drawdown >= -0.005) reduced = false;
    if (!s.previous) return rotation.book.weights[0];
    const [spy, qqq] = s.previous.assetReturns;
    const weight = Math.sign(qqq - spy) * (reduced ? 0.125 : 0.5);
    return [weight, -weight];
  };
}, {
  horizons: rotation.options.horizons, costBps: rotation.book.costBps,
  shortBorrowBpsPerBar: rotation.book.shortBorrowBpsPerBar, trace: true,
  scenarios: [{name:'One session late', delayBars:1},
              {name:'Half fills', fillFraction:0.5}, {name:'One extra bp', extraCostBps:1}],
});
const stop = strategyReplay(test.assetReturns, () => {
  let stopped = false;
  return s => {
    stopped ||= s.drawdown <= test.stopDrawdown;
    return stopped ? [0,0] : test.target;
  };
}, {...test, trace:true});
process.stdout.write(JSON.stringify([book, fills, daily, pair, feedback, stop]));
"""
for mode in ("on", "off"):
    with patch.dict(os.environ, NANUQUANT_BLOOD="1" if mode == "on" else "0"):
        py = run()
    js = json.loads(
        subprocess.check_output(
            ["node", "-e", javascript, js_package, mode],
            input=json.dumps([fixture, sample.to_list(), rotation, test]),
            text=True,
        )
    )
    if mode == "on":
        reference = js
    compare(py, js)
    compare(py, reference)
print("Installed fragility reports, decisions and fills matched with Blood on and off")
