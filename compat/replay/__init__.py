"""Install the host replay modules with the fused daily report as their profile."""

import shutil
from pathlib import Path

from .check import verify

HERE = Path(__file__).parent


def inject(target, anchor, block):
    source = (HERE / target.name).read_text()
    if target.exists() or source.count(anchor) != 1:
        raise ValueError(f"Unexpected diagnostics source in {target}")
    target.write_text(source.replace(anchor, block + anchor))


def install_search(target, changes):
    """Use Blood for the screen and retain scalar checks for all surviving moves."""
    text = (HERE / target.name).read_text()
    if target.exists():
        raise ValueError(f"Unexpected upstream search module in {target}")
    for old, new in changes:
        if text.count(old) != 1:
            raise ValueError(f"Unexpected search source at {old}")
        text = text.replace(old, new)
    target.write_text(text)


def install_python(pkg):
    verify()
    advanced = pkg / "advanced"
    if (advanced / "paths.py").exists() or (advanced / "_daily.py").exists():
        raise ValueError(
            "Upstream replay detected. Remove the replay backport before updating pins."
        )
    inject(
        advanced / "horizon.py",
        "    losses = _window_losses(values, h)",
        """    from ._accelerate import try_horizon
    packed = try_horizon(values, h, confidence)
    if packed is not None:
        return HorizonRisk(h, confidence, *packed)
""",
    )
    shutil.copy(HERE / "accelerate.py", advanced / "_accelerate.py")
    shutil.copy(HERE / "_exact.py", advanced)
    inject(
        advanced / "decisions.py",
        "    relation = sharpe_relation(values.tolist(), threshold)",
        """    if threshold == 0:
        from ._accelerate import try_sign
        result = try_sign(values)
        if result is not None:
            return result
""",
    )
    inject(
        advanced / "stress.py",
        "    return stress_interval(np.sort(base)",
        """    from ._accelerate import try_stress
    bounds = try_stress(base, stress, budget, confidence)
    if bounds is not None:
        return None if bounds[0] == -1 else (bounds[0], bounds[1])
""",
    )
    shutil.copy(HERE / "paths.py", advanced)
    shutil.copy(HERE / "fragility_report.py", advanced)
    shutil.copy(HERE / "strategy_replay.py", advanced)
    install_search(
        advanced / "search.py",
        [
            (
                "    reference = _profile(data)",
                """    from .._dispatch import scalar_reference
    from ._accelerate import try_moves
    reference = scalar_reference(_profile, data)
    scores = try_moves(data, source, attempts)""",
            ),
            (
                "        depth, longest = _score(candidate)",
                """        if scores is None:
            depth, longest = _score(candidate)
        else:
            i = 2 * (dest - source - 1)
            depth, longest = scores[i], int(scores[i + 1])""",
            ),
            (
                "metrics = _profile(candidate)",
                "metrics = scalar_reference(_profile, candidate)",
            ),
        ],
    )
    (advanced / "_daily.py").write_text(
        "from .._report24 import report24 as daily_metrics\n"
    )
    names = ["PathEpisode", "PathSensitivity", "PathSummary", "path_sensitivity"]
    for directory, module in [(advanced, ".paths"), (pkg, ".advanced")]:
        with (directory / "__init__.py").open("a") as out:
            fragility = ".fragility_report" if directory == advanced else ".advanced"
            report = [
                "FragilityScenario",
                "PositionSummary",
                "StrategyFragilityReport",
                "StrategyPositions",
                "TradingActivity",
                "strategy_fragility_report",
            ]
            out.write(
                f"\nfrom {fragility} import {', '.join(report)}\n__all__.extend({report!r})\n"
            )
            strategy = ".strategy_replay" if directory == advanced else ".advanced"
            replay = [
                "ExecutionScenario",
                "ReplayBar",
                "ReplayComparison",
                "ReplayRun",
                "ReplayState",
                "StrategyReplay",
                "strategy_replay",
            ]
            out.write(
                f"\nfrom {strategy} import {', '.join(replay)}\n__all__.extend({replay!r})\n"
            )
            search = ".search" if directory == advanced else ".advanced"
            out.write(
                f"\nfrom {search} import CounterexampleResult, counterexample_search\n"
            )
            out.write(
                '__all__.extend(["CounterexampleResult", "counterexample_search"])\n'
            )
            decision = ".decisions" if directory == advanced else ".advanced"
            exports = [
                "SharpeDecision",
                "OosSharpeDecisions",
                "sharpe_decision",
                "oos_sharpe_decisions",
            ]
            out.write(
                f"\nfrom {decision} import {', '.join(exports)}\n__all__.extend({exports!r})\n"
            )
            out.write(
                "\nfrom .horizon import HorizonRisk, horizon_risk\n"
                if directory == advanced
                else "\nfrom .advanced import HorizonRisk, horizon_risk\n"
            )
            out.write('__all__.extend(["HorizonRisk", "horizon_risk"])\n')
            stress = ".stress" if directory == advanced else ".advanced"
            out.write(
                f"from {stress} import ReverseStressResult, StressOffset, reverse_stress_test\n"
            )
            out.write(
                '__all__.extend(["ReverseStressResult", "StressOffset", "reverse_stress_test"])\n'
            )
            out.write(
                f"\nfrom {module} import {', '.join(names)}\n__all__.extend({names!r})\n"
            )


