"""Preserve session medians and samples alongside the median across sessions."""

import json
from pathlib import Path
from statistics import median

root = Path(".work/timing")
for target in ("native", "wasm"):
    sessions = [
        json.loads((root / f"{target}-{i}.json").read_text()) for i in range(1, 4)
    ]
    results = []
    for group in zip(*sessions, strict=True):
        row = group[0]
        keys = ("n", "method", "reps")
        assert all(all(other[key] == row[key] for key in keys) for other in group)
        times = {
            k: median(other["median_us"][k] for other in group)
            for k in row["median_us"]
        }
        results.append(
            {
                **{key: row[key] for key in keys},
                "median_us": times,
                "sessions": [
                    {k: other[k] for k in ("median_us", "samples_us")}
                    for other in group
                ],
            }
        )
    (root / f"{target}.json").write_text(json.dumps(results, indent=2) + "\n")
