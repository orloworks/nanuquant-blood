#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
case ${1:-} in
  "") ./setup.sh --hybrid; ./library/build.sh; python3 compat/build.py; ./compat/check.sh ;;
  --prepared) ;;
  *) exit 2 ;;
esac
export NQ_HYBRID=1 NANUQUANT_BLOOD=1 NANUQUANT_BLOOD_SHARPE=1
py=.work/release-venv/bin/python
"$py" scale24/run.py
"$py" scale24/verify.py
"$py" hybrid/batch.py
"$py" scale24/run.py --time
"$py" scale24/blocked.py
"$py" hybrid/batch.py --time
"$py" hybrid/control.py
"$py" hybrid/applications.py
"$py" scale24/report.py --hybrid
"$py" hybrid/chart.py