def install_ts(src):
    core = src / "core"
    if (core / "paths.ts").exists() or (core / "daily.ts").exists():
        raise ValueError(
            "Upstream replay detected. Remove the replay backport before updating pins."
        )
    inject(
        core / "horizon.ts",
        "  const losses = windowLosses(data, horizon);",
        "  const packed = tryHorizon(data, horizon, confidence);\n  if (packed) return packed;\n",
    )
    with (core / "horizon.ts").open("a") as out:
        out.write('\nimport { tryHorizon } from "./accelerate";\n')
    shutil.copy(HERE / "accelerate.ts", core)
    shutil.copy(HERE / "exact.ts", core)
    inject(
        core / "decisions.ts",
        "  return [sharpeRelation(data, threshold)",
        """  if (threshold === 0) {
    const result = trySign(data);
    if (result) return result;
  }
""",
    )
    with (core / "decisions.ts").open("a") as out:
        out.write('\nimport { trySign } from "./accelerate";\n')
    inject(
        core / "stress.ts",
        "  return stressInterval(base.sort()",
        """  const bounds = tryStress(base, stress, budget, confidence);
  if (bounds) return bounds[0] === -1 ? null : bounds;
""",
    )
    with (core / "stress.ts").open("a") as out:
        out.write('\nimport { tryStress } from "./accelerate";\n')
    shutil.copy(HERE / "paths.ts", core)
    shutil.copy(HERE / "fragilityReport.ts", core)
    shutil.copy(HERE / "strategyReplay.ts", core)
    install_search(
        core / "search.ts",
        [
            (
                "  const reference = profile(data);",
                """  const reference = scalarReference(profile, data);
  const scores = tryMoves(data, source, attempts);""",
            ),
            (
                "    const [depth, longest] = score(work);",
                """    const i = 2 * (dest - source - 1);
    const [depth, longest] = scores ? [scores[i], scores[i + 1]] : score(work);""",
            ),
            (
                "const metrics = profile(work);",
                "const metrics = scalarReference(profile, work);",
            ),
        ],
    )
    with (core / "search.ts").open("a") as out:
        out.write('\nimport { tryMoves } from "./accelerate";\n')
        out.write('import { scalarReference } from "../metric";\n')
    (core / "daily.ts").write_text(
        'export { report24 as dailyMetrics } from "../report24";\n'
    )
    with (src / "index.ts").open("a") as out:
        out.write('\nexport { horizonRisk } from "./core/horizon";\n')
        out.write(
            'export type { HorizonRisk, HorizonRiskOptions } from "./core/horizon";\n'
        )
        out.write('\nexport { pathSensitivity } from "./core/paths";\n')
        out.write(
            'export type { PathEpisode, PathMetrics, PathSensitivity, PathSummary } from "./core/paths";\n'
        )
        out.write('export { reverseStressTest } from "./core/stress";\n')
        out.write(
            'export type { ReverseStressOptions, ReverseStressResult, StressOffset } from "./core/stress";\n'
        )
        out.write(
            'export { sharpeDecision, oosSharpeDecisions } from "./core/decisions";\n'
        )
        out.write(
            'export type { SharpeDecisionOptions, SharpeDecision, OosSharpeDecisions } from "./core/decisions";\n'
        )
        out.write('export { counterexampleSearch } from "./core/search";\n')
        out.write(
            'export type { CounterexampleOptions, CounterexampleResult } from "./core/search";\n'
        )
        out.write('export { strategyFragilityReport } from "./core/fragilityReport";\n')
        out.write(
            'export type { FragilityScenario, PositionSummary, StrategyFragilityOptions, '
            'StrategyFragilityReport, StrategyPositions, TradingActivity } from "./core/fragilityReport";\n'
        )
        out.write('export { strategyReplay } from "./core/strategyReplay";\n')
        out.write(
            'export type { ExecutionScenario, ReplayBar, ReplayComparison, ReplayRun, '
            'ReplayState, StrategyReplay, StrategyReplayOptions } from "./core/strategyReplay";\n'
        )
