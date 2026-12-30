"""Replay public named examples with a bit-exact check on every native call."""

from pathlib import Path
import json
import sys

import numpy as np

sys.path.insert(0, str(Path("dist").resolve()))
import nanuquant_blood as nq

bridge = nq._bridge
assert set(bridge._fast) == {"compute", "metrics", "report24"}
calls = {}
invoke = bridge._invoke


def bits(value):
    if isinstance(value, dict):
        return tuple((k, bits(v)) for k, v in value.items())
    a = np.asarray(value)
    return type(value), a.shape, a.dtype, a.tobytes()


def checked(name, values):
    result = invoke(name, values)
    control = bridge._portable(name, values)
    assert bits(result) == bits(control), name
    calls[name] = calls.get(name, 0) + 1
    return result


bridge._invoke = checked
cases = json.loads(Path("library/examples.json").read_text())
for name, case in cases.items():
    getattr(nq, name)(case["x"], case["y"], **case["options"])
x = np.array([0.01, -0.03, 0.04, -0.01])
nq.batch_metrics(x)
nq.sharpe(x)
nq.try_report24(x)
assert set(calls) == set(bridge._fast)
print(len(cases), "named examples replayed, bit-identical bridge outputs", calls)
