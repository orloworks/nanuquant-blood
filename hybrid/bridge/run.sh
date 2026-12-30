#!/usr/bin/env bash
# Requires built, adjacent nanuquant-blood and blood-stats checkouts and compat/check.sh.
set -euo pipefail
cd "$(dirname "$0")/../.."
export OPENBLAS_NUM_THREADS=1 POLARS_MAX_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
export BLOOD=${BLOOD:-"$PWD/.work/blood"}
stage=$(mktemp -d "$PWD/.work/before-bridge.XXXXXX")
trap 'rm -rf "$stage"' EXIT
export BASELINE="$stage"
mkdir -p "$stage/nq/.work" "$stage/stats" .work/timing
git archive 70586b5467a0f0887749b3395a48aaf207bc7918 | tar -x -C "$stage/nq"
git -C ../blood-stats archive e113df29843a9e4b70e14839df7603bd235ad82c | tar -x -C "$stage/stats"
ln -s "$PWD/.work/py" "$stage/nq/.work/py"
ln -s "$PWD/.work/ts" "$stage/nq/.work/ts"
(
  cd "$stage/nq"
  ./library/build.sh
  # Isolate host overhead by using the exact same kernel bytes for both bindings.
  cp "$OLDPWD/dist/libnanuquant.so" "$OLDPWD/dist/nanuquant.wasm" dist/
  python3 compat/build.py
)
for run in 1 2 3; do
  .work/release-venv/bin/python hybrid/bridge/compare.py
  node hybrid/bridge/compare.mjs
  for target in native wasm; do
    mv ".work/timing/$target.json" ".work/timing/$target-$run.json"
  done
done
python3 hybrid/bridge/summary.py
