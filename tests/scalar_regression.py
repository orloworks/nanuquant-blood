"""Native regression check against a pre-optimization release library.

Pass the old .so as the sole argument. Run from the repository root after
building the optimized package. No prior binary is needed for selection.py.
"""

import ctypes as c, math, random, sys
from pathlib import Path
import hashlib, json

sys.path.insert(0, "dist")
import nanuquant_blood as api

original = Path(sys.argv[1]).resolve()
expected = json.loads(Path("scale24/baseline/environment.json").read_text())["hashes"][
    "dist/libnanuquant.so"
]
assert hashlib.sha256(original.read_bytes()).hexdigest() == expected
old = c.CDLL(str(original))
old.nq.argtypes = api._lib.nq.argtypes
rng = random.Random(23)
count = 0


def run(lib, values, op, q, size):
    n = len(values)
    src = (c.c_double * n)(*values)
    z = (c.c_double * size)()
    ret = lib.nq(src, n, None, 0, op, 252, q, 0.015, z, size)
    assert not lib.blood_last_trap_code()
    return ret, z[0]


for n in list(range(1, 53)) + [
    63,
    64,
    65,
    99,
    127,
    128,
    129,
    255,
    256,
    257,
    1001,
    4096,
]:
    for a in [
        [rng.gauss(0, 0.05) for _ in range(n)],
        [rng.choice([-0.02, 0, 0.01, math.nan]) for _ in range(n)],
        [0.0] * n,
        [0.02] * n,
        [-0.03] * n,
        [rng.choice([-0.1, 0.2, -1.0, -1.1, 0, math.nan]) for _ in range(n)],
        [math.nan] * n,
    ]:
        for op in range(1, 56):
            params = (
                [0.05, 0.5, 0.95, 1.0, 0.0]
                if op in range(42, 47)
                else (
                    [0.0, 0.01]
                    if op in (8, 13, 20)
                    else [0.95]
                    if op in (50, 51)
                    else [0.0]
                )
            )
            for q in params:
                before = run(old, a, op, q, n)
                after = run(api._lib, a, op, q, 1 if 6 <= op <= 39 else n)
                assert before == after or (
                    before[0] == after[0]
                    and math.isnan(before[1])
                    and math.isnan(after[1])
                ), (op, q, n, before, after, a[:10])
                count += 1
print(count, "differential checks passed")
