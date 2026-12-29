#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
base=$PWD/.work
venv=$base/release-venv
(cd .work/py && UV_PROJECT_ENVIRONMENT="$venv" uv sync --frozen --extra dev --extra reports --no-install-project --python 3.12.16)
uv pip install --python "$venv/bin/python" --reinstall --no-deps dist/compat/nanuquant-*.whl
NANUQUANT_BLOOD_SHARPE=1 "$venv/bin/python" compat/check.py
rm -rf "$base/release-check"
mkdir -p "$base/release-check"
cp compat/check.mjs "$base/release-check/"
npm install --ignore-scripts --no-audit --no-fund --prefix "$base/release-check" "$PWD"/dist/compat/*.tgz
(cd "$base/release-check" && node check.mjs)
(cd "$base/release-ts" && npm run typecheck && npm test -- --minWorkers=1 --maxWorkers=4)
cp -r "$base/py/scripts" "$base/py/tests" "$base/py/pyproject.toml" "$base/release-check/"
(cd "$base/release-check" && "$venv/bin/python" -m pytest -o addopts= -q -rs --tb=short tests)
