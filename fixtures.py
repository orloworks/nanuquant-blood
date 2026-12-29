import json
from common import digest
import numpy as np
import polars as pl


def upstream(cases, data):
    # Reproduce tests/conftest.py without adding pandas or a parquet engine.
    x = np.random.RandomState(42).normal(0.0005, 0.02, 1000)
    x[0] = -0.05
    x[100:105] = [0.03, 0.02, 0.01, 0.02, 0.03]
    x[200:207] = -0.02
    x[500] = 0.15
    x[600] = -0.12
    cases.update(
        sample=x.tolist(),
        benchmark=np.random.RandomState(123).normal(0.0003, 0.015, 1000).tolist(),
        single_return=[0.05],
        winners=[0.01, 0.02, 0.03, 0.01, 0.02],
        losers=[-0.01, -0.02, -0.03, -0.01, -0.02],
        flat_returns=[0.0] * 5,
    )
    for ticker in ["SPY", "QQQ", "BND"]:
        path = f".work/py/tests/.data_cache/{ticker}_max.parquet"
        data[path] = digest(path)
        df = pl.read_parquet(path)
        cases[ticker] = df["returns"].to_list()
        for years in [1, 3, 5, 10, 20]:
            cases[f"{ticker}-{years}y"] = df.filter(
                pl.col("Date") >= pl.col("Date").max().dt.offset_by(f"-{years}y")
            )["returns"].to_list()
    cases["SPY_flat_days"] = [v if i % 7 else 0.0 for i, v in enumerate(cases["SPY"])]
    cases["SPY_crash_first"] = [-0.5, -0.3] + cases["SPY"]
    for n in range(1, 252):
        cases[f"constant-{n}"] = [0.01] * n
    for n in [16, 32, 128, 252, 2520]:
        cases[f"near-{n}"] = [0.01 + (i % 5 - 2) * 1e-13 for i in range(n)]
    for file in ["gaps", "resampling"]:
        path = f".work/ts/tests/fixtures/expected/{file}.json"
        data[path] = digest(path)
        d = json.load(open(path))
        if file == "gaps":
            for key in ["returns", "benchmark"]:
                cases[file + key] = d[key]
        else:
            for key, values in d["inputs"].items():
                if key in ["GROWTHS", "LENGTHS"]:
                    continue
                if isinstance(values[0], list):
                    for i, x in enumerate(values):
                        cases[f"{file}-{key}-{i}"] = x
                else:
                    cases[file + key] = values
    cases["ruin-minimal"] = [-1.5]
