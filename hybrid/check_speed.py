"""Optional release check for the benefit of switching from 24 calls to report24."""

import argparse
import csv
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument(
    "--minimum",
    type=float,
    default=1.0,
    help="minimum hybrid scalar / report24 ratio on the two largest datasets",
)
args = parser.parse_args()
if not 0 < args.minimum < float("inf"):
    parser.error("expected a finite positive minimum")
with Path(__file__).with_name("batch.csv").open() as f:
    rows = {(row["dataset"], row["target"]): row for row in csv.DictReader(f)}
failures = []
for label in ("1000000", "10000000"):
    for target in ("native", "wasm"):
        row = rows[label, target]
        ratio = float(row["scalar_ms"]) / float(row["once_ms"])
        print(f"{label} {target} {ratio:.2f}x")
        if not ratio >= args.minimum:
            failures.append((label, target))
if failures:
    raise SystemExit(f"Below {args.minimum}x on {failures}")
