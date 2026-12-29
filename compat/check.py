"""Verify that the installed distribution really dispatches to native Blood."""

from pathlib import Path
from unittest.mock import patch

import polars as pl
import nanuquant as nq
from nanuquant import _blood, indicators

assert "site-packages" in Path(nq.__file__).parts
assert nq.__version__ == "0.17.0+blood.1"
prices = pl.Series("close", [100.0, 90.0, 110.0, 88.0])
with patch.object(_blood, "compute", wraps=_blood.compute) as compute:
    assert abs(nq.sharpe(pl.Series([0.01, 0.0, -0.01]))) < 1e-12
    out = (
        prices.to_frame()
        .lazy()
        .select(indicators.max_drawdown(pl.col("close"), 2))
        .collect()
    )
    assert out.to_series().to_list() == [None, 0.1, 0.0, 0.2]
    assert {call.args[0] for call in compute.call_args_list} == {
        "sharpe",
        "window_max_drawdown",
    }
    compute.reset_mock()
    assert nq.sharpe(pl.Series([0.0, 0.0])) == 0
    assert compute.call_count == 0
print("Installed native dispatch and constant-series fallback passed")
