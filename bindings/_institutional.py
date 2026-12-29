"""Marshalling for the Blood execution, risk and statistical routines."""

from typing import NamedTuple
from . import compute


class ImplementationShortfallResult(NamedTuple):
    total_shortfall: float
    delay_cost: float
    trading_cost: float
    opportunity_cost: float
    shortfall_bps: float
    realized_pnl: float
    paper_pnl: float


def implementation_shortfall(
    decision_price,
    execution_prices,
    quantities,
    side=1,
    arrival_price=None,
    end_price=None,
    unfilled_quantity=0.0,
):
    if len(execution_prices) != len(quantities):
        raise ValueError("execution_prices and quantities must have same length")
    if not len(quantities):
        return ImplementationShortfallResult(*([0.0] * 7))
    if decision_price <= 0:
        raise ValueError("decision_price must be positive")
    arrival = execution_prices[0] if arrival_price is None else arrival_price
    end = execution_prices[-1] if end_price is None else end_price
    meta = [decision_price, side, arrival, end, unfilled_quantity]
    return ImplementationShortfallResult(
        *compute(265, execution_prices, [*quantities, *meta])
    )


def market_impact_estimate(
    trade_volume, avg_daily_volume, volatility, impact_coefficient=0.1, exponent=0.5
):
    if trade_volume < 0:
        raise ValueError("trade_volume must be non-negative")
    if avg_daily_volume <= 0:
        raise ValueError("avg_daily_volume must be positive")
    if volatility < 0:
        raise ValueError("volatility must be non-negative")
    return compute(
        261, [trade_volume, avg_daily_volume, volatility, impact_coefficient, exponent]
    )


def execution_vwap(execution_prices, quantities):
    return compute(263, execution_prices, quantities)


def spread_cost(bid, ask, mid=None):
    n = max((len(v) for v in (bid, ask, mid) if hasattr(v, "__len__")), default=1)

    def vector(v):
        if not hasattr(v, "__len__"):
            return [v] * n
        if len(v) != n:
            raise ValueError("mismatched prices")
        return list(v)

    return compute(262, vector(bid), vector(ask) + ([] if mid is None else vector(mid)))


def vwap_slippage(execution_prices, quantities, benchmark_vwap, side=1):
    return compute(264, execution_prices, quantities, param=benchmark_vwap, rate=side)


def _autocorrelation(returns, lag=1):
    return compute(266, returns, param=lag)


import numpy as np
import polars as pl


class LedoitWolfResult(NamedTuple):
    covariance: np.ndarray
    shrinkage_intensity: float
    sample_covariance: np.ndarray


class MCRResult(NamedTuple):
    mcr: list[float]
    pcr: list[float]
    total_risk: float
    asset_names: list[str]


class AbsorptionRatioResult(NamedTuple):
    absorption_ratio: float
    n_components: int
    total_assets: int
    eigenvalues: list[float]


def _complete(frame):
    if frame.is_empty():
        raise ValueError("Returns matrix is empty")
    x = frame.to_numpy().astype(float, copy=False)
    return x[np.isfinite(x).all(axis=1)]


def _weights(frame, weights):
    if len(weights) != frame.width:
        raise ValueError("Weight count must match asset count")
    if not np.isfinite(weights).all():
        raise ValueError("Weights must be finite")
    return list(weights)


def holdings_returns(returns_matrix, weights):
    w = _weights(returns_matrix, weights)
    x = returns_matrix.to_numpy().astype(float, copy=False).T
    values = compute("holdings_returns", x, w) if x.shape[1] else []
    return pl.Series("holdings_returns", values, dtype=pl.Float64)


def marginal_contribution_to_risk(returns_matrix, weights):
    w = _weights(returns_matrix, weights)
    packed = compute("marginal_contribution_to_risk", _complete(returns_matrix).T, w)
    return MCRResult(
        packed[: len(w)], packed[len(w) : -1], packed[-1], returns_matrix.columns
    )


def ledoit_wolf_covariance(returns_matrix):
    n = returns_matrix.width
    data = compute(267, _complete(returns_matrix))
    sample, shrunk = np.asarray(data[:-1]).reshape(2, n, n)
    return LedoitWolfResult(shrunk, data[-1], sample)


def correlation_from_covariance(covariance):
    mat = np.asarray(covariance, dtype=float)
    return np.asarray(compute(268, mat)).reshape(mat.shape)


def portfolio_volatility(
    returns_matrix,
    weights,
    *,
    use_shrinkage=False,
    annualize=True,
    periods_per_year=252,
):
    w = _weights(returns_matrix, weights)
    cov = (
        ledoit_wolf_covariance(returns_matrix).covariance
        if use_shrinkage
        else compute("sample_cov_matrix", _complete(returns_matrix))
    )
    return compute(269, cov, w, periods=periods_per_year if annualize else 1)


def absorption_ratio(returns_matrix, n_components=None, *, fraction=0.2):
    x = _complete(returns_matrix)
    n = returns_matrix.width
    if n < 2:
        raise ValueError("At least 2 assets required for absorption ratio")
    if len(x) < n:
        raise ValueError("Need at least as many complete observations as assets")
    k = min(n, n_components if n_components is not None else max(1, int(fraction * n)))
    data = compute(271, compute("sample_cov_matrix", x), rate=k)
    return AbsorptionRatioResult(data[-1], k, n, data[:-1])


def lower_tail_dependence(returns1, returns2, threshold_quantile=0.05):
    if not 0 < threshold_quantile < 0.5:
        raise ValueError("threshold_quantile must be between 0 and 0.5")
    if len(returns1) != len(returns2):
        raise ValueError("series must have the same length")
    a, b = np.asarray(returns1, dtype=float), np.asarray(returns2, dtype=float)
    mask = np.isfinite(a) & np.isfinite(b)
    a, b = a[mask], b[mask]
    if not len(a):
        return 0.0
    return compute(
        270,
        a,
        b,
        param=compute("quantile", a, param=threshold_quantile),
        rate=compute("quantile", b, param=threshold_quantile),
    )


class ARCHTestResult(NamedTuple):
    statistic: float
    p_value: float
    lags: int
    has_arch_effects: bool


class GARCHResult(NamedTuple):
    omega: float
    alpha: float
    beta: float
    conditional_volatility: pl.Series
    long_run_variance: float
    persistence: float
    forecast: float
    method: str


def _observations(returns):
    x = np.asarray(returns, dtype=float)
    return x[np.isfinite(x)]


def arch_effect_test(returns, lags=12):
    statistic, p = compute(273, _observations(returns), param=lags)
    return ARCHTestResult(statistic, p, lags, p < 0.05)


def garch_volatility(returns, p=1, q=1, *, forecast_horizon=1):
    import warnings

    if p != 1 or q != 1:
        raise ValueError("Only GARCH(1,1) is supported")
    result = compute(272, _observations(returns), param=forecast_horizon)
    warnings.warn(
        "garch_volatility uses variance targeting. Parameters are fixed, not estimated.",
        UserWarning,
        stacklevel=2,
    )
    return GARCHResult(
        result[-3],
        0.1,
        0.85,
        pl.Series("conditional_volatility", result[:-3]),
        result[-2],
        0.95,
        result[-1],
        "variance_targeting",
    )
