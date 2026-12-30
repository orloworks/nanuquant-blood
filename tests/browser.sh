#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
scratch=$(mktemp -d "$PWD/.work/browser-XXXXXX")
trap 'rm -rf "$scratch"' EXIT
cat > "$scratch/entry.mjs" <<'JS'
import {createNanuQuant} from '../../dist/index.mjs'
import bytes from '../../dist/nanuquant.wasm'
const api=createNanuQuant(bytes)
const returns=[.02,-.01,.03]
const moves=api.moveDrawdowns([-.5,1,-.5,1],{moveIndex:1,maxCandidates:2})
if(moves.join()!=="-0.75,3,-0.75,3")throw Error("move drawdowns")
const [sign,method]=api.sharpeRelation([1,-1])
if(sign!==0||method!==3||api.sharpeRelation([1,-1,Number.MIN_VALUE])[0]!==1)throw Error("exact sign")
const horizon=api.horizonRisk([.01,NaN,-.25,.125],{horizon:2})
const bounds=api.stressInterval([.375],[1,0,0,0],{lossBudget:.5,confidence:.375})
if(bounds[0]===.5&&bounds[1]===.5&&horizon[7]===2&&horizon[8]===4&&Math.abs(api.sharpe(returns)-10.167822548835883)<1e-10&&api.batchMetrics(returns)[2]<0&&api.fomcCalendar().events.length>0)document.body.textContent="browser passed"
JS
.work/ts/node_modules/.bin/esbuild "$scratch/entry.mjs" --bundle --loader:.wasm=binary --platform=browser --outfile="$scratch/smoke.js"
echo '<!doctype html><body><script src="smoke.js"></script></body>' >"$scratch/index.html"
chromium --headless --disable-background-networking --disable-gpu --user-data-dir="$scratch/profile" --dump-dom "file://$scratch/index.html" >"$scratch/dom" 2>"$scratch/log" || { tail "$scratch/log"; exit 1; }
grep 'browser passed' "$scratch/dom"
