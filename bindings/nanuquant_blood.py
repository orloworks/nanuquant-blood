"""Buffer adapter for the NanuQuant Blood shared library and exact host decisions."""

from __future__ import annotations
import ctypes as c
import numpy as np

if __package__:
    from ._blood_bridge import Unsupported
    from ._blood_bridge.adapter import NanuQuant as _NanuQuant
else:
    from _blood_bridge import Unsupported
    from _blood_bridge.adapter import NanuQuant as _NanuQuant
import json
from pathlib import Path
from functools import partial, lru_cache

_root = Path(__file__).resolve().parent
operations = json.loads((_root / "operations.json").read_text())
_bridge = _NanuQuant(_root / "libnanuquant.so", header=_root / "nanuquant.h")
_lib = _bridge.library
_array = c.POINTER(c.c_double)
_empty = np.empty(0, dtype=np.float64)


def try_report24(values):
    try:
        return _bridge.report24(values)
    except Unsupported:
        return None


from dataclasses import dataclass
from types import SimpleNamespace


@dataclass(frozen=True)
class MetricsConfig:
    risk_free_rate: float = 0.0
    periods_per_year: int = 252
    var_confidence: float = 0.95
    rolling_window: int = 126
    mar: float = 0.0
    ddof: int = 1


DEFAULT_CONFIG = _config = MetricsConfig()


def get_config():
    return _config


def set_config(config):
    global _config, DEFAULT_CONFIG
    if (
        not isinstance(config, MetricsConfig)
        or config.periods_per_year <= 0
        or not 0 < config.var_confidence < 1
    ):
        raise ValueError("invalid configuration")
    DEFAULT_CONFIG = _config = config


def reset_config():
    set_config(MetricsConfig())


class MetricsError(Exception):
    """Base exception for nanuquant."""


class EmptySeriesError(MetricsError):
    """Raised when returns series is empty."""

    def __init__(self, message: str = "Returns series is empty") -> None:
        super().__init__(message)


class InsufficientDataError(MetricsError):
    """Raised when not enough data for calculation."""

    def __init__(self, required: int, actual: int, metric: str = "") -> None:
        msg = f"Insufficient data for {metric}: requires {required}, got {actual}"
        super().__init__(msg)
        self.required = required
        self.actual = actual
        self.metric = metric


class BenchmarkMismatchError(MetricsError):
    """Raised when strategy and benchmark lengths differ."""

    def __init__(self, strategy_len: int, benchmark_len: int) -> None:
        msg = f"Strategy length ({strategy_len}) != benchmark length ({benchmark_len})"
        super().__init__(msg)
        self.strategy_len = strategy_len
        self.benchmark_len = benchmark_len


class InvalidFrequencyError(MetricsError):
    """Raised when frequency cannot be determined or is invalid."""

    def __init__(self, message: str = "Cannot determine data frequency") -> None:
        super().__init__(message)


def _flat(values):
    if isinstance(values, (Prices, Returns)):
        values = values.returns()
    if isinstance(values, (int, float)):
        return [values], 0
    if hasattr(values, "to_list") and str(getattr(values, "dtype", "")).startswith(
        ("Date", "Datetime")
    ):
        return values.to_list(), 0
    if hasattr(values, "to_numpy"):
        values = values.to_numpy()
    try:
        view = memoryview(values)
    except TypeError:
        view = None
    if (
        view is not None
        and view.format == "d"
        and view.c_contiguous
        and view.ndim in (1, 2)
        and view.nbytes
    ):
        cols = view.shape[1] if view.ndim == 2 else 0
        return view.cast("B").cast("d"), cols
    if hasattr(values, "tolist"):
        values = values.tolist()
    values = list(values)
    values = [float("nan") if item is None else item for item in values]
    if values and isinstance(values[0], (list, tuple)):
        width = len(values[0])
        if not width or any(len(r) != width for r in values):
            raise ValueError("expected rectangular matrix")
        return [v for row in values for v in row], width
    return values, 0


def _numeric(values):
    # NanuQuant represents missing observations as NaN, including matrix cells.
    array = np.asarray(values, dtype=np.float64)
    return array if array.flags.aligned else array.copy()


