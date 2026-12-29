#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
compiler=${BLOOD:-"$PWD/.work/blood"}
mkdir -p .work dist
stage=$(mktemp -d "$PWD/.work/library-XXXXXX")
trap 'rm -rf "$stage"' EXIT
cp library/*.blood risk/lib.blood "$stage/"
(
 cd "$stage"
 "$compiler" check
 "$compiler" test --release
 "$compiler" build risk --release --emit cdylib -o ../../dist/libnanuquant.so --emit-header ../../dist/nanuquant.h
 "$compiler" build risk --release --emit cdylib --target wasm32-unknown-unknown -o ../../dist/nanuquant.wasm
)
cp bindings/*.* LICENSE LICENSE-ts LICENSE-scipy NOTICE LICENSE-gs-quant dist/
.work/ts/node_modules/.bin/esbuild bindings/calendars.mts --format=esm --target=esnext --outfile=dist/calendars.mjs
.work/ts/node_modules/.bin/esbuild bindings/exceptions.mts --format=esm --target=esnext --outfile=dist/exceptions.mjs
python3 library/package.py
