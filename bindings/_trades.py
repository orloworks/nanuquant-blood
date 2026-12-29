"""Convert dated Polars rows to Blood ledger records."""

from __future__ import annotations

from bisect import bisect_right
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from math import isfinite
import polars as pl
from . import compute, EmptySeriesError


class MissingColumnError(ValueError):
    pass


class InvalidPriceError(ValueError):
    pass


class InvalidDirectionError(ValueError):
    pass


class InvalidTradeTimesError(ValueError):
    pass


@dataclass
class TradeResult:
    returns: pl.Series
    dates: pl.Series | None
    n_trades: int
    n_winning: int
    n_losing: int
    total_fees: float
    aggregation: str
    periods_per_year: int
    has_mtm: bool
    warnings: list[str]


def validate_trade_dataframe(df, require_exit=False):
    if df.is_empty():
        raise EmptySeriesError()
    for k in ["entry_time", "entry_price"] + (
        ["exit_time", "exit_price"] if require_exit else []
    ):
        if k not in df:
            raise MissingColumnError(k)
    for row in df.iter_rows(named=True):
        for k in ("entry_price", "exit_price"):
            v = row.get(k)
            if v is None and k == "exit_price":
                continue
            if v is None or not isfinite(v) or v <= 0:
                raise InvalidPriceError(f"{k} must be positive")
        if row.get("direction", "long") not in ("long", "short"):
            raise InvalidDirectionError("invalid direction")


def validate_trade_times(df):
    for row in df.iter_rows(named=True):
        if row.get("exit_time") is not None and row["exit_time"] <= row["entry_time"]:
            raise InvalidTradeTimesError("exit_time must follow entry_time")


def _day(d):
    return d.date() if isinstance(d, datetime) else d


def _qty(row):
    v = row.get("quantity", 1.0)
    if not isfinite(v) or v <= 0:
        raise ValueError("quantity must be positive")
    return v if row.get("direction", "long") == "long" else -v


def calculate_single_trade_return(
    entry_price, exit_price, direction="long", fees=0.0, quantity=1.0, method="simple"
):
    if entry_price <= 0:
        raise InvalidPriceError("entry_price must be positive")
    if exit_price <= 0:
        raise InvalidPriceError("exit_price must be positive")
    if direction not in ("long", "short"):
        raise InvalidDirectionError(direction)
    if method not in ("log", "simple"):
        raise ValueError("invalid return method")
    return compute(
        "calculate_single_trade_return",
        [entry_price, exit_price],
        param=_qty(dict(quantity=quantity, direction=direction)),
        periods=1 if method == "log" else 252,
        rate=fees,
    )


class _PriceBook:
    def __init__(self, prices, has_symbol):
        self.days = defaultdict(list)
        self.values = defaultdict(list)
        self.dates = defaultdict(set)
        if prices is None:
            return
        for k in ["date", "close"] + (["symbol"] if has_symbol else []):
            if k not in prices:
                raise MissingColumnError(k)
        for row in prices.sort("date").iter_rows(named=True):
            d = _day(row["date"])
            if d is None:
                continue
            s = row["symbol"] if has_symbol else None
            self.dates[s].add(d)
            if row["close"] is not None and isfinite(row["close"]):
                self.days[s].append(d)
                self.values[s].append(row["close"])

    def at_or_before(self, d, s):
        i = bisect_right(self.days[s], d)
        return self.values[s][i - 1] if i else None


_build_price_lookup = _PriceBook


