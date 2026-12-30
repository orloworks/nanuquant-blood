"""Write one P6 report per complete 252-session block from the offline pilot."""

import hashlib
import json
import sys
from pathlib import Path

import polars as pl

from propose import propose
from scenarios import evaluate, prepare

CACHE = Path(__file__).resolve().parents[1] / ".work/py/tests/.data_cache"
# Same end-aligned samples as the P5 pilot. Never silently change the sample.
DIGESTS = {
    "SPY": "cdc5fb729eecab8a05fea6a13060e89c4bb74a9aa5a21aaaab540ca9bc7795ee",
    "QQQ": "121f62183e58936a8fb2a532e837bd0aea84658af4ec7537b69a191a9cddcd34",
    "BND": "1d3f4cf3a0e6ecf1b28a75d455ea10f5fe8591da3852894b60b7d23d26469e80",
}


def blocks():
    for ticker, digest in DIGESTS.items():
        frame = pl.read_parquet(CACHE / f"{ticker}_max.parquet")
        raw = frame["returns"].to_numpy().astype("<f8").tobytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError(f"Unexpected {ticker} pilot history")
        for start in range(len(frame) % 252, len(frame), 252):
            sample = frame.slice(start, 252)
            case = {
                "returns": sample["returns"].to_list(),
                "horizons": [10],
                "confidence": 0.95,
                "max_candidates": 5,
                "max_displacement": 5,
            }
            yield ticker, str(sample["Date"][0].date()), case


if __name__ == "__main__":
    import nanuquant as nq

    matched = excluded = 0
    totals = {
        key: {"attempts": 0, "verified": 0, "blocks_with_hits": 0}
        for key in ("baseline", "proposed")
    }
    for ticker, date, case in blocks():
        batch = propose(prepare(case))
        report = evaluate(case, batch, nq)
        if report["matched_attempts"]:
            matched += 1
            for key, counts in totals.items():
                counts["attempts"] += report[key]["attempts"]
                counts["verified"] += report[key]["verified"]
                counts["blocks_with_hits"] += int(report[key]["verified"] > 0)
        else:
            excluded += 1
        print(json.dumps({"ticker": ticker, "start": date, **report}, allow_nan=False))
    print(
        json.dumps({"matched": matched, "excluded": excluded, **totals}),
        file=sys.stderr,
    )
