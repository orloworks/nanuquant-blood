"""One daily report per call. Never cache results or borrow input beyond the call."""

import ctypes as c
import os
from threading import local

import numpy as np
import polars as pl

from nanuquant._dispatch import backend
from nanuquant.config import get_config

_names = __METRICS__  # noqa: F821 - substituted by install_python at build time
_cache = local()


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
                fn = native._lib.nq_report24
                fn.argtypes = [native._array, c.c_size_t, native._array, c.c_size_t]
                size = max(24, len(series))
                if getattr(_cache, "size", 0) < size:
                    _cache.work = np.empty(size, dtype=np.float64)
                    _cache.size = size
                work = _cache.work
                status = fn(
                    values.ctypes.data_as(native._array),
                    len(values),
                    work.ctypes.data_as(native._array),
                    len(work),
                )
                if status == 1:
                    return dict(zip(_names, work[:24].tolist(), strict=True))
                if status != 0:
                    raise RuntimeError("Blood report failed")
    return None
