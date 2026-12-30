#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
root=$PWD
stage=$(mktemp -d "$root/.work/packages-XXXXXX")
trap 'rm -rf "$stage"' EXIT
cd "$stage"
uv venv -q --python "${NQ_BUILD_PYTHON:-$root/.work/py/.venv/bin/python}" .venv
tag=$(.venv/bin/python -c 'import sys; print("cp%d%d" % sys.version_info[:2])')
uv pip install -q "$root"/dist/nanuquant_blood-0.1.0-"$tag"-*.whl
.venv/bin/python - <<'PY'
import nanuquant_blood as nq
import json
from pathlib import Path
assert len(nq._bridge._fast) == 3
assert nq.move_drawdowns([-.5,1,-.5,1], move_index=1, max_candidates=2) == [-.75,3,-.75,3]
assert nq.sharpe_relation([.01, -.01]) == [0, 3]
assert nq.sharpe_relation([0.] * 251 + [1/32], threshold=1) == [0, 2]
assert nq.stress_interval([.375], [1,0,0,0], loss_budget=.5, confidence=.375) == [.5,.5]
assert nq.horizon_risk([.01, None, -.25, .125], horizon=2)[7:] == [2, 4]
assert abs(nq.comp([.1,.1])-.21)<1e-12
profile = json.loads(Path(nq.__file__).with_name("polars-profile.json").read_text())["profile"]
want = {"apple-arm64":9.132855891532699e16, "x86-64":9.206213342205643e16}[profile]
assert abs(nq.sharpe([.01]*252)/want-1)<1e-9
print(len(nq.operations),'native operations installed')
PY
npm install --silent --no-audit --no-fund --ignore-scripts "$root"/dist/*.tgz
cat > smoke.mts <<'JS'
import nq,{sharpe,batchMetrics} from 'nanuquant-blood'
import {createNanuQuant} from 'nanuquant-blood/browser'
const samples: number[]=nq.monteCarlo(Array(12).fill(0.01),{method:"iid",nSims:2,horizon:3}).finalReturns
if(samples.length!==2 || nq.walkForwardWindows(10,{train:4,test:2}).length!==3)throw Error("options")
if(nq.oosAggregate([1,2,-1,3]).sharpeStripped!==1)throw Error("summary")
const moves: number[] = nq.moveDrawdowns([-.5,1,-.5,1], {moveIndex:1,maxCandidates:2})
if (moves.join() !== "-0.75,3,-0.75,3") throw Error("move drawdowns")
const verdict: [-1|0|1,0|1|2|3] = nq.sharpeRelation([...Array(251).fill(0), 1/32], {threshold: 1})
if (verdict[0] !== 0 || verdict[1] !== 2) throw Error("exact threshold")
const bounds: [number,number] = nq.stressInterval([.375],[1,0,0,0],{lossBudget:.5,confidence:.375})
if (bounds[0]!==.5 || bounds[1]!==.5) throw Error("stress interval")
const row = nq.horizonRisk([.01, NaN, -.25, .125], {horizon: 2})
if (row[7] !== 2 || row[8] !== 4) throw Error("horizon")
const v: number=nq.comp([.1,.1])
if(sharpe([.1,.2])!==batchMetrics([.1,.2])[3])throw Error('named exports')
if(Math.abs(v-.21)>1e-12 || typeof createNanuQuant!=='function')throw Error("package")
JS
"$root"/.work/ts/node_modules/.bin/tsc --strict --target es2022 --module nodenext smoke.mts
node smoke.mjs
node --input-type=module <<'JS'
import {readFileSync} from 'node:fs'
import {createNanuQuant} from 'nanuquant-blood/browser'
const api=createNanuQuant(readFileSync(new URL(import.meta.resolve('nanuquant-blood/wasm'))))
if(Math.abs(api.comp([.1,.1])-.21)>1e-12) throw Error("wasm")
if (api.horizonRisk([-.5, -.25, .125], {horizon: 1, confidence: .5})[3] !== .25) throw Error("ES")
console.log('Node and browser entry points passed in Node')
JS
.venv/bin/python - "$root/library/examples.json" <<'PY'
import json,sys,nanuquant_blood as nq
with open(sys.argv[1]) as f:
    examples=json.load(f)
for name,c in examples.items():
    getattr(nq,name)(c['x'],c['y'],**c['options'])
print(len(examples),"Python named examples ran from wheel")
PY
node --input-type=module - "$root/library/examples.json" <<'JS'
import * as nq from 'nanuquant-blood'
import fs from 'node:fs'
import assert from 'node:assert/strict'
const examples=JSON.parse(fs.readFileSync(process.argv[2]))
for(const {alias,x,y,options} of Object.values(examples)){
 const actual=nq[alias](x,y,options)
 assert.notEqual(actual,undefined,alias)
}
console.log(Object.keys(examples).length,"Node named examples ran from npm archive")
JS
