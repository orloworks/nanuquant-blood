#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
test "$(uname -sm)" = 'Linux x86_64'
test -z "$(git status --porcelain)" || { echo "Commit changes before packaging" >&2; exit 1; }
version=blood.4
revision=$(git rev-parse HEAD)
out="dist/releases/$version-${revision:0:12}"
test ! -e "$out" || { echo "Release directory already exists: $out" >&2; exit 1; }
unset BLOOD NANUQUANT_BLOOD NANUQUANT_BLOOD_SHARPE
./setup.sh --hybrid
./library/build.sh
python3 compat/build.py
./compat/check.sh
mkdir -p dist/releases
stage=$(mktemp -d dist/releases/.staging-XXXXXXXX)
trap 'rm -rf "$stage"' EXIT
cp "dist/compat/nanuquant-0.17.0+$version-py3-none-linux_x86_64.whl" \
   "dist/compat/nanuquant-ts-3.2.0-$version.tgz" "$stage/"
{
  echo "source $revision"
  echo "python-reference $(git -C .work/py rev-parse HEAD)"
  echo "ts-reference $(git -C .work/ts rev-parse HEAD)"
  .work/blood --version
  .work/release-venv/bin/python --version
  node --version
} >"$stage/BUILD.txt"
(cd "$stage" && sha256sum BUILD.txt *.whl *.tgz > SHA256SUMS && sha256sum -c SHA256SUMS)
mv -T "$stage" "$out"
echo "Verified bundle: $out"