def build_equity_curve(trades, initial_capital, prices=None):
    if trades.is_empty():
        return pl.DataFrame(
            schema={
                "date": pl.Date,
                "cash": pl.Float64,
                "position_value": pl.Float64,
                "nav": pl.Float64,
                "daily_return": pl.Float64,
            }
        )
    validate_trade_dataframe(trades)
    validate_trade_times(trades)
    book = _PriceBook(prices, "symbol" in trades)
    feed = set()
    starts, ends = defaultdict(list), defaultdict(list)
    for i, row in enumerate(trades.iter_rows(named=True)):
        feed.update(book.dates[row.get("symbol")])
        starts[_day(row["entry_time"])].append((i, row))
        if row.get("exit_time") is not None and row.get("exit_price") is not None:
            ends[_day(row["exit_time"])].append((i, row))
    event_days = set(starts) | set(ends)
    lo, hi = min(event_days), max(event_days)
    if len(trades) > sum(map(len, ends.values())) and feed:
        hi = max(hi, max(feed))
    days = (
        sorted(event_days | {d for d in feed if lo <= d <= hi})
        if prices is not None
        else pl.date_range(lo, hi, eager=True).to_list()
    )
    active = {}
    records = []
    for d in days:
        for i, row in starts[d]:
            active[i] = row
            records.extend((1, _qty(row), row["entry_price"], row.get("fees", 0.0)))
        for i, row in ends[d]:
            del active[i]
            records.extend((2, _qty(row), row["exit_price"], row.get("fees", 0.0)))
        for row in active.values():
            mark = book.at_or_before(d, row.get("symbol"))
            records.extend(
                (3, _qty(row), row["entry_price"] if mark is None else mark, 0)
            )
        records.extend((0, 0, 0, 0))
    data = compute(274, records, param=initial_capital)
    return pl.DataFrame(
        {
            "date": days,
            **{
                name: data[j::4]
                for j, name in enumerate(
                    ("cash", "position_value", "nav", "daily_return")
                )
            },
        }
    )


def build_equity_curve_no_mtm(trades, initial_capital):
    return build_equity_curve(trades, initial_capital)


def trades_to_returns(
    trades,
    prices=None,
    aggregation="trade",
    initial_capital=None,
    method="simple",
    include_fees=True,
    fill_gaps=True,
    trades_per_year=None,
):
    validate_trade_dataframe(trades)
    validate_trade_times(trades)
    if aggregation not in ("trade", "equity", "D", "W", "M"):
        raise ValueError("invalid aggregation")
    if method not in ("simple", "log"):
        raise ValueError("invalid method")
    if aggregation == "equity" and initial_capital is None:
        raise ValueError("initial_capital is required")
    if not include_fees:
        trades = trades.with_columns(pl.lit(0.0).alias("fees"))
    closed = [
        r
        for r in trades.iter_rows(named=True)
        if r.get("exit_price") is not None and r.get("exit_time") is not None
    ]
    fees = [r.get("fees", 0.0) for r in closed]
    records = [
        [r["entry_price"], r["exit_price"], _qty(r), f] for r, f in zip(closed, fees)
    ]
    values = (
        compute("trades_to_returns", records, param=int(method == "log"))
        if records
        else []
    )
    wins, losses, total = compute(275, values, fees) if values else (0, 0, 0.0)
    dates = [r["exit_time"] for r in closed]
    warnings = []
    equity = aggregation != "trade" and initial_capital is not None
    if equity:
        frame = build_equity_curve(trades, initial_capital, prices)
        dates = frame["date"].to_list()
        values = frame["daily_return"].to_list()
        if prices is None:
            warnings.append("Intra-trade volatility not captured without market prices")
    if aggregation == "trade":
        periods = trades_per_year or 252
        if not closed:
            warnings.append("No closed trades found")
        elif not trades_per_year:
            warnings.append(
                "Using default periods_per_year=252 for trade-level returns"
            )
    else:
        periods = (
            365
            if (
                equity
                and (
                    prices is None
                    or sum(d.weekday() >= 5 for d in dates) * 7 >= len(dates)
                )
            )
            or (not equity and fill_gaps)
            else 252
        )
        if aggregation in ("W", "M") or (not equity and dates):
            freq = {"D": "1d", "W": "1w", "M": "1mo"}[aggregation]
            periods = {"W": 52, "M": 12}.get(aggregation, periods)
            groups = defaultdict(list)
            for d, v in zip(
                pl.Series([_day(d) for d in dates], dtype=pl.Date).dt.truncate(freq),
                values,
            ):
                groups[d].append(v)
            dates = sorted(groups)
            if fill_gaps and dates:
                dates = pl.date_range(
                    dates[0], dates[-1], interval=freq, eager=True
                ).to_list()
            values = [compute("comp", groups[d]) if groups[d] else 0.0 for d in dates]
    return TradeResult(
        pl.Series("returns", values, dtype=pl.Float64),
        pl.Series("date", dates) if dates else None,
        len(closed),
        int(wins),
        int(losses),
        total,
        aggregation,
        periods,
        equity and prices is not None,
        warnings,
    )
