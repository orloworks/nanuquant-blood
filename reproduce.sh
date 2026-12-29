#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ ${1:-} == --from-samples ]]; then
  exec python3 report.py
fi
mkdir -p .work results
fetch() {
  local name=$1 repo=$2 sha=$3
  if [[ ! -d .work/$name/.git ]]; then
    git clone --no-checkout "https://github.com/orloworks/$repo.git" ".work/$name"
  fi
  git -C ".work/$name" checkout --detach "$sha"
  test "$(git -C ".work/$name" rev-parse HEAD)" = "$sha"
  git -C ".work/$name" diff --quiet HEAD
}
fetch py nanuquant dfafe08484468897f10c1bc613d7686d67aed42e
fetch ts nanuquant-ts e840385a48a212bd727a957432acede842069764
fetch mr market-regimes 30dfa6cf7ff3ba83019a363181961e561d0020aa
(
 cd .work
 file=blood-0.0.26-linux-x86_64.tar.gz
 if [[ ! -f $file ]]; then
   gh release download v0.0.26 -R anomalyco/blood -p "$file"
 fi
 echo "48d8559540831112ae35d5699db990eec5176566eee8e3ac29505fd34e62c1e6  $file" | sha256sum -c -
 tar xf "$file"
 curl -fsSL https://raw.githubusercontent.com/plotly/datasets/master/finance-charts-apple.csv -o apple.csv
 echo '24c7604edfd5afe862ddb9f9535e2fd7351f43711bfc442bca52055e15e37bcd  apple.csv' | sha256sum -c -
 (cd py && uv sync --frozen --no-dev --python 3.12.16)
 (cd ts && npm ci && npm run build)
 mkdir -p mr/node_modules
 ln -sfn ../../ts mr/node_modules/nanuquant-ts
)
py=.work/py/.venv/bin/python
"$py" build.py
"$py" parity.py
"$py" boundaries.py
"$py" bench.py
"$py" evidence.py
"$py" report.py
