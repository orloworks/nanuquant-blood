"""Independent regression checks for the block-reduction boundaries."""

import json
import math
from pathlib import Path
import random
import subprocess
import sys
import tempfile

from common import cmd, save

rng = random.Random(79321)
cases = {}
for length in [
    3,
    4,
    5,
    11,
    12,
    15,
    16,
    17,
    31,
    32,
    33,
    63,
    64,
    65,
    127,
    128,
    129,
    255,
    256,
    257,
    383,
    384,
    385,
    2520,
]:
    for base in [-0.004, 0.01, 0.03125]:
        for step in [0, 1e-16, 1e-13]:
            values = [base + step * rng.randint(-5, 5) for _ in range(length)]
            label = f"{length}/{base}/{step}"
            cases[label] = values
            missing = values.copy()
            missing.insert(min(127, length // 2), None)
            cases[label + "/null"] = missing

# The original sweep also includes a deliberately ill-conditioned 252-day case.
for n in range(1, 253):
    cases[f"constant-{n}"] = [0.01] * n

library = "--library" in sys.argv
if library:
    for n in (252, 2520):
        cases[f"near-{n}"] = [0.01 + (i % 5 - 2) * 1e-13 for i in range(n)]

with tempfile.TemporaryDirectory(dir=".work") as directory:
    root = Path(directory)
    (root / ".work").mkdir()
    for path in [
        "worker.py",
        "worker.mjs",
        "glue.mjs",
        ".work/risk.so",
        ".work/risk.wasm",
    ]:
        source = Path(path)
        if library:
            source = {
                ".work/risk.so": Path("dist/libnanuquant.so"),
                ".work/risk.wasm": Path("dist/nanuquant.wasm"),
            }.get(path, source)
        (root / path).symlink_to(source.resolve())
    (root / ".work/cases.json").write_text(json.dumps(list(cases.values())))

    def run(k):
        return json.loads(subprocess.check_output(cmd(k, "cases"), cwd=root))

    reference = run("py")
    summary = {}
    for k in ("native", "wasm"):
        rows = run(k)
        errors = []
        failed = []
        for name, actual, expected in zip(cases, rows, reference, strict=True):
            for idx in (3, 8):
                a, b = actual[idx], expected[idx]
                assert math.isfinite(a) and math.isfinite(b)
                error = abs(a - b)
                limit = 1e-12 + 1e-9 * abs(b)
                errors.append((error, name, a, b, error / limit))
                if error > limit:
                    failed.append([name, idx, a, b])
        summary[k] = dict(
            series=len(cases),
            comparisons=len(errors),
            failures=failed,
            largest_absolute=max(errors),
            largest_tolerance_fraction=max(e[-1] for e in errors),
        )
    if library:
        sys.path.insert(0, str(Path("dist").resolve()))
        import nanuquant_blood as nq
        import numpy as np

        expected = [row[3] for row in reference]
        actual = []
        for series in cases.values():
            x = np.asarray(series, dtype=np.float64)
            batch = nq._bridge.metrics(x, len(x), 0, {"length": 5, "capacity": 5})
            single = nq._bridge.compute(
                x, [], 4, 252, 0, 0, {"length": 1, "capacity": len(x)}
            )
            assert single["status"] == batch["status"] == 1
            actual.append([batch["values"][3], single["values"][0], nq.sharpe(series)])
        node = subprocess.check_output(
            ["node", "tests/sharpe.mjs"],
            input=json.dumps(list(cases.values())),
            text=True,
        )
        for target, values in [
            ("native-bridge", actual),
            ("wasm-bridge", json.loads(node)),
        ]:
            np.testing.assert_allclose(
                values,
                np.repeat(np.array(expected)[:, None], 3, axis=1),
                rtol=1e-9,
                atol=1e-12,
                err_msg=target,
            )
            summary[target] = dict(
                series=len(cases), comparisons=3 * len(cases), failures=[]
            )
        Path(".work/sharpe-check.json").write_text(json.dumps(summary, indent=2) + "\n")
        for target, result in summary.items():
            print(
                target,
                result["comparisons"],
                "comparisons,",
                len(result["failures"]),
                "failures",
            )
    else:
        save("boundaries", summary)
    if any(v["failures"] for v in summary.values()):
        raise SystemExit("Additional Sharpe regression found")
