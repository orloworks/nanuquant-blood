"""Build the public Python module layout from the standalone operation table."""

from types import ModuleType
import sys


def register(package):
    parent = sys.modules[package]

    def module(path, names):
        qualified = package + "." + path
        mod = ModuleType(qualified)
        mod.__package__ = qualified.rpartition(".")[0]
        sys.modules[qualified] = mod
        setattr(sys.modules[mod.__package__], path.split(".")[-1], mod)
        mod.__all__ = names.split()
        for name in mod.__all__:
            setattr(mod, name, getattr(parent, name))
        return mod

    module("config", "MetricsConfig DEFAULT_CONFIG get_config set_config reset_config")
    module(
        "exceptions",
        "MetricsError EmptySeriesError InsufficientDataError BenchmarkMismatchError InvalidFrequencyError",
    )
    module("core", "")
    module(
        "core.timeseries",
        "cumulative_returns equity_curve drawdown_details drawdown_distribution summary_stats histogram worst_periods weekly_returns monthly_returns quarterly_returns yearly_returns drawdown_stats",
    )
    module("core.utils", "compound_returns")
    module("core.risk", "max_drawdown volatility")
    ind = parent.indicators
    namespace = module("indicators", "")
    namespace.core = namespace
    vars(namespace).update(vars(ind))
    from . import _institutional as inst

    sys.modules[package + ".institutional"] = inst
    parent.institutional = inst
    for name in "newey_west_se historical_var entropic_var cornish_fisher_var probabilistic_sharpe_ratio expected_max_sharpe deflated_sharpe_ratio minimum_track_record_length downside_correlation upside_correlation".split():
        setattr(inst, name, getattr(parent, name))
    inst.parametric_var = parent.var
    inst.modified_var = parent.cornish_fisher_var
    for name in (
        "_helpers",
        "robustness",
        "execution",
        "var_extensions",
        "portfolio",
        "systemic",
        "volatility",
    ):
        sys.modules[package + ".institutional." + name] = inst
        setattr(inst, name, inst)
    module("core.periods", "period_stats trailing_returns")
    module("core.cashflow", "annualize modified_dietz simple_dietz mwr twr")
    reports = module(
        "reports",
        "MetricsReport full_metrics metrics_summary generate_html_report save_html_report",
    )

    def section(key):
        def compute(returns, benchmark=None, **options):
            return parent.full_metrics(returns, benchmark, **options)[key]

        return compute

    for key in parent._sections:
        if key != "summary":
            setattr(reports, "compute_" + key, section(key))
    reports.metrics = reports
    sys.modules[package + ".reports.metrics"] = reports
    from . import _simulation

    advanced = module("advanced", "")
    advanced.resampling = _simulation
    sys.modules[package + ".advanced.resampling"] = _simulation
    from . import _trades

    parent.trades = _trades
    sys.modules[package + ".trades"] = sys.modules[package + ".trades.equity"] = _trades
    _trades.equity = _trades
