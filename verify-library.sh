#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
case ${1:-} in
  --from-samples|--prepared) ;;
    "")
    ./setup.sh
    .work/py/.venv/bin/python build.py
  .work/py/.venv/bin/python parity.py
    ;;
  *) echo "Usage: $0 [--prepared|--from-samples]" >&2; exit 2 ;;
esac
if [[ ${1:-} != --from-samples ]]; then
  ./library/build.sh
fi
py=.work/py/.venv/bin/python
"$py" tests/check.py
"$py" tests/bridge.py
"$py" tests/selection.py
"$py" tests/horizon.py
"$py" tests/stress.py
"$py" tests/decisions.py
"$py" tests/search.py
"$py" tests/institutional.py
"$py" tests/integration.py
"$py" tests/optimizer.py
node tests/interfaces.mjs
./tests/packages.sh
./tests/browser.sh
if [[ ${1:-} != --from-samples ]]; then
  "$py" tests/bench.py
  "$py" tests/adapters.py
fi
python3 library/charts.py
"${NQ_BUILD_PYTHON:-$py}" tests/artifacts.py
