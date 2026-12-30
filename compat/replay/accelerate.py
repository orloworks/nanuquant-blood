"""Adapt Blood diagnostics after host validation."""

from nanuquant._dispatch import backend
from nanuquant.exceptions import InsufficientDataError, MetricsError


def try_moves(data, source, attempts):
    if attempts < 2 or len(data) + max(len(data), 2 * attempts) >= 2**28:
        return None
    native = backend()
    if native is None:
        return None
    try:
        scores = native.compute("move_drawdowns", data, param=source, periods=attempts)
    except native.MetricsError as exc:
        raise MetricsError(str(exc)) from exc
    if len(scores) != attempts * 2:
        raise RuntimeError("Unexpected Blood drawdown layout")
    return scores


def try_sign(values):
    if (
        not 32 <= len(values) < 2**27
        or not values.flags.aligned
        or not values.flags.c_contiguous
    ):
        return None
    native = backend()
    if native is None:
        return None
    relation, code = native.compute("sharpe_relation", values)
    if code not in (1, 3) or relation not in (-1, 0, 1):
        raise RuntimeError("Unexpected Blood sign result")
    return int(relation), "blood_sum" if code == 3 else "exact_sum"


def try_horizon(values, horizon, confidence):
    # Long windows on large inputs favor vectorized NumPy products.
    if horizon > 21 or (horizon > 10 and len(values) > 2520):
        return None
    if (
        len(values) >= 2**27
        or not values.flags.aligned
        or not values.flags.c_contiguous
    ):
        return None
    native = backend()
    if native is None:
        return None
    try:
        row = native.compute("horizon_risk", values, param=horizon, rate=confidence)
    except native.InsufficientDataError as exc:
        raise InsufficientDataError(
            1, 0, f"complete windows of length {horizon}"
        ) from exc
    except native.MetricsError as exc:
        raise MetricsError(str(exc)) from exc
    valid, skipped, es, cutoff, mass, count, worst, start, end = row
    return (
        int(valid),
        int(skipped),
        es,
        cutoff,
        mass,
        count,
        worst,
        int(start),
        int(end),
    )


def try_stress(base, stress, budget, confidence):
    # For short offset slices, binding overhead dominates the exact scan.
    if len(base) + len(stress) < 256 or 2 * len(base) + len(stress) >= 2**28:
        return None
    native = backend()
    if native is None:
        return None
    return native.compute(
        "stress_interval", base, stress, param=budget, rate=confidence
    )
