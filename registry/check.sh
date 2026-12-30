#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
check=$PWD/.work/registry-check
rm -rf "$check"
mkdir -p "$check"
uvx twine check --strict dist/registry/pypi/*.whl
uv venv --python 3.12 "$check/venv"
uv pip install --python "$check/venv/bin/python" dist/registry/pypi/*-cp312-*.whl
"$check/venv/bin/python" -c 'import nanuquant_blood as nq, numpy as np; assert len(nq.report24(np.array([.01,-.02,.015,.004]))) == 24'
for first in nanuquant nanuquant_blood; do
  PYTHONPATH="$PWD/.work/py" "$check/venv/bin/python" - "$first" <<'PY'
import importlib, sys
importlib.import_module(sys.argv[1])
import nanuquant, nanuquant_blood as nq, polars as pl
from unittest.mock import patch
from nanuquant_blood import _blood
assert nq.__version__ == "0.4.0"
assert pl.Expr.metrics is not pl.Expr.blood_metrics
assert pl.Expr.ind is not pl.Expr.blood_ind
x = pl.Series([.01, -.02, .015, .004])
with patch.object(_blood, "compute", wraps=_blood.compute) as compute:
    assert abs(nq.sharpe(x) - nanuquant.sharpe(x)) < 1e-10
    compute.assert_called_once()
PY
done
uv pip install --python "$check/venv/bin/python" msgspec
"$check/venv/bin/python" compat/check.py --registry
npm publish --ignore-scripts --dry-run --access public dist/registry/npm/*.tgz
npm install --ignore-scripts --no-audit --no-fund --prefix "$check" "$PWD"/dist/registry/npm/*.tgz "$PWD/.work/ts"
sed 's/nanuquant-ts/nanuquant-blood-ts/g' compat/check.mjs > "$check/check.mjs"
(cd "$check" && node check.mjs)
(cd "$check" && "$check/venv/bin/python" ../../compat/replay/strategy.py --registry)
"$check/venv/bin/python" experiments/check.py --registry
