"""Adapt pinned functions without changing public signatures or export names."""

import ast
import json
import re
import shutil
from pathlib import Path

ORDER = json.loads(Path("scale24/metrics.json").read_text())
METRICS = set(ORDER)


def install_python(pkg):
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
