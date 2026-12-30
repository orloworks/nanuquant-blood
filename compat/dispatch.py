"""Install the Blood fast path after the original Polars input validation."""

import math
import os
from contextvars import ContextVar

import polars as pl
from nanuquant.config import get_config

_sensitive = {"sharpe", "volatility", "var", "cvar", "skewness", "kurtosis"}
_scalar = ContextVar("nanuquant_scalar_reference", default=False)


def scalar_reference(profile, data):
    """Run the pinned scalar implementations without changing process settings."""
    token = _scalar.set(True)
    try:
        return profile(data)
    finally:
        _scalar.reset(token)


def backend():
    if _scalar.get() or os.environ.get("NANUQUANT_BLOOD") == "0":
        return None
    try:
        from nanuquant import _blood
    except OSError:
        # Dynamic loader cannot use the packaged shared library on this host.
        return None
    return _blood


def metric(name, data, *, periods=None, param=None):
    if _scalar.get() or os.environ.get("NANUQUANT_BLOOD") == "0":
        return None
    if name == "sharpe" and os.environ.get("NANUQUANT_BLOOD_SHARPE") == "0":
        return None
    if not len(data) or data.dtype != pl.Float64:
        return None
    if name in {"volatility", "sharpe"} and get_config().ddof != 1:
        return None
    if periods is None:
        periods = get_config().periods_per_year
    if (
        not isinstance(periods, (int, float))
        or not math.isfinite(periods)
        or periods <= 0
    ):
        return None
    if name in _sensitive:
        if len(data) < 2:
            return None
        low, high = data.min(), data.max()
        if high - low <= 1e-8 * max(1.0, abs(low), abs(high)):
            return None
    if name in {"cagr", "calmar"} and data.min() <= -1:
        return None
    if not data.is_finite().all():
        return None
    native = backend()
    if native is None:
        return None
    result = native.compute(name, data, periods=periods, param=param, rate=0)
    # For near-total losses the reference rounds through total return first.
    if name in {"cagr", "calmar"} and result < 0:
        return None
    return result
