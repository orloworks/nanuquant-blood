"""Replay the offline SPY/QQQ rotation with a drawdown-based sizing rule."""

import importlib
import sys

import polars as pl

from strategy_fragility import example


def evaluate(nq, case):
    book = case["book"]
    first_weight = book["weights"][0][0]

    def factory():
        reduced = False

        def decide(state):
            nonlocal reduced
            if state.drawdown <= -0.01:
                reduced = True
            elif state.drawdown >= -0.005:
                reduced = False
            if state.previous is None:
                return [first_weight, -first_weight]
            spy, qqq = state.previous.asset_returns
            direction = (qqq > spy) - (qqq < spy)
            weight = direction * (0.125 if reduced else 0.5)
            return [weight, -weight]

        return decide

    return nq.strategy_replay(
        pl.DataFrame(book["assetReturns"], schema=["SPY", "QQQ"], orient="row"),
        factory,
        cost_bps=book["costBps"],
        short_borrow_bps_per_bar=book["shortBorrowBpsPerBar"],
        horizons=case["options"]["horizons"],
        scenarios=[
            nq.ExecutionScenario("One session late", delay_bars=1),
            nq.ExecutionScenario("Half fills", fill_fraction=0.5),
            nq.ExecutionScenario("One extra bp", extra_cost_bps=1),
        ],
        trace=True,
    )


def markdown(case, replay):
    dates = case["dates"]
    lines = [
        "# Strategy-aware replay",
        "",
        f"SPY and QQQ · {dates[0]} through {dates[-1]} · {len(dates)} sessions",
        "",
        "The strategy goes long the previous session’s weaker ETF and short the stronger one. "
        "It starts at 50% of equity per leg and cuts each leg to 12.5% when drawdown reaches "
        "1%. It resumes normal sizing within 0.5% of its own equity peak. Ties target cash.",
        "",
        f"The immediate-fill baseline returned {replay.baseline.risk.total_return:+.2%}. "
        "Each row uses identical execution assumptions for both columns. The fixed column "
        "keeps the baseline sizing decisions. The rerun sizes from its own equity history.",
        "",
        "| Execution | Fixed | Rerun | Rerun minus fixed | Changed decisions | First change |",
        "| --- | ---: | ---: | ---: | ---: | --- |",
    ]
    for item in replay.scenarios:
        changed = item.first_changed_bar
        date = dates[changed] if changed is not None else "None"
        lines.append(
            f"| {item.name} | {item.fixed.total_return:+.2%} | "
            f"{item.replayed.risk.total_return:+.2%} | {item.feedback_return_delta * 100:+.2f} pp "
            f"| {item.changed_decisions} | {date} |"
        )
    late = replay.scenarios[0]
    t = late.first_changed_bar
    if t is not None:
        lines.extend(["", "## First change under delayed execution", ""])
        for label, path in [("Baseline", replay.baseline), ("Delayed", late.replayed)]:
            history = [1.0] + [b.equity for b in path.bars[:t]]
            drawdown = history[-1] / max(history) - 1
            gross = sum(abs(w) for w in path.bars[t].target)
            lines.append(
                f"- {label} drawdown entering {dates[t]} was {drawdown:.2%}. "
                f"The strategy requested {gross:.0%} gross exposure."
            )
    lines += [
        "",
        "Costs are 1 bp per traded dollar and 0.1 bp per session on short exposure before "
        "the indicated shock. Half fills execute half the required change on each leg and "
        "cancel the remainder. Delayed decisions execute one session later at then-current "
        "equity. Both paths use the same historical prices. The illustration assumes fills "
        "at the decision close in the baseline, zero cash interest and no margin constraints.",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    api = importlib.import_module(
        "nanuquant_blood" if "--registry" in sys.argv else "nanuquant"
    )
    sample = example()
    print(markdown(sample, evaluate(api, sample)))
