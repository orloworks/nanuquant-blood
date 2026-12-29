"""Marshal stochastic requests to Blood, preserving full 64-bit stream seeds."""

import ctypes as c
import math
import numbers
from . import (
    compute,
    _lib,
    EmptySeriesError,
    InsufficientDataError,
    BenchmarkMismatchError,
    MonteCarloResult,
    OptimalBlockLength,
    MeanDifferenceResult,
    SliceBootstrapResult,
    PathPermutationResult,
)

_CHUNK_ELEMENTS = 1 << 22
_METHODS = ("stationary", "circular", "iid")
_lib.nq_indices.argtypes = [
    c.c_uint64,
    c.c_uint64,
    c.c_uint64,
    c.c_uint64,
    c.c_uint32,
    c.c_double,
    c.c_void_p,
    c.c_size_t,
]
_lib.nq_indices.restype = c.c_int32


def _int(name, v, positive=True):
    if not isinstance(v, numbers.Integral) or isinstance(v, bool):
        raise TypeError(f"{name} must be an int")
    if positive and v < 1:
        raise ValueError(f"{name} must be positive")
    return int(v)


def _resample_indices(n_streams, length, pool, method, block, seed, first=0):
    import numpy as np

    output = np.empty((n_streams, length), dtype=np.int32)
    step = max(1, _CHUNK_ELEMENTS // length)
    for offset in range(0, n_streams, step):
        part = output[offset : offset + step]
        rc = _lib.nq_indices(
            seed,
            first + offset,
            length,
            pool,
            _METHODS.index(method),
            block,
            part.ctypes.data,
            part.size,
        )
        if rc != 1:
            raise ValueError("invalid sampling request")
    return output.astype(np.int64)


def simulate(name, x, y, **opts):
    import numpy as np
    import polars as pl

    mc = name == "monte_carlo"
    paired = name == "bootstrap_mean_difference"
    optimal = name == "optimal_block_length"
    slices = not (mc or paired or optimal)
    a = np.asarray(x, dtype=float)
    b = np.asarray(y, dtype=float)
    if a.ndim != 1 or b.ndim != 1:
        raise ValueError("expected one-dimensional data")
    if paired or slices:
        if len(a) != len(b):
            if paired:
                raise BenchmarkMismatchError(len(a), len(b))
            raise ValueError("lengths must match")
        if paired:
            keep = ~(np.isnan(a) | np.isnan(b))
            a, b = a[keep], b[keep]
    else:
        a = a[~np.isnan(a)]
    if not len(a) and not slices:
        raise EmptySeriesError()
    if slices:
        if not np.isfinite(a).all() or (a <= -1).any():
            raise ValueError("growths must be above -1")
        if not all(float(v).is_integer() for v in b):
            raise ValueError("length must be a whole number")
        if (b < 1).any():
            raise ValueError("length must be at least 1")
    if not np.isfinite(a).all() or not np.isfinite(b).all():
        raise ValueError("values must be finite")
    method = opts.pop("method", "stationary")
    if method not in _METHODS:
        raise ValueError("invalid method")
    block = opts.pop("block_length", None)
    if method == "iid":
        block = 1
    if isinstance(block, bool):
        raise TypeError("block_length must be a number, got bool")
    if block is not None and not block > 0:
        raise ValueError("block_length must be positive")
    minimum = 11 if optimal or (not slices and block is None) else (1 if mc else 2)
    if len(a) < minimum:
        raise InsufficientDataError(minimum, len(a), name)
    if optimal:
        return OptimalBlockLength(*compute(name, a))
    seed = _int("seed", opts.pop("seed", 42), False)
    count, default = (
        ("n_sims", 10000)
        if mc
        else ("n_permutations", 1000)
        if name == "path_permutation_drawdown"
        else ("n_resamples", 2000)
    )
    sims = _int(count, opts.pop(count, default))
    periods = _int("periods_per_year", opts.pop("periods_per_year", 252))
    horizon = opts.pop("horizon", None)
    h = _int("horizon", len(a) if horizon is None else horizon)
    confidence = opts.pop("confidence", 0.95)
    if not 0 < confidence < 1:
        raise ValueError("invalid confidence")
    levels = list(opts.pop("percentiles", (5, 25, 50, 75, 95))) if mc else []
    if not all(0 <= v <= 100 for v in levels):
        raise ValueError("percentiles must be within [0, 100]")
    labels = [f"p{v:g}" for v in levels]
    if len(set(labels)) != len(labels):
        raise ValueError("percentiles must be distinct")
    paths = opts.pop("return_paths", False)
    if opts:
        raise TypeError(f"unexpected arguments: {list(opts)}")
    header = [
        seed & 0xFFFFFFFF,
        (seed >> 32) & 0xFFFFFFFF,
        _METHODS.index(method),
        block or 0,
        h,
        confidence,
        *levels,
    ]
    result = compute(name, a, [*b, *header], param=sims, periods=periods, rate=0)
    if not mc:
        record = {
            "bootstrap_mean_difference": MeanDifferenceResult,
            "slice_growth_bootstrap": SliceBootstrapResult,
            "path_permutation_drawdown": PathPermutationResult,
        }[name]
        return record(*result)
    start = sims * (h + 5)
    data = np.asarray(result)
    rows = data[:start].reshape(sims, h + 5)
    bands = data[start:-1].reshape(len(levels), h + 1)
    return MonteCarloResult(
        pl.Series("final_return", rows[:, -4]),
        pl.Series("max_drawdown", rows[:, -3]),
        pl.Series("max_drawdown_duration", rows[:, -2].astype(np.int64)),
        pl.Series("return_to_vol", rows[:, -1]),
        pl.DataFrame({"day": range(h + 1), **dict(zip(labels, bands))}),
        rows[:, : h + 1].copy() if paths else None,
        result[-1],
    )


def multiple(name, x, *, n_resamples=1000, seed=42, block_length=None):
    from . import RealityCheckResult, SpaResult, RomanoWolfResult
    import numpy as np
    import polars as pl

    if not len(x) or not hasattr(x[0], "__len__"):
        raise ValueError("excess_matrix must be 2-D")
    if any(len(row) != len(x[0]) for row in x):
        raise ValueError("rows must have the same length")
    matrix = np.asarray(x, dtype=float)
    if matrix.ndim != 2:
        raise ValueError("excess_matrix must be 2-D")
    missing = np.isnan(matrix)
    matrix = matrix[:, ~missing.any(axis=0)]
    n = matrix.shape[1]
    if n < 3:
        empty = np.flatnonzero(missing.all(axis=1)).tolist()
        detail = (
            f"candidates {empty} have no values"
            if empty
            else f"after dropping {missing.any(axis=0).sum()} periods"
        )
        raise InsufficientDataError(3, n, detail)
    if not np.isfinite(matrix).all():
        raise ValueError("excess returns must be finite")
    if name != "reality_check" and any((row == row[0]).all() for row in matrix):
        raise ValueError("constant excess returns")
    if block_length is None and n < 11:
        raise InsufficientDataError(11, n, name)
    if block_length is not None and not block_length > 0:
        raise ValueError("block_length must be positive")
    seed = _int("seed", seed, False)
    result = compute(
        name,
        matrix,
        [seed & 0xFFFFFFFF, (seed >> 32) & 0xFFFFFFFF, block_length or 0],
        param=_int("n_resamples", n_resamples),
        rate=0,
    )
    if name == "reality_check":
        return RealityCheckResult(*result)
    if name == "spa_test":
        return SpaResult(*result)
    m = len(matrix)
    return RomanoWolfResult(
        pl.Series("p_value", result[:m]),
        pl.Series("statistic", result[m : 2 * m]),
        int(result[-2]),
        result[-1],
    )


def calibration(
    x,
    *,
    train,
    test,
    step=None,
    embargo=0,
    mode="rolling",
    n_sims=2000,
    method="stationary",
    block_length=None,
    seed=42,
):
    from . import MonteCarloCalibration
    import polars as pl

    data = x.cast(pl.Float64).fill_nan(None).drop_nulls()
    if not data.is_finite().all():
        raise ValueError("returns must be finite")
    if mode not in ("rolling", "expanding") or method not in _METHODS:
        raise ValueError("invalid mode or method")
    train = _int("train", train)
    test = _int("test", test)
    step = _int("step", test if step is None else step)
    seed = _int("seed", seed, False)
    if embargo < 0:
        raise ValueError("negative embargo")
    if train + test + embargo > len(data):
        raise InsufficientDataError(
            train + test + embargo, len(data), "no walk-forward window fits"
        )
    if block_length is None and method != "iid" and train < 11:
        raise InsufficientDataError(11, train)
    if block_length is not None and not block_length > 0:
        raise ValueError("block_length must be positive")
    header = [
        train,
        test,
        step,
        embargo,
        int(mode == "expanding"),
        seed & 0xFFFFFFFF,
        (seed >> 32) & 0xFFFFFFFF,
        _METHODS.index(method),
        block_length or 0,
    ]
    result = compute(
        "monte_carlo_calibration", data, header, param=_int("n_sims", n_sims), rate=0
    )
    rows = [result[i : i + 8] for i in range(0, len(result) - 4, 8)]
    fields = ("realized", "simulated_median", "pit", "block_length")
    return MonteCarloCalibration(
        [tuple(map(int, row[:4])) for row in rows],
        *[pl.Series(k, [row[i] for row in rows]) for i, k in enumerate(fields, 4)],
        *result[-4:],
    )
