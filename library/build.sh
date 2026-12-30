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
# Reuse a verified archive between builds. A source checkout works offline.
rev=f80f3f7dc7fe0a953e502faee6e9f314567ab8c9
digest=8815aa4f90483ceb1f70c3749e03ef4463f65d6b2e8d562d0693a40154344eaa
bridge=${BLOOD_BRIDGE_SRC:-}
if [[ -z "$bridge" ]]; then
  archive=.work/bridge-$rev.tar.gz
  if [[ ! -f "$archive" ]]; then
    curl -fsSL --retry 3 "https://codeload.github.com/orloworks/blood-bridge/tar.gz/$rev" -o "$archive.part"
    mv "$archive.part" "$archive"
  fi
  echo "$digest  $archive" | shasum -a 256 -c -
  bridge="$stage/bridge"
  mkdir -p "$bridge"
  tar -xzf "$archive" --strip-components=1 -C "$bridge"
fi
python3 "$bridge/scripts/embed.py" nanuquant dist/_blood_bridge
cp bindings/*.* LICENSE LICENSE-ts LICENSE-scipy NOTICE LICENSE-gs-quant dist/
.work/ts/node_modules/.bin/esbuild bindings/calendars.mts --format=esm --target=esnext --outfile=dist/calendars.mjs
.work/ts/node_modules/.bin/esbuild bindings/exceptions.mts --format=esm --target=esnext --outfile=dist/exceptions.mjs
python3 library/package.py
