import sys, json, subprocess
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path("dist").resolve()))
import nanuquant_blood as lib

for c in json.loads(subprocess.check_output(["node", "tests/optimizer.mjs"])):
    expected = c["expected"]
    n = len(expected["weights"])

    def objective(w):
        return sum((v - (i + 1) * 2 / (n * (n + 1))) ** 2 for i, v in enumerate(w))

    native = lib.optimize_weights(
        objective, n, min_weight=0.05, max_weight=0.8, seed=57
    )
    for result in [native, c["actual"]]:
        np.testing.assert_allclose(
            result["weights"], expected["weights"], atol=1e-12, rtol=1e-9
        )
        assert (
            result["iterations"] == expected["iterations"]
            and result["converged"] == expected["converged"]
        )
        np.testing.assert_allclose(
            result.get("objectiveValue", result.get("objective_value")),
            expected["objectiveValue"],
            atol=1e-12,
            rtol=1e-9,
        )
print("optimizer checks passed")
