"""Reproduce a signed, daily rebalanced example with the offline price cache."""

import hashlib
import importlib
import sys

import polars as pl

from history import CACHE, DIGESTS


def history(ticker):
    frame = pl.read_parquet(CACHE / f"{ticker}_max.parquet")
    raw = frame["returns"].to_numpy().astype("<f8").tobytes()
    if hashlib.sha256(raw).hexdigest() != DIGESTS[ticker]:
        raise ValueError(f"Unexpected {ticker} history")
    return frame.select("Date", pl.col("returns").alias(ticker))


def example():
    prices = history("SPY").join(history("QQQ"), on="Date", validate="1:1").sort("Date")

    # One signal observation before each 252-session block. Start each book flat.
    def targets(block):
        returns = block.drop("Date")
        side = (returns["QQQ"] - returns["SPY"]).sign().shift(1) * 0.5
        return {
            "weights": list(zip(side[1:], -side[1:], strict=True)),
            "assetReturns": returns.slice(1).rows(),
            "costBps": 1,
            "shortBorrowBpsPerBar": 0.1,
        }

    return {
        "dates": [str(x.date()) for x in prices["Date"].tail(252)],
        "book": targets(prices.tail(253)),
        "stress": targets(prices.slice(len(prices) - 505, 253)),
        "options": {
            "horizons": [1, 5, 10, 21],
            "dailySearchBudget": 5,
            "lossBudget": 0.02,
        },
    }


def evaluate(nq, case):
    def book(data):
        def frame(key):
            return pl.DataFrame(data[key], schema=["SPY", "QQQ"], orient="row")

        return nq.StrategyPositions(
            frame("weights"),
            frame("assetReturns"),
            data["costBps"],
            data["shortBorrowBpsPerBar"],
        )

    options = case["options"]
    past = nq.strategy_fragility_report(book(case["stress"]), horizons=[1])
    return nq.strategy_fragility_report(
        book(case["book"]),
        horizons=options["horizons"],
        daily_search_budget=options["dailySearchBudget"],
        loss_budget=options["lossBudget"],
        stress_returns=pl.Series(past.net_returns),
    )


def markdown(case, report):
    dates = case["dates"]
    p, t = report.positions, report.trading
    lines = [
        "# Strategy Fragility Report",
        "",
        f"SPY and QQQ · {dates[0]} through {dates[-1]} · {len(dates)} sessions",
        "",
        "Each close, put 50% of NAV long the weaker ETF and 50% short the stronger ETF "
        "for the following session. Stay flat on ties. The baseline assumes an immediate "
        "close fill, 1 bp per traded dollar and 0.1 bp per session on short exposure.",
        "",
        f"Mean gross exposure was {p.mean_gross:.0%} and mean net exposure was {p.mean_net:.0%}. "
        f"The two legs reversed direction {p.side_flips} times in total. The book traded "
        f"{t.total_traded_notional:.2f} times NAV. An additional "
        f"{t.break_even_extra_bps:.3f} bp per traded dollar would erase the compounded gain.",
        "",
        "| Scenario | Return | Max drawdown | Longest underwater | 10-session ES (95%) |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for name, path in [
        ("Baseline", report.baseline),
        (
            "Set the " + dates[report.best_bars[0]] + " return to zero",
            report.without_best,
        ),
        ("Add 1 bp per traded dollar", t.at_extra_cost),
        ("Delay targets one session", report.delayed),
    ]:
        es = next(r.expected_shortfall for r in path.horizons if r.horizon == 10)
        lines.append(
            f"| {name} | {path.total_return:+.2%} | {path.deepest.depth:.2%} "
            f"| {path.longest_underwater} sessions | {es:.2%} |"
        )
    lines += [
        "",
        "## Mixing in the previous 252 sessions",
        "",
        "| Horizon | Baseline ES | Prior ES | Mixture weights reaching 2% ES |",
        "| --- | ---: | ---: | --- |",
    ]
    for row in report.reverse_stress:
        reach = (
            "None"
            if row.interval is None
            else f"{row.interval[0]:.2%} to {row.interval[1]:.2%}"
        )
        lines.append(
            f"| {row.horizon} | {row.baseline_es:.2%} | {row.stress_es:.2%} | {reach} |"
        )
    search = report.daily_search
    if search.comparison:
        start, end = search.move
        lines += [
            "",
            "## Reordering the same P&L",
            "",
            f"Moving the return on {dates[start]} to the slot for {dates[end]} raises the longest "
            f"underwater spell from {report.baseline.longest_underwater} to "
            f"{search.comparison.after.longest_underwater} sessions. The 24 daily metrics stay "
            f"within replay tolerance. The search tried {search.attempts} placements.",
        ]
    lines += [
        "",
        "This historical illustration assumes liquid fills, zero cash interest and no margin "
        "constraints. Only the target delay recalculates trading. The cost shock holds turnover "
        "fixed. Mixture weights describe historical windows and carry no forecast probability.",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    api = importlib.import_module(
        "nanuquant_blood" if "--registry" in sys.argv else "nanuquant"
    )
    sample = example()
    print(markdown(sample, evaluate(api, sample)))
