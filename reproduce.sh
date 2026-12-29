#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ ${1:-} == --from-samples ]]; then
  exec python3 report.py
fi
./setup.sh
py=.work/py/.venv/bin/python
"$py" build.py
"$py" parity.py
"$py" boundaries.py
"$py" bench.py
"$py" evidence.py
"$py" report.py
