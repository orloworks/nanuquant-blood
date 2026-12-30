#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
compiler=${BLOOD:-"$PWD/.work/blood"}
mkdir -p .work dist
stage=$(mktemp -d "$PWD/.work/library-XXXXXX")
trap 'rm -rf "$stage"' EXIT
cp library/*.blood "$stage/"
python3 reduction.py "$stage/lib.blood" dist/polars-profile.json
(
 cd "$stage"
 "$compiler" check
 "$compiler" test --release
 "$compiler" build risk --release --emit cdylib -o ../../dist/libnanuquant.so --emit-header ../../dist/nanuquant.h
 "$compiler" build risk --release --emit cdylib --target wasm32-unknown-unknown -o ../../dist/nanuquant.wasm
)
# The pinned generator is source-only and works without a network connection.
bridge=${BLOOD_BRIDGE_SRC:-}
if [[ -z "$bridge" ]]; then
  shasum -a 256 -c vendor/blood-bridge.sha256
  bridge="$stage/bridge"
  mkdir -p "$bridge"
  tar -xzf vendor/blood-bridge.tar.gz -C "$bridge"
fi
py="${NQ_BUILD_PYTHON:-$PWD/.work/py/.venv/bin/python}"
"$py" "$bridge/scripts/embed.py" nanuquant dist/_blood_bridge --compile
python3 compat/replay/check.py
cp compat/replay/_exact.py dist/
.work/ts/node_modules/.bin/esbuild compat/replay/exact.ts --format=esm --target=es2022 --outfile=dist/exact.mjs
cp bindings/*.* LICENSE LICENSE-ts LICENSE-scipy NOTICE LICENSE-gs-quant dist/
.work/ts/node_modules/.bin/esbuild bindings/calendars.mts --format=esm --target=esnext --outfile=dist/calendars.mjs
.work/ts/node_modules/.bin/esbuild bindings/exceptions.mts --format=esm --target=esnext --outfile=dist/exceptions.mjs
"$py" library/package.py