def _metrics(values, width):
    data = _numeric(values)
    length = (len(data) // width) * 5
    result = _bridge.metrics(data, width, 0, {"capacity": length, "length": length})
    if result["status"] == -1:
        raise EmptySeriesError()
    if result["status"] != 1:
        raise ValueError("metric failed")
    return result["values"].tolist()


def _rows(op, rate):
    if op in (214, 215, 240, 274):
        return 4
    if op in (164, 258):
        return 7
    if op == 173:
        return 6 if rate >= 2 else 5
    if op == 178 or 181 <= op <= 184:
        return 3
    if op in (228, 229, 230):
        return {228: 6, 229: 5, 230: 2}[op]
    if 135 <= op <= 138 or op in (202, 231, 236, 237, 238, 253, 257):
        return 1
    return 0


def compute(name, x, y=(), *, param=None, periods=None, rate=None, bins=None):
    spec = (name,) if isinstance(name, int) and 261 <= name <= 275 else operations[name]
    op = spec[0]
    if param is None and op in (50, 51):
        param = _config.var_confidence
    if periods is None and op in (1, 2, 4, 5, 7, 19, 20, 22, 30, 47, 48, 81, 85, 147):
        periods = _config.periods_per_year
    if rate is None and op in (4, 5, 20, 22, 30, 47, 48, 85, 147):
        rate = _config.risk_free_rate
    q = param if param is not None else spec[1] if len(spec) > 1 else 0
    p = periods if periods is not None else spec[2] if len(spec) > 2 else 252
    if rate is None:
        rate = spec[3] if len(spec) > 3 else 0.0
    if op in (67, 107):
        if not isinstance(x, int) or x < 0:
            raise ValueError("expected a nonnegative count")
        if x == 0:
            return []
        x = [0.0] * x
    # Fixed unary outputs use the same checked ABI as the full registry.
    standard = op <= 5 and p == 252 and q == 0 and rate == 0
    transform = 60 <= op <= 73 and isinstance(y, tuple) and not y
    if standard or 6 <= op <= 39 or transform:
        if (
            type(x) is np.ndarray
            and x.ndim == 1
            and x.dtype == np.float64
            and x.flags.c_contiguous
            and x.flags.aligned
        ):
            a = x
        else:
            a, _ = _flat(x)
        if not len(a) and not transform:
            raise EmptySeriesError()
        values = _numeric(a)
        if transform and len(a) >= 2**27:
            raise ValueError("request exceeds the shared 2 GiB buffer limit")
        count = len(a) if transform else 1
        layout = {"length": count, "capacity": max(count, 1)}
        if standard:
            result = _bridge.metrics(values, len(a), op, layout)
        else:
            result = _bridge.compute(values, _empty, op, p, q, rate, layout)
        if result["status"] == -1:
            raise EmptySeriesError()
        if result["status"] != 1:
            raise ValueError(f"invalid arguments to {name}")
        out = result["values"]
        return out.tolist() if transform else float(out[0])
    a, n = _flat(x)
    b, m = _flat(y)
    length = len(a)
    width = 0
    scalar = True
    scratch = 0
    if op == 279:
        if n or any(isinstance(v, bool) or not isinstance(v, (int, np.integer)) for v in (q, p)):
            raise MetricsError("Expected a vector, integer move index and positive budget")
        if not len(a):
            raise EmptySeriesError()
        if not 0 <= q < len(a) or p <= 0:
            raise MetricsError("Invalid move index or budget")
        q, p = int(q), min(int(p), len(a))
        scalar, length = False, 2 * min(p, len(a) - q - 1)
    elif op == 278:
        if n or isinstance(q, (bool, np.bool_)) or not isinstance(q, (int, float, np.integer, np.floating)):
            raise MetricsError("Expected a return vector and finite threshold")
        try:
            q = float(q)
        except OverflowError as exc:
            raise MetricsError("Threshold must be finite") from exc
        if not np.isfinite(q):
            raise MetricsError("Threshold must be finite")
        a = _numeric(a)
        scalar, length = False, 2
    elif op == 277:
        if n or m or isinstance(q, (bool, np.bool_)) or not (0 <= q < np.inf and 0 < rate < 1):
            raise MetricsError("expected two loss vectors, nonnegative budget and confidence in (0,1)")
        a, b = np.sort(_numeric(a)), np.sort(_numeric(b))
        if not np.isfinite(a).all() or not np.isfinite(b).all():
            raise MetricsError("stress_interval expects finite losses")
        scalar, length = False, 2
    elif op == 276:
        if n or isinstance(q, (bool, np.bool_)) or not isinstance(q, (int, float, np.integer)):
            raise ValueError("expected a return vector and a positive integer horizon")
        scalar, length = False, 9
    elif op == 275:
        scalar, length = False, 3
    elif op in (272, 273):
        if not 1 <= q <= 1000000 or int(q) != q:
            raise ValueError("invalid lag or horizon")
        scalar = False
        length = len(a) + 3 if op == 272 else 2
        if op == 273:
            scratch = len(a) + (len(a) - int(q)) * (int(q) + 1)
    elif op in (267, 268, 269, 271):
        if not n:
            raise ValueError("expected matrix")
        q = n
        length = {267: 2 * n * n + 1, 268: n * n, 269: 1, 271: n + 1}[op]
        scratch = 2 * n * n + n if op == 267 else n * n
        scalar = op == 269
    elif op == 265:
        length, scalar = 7, False
    elif op == 260:
        scalar, length = False, max(len(a) - 1, 0)
    elif op == 258:
        if n != 7 or not (0 <= q <= 1e6 and int(q) == q):
            raise ValueError("invalid grid")
        scratch = 7 * int(q)
    elif op == 259:
        if not n or m != 8:
            raise ValueError("invalid sweep")
        p = n
        scalar = False
        length = 4 * (len(b) // 8) + 6
        scratch = 4 * (len(a) // n) + 4 * n + 16 + 5 * (len(b) // 8)
    elif op in (255, 256):
        if not n or (b and m != len(a) // n + 1):
            raise ValueError("invalid schedule")
        p = n
        scalar = False
        width = n + 1
        length = width * (2 if op == 255 else 6)
        scratch = 12 * n + 2 * (len(a) // n) + 32
    elif op == 257:
        scratch = len(a) + 3
    elif 252 <= op <= 254:
        if not n:
            raise ValueError("expected matrix")
        p = n
        rows = len(a) // n
        scalar = False
        length = 2 * rows + 2 if op == 252 else n
        scratch = 4 * rows + 4 * n + 10
    elif 248 <= op <= 251:
        if not n:
            raise ValueError("expected matrix")
        p = n
        rows = len(a) // n
        scalar = False
        width = 3 if op == 250 else 0
        length = {248: 2, 249: 3, 250: 3 * n, 251: rows}[op]
        scratch = 5 * n + 2 * rows + 4
    elif op in (246, 247):
        if (
            not n
            or len(a) // n > 4096
            or (op == 247 and not (2 <= q <= 100000 and int(q) == q))
        ):
            raise ValueError("invalid frontier")
        p = n
        scalar = False
        rows = len(a) // n
        width = rows + 1 if op == 247 else 0
        length = width * int(q) if op == 247 else rows
        scratch = 24 + 6 * rows + rows**2 + len(a) + length + 1
    elif 241 <= op <= 244:
        if not n or len(b) != len(a) // n:
            raise ValueError("incompatible baseline")
        p = n
        scalar = False
        length = len(b)
        scratch = n + length + 10
    elif op == 237:
        if not (1 <= q <= 1000000 and int(q) == q):
            raise ValueError("invalid simulation count")
        scratch = 9 * len(a) + int(q) + 4
    elif op == 238:
        if n != 4:
            raise ValueError("expected four trade columns")
    elif op == 239:
        scalar, length = False, 3
    elif op == 240:
        scratch = 7 * len(a)
    elif op == 228:
        if n != 3 or not (0 <= q <= 1e7 and 0 <= rate <= 1e7):
            raise ValueError("expected event data")
        scratch = 6 * len(b) * min(len(a) // 3, int(q + rate + 1))
    elif op in (229, 230, 231):
        scratch = 5 * len(a)
    elif op == 233:
        scalar, length = False, 4
    elif 219 <= op <= 221:
        scratch = 2 * len(a)
        scalar = False
    elif 222 <= op <= 224:
        if not n:
            raise ValueError("expected candidate matrix")
        p = n
        rows = len(a) // n
        scratch = 10 * rows + 2 * n + 8
        scalar = False
        length = {222: 4, 223: 6, 224: 2 * rows + 2}[op]
    elif op in (214, 215):
        if not a or not 0 <= a[0] <= 10000000:
            raise ValueError("invalid window count")
        scratch = 4 * int(a[0])
    elif op == 216:
        scalar, length = False, 6
    elif op in (217, 218):
        if not n or len(a) // n > 4096:
            raise ValueError("invalid asset matrix")
        p = n
        scalar, length = False, len(a) // n
        scratch = 8 * length**2 + 10 * length
    elif 200 <= op <= 204:
        if not n:
            raise ValueError("expected matrix")
        rows = len(a) // n
        if op == 204 and b and m != rows:
            raise ValueError("invalid weights")
        p = n
        scratch = 3 * rows + n + 1
        scalar = False
        length = {202: n, 203: 2 * rows + 1, 204: n + 1}.get(op, rows)
    elif op in (207, 208):
        scalar, length = False, op - 205
    elif 190 <= op <= 194:
        if not (1 <= q <= 1_000_000 and int(q) == q):
            raise ValueError("invalid simulation count")
        q = int(q)
        scalar = False
        length = {
            190: 2,
            191: 7,
            192: 5,
            193: 3,
            194: q * (len(a) + 5) + 5 * (len(a) + 1) + 1,
        }[op]
        if op == 194 and len(b) >= 6:
            h = int(b[4])
            if h < 1 or h > 2**31 - 1:
                raise ValueError("invalid horizon")
            length = q * (h + 5) + (len(b) - 6) * (h + 1) + 1
        scratch = 10 + len(a) + q + length + len(a)
    elif op == 226:
        scalar, length = False, 9
    elif 181 <= op <= 188 or op in (225, 227, 235):
        from datetime import date

        b = [
            v.toordinal() - date(1970, 1, 1).toordinal() if isinstance(v, date) else v
            for v in b
        ]
        scalar = False
        if op == 235:
            length, scratch = 4, 3 * len(a)
        if op == 225:
            length, scratch = 13, 3 * len(a)
        if op == 227:
            scalar, length, scratch = True, 1, 6 * len(a) + 4
        if op == 185:
            length = 8
    elif 100 <= op <= 114:
        if op in (106, 107):
            n = len(a)
        if not n:
            raise ValueError("expected matrix")
        rows = len(a) // n
        if op == 103 and (not m or len(b) // m != n):
            raise ValueError("incompatible shapes")
        if op in (102, 108) and m != n:
            raise ValueError("incompatible shapes")
        p = n
        width = rows if op == 100 else m if op == 103 else n
        length = rows * m if op == 103 else n * n if op >= 106 else len(a)
        if op in (104, 105, 108, 113):
            width = 0
            length = {104: min(n, rows), 105: 1, 108: rows, 113: n}[op]
        scalar = op == 105
    elif op in (139, 141, 142, 143, 144):
        scalar, length = False, {139: 3, 141: 5, 142: 3, 143: 2, 144: 2}[op]
    elif 150 <= op <= 162:
        scalar = False
        if 157 <= op <= 160:
            width = length
            length *= 3
    elif op == 163:
        scalar, length = False, 10
    elif op in (172, 175, 177, 180):
        scalar, length = False, {172: 11, 175: 4, 177: 2, 180: 2}[op]
    elif op in (174, 179):
        width = (len(b) or 512) if op == 174 else len(a)
        scalar, length = False, width * 2
    elif op == 81:
        scalar, length = False, 2
    elif 60 <= op <= 73 or 90 <= op <= 99 or 124 <= op <= 126:
        scalar = False
    else:
        length = 1
    capacity = max(
        11,
        scratch,
        3 * len(a) if 181 <= op <= 184 else 0,
        2 * len(a) if op == 180 else 0,
        5 * len(a) if op == 178 else 0,
        (6 if rate >= 2 else 5) * int(q) if op == 173 and 0 < q <= 1000000 else 0,
        7 * len(a) if op == 164 else 0,
        1 if 6 <= op <= 39 else len(a),
        length,
        3 * len(a) if op == 124 else 0,
        2 * n * n + n if 109 <= op <= 114 else 0,
    )
    if capacity + len(a) + len(b) >= 2**28:
        raise ValueError("request exceeds the shared 2 GiB buffer limit")
    stride = _rows(op, rate)
    layout = {"capacity": capacity}
    if stride:
        layout["row_width"] = stride
    else:
        layout["length"] = 1 if scalar else length
    result = _bridge.compute(_numeric(a), _numeric(b), op, p, q, rate, layout)
    rc, out = result["status"], result["values"].tolist()
    if op == 279 and rc == -4:
        raise MetricsError("Cannot resolve drawdown at this wealth scale")
    if op == 279 and rc == -2:
        raise MetricsError("Expected finite simple returns above -1")
    if op == 278:
        if rc == -3:
            raise InsufficientDataError(2, len(a), "sharpe_relation")
        if rc == -2:
            raise MetricsError("Sharpe decisions require finite inputs")
        if rc == 0:
            if __package__:
                from ._exact import sharpe_relation
            else:
                from _exact import sharpe_relation
            return [sharpe_relation(a.tolist(), q), 2 if q else 1]
    if op == 277 and rc in (0, 1):
        if __package__:
            from ._exact import stress_interval
        else:
            from _exact import stress_interval
        bounds = stress_interval(a.tolist(), b.tolist(), float(q), float(rate), out if rc else None)
        return list(bounds) if bounds is not None else [-1.0, -1.0]
    if op == 276 and rc == -3:
        raise InsufficientDataError(1, 0, f"complete windows of length {q}")
    if op == 276 and rc == -4:
        raise MetricsError("Holding-period product overflow or underflow")
    if op in (214, 215) and rc > 0:
        return [list(map(int, out[4 * i : 4 * i + 4])) for i in range(rc - 1)]
    if op == 274 and rc > 0:
        return out[: 4 * (rc - 1)]
    if rc > 0 and op in (237, 238, 253, 257):
        return out[: rc - 1]
    if rc > 0 and op == 240:
        keys = "mean std min max count median p5 p95 pct_positive skew kurtosis".split()
        result = {
            "episodes": rc - 1,
            "unrecovered": sum(v != v for v in out[2 : 4 * (rc - 1) : 4]),
        }
        for j, k in enumerate(["depth", "time_to_valley", "recovery_time", "duration"]):
            result[k] = _summary(out[j : 4 * (rc - 1) : 4], bins)
        return result
    if rc > 0 and op in (228, 229):
        cols = 6 if op == 228 else 5
        return [out[i * cols : (i + 1) * cols] for i in range(rc - 1)]
    if rc > 0 and op == 230:
        return [out[i : 2 * (rc - 1) : 2] for i in range(2)]
    if rc > 0 and op in (231, 236):
        return out[: rc - 1]
    if rc == 1 and op == 234 and out[0] != out[0]:
        return None
    if rc == -1:
        raise EmptySeriesError("empty series")
    if (135 <= op <= 138 or op == 202) and rc > 0:
        return out[: rc - 1]
    if op in (164, 258) and rc > 0:
        return [out[i * 7 : i * 7 + 7] for i in range(rc - 1)]
    if op in (173, 178) and rc > 0:
        width = (6 if rate >= 2 else 5) if op == 173 else 3
        return [out[i * width : (i + 1) * width] for i in range(rc - 1)]
    if 181 <= op <= 184 and rc > 0:
        return [out[i * 3 : i * 3 + 3] for i in range(rc - 1)]
    if rc != 1:
        raise ValueError(f"invalid arguments to {name}")
    if op == 132:
        return (
            None
            if out[0] < 0
            else ["robust", "stable", "moderate", "fragile", "very fragile"][
                int(out[0])
            ]
        )
    if scalar:
        return out[0]
    if width:
        return [out[i : i + width] for i in range(0, length, width)]
    return out


@lru_cache(None)
def __getattr__(name):
    if name in operations:
        operation = partial(_invoke, name)
        return operation
    raise AttributeError(name)


__all__ = list(operations)

_sections = json.loads((_root / "report.json").read_text())


def _report(x, benchmark, periods_per_year, risk_free_rate, var_confidence, summary):
    if periods_per_year is None:
        periods_per_year = _config.periods_per_year
    if risk_free_rate is None:
        risk_free_rate = _config.risk_free_rate
    if var_confidence is None:
        var_confidence = _config.var_confidence
    cache = {}

    def metric(key):
        name = key
        idx = None
        if key == "total_return":
            name = "comp"
        if key in ("alpha", "beta"):
            name, idx = "greeks", int(key == "beta")
        for test in ("shapiro_wilk", "jarque_bera"):
            if key.startswith(test + "_"):
                name, idx = test, int(key.endswith("pvalue"))
        if name not in cache:
            options = {"rate": risk_free_rate}
            if name != "information_ratio":
                options["periods"] = periods_per_year
            if name in ("var", "cvar"):
                options["param"] = var_confidence
            cache[name] = compute(
                name,
                x,
                benchmark
                if name in ("greeks", "information_ratio", "treynor_ratio", "r_squared")
                else (),
                **options,
            )
        return cache[name] if idx is None else cache[name][idx]

    if summary:
        names = _sections["summary"] + (
            " alpha beta information_ratio" if benchmark is not None else ""
        )
        return {key: metric(key) for key in names.split()}
    return {
        group: None
        if group == "benchmark_metrics" and benchmark is None
        else {key: metric(key) for key in names.split()}
        for group, names in _sections.items()
        if group != "summary"
    }


def full_metrics(
    returns,
    benchmark=None,
    *,
    periods_per_year=None,
    risk_free_rate=None,
    var_confidence=None,
):
    return MetricsReport(
        **_report(
            returns, benchmark, periods_per_year, risk_free_rate, var_confidence, False
        )
    )


def metrics_summary(
    returns, benchmark=None, *, periods_per_year=None, risk_free_rate=None
):
    return _report(returns, benchmark, periods_per_year, risk_free_rate, 0.95, True)


def generate_html_report(returns, benchmark=None, *, title="NanuQuant", **options):
    from html import escape

    groups = full_metrics(returns, benchmark, **options)
    heading = escape(title)
    sections = []
    for group, values in groups.items():
        if values is None:
            continue
        rows = "".join(
            f'<tr><th scope="row">{key.replace("_", " ").title()}</th><td>{value:.8g}</td></tr>'
            for key, value in values.items()
        )
        sections.append(
            f"<section><h2>{group.replace('_metrics', '').title()}</h2><table>{rows}</table></section>"
        )
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{heading}</title><style>
    body{{font:16px system-ui;margin:4% auto;width:92%;max-width:1180px;color:#142e36}}main{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(320px,100%),1fr));gap:2rem}}h2{{border-top:3px solid #127e70;padding-top:.8rem}}table{{width:100%;border-collapse:collapse}}th,td{{padding:.6rem 0;border-bottom:1px solid #ddd}}th{{text-align:left;font-weight:400}}td{{text-align:right;font-variant-numeric:tabular-nums}}</style>
    <h1>{heading}</h1><main>{"".join(sections)}</main></html>"""


def save_html_report(returns, filepath, benchmark=None, **options):
    Path(filepath).write_text(
        generate_html_report(returns, benchmark, **options), encoding="utf8"
    )


__all__ += [
    "full_metrics",
    "metrics_summary",
    "generate_html_report",
    "save_html_report",
]

if __package__:
    from .event_calendars import (
        CalendarEvent,
        EventCalendar,
        earnings_calendar,
        fomc_calendar,
        fetch_event_calendar,
    )
else:
    from event_calendars import (
        CalendarEvent,
        EventCalendar,
        earnings_calendar,
        fomc_calendar,
        fetch_event_calendar,
    )
__all__ += [
    "CalendarEvent",
    "EventCalendar",
    "earnings_calendar",
    "fomc_calendar",
    "fetch_event_calendar",
]


def distribution(returns, *, dates=None, compounded=True, bins=None):
    x, _ = _flat(returns)
    days = [] if dates is None else dates
    result = {}
    for label in ["Daily", "Weekly", "Monthly", "Quarterly", "Yearly"]:
        series = (
            list(x)
            if label == "Daily"
            else [
                row[2]
                for row in compute(
                    label.lower() + "_returns", x, days, param=int(not compounded)
                )
            ]
        )
        keys = "mean std min max count median p5 p95 pct_positive skew kurtosis".split()
        result[label] = dict(
            values=series,
            outliers=compute("iqr_outliers", series),
            **_summary(series, bins),
        )
    return result


__all__ += ["distribution"]

_lib.nq_optimize.argtypes = [c.c_uint64, _array, c.c_size_t]


def optimize_weights(
    objective,
    n,
    *,
    min_weight=0.0,
    max_weight=1.0,
    max_iterations=500,
    tolerance=1e-8,
    initial_step=0.05,
    restarts=4,
    seed=42,
):
    if not isinstance(n, int) or not 1 <= n <= 4096:
        raise ValueError("invalid asset count")
    state = (c.c_double * (24 + 6 * n + n * n))()
    state[:7] = [
        min_weight,
        max_weight,
        max_iterations,
        tolerance,
        initial_step,
        restarts,
        seed,
    ]
    while True:
        rc = _lib.nq_optimize(n, state, len(state))
        if rc < 0 or _lib.blood_last_trap_code():
            raise ValueError("invalid optimizer configuration")
        weights = state[24 : 24 + n]
        if rc == 0:
            return dict(
                weights=weights,
                objective_value=state[15],
                converged=bool(state[13]),
                iterations=int(state[12]),
                nan_count=int(state[14]),
            )
        state[7] = objective(weights)


__all__ += ["optimize_weights"]

stats = SimpleNamespace(**{k: partial(compute, k) for k in operations})
indicators = SimpleNamespace(
    **{
        k: partial(compute, k)
        for k, v in operations.items()
        if 150 <= v[0] <= 162
        or 186 <= v[0] <= 188
        or k in ("sma", "ema", "rsi", "max_drawdown")
    }
)
indicators.momentum_13612u = indicators.momentum13612u
indicators.momentum_13612w = indicators.momentum13612w


def extend_pandas():
    """Opt in to non-conflicting scalar methods on pandas Series."""
    import pandas as pd
    from functools import partialmethod

    for name, spec in operations.items():
        if spec[0] <= 55 and not hasattr(pd.Series, name):
            setattr(pd.Series, name, partialmethod(_series_metric, name))


def _series_metric(series, name, **opts):
    return compute(name, series, **opts)


__all__ += [
    "stats",
    "indicators",
    "MetricsConfig",
    "get_config",
    "set_config",
    "reset_config",
    "extend_pandas",
]

from collections import namedtuple
from dataclasses import field
from typing import Literal, Union, Sequence
from datetime import datetime

__version__ = "0.1.0"
RiskFree = Union[float, Sequence[float]]


class Returns:
    def __init__(self, data):
        self.data = data

    def returns(self):
        return self.data


class Prices(Returns):
    def returns(self):
        return compute("price_returns", self.data)


class MetricsReport(dict):
    def __getattr__(self, name):
        if name in self:
            return self[name]
        raise AttributeError(name)

    def to_dict(self):
        return {k.removesuffix("_metrics"): v for k, v in self.items() if v is not None}

    def to_json(self, indent=2):
        return json.dumps(self.to_dict(), indent=indent)

    def to_polars(self):
        import polars as pl

        return pl.DataFrame(
            [
                dict(category=k, metric=m, value=float(v))
                for k, row in self.to_dict().items()
                for m, v in row.items()
            ]
        )


class MetricsNamespace:
    def __init__(self, expr):
        self.expr = expr

    def __getattr__(self, name):
        if (
            name not in operations
            or operations[name][0] > 55
            and not 90 <= operations[name][0] <= 99
        ):
            raise AttributeError(name)

        def apply(**opts):
            import polars as pl

            return self.expr.map_batches(
                lambda series: _invoke(name, series, **opts),
                return_dtype=pl.Float64,
                returns_scalar=operations[name][0] <= 55,
            )

        return apply


class IndicatorsNamespace(MetricsNamespace):
    def __getattr__(self, name):
        if not hasattr(indicators, name):
            raise AttributeError(name)

        def apply(*args, **opts):
            return getattr(indicators, name)(self.expr, *args, **opts)

        return apply


TradeDirection = Literal["long", "short"]

# Trade status
TradeStatus = Literal["open", "closed"]

# Return calculation method
ReturnMethod = Literal["simple", "log"]

# Aggregation mode for converting trades to returns
AggregationMode = Literal["trade", "equity", "D", "W", "M"]


@dataclass
class Trade:
    """Single trade representation.

    Attributes
    ----------
    entry_time : datetime
        Trade entry timestamp.
    exit_time : datetime | None
        Trade exit timestamp. None for open trades.
    entry_price : float
        Entry price per unit.
    exit_price : float | None
        Exit price per unit. None for open trades.
    quantity : float
        Trade size (absolute value).
    direction : TradeDirection
        Trade direction: "long" or "short".
    symbol : str | None
        Optional ticker/symbol identifier.
    fees : float
        Total transaction costs (entry + exit).
    trade_id : str | None
        Optional unique trade identifier.
    """

    entry_time: datetime
    entry_price: float
    exit_time: datetime | None = None
    exit_price: float | None = None
    quantity: float = 1.0
    direction: TradeDirection = "long"
    symbol: str | None = None
    fees: float = 0.0
    trade_id: str | None = None

    @property
    def is_closed(self) -> bool:
        """Return True if trade has been closed."""
        return self.exit_time is not None and self.exit_price is not None

    @property
    def status(self) -> TradeStatus:
        """Return trade status."""
        return "closed" if self.is_closed else "open"


@dataclass
class TradeResult:
    """Result of trade-to-returns conversion.

    Attributes
    ----------
    returns : Sequence
        Period returns series.
    dates : Sequence | None
        Corresponding dates (if available).
    n_trades : int
        Number of trades processed.
    n_winning : int
        Number of winning trades.
    n_losing : int
        Number of losing trades.
    total_fees : float
        Total fees across all trades.
    aggregation : str
        Aggregation mode used.
    periods_per_year : int
        Recommended annualization factor.
    has_mtm : bool
        Whether mark-to-market pricing was applied.
    warnings : list[str]
        Any warnings or caveats about the results.
    """

    returns: Sequence
    dates: Sequence | None = None
    n_trades: int = 0
    n_winning: int = 0
    n_losing: int = 0
    total_fees: float = 0.0
    aggregation: str = "trade"
    periods_per_year: int = 252
    has_mtm: bool = False
    warnings: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        """Ensure returns series has correct name."""
        if hasattr(self.returns, "alias") and self.returns.name != "returns":
            self.returns = self.returns.alias("returns")


@dataclass
class TradeConfig:
    """Configuration for trade-to-returns conversion.

    Attributes
    ----------
    default_return_method : ReturnMethod
        Default method for calculating returns ("simple" or "log").
    default_aggregation : AggregationMode
        Default aggregation mode ("trade", "equity", "D", "W", "M").
    include_fees_default : bool
        Whether to include fees by default.
    fill_gaps_default : bool
        Whether to fill gaps in calendar aggregation by default.
    warn_on_missing_prices : bool
        Whether to warn when MTM is not possible due to missing prices.
    min_trades_for_metrics : int
        Minimum trades required for reliable metrics.
    """

    default_return_method: ReturnMethod = "simple"
    default_aggregation: AggregationMode = "trade"
    include_fees_default: bool = True
    fill_gaps_default: bool = True
    warn_on_missing_prices: bool = True
    min_trades_for_metrics: int = 30


# Module-level default config

CovarianceResult = namedtuple(
    "CovarianceResult",
    ("matrix", "correlation_matrix", "volatilities", "shrinkage_intensity"),
)
PSRResult = namedtuple("PSRResult", ("psr", "p_value"))
LinearFit = namedtuple("LinearFit", ("slope", "intercept", "r_squared"))
MeanDifferenceResult = namedtuple(
    "MeanDifferenceResult",
    (
        "p_value",
        "mean_difference",
        "annualised_difference",
        "ci_lower",
        "ci_upper",
        "n",
        "block_length",
    ),
)
MonteCarloCalibration = namedtuple(
    "MonteCarloCalibration",
    (
        "windows",
        "realized",
        "simulated_median",
        "pit",
        "block_lengths",
        "coverage_50",
        "coverage_90",
        "mean_pit",
        "ks_statistic",
    ),
)
MonteCarloResult = namedtuple(
    "MonteCarloResult",
    (
        "final_returns",
        "max_drawdowns",
        "max_drawdown_durations",
        "return_to_vol",
        "bands",
        "paths",
        "block_length",
    ),
)
NeweyWestResult = namedtuple("NeweyWestResult", ("t_stat", "p_value", "lags"))
OptimalBlockLength = namedtuple("OptimalBlockLength", ("stationary", "circular"))
PathPermutationResult = namedtuple(
    "PathPermutationResult", ("p_value", "max_drawdown", "n_permutations")
)
RealityCheckResult = namedtuple(
    "RealityCheckResult", ("p_value", "statistic", "n_resamples", "block_length")
)
RomanoWolfResult = namedtuple(
    "RomanoWolfResult", ("p_values", "statistics", "n_resamples", "block_length")
)
SliceBootstrapResult = namedtuple(
    "SliceBootstrapResult", ("p_value", "growth", "ci_lower", "ci_upper", "n_resamples")
)
SpaResult = namedtuple(
    "SpaResult",
    ("p_value", "p_lower", "p_upper", "statistic", "n_resamples", "block_length"),
)
__all__ += [
    "BenchmarkMismatchError",
    "CovarianceResult",
    "DEFAULT_CONFIG",
    "EmptySeriesError",
    "IndicatorsNamespace",
    "InsufficientDataError",
    "InvalidFrequencyError",
    "LinearFit",
    "MeanDifferenceResult",
    "MetricsError",
    "MetricsNamespace",
    "MetricsReport",
    "MonteCarloCalibration",
    "MonteCarloResult",
    "NeweyWestResult",
    "OptimalBlockLength",
    "PathPermutationResult",
    "Prices",
    "RealityCheckResult",
    "Returns",
    "RiskFree",
    "RomanoWolfResult",
    "SliceBootstrapResult",
    "SpaResult",
    "Trade",
    "TradeConfig",
    "TradeResult",
    "__version__",
]
_results = {
    139: LinearFit,
    142: NeweyWestResult,
    190: OptimalBlockLength,
    191: MeanDifferenceResult,
    192: SliceBootstrapResult,
    193: PathPermutationResult,
    222: RealityCheckResult,
    223: SpaResult,
}


def _positive(value, label):
    import numbers

    if isinstance(value, bool) or not isinstance(value, numbers.Integral) or value < 1:
        raise ValueError(f"{label} must be >= 1")
    return int(value)


def _summary(values, bins=None):
    keys = "mean std min max count median p5 p95 pct_positive skew kurtosis".split()
    data = dict(zip(keys, compute("summary_stats", values)))
    data["count"] = int(data["count"])
    if bins is not None:
        data["histogram"] = _histogram(values, bins)
    return data


def _histogram(values, bins=50, density=False, range=None):
    import polars as pl

    rows = compute(
        "histogram",
        values,
        () if range is None else range,
        param=_positive(bins, "bins"),
        rate=int(density) * 2,
    )
    schema = dict(
        bin_start=pl.Float64,
        bin_end=pl.Float64,
        bin_center=pl.Float64,
        count=pl.UInt32,
        frequency=pl.Float64,
    )
    if density:
        schema["density"] = pl.Float64
    return pl.DataFrame(rows, schema=schema, orient="row", strict=False)


def _invoke(name, x, y=(), *args, **opts):
    if name == "move_drawdowns":
        if "move_index" in opts:
            opts["param"] = opts.pop("move_index")
        if "max_candidates" in opts:
            opts["periods"] = opts.pop("max_candidates")
        return compute(name, x, y, **opts)
    if name == "sharpe_relation" and "threshold" in opts:
        opts["param"] = opts.pop("threshold")
        return compute(name, x, y, **opts)
    if name == "stress_interval":
        if "loss_budget" in opts:
            opts["param"] = opts.pop("loss_budget")
        if "confidence" in opts:
            opts["rate"] = opts.pop("confidence")
        return compute(name, x, y, **opts)
    if name == "horizon_risk":
        if "horizon" in opts:
            opts["param"] = opts.pop("horizon")
        if "confidence" in opts:
            opts["rate"] = opts.pop("confidence")
        return compute(name, x, y, **opts)
    if __package__ and name == "trades_to_returns" and hasattr(x, "iter_rows"):
        from ._trades import trades_to_returns

        if not isinstance(y, tuple):
            opts["prices"] = y
        return trades_to_returns(x, **opts)
    import math

    if name == "annualize" and isinstance(y, (int, float)):
        year = args[0] if args else opts.pop("days_per_year", 365.25)
        if not (year > 0 and y > 0):
            raise ValueError("days and days_per_year must be positive")
        return compute(name, x, param=y, periods=year)
    if name in ("simple_dietz", "modified_dietz") and isinstance(x, (float, int)):
        flows = args[0] if args else opts.pop("flows")
        if not math.isfinite(x):
            raise ValueError("start_value must be finite")
        if not math.isfinite(y):
            raise ValueError("end_value must be finite")
        if not all(math.isfinite(v) for v in flows):
            raise ValueError("flows must be finite")
        days, period = [], 1
        if name == "modified_dietz":
            days = args[1] if len(args) > 1 else opts.pop("flow_days")
            period = args[2] if len(args) > 2 else opts.pop("period_days")
            if len(days) != len(flows):
                raise ValueError("flows and flow_days differ in length")
            if not math.isfinite(period) or period <= 0:
                raise ValueError("period_days must be positive")
            if not all(0 <= d <= period for d in days):
                raise ValueError("flow_days must lie within the period")
        return compute(name, flows, days, param=x, rate=y, periods=period)
    if name == "twr":
        y = opts.pop("transfers", y)
        if y is None:
            y = ()
        if len(y) and len(y) != len(x):
            raise ValueError("transfers length mismatch")
        if any(v is not None and math.isinf(v) for v in y):
            raise ValueError("transfers must be finite or missing")
    if (
        name == "mwr"
        and not (isinstance(y, list) and all(isinstance(d, (float, int)) for d in y))
        and not any(k in opts for k in ("param", "rate", "periods"))
    ):
        from datetime import date, datetime

        y = opts.pop("dates", y)
        if len(y) != len(x):
            raise ValueError("dates length mismatch")
        if not all(math.isfinite(v) for v in x):
            raise ValueError("amounts must be finite")
        if not all(isinstance(d, date) for d in y):
            raise TypeError("dates must be date or datetime values")
        y = [
            (d - datetime(1970, 1, 1, tzinfo=d.tzinfo)).total_seconds() / 86400
            if isinstance(d, datetime)
            else (d - date(1970, 1, 1)).days
            for d in y
        ]
    if name == "oos_aggregate" and (
        y is None or not len(x) or len(y) != 2 * len(x) or args or opts
    ):
        returns = opts.pop("window_returns", y)
        drawdowns = args[0] if args else opts.pop("window_max_dd", None)
        if len(args) > 1 or opts:
            raise TypeError("unexpected aggregate options")
        values = compute(name, x)
        if returns is not None and len(returns):
            values[6:8] = compute(name, returns)[:2]
        if drawdowns is not None and len(drawdowns):
            values[8] = compute(name, drawdowns)[2]
        return dict(
            zip(
                "sharpe_p10 sharpe_p50 sharpe_p90 sharpe_iqr sharpe_stripped consistency return_p10 return_p50 max_dd_p90".split(),
                values,
            )
        )
    if name == "walk_forward_decay":
        if len(x) != len(y):
            raise ValueError("series lengths must match")
        clean = lambda data: [
            v if v is not None and math.isfinite(v) else math.nan for v in data
        ]
        return dict(
            zip(
                "mean_decay median_decay pct_negative slope r_squared".split(),
                compute(name, clean(x), clean(y)),
            )
        )
    if name == "worst_periods" and not isinstance(y, (list, tuple)):
        opts["window"] = y
        if args:
            opts["k"] = args[0]
        y = ()
    elif args:
        raise TypeError(f"unexpected positional arguments to {name}")
    structured = type(x).__module__.startswith("polars")
    if name in ("downside_correlation", "upside_correlation") and "threshold" in opts:
        opts["param"] = opts.pop("threshold")
    if structured and name == "worst_periods":
        import polars as pl

        w = _positive(opts.pop("window", 21), "window")
        k = _positive(opts.pop("k", 5), "k")
        rows = compute(name, x, param=w, periods=k)
        return pl.DataFrame(
            rows,
            schema=dict(start=pl.Int64, end=pl.Int64, **{"return": pl.Float64}),
            orient="row",
            strict=False,
        )
    if structured and name == "drawdown_details":
        import polars as pl

        rows = compute(name, x, param=opts.pop("top_n", None) or 0)
        dates = opts.pop("dates", None)
        schema = {
            k: pl.Int64
            for k in "start valley end depth length time_to_valley recovery".split()
        }
        schema["depth"] = pl.Float64
        if dates is not None:
            for k in ("start", "valley", "end"):
                schema[k] = dates.dtype
        for row in rows:
            for i, v in enumerate(row):
                if i != 3:
                    row[i] = (
                        None
                        if v != v
                        else dates[int(v)]
                        if dates is not None and i < 3
                        else int(v)
                    )
        return pl.DataFrame(rows, schema=schema, orient="row")
    if structured and name in ("period_stats", "trailing_returns"):
        dates = opts.pop("dates", y)
        as_of = opts.pop("as_of", None)
        if len(x) != len(dates):
            raise ValueError("returns and dates length mismatch")
        pairs = sorted(
            (
                (d, v)
                for d, v in zip(dates, x)
                if d is not None and (as_of is None or d <= as_of)
            ),
            key=lambda pair: pair[0],
        )
        days, values = zip(*pairs) if pairs else ([], [])
        keys = (
            "mtd ytd m3 m6 y1 y3 y5 y10"
            if name == "trailing_returns"
            else "expected_month expected_year best_month worst_month best_year worst_year avg_up_month avg_down_month month_win_rate quarter_win_rate year_win_rate month_skew month_kurtosis"
        )
        return dict(
            zip(
                keys.split(),
                (math.nan if math.isnan(v) else v for v in compute(name, values, days)),
            )
        )
    if structured and name in (
        "monthly_returns",
        "yearly_returns",
        "weekly_returns",
        "quarterly_returns",
    ):
        import polars as pl

        dates = opts.pop("dates", y)
        if len(dates):
            if len(dates) != len(x):
                raise ValueError("date and return lengths must match")
            pairs = sorted(
                ((d, v) for d, v in zip(dates, x) if d is not None),
                key=lambda pair: pair[0],
            )
            dates, x = zip(*pairs) if pairs else ([], [])
        rows = compute(name, x, dates, param=int(not opts.pop("compounded", True)))
        period = name.split("_")[0].removesuffix("ly")
        schema = {"year": pl.Int64}
        if period == "year":
            rows = [[a, c] for a, b, c in rows]
        else:
            schema[period] = pl.Int64
        schema["return"] = pl.Float64
        return pl.DataFrame(rows, schema=schema, orient="row", strict=False)
    if name == "summary_stats" and not isinstance(y, list):
        return _summary(x, **opts)
    if name == "histogram" and not isinstance(y, list):
        return _histogram(x, **opts)
    if name == "drawdown_distribution" and "param" not in opts:
        depth = opts.pop("min_depth", 0)
        if not 0 <= depth <= 1:
            raise ValueError("min_depth must be between 0 and 1")
        opts["param"] = depth
    if structured and name == "drawdown_stats":
        return dict(
            zip(
                "max_dd max_dd_days longest_dd_days avg_dd avg_dd_days current_dd current_dd_days episodes time_underwater avg_underwater".split(),
                compute(name, x),
            )
        )

    op = operations[name][0]
    if op in (50, 51, 167, 168, 212, 213):
        if isinstance(y, (float, int)):
            opts["param"], y = y, ()
        if "confidence" in opts:
            opts["param"] = opts.pop("confidence")
        if opts.pop("method", None) == "historical":
            name = "historical_var" if op == 50 else "historical_cvar"
    if op == 130 and isinstance(y, (float, int)):
        opts["param"], y = y, ()
    if op in (52, 142) and "lags" in opts:
        lags = opts.pop("lags")
        if lags is not None:
            opts["param"] = lags
    if op in (144, 146):
        opts["param"] = opts.pop(
            "benchmark_sr" if op == 144 else "target_sr", opts.get("param", 0)
        )
        if "confidence" in opts:
            opts["rate"] = opts.pop("confidence")
    if op == 145 and structured:
        if "var_sharpe" not in opts:
            raise TypeError("var_sharpe is required")
        opts["param"] = opts.pop("n_trials")
        opts["rate"] = opts.pop("var_sharpe")
    if structured and 90 <= op <= 99 and "param" not in opts:
        opts["param"] = _config.rolling_window
    if structured and op == 65:
        import polars as pl

        rf = opts.pop("risk_free_rate", y)
        if isinstance(rf, tuple) and not rf:
            rf = _config.risk_free_rate
        if isinstance(rf, (float, int)):
            opts["rate"] = rf
            y = ()
        elif isinstance(rf, pl.Series):
            if len(rf) != len(x):
                raise MetricsError("rate series length mismatch")
            if len(rf) and not rf.cast(pl.Float64).fill_nan(None).drop_nulls().len():
                raise MetricsError("missing risk-free series")
            y = rf.cast(pl.Float64)
        else:
            raise TypeError("expected a scalar or Polars Series")
    if (
        structured
        and "risk_free_rate" in opts
        and not isinstance(opts["risk_free_rate"], (float, int, type(None)))
    ):
        if op not in (4, 5, 20, 91, 92):
            raise TypeError("subtract the rate with excess_returns first")
        x = _invoke("excess_returns", x, opts.pop("risk_free_rate"))
        opts["rate"] = 0
    if op == 52 and not len(x):
        return 0.0
    if __package__ and 222 <= op <= 224 and not isinstance(y, list):
        from ._simulation import multiple

        return multiple(name, x, **opts)
    if __package__ and op == 237 and structured:
        from ._simulation import calibration

        return calibration(x, **opts)
    if (
        190 <= op <= 194
        and __package__
        and (structured or opts or op in (192, 193) or not isinstance(y, list))
        and not any(k in opts for k in ("param", "periods", "rate"))
    ):
        from ._simulation import simulate

        return simulate(name, x, y, **opts)
    if op in (191, 192, 193, 194, 222, 223, 224, 237):
        for key in ("n_resamples", "n_permutations", "n_sims"):
            if key in opts:
                opts["param"] = opts.pop(key)
        if "seed" in opts:
            opts["rate"] = opts.pop("seed")
    if "risk_free_rate" in opts:
        opts["rate"] = opts.pop("risk_free_rate")
    if "periods_per_year" in opts:
        opts["periods"] = opts.pop("periods_per_year")
    if "rolling_period" in opts:
        opts["param"] = opts.pop("rolling_period")
    if "dates" in opts:
        y = opts.pop("dates")
    if op in (214, 215) and not isinstance(x, (tuple, list)):
        import numbers

        def count(key, v, minimum=0):
            if (
                isinstance(v, bool)
                or not isinstance(v, numbers.Integral)
                or v < minimum
            ):
                raise ValueError(f"{key} must be an integer >= {minimum}")
            return int(v)

        n = count("n", x)
        embargo = count("embargo", opts.pop("embargo", 0))
        if op == 214:
            test = count("test", opts.pop("test"), 1)
            step = opts.pop("step", None)
            mode = opts.pop("mode", "rolling")
            if mode not in ("rolling", "expanding"):
                raise ValueError("unknown mode")
            spec = [
                n,
                count("train", opts.pop("train"), 1),
                test,
                count("step", test if step is None else step, 1),
                embargo,
                int(mode == "expanding"),
            ]
            return [tuple(row) for row in compute(name, spec, **opts)]
        import numpy as np

        rows = compute(
            name, [n, count("n_splits", opts.pop("n_splits", y), 2), embargo], **opts
        )
        return [(np.r_[0:left, right:n], np.arange(a, b)) for left, right, a, b in rows]
    if op == 237 and "train" in opts:
        test = opts.pop("test")
        y = [
            opts.pop("train"),
            test,
            opts.pop("step", None) or test,
            opts.pop("embargo", 0),
            int(opts.pop("mode", "rolling") == "expanding"),
        ]
    paths = opts.pop("return_paths", False) if op == 194 else False
    result = compute(name, x, y, **opts)
    if structured and op in (143, 180):
        return tuple(result)
    if op == 144 and structured:
        return PSRResult(*result)
    if structured and (60 <= op <= 66 or 90 <= op <= 99):
        import polars as pl

        return pl.Series(x.name, result, dtype=pl.Float64).fill_nan(None)
    if op in _results:
        return _results[op](*result)
    if op == 224:
        m = (len(result) - 2) // 2
        return RomanoWolfResult(
            result[:m], result[m : 2 * m], int(result[-2]), result[-1]
        )
    if op == 237:
        rows = [result[i : i + 8] for i in range(0, len(result) - 4, 8)]
        return MonteCarloCalibration(
            [tuple(map(int, r[:4])) for r in rows],
            *[[r[j] for r in rows] for j in range(4, 8)],
            *result[-4:],
        )
    if op == 194:
        n = len(x)
        m = int(opts.get("param", operations[name][1]))
        rows = [result[i * (n + 5) : (i + 1) * (n + 5)] for i in range(m)]
        start = m * (n + 5)
        bands = [
            result[start + i * (n + 1) : start + (i + 1) * (n + 1)] for i in range(5)
        ]
        return MonteCarloResult(
            *[[r[j] for r in rows] for j in range(-4, 0)],
            bands,
            [r[: n + 1] for r in rows] if paths else None,
            result[-1],
        )
    return result


def batch_metrics(returns, width=None):
    """Fused daily metrics. Borrow contiguous native-endian float64 buffers."""
    if (
        type(returns) is np.ndarray
        and returns.ndim == 1
        and returns.dtype == np.float64
        and returns.flags.c_contiguous
    ):
        values, cols = returns, 0
    else:
        values, cols = _flat(returns)
    if cols and width is not None and width != cols:
        raise ValueError("invalid width")
    size = len(values)
    width = cols or (size if width is None else width)
    if not size:
        raise EmptySeriesError()
    if not isinstance(width, int) or width <= 0 or size % width:
        raise ValueError("invalid width")
    return _metrics(values, width)


__all__.append("batch_metrics")

indicators.IndicatorsNamespace = IndicatorsNamespace
indicators.max_drawdown = lambda prices, period=14: compute(
    "window_max_drawdown", prices, param=period
)
stats.Prices = Prices
stats.Returns = Returns
for _alias, _op in dict(
    conditional_value_at_risk="cvar",
    expected_shortfall="cvar",
    r2="r_squared",
    ror="risk_of_ruin",
    skew="skewness",
    upi="ulcer_performance_index",
    value_at_risk="var",
    win_loss_ratio="payoff_ratio",
).items():
    setattr(stats, _alias, partial(compute, _op))


indicators._MDD_BLOCK_FLOATS = 1 << 18


def _indicator(
    name,
    prices,
    period=None,
    *,
    seed=None,
    method="wilder",
    adjust=False,
    percent=False,
    annualize=False,
    periods_per_year=252,
):
    """Translate host types and options. Blood cleans prices and computes the series."""
    import numbers

    def positive(v, label):
        if isinstance(v, bool) or not isinstance(v, numbers.Integral) or v < 1:
            raise ValueError(f"{label} must be a positive integer")
        return int(v)

    all_time = name == "current_drawdown" and period is None
    w = 1 if name == "current_price" or all_time else positive(period, "period")
    periods = positive(periods_per_year, "periods_per_year")
    mode = int(percent) + 2 * int(annualize or all_time)
    if name == "ema":
        if seed not in (None, "first", "sma") or (seed == "sma" and adjust):
            raise ValueError("invalid EMA seed or adjust")
        mode = 2 if seed == "sma" else int(adjust)
    if name == "rsi":
        if method != "wilder":
            raise ValueError("only wilder RSI is supported")
        if seed not in (None, "zero", "first_change", "sma"):
            raise ValueError("invalid RSI seed")
        mode = {None: 0, "zero": 0, "first_change": 1, "sma": 2}[seed]
    if name == "trend_clarity" and w < 3:
        raise ValueError("period must be at least 3")

    def run(values):
        if not len(values):
            return []
        clean = compute("current_price", values, rate=1)
        if name == "current_price":
            return clean
        if name == "window_max_drawdown" and len(clean) > indicators._MDD_BLOCK_FLOATS:
            # Carry the preceding window across each chunk boundary.
            rows = max(1, indicators._MDD_BLOCK_FLOATS)
            output = []
            for start in range(0, len(clean), rows):
                left = max(0, start - w + 1)
                block = compute(name, clean[left : start + rows], param=w, rate=mode)
                output.extend(block[start - left :])
            return output
        return compute(name, clean, param=w, periods=periods, rate=mode)

    if type(prices).__module__.startswith("numpy"):
        return run(prices)
    import polars as pl

    def apply(s):
        if not (s.dtype.is_numeric() or s.dtype == pl.Null):
            raise TypeError("prices must be numeric")
        return pl.Series(s.name, run(s.cast(pl.Float64)), dtype=pl.Float64).fill_nan(
            None
        )

    if isinstance(prices, pl.Expr):
        return prices.map_batches(apply, return_dtype=pl.Float64)
    if isinstance(prices, pl.Series):
        return apply(prices)
    raise TypeError("expected a Polars Series or Expr")


for _name in (
    "current_price",
    "sma",
    "ema",
    "rsi",
    "cumulative_return",
    "current_drawdown",
    "std_dev_return",
    "moving_average_return",
    "trend_clarity",
    "window_max_drawdown",
):
    setattr(indicators, _name, partial(_indicator, _name))
indicators.max_drawdown = indicators.window_max_drawdown
try:
    import polars as _pl
except ImportError:
    pass
else:
    if not hasattr(_pl.Expr, "metrics"):
        _pl.api.register_expr_namespace("metrics")(MetricsNamespace)
    if not hasattr(_pl.Expr, "ind"):
        _pl.api.register_expr_namespace("ind")(IndicatorsNamespace)
