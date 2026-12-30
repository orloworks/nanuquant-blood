"""One daily report per call. Never cache results or borrow input beyond the call."""

import os

import numpy as np
import polars as pl

from nanuquant._dispatch import backend
from nanuquant.config import get_config

_names = __METRICS__  # noqa: F821 - substituted by install_python at build time


def report24(returns: pl.Series | np.ndarray) -> dict[str, float]:
    """Compute the 24 default metrics in public API order from a single series."""
    import nanuquant as nq

    if isinstance(returns, np.ndarray):
        if returns.ndim != 1:
            raise ValueError("expected one-dimensional returns")
        series = pl.Series("returns", returns)
    elif isinstance(returns, pl.Series):
        series = returns
    else:
        raise TypeError("expected a Polars Series or NumPy array")
    packed = try_report24(series)
    if packed is not None:
        return packed
    return {name: getattr(nq, name)(series) for name in _names}


def try_report24(series):
    if not isinstance(series, pl.Series):
        return None
    config = get_config()
    if (
        config.ddof == 1
        and config.risk_free_rate == 0
        and config.periods_per_year == 252
        and os.environ.get("NANUQUANT_BLOOD_SHARPE") != "0"
        and series.dtype == pl.Float64
        and len(series) >= 4
        and not series.null_count()
    ):
        native = backend()
        if native is not None:
            values = series.to_numpy()
            if values.flags.aligned and values.flags.c_contiguous:
                return native.try_report24(values)
    return None
