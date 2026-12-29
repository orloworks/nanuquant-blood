"""Adapt pinned functions without changing public signatures or export names."""

import ast
import json
import re
import shutil
from pathlib import Path

ORDER = json.loads(Path("scale24/metrics.json").read_text())
METRICS = set(ORDER)


def install_python(pkg):
    install_reports(pkg)
    (pkg / "_report24.py").write_text(
        Path("compat/report24.py").read_text().replace("__METRICS__", repr(ORDER))
    )
    with (pkg / "__init__.py").open("a") as f:
        f.write('\nfrom ._report24 import report24\n__all__.append("report24")\n')
    shutil.copy("compat/dispatch.py", pkg / "_dispatch.py")
    found = set()
    for path in (pkg / "core").glob("*.py"):
        lines = path.read_text().splitlines(keepends=True)
        for fn in reversed(ast.parse("".join(lines)).body):
            if not isinstance(fn, ast.FunctionDef) or fn.name not in METRICS:
                continue
            name = fn.name
            assert name not in found
            found.add(name)
            assignment = next(
                n
                for n in fn.body
                if isinstance(n, ast.Assign)
                and isinstance(n.value, ast.Call)
                and ast.unparse(n.value.func) == "validate_returns"
            )
            data = ast.unparse(assignment.targets[0])
            options = {
                "sharpe": ", periods=ann_factor",
                "sortino": ", periods=ann_factor",
                "volatility": ", periods=periods_per_year if annualize else 1",
                "omega": ", periods=periods_per_year, param=threshold",
                "cagr": ", periods=periods_per_year",
                "calmar": ", periods=periods_per_year",
                "var": ", param=confidence",
                "cvar": ", param=confidence",
                "avg_return": ", param=int(exclude_zeros)",
                "win_rate": ", param=int(exclude_zeros)",
            }.get(name, "")
            condition = {
                "sortino": "ddof == 0",
                "omega": "threshold == 0",
                "var": "sigma == 1 and 0 < confidence < 1",
                "cvar": "not strict and sigma == 1 and 0 < confidence < 1",
            }.get(name)
            indent = "        " if condition else "    "
            block = f"    if {condition}:\n" if condition else ""
            block += f"{indent}from nanuquant._dispatch import metric as _metric\n{indent}_result = _metric({name!r}, {data}{options})\n{indent}if _result is not None:\n{indent}    return _result\n"
            lines.insert(assignment.end_lineno, block)
        path.write_text("".join(lines))
    assert found == METRICS, METRICS - found


def install_ts(src):
    imports = {}
    shutil.copy("compat/metric.ts", src)
    found = set()
    for path in (src / "core").glob("*.ts"):
        text = path.read_text()
        changed = False
        for name in sorted(METRICS):
            alias = (
                "varMetric"
                if name == "var"
                else re.sub(r"_(.)", lambda m: m[1].upper(), name)
            )
            match = re.search(
                r"export function "
                + alias
                + r"\(\s*returns: number\[\](.*?)\): number \{",
                text,
                re.S,
            )
            if not match:
                continue
            assert name not in found and "export function" not in match[1]
            found.add(name)
            imports[name] = (alias, path.stem)
            args = ", options" if "options:" in match[1] else ""
            at = match.end()
            data = "returns"
            if name in {"sharpe", "sortino", "omega"}:
                data = "excess" if name == "sharpe" else "adjustedReturns"
                start = text.index(f"const {data} = validateReturns(", at)
                at = text.index("  );", start) + 4
                assert "export function" not in text[match.end() : at]
                args = ", {...options, riskFreeRate: 0, periodsPerYear: annFactor}"
            text = (
                text[:at]
                + f'\n  const fromBlood = bloodMetric("{name}", {data}{args});\n  if (fromBlood !== undefined) return fromBlood;'
                + text[at:]
            )
            changed = True
        if changed:
            path.write_text(
                text.replace(
                    "\nimport ",
                    '\nimport { bloodMetric } from "../metric";\nimport ',
                    1,
                )
            )
    assert found == METRICS, METRICS - found

    functions = [imports[name] for name in ORDER]
    template = Path("compat/report24.ts").read_text()
    declarations = "\n".join(
        f'import {{ {alias} }} from "./core/{module}";' for alias, module in functions
    )
    (src / "report24.ts").write_text(
        template.replace("// IMPORTS", declarations).replace(
            "/* FUNCTIONS */", ", ".join(alias for alias, _ in functions)
        )
    )
    with (src / "index.ts").open("a") as f:
        f.write('\nexport { report24 } from "./report24";\n')


def install_reports(pkg):
    """Reuse a call-local report in the pinned summary and full report builders."""
    path = pkg / "reports/metrics.py"
    source = path.read_text()
    functions = {
        f.name: f for f in ast.parse(source).body if isinstance(f, ast.FunctionDef)
    }
    groups = {
        "compute_returns_metrics",
        "compute_risk_metrics",
        "compute_performance_metrics",
        "compute_distribution_metrics",
    }
    replacements = {}
    seen = set()
    for name in sorted(groups | {"metrics_summary", "full_metrics"}):
        fn = functions[name]
        original = ast.get_source_segment(source, fn)
        if name in groups:
            # Keep the public signature and delegate to a private implementation
            # that can also take the shared result from full_metrics.
            private = ast.parse(original).body[0]
            private.name = "_" + name
            private.args.kwonlyargs.append(ast.arg(arg="_packed"))
            private.args.kw_defaults.append(ast.Constant(None))
            args = ["returns"] + [f"{arg.arg}={arg.arg}" for arg in fn.args.kwonlyargs]
            fn.body[1:] = ast.parse(f"return _{name}({', '.join(args)})").body
            target = private
        else:
            start = "returns_metrics" if name == "full_metrics" else "result"
            index = next(
                i
                for i, node in enumerate(fn.body)
                if isinstance(node, ast.Assign)
                and ast.unparse(node.targets[0]) == start
            )
            condition = "ppy == 252 and isinstance(rf,(int,float)) and rf == 0"
            if name == "full_metrics":
                condition += " and confidence == 0.95"
            fn.body[index:index] = ast.parse(f"""
from nanuquant._report24 import try_report24
_packed = try_report24(returns) if {condition} else None
""").body
            target = fn
        for node in ast.walk(target):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id in groups
            ):
                node.func.id = "_" + node.func.id
                node.keywords.append(
                    ast.keyword(
                        arg="_packed", value=ast.Name(id="_packed", ctx=ast.Load())
                    )
                )
            if isinstance(node, ast.Dict):
                for i, value in enumerate(node.values):
                    if (
                        isinstance(value, ast.Call)
                        and isinstance(value.func, ast.Name)
                        and value.func.id in METRICS
                    ):
                        key = value.func.id
                        if name in groups:
                            seen.add(key)
                        node.values[i] = ast.parse(
                            f"_packed[{key!r}] if _packed is not None else {ast.unparse(value)}",
                            mode="eval",
                        ).body
        updated = ast.unparse(fn)
        if name in groups:
            private.body = private.body[1:]
            updated += "\n\n" + ast.unparse(private)
        replacements[original] = updated
    assert seen == METRICS, METRICS - seen
    for original, updated in replacements.items():
        assert source.count(original) == 1
        source = source.replace(original, updated)
    path.write_text(source)
