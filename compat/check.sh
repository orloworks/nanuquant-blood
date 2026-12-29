#!/usr/bin/env bash
set -euo pipefail
export POLARS_MAX_THREADS=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
cd "$(dirname "$0")/.."
base=$PWD/.work
venv=$base/release-venv
(cd .work/py && UV_PROJECT_ENVIRONMENT="$venv" uv sync --frozen --extra dev --extra reports --no-install-project --python 3.12.16)
uv pip install --python "$venv/bin/python" --reinstall --no-deps dist/compat/nanuquant-0.17.0+blood.2-*.whl
"$venv/bin/python" compat/check.py
rm -rf "$base/release-check"
mkdir -p "$base/release-check"
cp compat/check.mjs "$base/release-check/"
npm install --ignore-scripts --no-audit --no-fund --prefix "$base/release-check" "$PWD"/dist/compat/nanuquant-ts-3.2.0-blood.2.tgz
for ext in d.ts d.mts; do
  cmp "$base/ts/dist/index.$ext" "$base/release-check/node_modules/nanuquant-ts/dist/index.$ext"
done
(cd "$base/release-check" && node check.mjs)
(cd "$base/release-ts" && npm run typecheck && npm test -- --minWorkers=1 --maxWorkers=4)
cp -r "$base/py/scripts" "$base/py/tests" "$base/py/pyproject.toml" "$base/release-check/"
(cd "$base/release-check" && "$venv/bin/python" -m pytest -o addopts= -q -rs --tb=short tests)
