#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
case ${1:-} in
  "") ./setup.sh; ./library/build.sh ;;
  --prepared) ;;
  *) echo "Usage: $0 [--prepared]" >&2; exit 2 ;;
esac
py=.work/py/.venv/bin/python
"$py" scale24/run.py
"$py" scale24/run.py --time
"$py" scale24/blocked.py
"$py" scale24/verify.py
"$py" scale24/report.py
"$py" scale24/changes.py
