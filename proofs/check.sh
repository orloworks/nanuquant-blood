#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if grep -nE '\b(sorry|admit|axiom|unsafe|native_decide)\b' ./*.lean; then
    echo "Unexpected proof assumption or placeholder" >&2
    exit 1
fi
lake build
audit=$(lake env lean Audit.lean)
printf '%s\n' "$audit"
python3 - "$audit" <<'PY'
import re
import sys

allowed = {"propext", "Classical.choice", "Quot.sound"}
for name in ["signRule", "thresholdRules", "equalityRules", "addExact", "signedExact", "limbOrder"]:
    match = re.search(rf"'NanuQuant\.{name}' depends on axioms: \[([^\]]*)\]", sys.argv[1])
    if not match or set(match[1].split(", ")) - allowed:
        raise SystemExit(f"Unexpected proof dependencies for {name}")
PY
