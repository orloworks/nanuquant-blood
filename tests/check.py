from pathlib import Path
import inspect, json, math, random, re, subprocess, sys
import numpy as np
import polars as pl
import nanuquant as ref

sys.path.insert(0, str(Path("dist").resolve()))
import nanuquant_blood as lib


def camel(name):
    if name == "var":
        return "varMetric"
    return re.sub("_([a-z])", lambda m: m[1].upper(), name)


def make(name, spec, seed):
    op = spec[0]
    g = random.Random(seed)
    a = lambda v: pl.Series(v, dtype=pl.Float64)
    size = [16, 64, 129, 252, 513][seed]
    x = [g.gauss(0.001, 0.022) for _ in range(size)]
    y = []
    if seed == 2:
        x[3] = 0.0
    opt = {}
    if op in (80, 81, 82, 83, 84, 85, 86, 87, 96, 97):
        y = [g.gauss(0.0003, 0.01) for _ in x]
    if op in (34, 35, 70, 80):
        x = [0.2, 0.3, 0.5]
        if op == 80:
            y = [0.5, 0.25, 0.25]
    if op == 54:
        x = [0.02 + 0.2 * seed]
    if op in (53, 55):
        x = [-1.5 + seed]
    if op == 67:
        x = seed + 2
    if op == 68:
        x = [0.0, 0.25, 0.1 + 0.02 * seed]
    if op in (71, 72, 95, 125, 126):
        x = [100 + 50 * v for v in x]
    if 90 <= op <= 99 or op in (71, 72):
        opt["param"] = 7
    if op == 66:
        opt["param"] = 1.75
    if 100 <= op <= 114:
        x = [[3 + seed, 0.2], [0.2, 1.5]]
        if op == 101:
            opt["param"] = 2
        if op in (102, 103):
            y = [[2, 3], [1, 2]]
        if op == 106:
            x = [1, 2, 3]
        if op == 107:
            x = 3
        if op == 113:
            y = [0.4, 0.6]
        if 108 <= op <= 111:
            x = [[g.gauss(0, 0.01) for _ in range(3)] for _ in range(size)]
            if op == 108:
                y = x
                x = [[0.5, 0.3, 0.2] for _ in range(size)]
    if op == 120:
        x = 0.1 + seed * 0.01
        opt["param"] = 330
    if op in (121, 122):
        x = [12.0, -3.0, 4.0]
        opt = {"param": 100.0, "rate": 125.0 + seed, "periods": 30}
        if op == 122:
            y = [4.0, 12.0, 28.0]
    if op == 123:
        x = [100.0, 121.0, 125.0 + seed]
        y = [0.0, 20.0, 0.0]
    if op == 124:
        x = [0.1, 0.05, 0.4, 0.02, 0.01, None]
    if op == 130:
        x = seed + 2
        opt["param"] = 0.35
    if op in (131, 132):
        x = 0.2 * seed
    if op == 133:
        x = [0.12, 0.55, 0.78]
        y = [20, 38, 24 + seed]
    if op == 134:
        x = [100.0, 50.0 + 20 * seed]
        opt["rate"] = 0.2
    if op == 141:
        y = [g.gauss(0.001, 0.02) for _ in x]
    if op == 145:
        opt = dict(param=4 + seed, rate=0.3)
    if 150 <= op <= 160:
        x = [100.0 + v * 50 for v in x]
    if op == 160:
        y = [v - 1 for v in x]
    if op in (169, 170, 171):
        y = [g.gauss(0, 0.01) for _ in x]
    if op in (161, 162):
        opt["param"] = 7
    if op == 176:
        opt = dict(periods=100, param=0.03)
    if op == 177:
        x = 0.25 + seed * 0.2
    if op == 178:
        opt["param"] = 7
    if op == 179:
        y = [g.gauss(0.001, 0.02) for _ in x]
        opt["param"] = 7
    if op == 226:
        y = [[g.gauss(0, 0.02) for _ in x], [-g.random() for _ in x]]
    if 181 <= op <= 188 or op in (225, 227):
        from datetime import date, timedelta

        if 186 <= op <= 188:
            x = [100 + v * 40 for v in x]
        y = [18259 + 9 * i for i in range(len(x))]
        if op == 227:
            x = [
                [-100, 110],
                [-100, 230, -132],
                [-100, -10, 145],
                [-100, 100],
                [-100, 120, 5],
            ][seed]
            y = [[0, 365], [0, 365, 730], [0, 120, 540], [0, 0], [730, 1460, 0]][seed]
        dates = pl.Series([date(1970, 1, 1) + timedelta(days=i) for i in y])
    if 191 <= op <= 194:
        opt = dict(param=31, rate=seed + 31)
        if op == 191:
            y = [g.gauss(0.001, 0.01) for _ in x]
        if op in (192, 193):
            y = [g.randint(2, 50) for _ in x]
    if op in (200, 201):
        x = [[0.02 + seed * 0.01, 0.00001], [0.00001, 0.0000001]]
    if 202 <= op <= 204:
        x = [x, [g.gauss(0.001, 0.012) for _ in x]]
        y = [[0.3, 0.7], [0.4, 0.6]] if op == 204 else [0.3, 0.7]
    if op == 207:
        x = [100 + v * 20 for v in x]
    if op in (209, 211):
        x = 0.5 + seed
    if op == 210:
        x = 0.1 + seed * 0.2
    if op == 214:
        x = [size, 10, 5, 4, seed, seed % 2]
    if op == 215:
        x = [size, 5, seed]
    if op == 216:
        y = [g.gauss(0, 0.015) for _ in x]
    if op in (217, 218):
        x = [x] + [[g.gauss(0, 0.01 * (j + 1)) for _ in x] for j in range(seed + 1)]
        if op == 218:
            x.append([0.0] * size)
    if op in (219, 220):
        x = [100 + v * 100 for v in x]
        opt = dict(param=4 + seed, rate=seed % 2)
    if op == 221:
        x = [0.4, -0.1, 0.02 * seed]
        y = [0.5, 0.3, 0.2]
    if 222 <= op <= 224:
        opt = dict(param=37, rate=42 + seed)
        x = [x, [g.gauss(0.001, 0.012) for _ in x], [g.gauss(-0.002, 0.011) for _ in x]]
    if op == 228:
        from datetime import date, timedelta

        day = lambda i: date(1970, 1, 1) + timedelta(days=i)
        x = [[v, 18262 + i * 2, g.gauss(0, 0.01)] for i, v in enumerate(x)]
        y = [18262, 18267, 18267, 18288]
    if op in (229, 230, 233, 234):
        y = [g.gauss(0, 0.02) for _ in x]
    if op == 232:
        x = seed * 0.12
        y = [[0, 1], [0.1, 0.85], [0.4, 0.3]]
    if op == 235:
        y = [18262 + 3 * i for i in range(size)]
    if op == 237:
        y = [11 + seed, 5, 5 + seed, 0, seed % 2]
        opt = dict(param=31, rate=seed + 42)
    if op == 238:
        x = [[100.0, 105.0 + seed, 1.0, 0.1], [110.0, 103.0, -2.0, 0.05]]
        opt = dict(param=seed % 2)
    if op == 239:
        x = [seed * 0.2, 0.35, 0.8, seed * 0.15]
    if op == 240:
        opt = dict(param=seed * 0.01)
    if 241 <= op <= 244:
        x = [x, [g.gauss(0.002, 0.01) for _ in x], [g.gauss(-0.001, 0.02) for _ in x]]
        y = [0.2, 0.3, 0.5]
    if op == 245:
        opt = dict(param=seed)
    if op in (246, 247):
        x = [x, [g.gauss(0.002, 0.01) for _ in x], [g.gauss(-0.001, 0.02) for _ in x]]
        opt = dict(param=4 if op == 247 else 0.2)
    if 248 <= op <= 251:
        x = [
            x,
            [g.gauss(0.002, 0.01) + 0.75 * v for v in x],
            [g.gauss(-0.001, 0.02) for _ in x],
        ]
    if 252 <= op <= 254:
        x = [x, [g.gauss(0.002, 0.01) for _ in x], [g.gauss(-0.001, 0.02) for _ in x]]
        y = [seed % 3, 0.02, 0.6, 0.03, 10, 5, 3, 1000]
        if seed % 3 == 2:
            y += [0.15, 0.15, 0.7]
        if op == 252:
            y += [0.5, 0.3, 0.2]
        if op == 254:
            y = [0.4, 0.3, 0.3]
    if op in (255, 256):
        x = [x, [g.gauss(0.002, 0.01) for _ in x], [g.gauss(-0.001, 0.02) for _ in x]]
        y = [[i, 0.2, 0.3, 0.5] for i in range(0, size, 13)]
    if op == 257:
        x = [100.0, 110.0, 0.0, 94.0 + seed, 102.0]
        y = [0.0, 2.0, 0.0, 1.0, 0.0]
    if op == 258:
        x = [[0, 1, 1, 2, 1, 1, 1], [1, 2, 1, 2, 1, 1, 1]]
        opt = dict(param=seed + 2)
    if op == 259:
        x = [x, [g.gauss(0.002, 0.01) for _ in x], [g.gauss(-0.001, 0.02) for _ in x]]
        y = [
            [m, 0.02, mx, 0.03, l, 5, 3, 1000]
            for m in [0, 1]
            for l in ([7] if not m else [7, 10])
            for mx in [0.5, 0.7]
        ]
    if op == 260:
        x = [100 + v * 10 for v in x]
    c = dict(name=name, x=x, y=y, options=opt, alias=camel(name))
    if op == 279:
        source = seed + 1
        budget = 4 + seed
        c.update(options={"param": source, "periods": budget}, reference="direct drawdown replay")
        expected = []
        for dest in range(source + 1, source + 1 + budget):
            values = x.copy()
            values.insert(dest, values.pop(source))
            dd = ref.to_drawdown_series(a(values)).to_list()
            last_peak, longest = -1, 0
            for i, depth in enumerate(dd):
                if depth == 0:
                    last_peak = i
                longest = max(longest, i - last_peak)
            expected.extend([min(dd), longest])
    elif op == 278:
        cases = [
            (([-.01] * 3 + [.01] * 3) * 22, 0, [0, 3]),
            ([0.] * 251 + [1/32], 1, [0, 2]),
            ([1., 2.], 0, [1, 3]),
            ([-.25, -.25], 0, [0, 0]),
            ([1., -1., -(2.**-60)], 0, [-1, 1]),
        ]
        values, threshold, expected = cases[seed]
        c.update(x=values, options={"param": threshold}, reference="exact Sharpe boundaries")
    elif op == 277:
        corpus = json.loads(Path("tests/fixtures/risk_diagnostics_v1.json").read_text())
        case = corpus["stress_cases"][[0, 1, 2, 3, 5][seed]]
        c.update(x=[-r for r in case["baseline"]], y=[-r for r in case["stress"]],
                 options={"param": case["loss_budget"], "rate": case["confidence"]},
                 reference="hand-solved stress mixture")
        expected = case["interval"] or [-1., -1.]
    elif op == 276:
        corpus = json.loads(Path("tests/fixtures/risk_diagnostics_v1.json").read_text())
        case = corpus["horizon_cases"][[5, 0, 1, 2, 3][seed]]
        row = case["rows"][0]
        c.update(x=case["returns"], options={"param": row["horizon"], "rate": row["confidence"]},
                 reference="independent window enumeration")
        expected = [row[key] for key in ("valid_windows", "skipped_windows", "expected_shortfall",
                    "cutoff_loss", "tail_mass", "tail_count", "worst_loss", "worst_start", "worst_end")]
    elif name in ref.__all__ and inspect.isfunction(getattr(ref, name)):
        fn = getattr(ref, name)
        a = lambda v: pl.Series(v, dtype=pl.Float64)
        if op == 237:
            r = fn(
                a(x),
                train=y[0],
                test=5,
                step=y[2],
                mode="expanding" if seed % 2 else "rolling",
                n_sims=31,
                seed=seed + 42,
            )
            expected = np.r_[
                np.column_stack(
                    [r.windows, r.realized, r.simulated_median, r.pit, r.block_lengths]
                ).ravel(),
                r.coverage_50,
                r.coverage_90,
                r.mean_pit,
                r.ks_statistic,
            ]
        elif op == 238:
            from datetime import datetime

            t = [datetime(2024, 1, i) for i in [1, 2, 3]]
            trades = pl.DataFrame(
                dict(
                    entry_time=t[:2],
                    exit_time=t[1:],
                    entry_price=[100.0, 110.0],
                    exit_price=[105.0 + seed, 103.0],
                    quantity=[1.0, 2.0],
                    fees=[0.1, 0.05],
                    direction=["long", "short"],
                )
            )
            expected = fn(trades, method="log" if seed % 2 else "simple").returns
        elif op == 240:
            expected = fn(a(x), min_depth=opt["param"])
        elif op == 228:
            v, days, b = zip(*x)
            tbl = fn(
                a(v), pl.Series(list(map(day, days))), list(map(day, y)), benchmark=a(b)
            )
            expected = [
                [*(int(v.to_numpy()[j].astype("int64")) for v in tbl[:, :3]), *row[3:]]
                for j, row in enumerate(tbl.rows())
            ]
        elif op == 229:
            expected = [
                [18262 + j, *row[1:]] for j, row in enumerate(fn(a(x), a(y)).rows())
            ]
        elif 222 <= op <= 224:
            expected = fn(x, n_resamples=37, seed=42 + seed)
            if op == 224:
                expected = [
                    *expected.p_values,
                    *expected.statistics,
                    37,
                    expected.block_length,
                ]
        elif op in (219, 220):
            expected = fn(
                a(x), 4 + seed, method="multiplicative" if seed % 2 else "additive"
            )
        elif op == 214:
            expected = fn(
                size,
                train=10,
                test=5,
                step=4,
                embargo=seed,
                mode="expanding" if seed % 2 else "rolling",
            )
        elif op == 215:
            expected = []
            for train, test in fn(size, 5, embargo=seed):
                expected.append(
                    [
                        sum(train < test[0]),
                        size - sum(train > test[-1]),
                        test[0],
                        test[-1] + 1,
                    ]
                )
        elif op == 216:
            expected = fn(a(x), a(y))
        elif op == 191:
            expected = fn(a(x), a(y), n_resamples=31, seed=seed + 31)
        elif op == 192:
            expected = fn(x, y, n_resamples=31, seed=seed + 31)
        elif op == 193:
            expected = fn(x, y, n_permutations=31, seed=seed + 31)
        elif op == 194:
            res = fn(a(x), n_sims=31, seed=seed + 31, return_paths=True)
            paths = np.column_stack(
                [
                    res.paths,
                    res.final_returns,
                    res.max_drawdowns,
                    res.max_drawdown_durations,
                    res.return_to_vol,
                ]
            )
            expected = np.r_[
                paths.ravel(), res.bands.to_numpy()[:, 1:].T.ravel(), res.block_length
            ]
        elif op == 225:
            expected = fn(a(x), dates=dates)
        elif op == 226:
            expected = fn(x, *y)
        elif op == 227:
            expected = fn(x, dates)
        elif op == 181:
            tbl = fn(a(x), dates=dates)
            expected = sorted(
                [
                    [int(year), row["month"], v]
                    for row in tbl.to_dicts()
                    for year, v in row.items()
                    if year != "month" and v is not None
                ]
            )
        elif op == 182:
            expected = [[year, 0, v] for year, v in fn(a(x), dates=dates).rows()]
        elif op in (183, 184):
            expected = fn(a(x), dates=dates).to_numpy()
        elif op == 185:
            expected = list(fn(a(x), dates).values())
        elif op == 172:
            expected = list(fn(a(x)).values())
        elif op == 173:
            expected = fn(a(x)).to_numpy()
        elif op == 174:
            expected = [v.to_list() for v in fn(a(x))]
        elif op == 175:
            expected = list(fn(a(x)).values())[:4]
        elif op == 176:
            expected = fn(a(x), 0.03, 100)
        elif op == 177:
            expected = fn(x, 252, 30)
        elif op == 178:
            expected = fn(a(x), 7).to_numpy()
        elif op == 179:
            expected = fn(a(x), a(y), rolling_period=7).to_numpy().T
        elif op == 163:
            expected = list(fn(a(x)).values())
        elif op == 164:
            expected = fn(a(x)).to_numpy().tolist()
        elif op == 171:
            expected = fn(a(x), a(y))
        elif op == 130:
            expected = fn(x, 0.35)
        elif op in (131, 132):
            expected = fn(x)
        elif op == 133:
            expected = fn(x, y)
        elif op == 134:
            expected = fn(*x, fees=0.2)
        elif op == 141:
            expected = list(fn(x, y).values())
        elif op == 145:
            expected = fn(a(x), 4 + seed, var_sharpe=0.3)
        elif op == 67:
            expected = fn(x)
        elif op == 65:
            expected = fn(a(x), 0.0)
        elif op == 66:
            expected = fn(a(x), opt["param"])
        elif op in (80, 108):
            expected = fn(x, y)
        elif op in (81, 82, 83, 84, 85):
            expected = fn(a(x), a(y))
        elif op in (96, 97):
            expected = fn(a(x), a(y), rolling_period=7)
        elif 90 <= op <= 94:
            expected = fn(a(x), rolling_period=7)
        elif op in (109, 110, 111):
            expected = fn(x)
            if op != 109:
                expected = expected.matrix
        elif op == 120:
            expected = fn(x, 330)
        elif op == 121:
            expected = fn(100.0, 125.0 + seed, x)
        elif op == 122:
            expected = fn(100.0, 125.0 + seed, x, y, 30)
        elif op == 123:
            expected = fn(x, y)
        else:
            expected = fn(a(x))
        if isinstance(expected, pl.Series):
            expected = expected.to_numpy()
        c["reference"] = "python"
    elif op in (186, 187, 188):
        expected = getattr(
            ref.indicators,
            {186: "momentum_13612w", 187: "momentum_13612u", 188: "sma12_momentum"}[op],
        )(a(x), dates).to_numpy()
        c["reference"] = "python.indicators"
    elif op == 260:
        expected = ref.Prices(x).returns()
        c["reference"] = "python.Prices"
    elif op == 236:
        expected = ref.distribution(a(x))["Daily"]["outliers"]
        c["reference"] = "python.distribution"
    elif name == "beta":
        expected = ref.greeks(a(x), a(y))[1]
        c["reference"] = "python"
    else:
        args = [x]
        if y:
            args.append(y)
        if op in (53, 54, 55):
            args = [x[0]]
        if op in (71, 72, 95):
            args.append(7)
        if op in (98, 99):
            args.append({"rollingPeriod": 7})
        if op == 46:
            args.append(0.5)
        if 151 <= op <= 156:
            args.append(14)
        if op in (161, 162):
            args.append({"rollingPeriod": 7})
        if op == 101:
            args.append(2)
        if op == 201:
            args = [x, 252]
        if op == 204:
            args = [x, [dict(date=str(i), weights=w) for i, w in enumerate(y)]]
        if op in (205, 206):
            args = [x, 20]
        if op == 209:
            args = [x, 4, 0.3]
        if op == 211:
            args = [x, 2]
        if op == 221:
            args = [x, dict(baseline=y, tiltStrength=0.5)]
        if op == 232:
            args = [x, [dict(deviation=v, multiplier=w) for v, w in y]]
        if op == 239:
            args = [
                dict(
                    zip(
                        [
                            "correlationExcess",
                            "sharpeDecay",
                            "breadthCollapse",
                            "drawdownBrake",
                        ],
                        x,
                    )
                )
            ]
        if 241 <= op <= 244:
            args = [x, dict(baseline=y)]
        if op == 245:
            args = [
                [
                    "max_return",
                    "max_sharpe",
                    "min_drawdown",
                    "min_volatility",
                    "max_calmar",
                ][seed],
                x,
            ]
        if op in (246, 247):
            args = [
                x,
                dict(
                    maxIterations=500,
                    tolerance=1e-8,
                    initialStep=0.05,
                    restarts=4,
                    seed=42,
                ),
                0.2 if op == 246 else dict(nPoints=4, riskAxis="volatility"),
            ]
        c["args"] = args
        c["reference"] = "typescript"
        expected = None
    return c, expected


def check():
    cases = []
    expected = []
    for name, spec in lib.operations.items():
        for seed in range(5):
            c, e = make(name, spec, seed)
            cases.append(c)
            expected.append(e)
    node = json.loads(
        subprocess.check_output(
            ["node", "tests/check.mjs"], input=json.dumps(cases).encode()
        )
    )
    errors = []
    observations = {}
    examples = {}
    for idx, (c, e, r) in enumerate(zip(cases, expected, node["results"], strict=True)):
        if idx % 5 == 0:
            examples[c["name"]] = {
                field: c[field] for field in ("alias", "x", "y", "options", "reference")
            }
        if e is None:
            e = r["expected"]
        if c["name"] == "drawdown_distribution":

            def unpack(r):
                return [r["episodes"], r["unrecovered"]] + [
                    v
                    for k in ["depth", "time_to_valley", "recovery_time", "duration"]
                    for v in r[k].values()
                ]

            e = unpack(e)
        if isinstance(e, dict):
            e = list(e.values())
        v = lib.compute(c["name"], c["x"], c["y"], **c["options"])
        for k, z in [("native", v), ("wasm", r["actual"])]:
            if c["name"] == "drawdown_distribution":
                z = unpack(z)
            stats = observations.setdefault(c["name"], {}).setdefault(
                k,
                dict(
                    cases=0,
                    finite=0,
                    nonfinite=0,
                    labels=0,
                    max_abs=0.0,
                    max_tolerance_fraction=0.0,
                ),
            )
            stats["cases"] += 1
            if isinstance(e, str):
                stats["labels"] += 1
                assert e == z
                continue
            actual, want = np.asarray(z, float), np.asarray(e, float)
            assert actual.shape == want.shape, (c["name"], actual.shape, want.shape)
            mask = np.isfinite(want)
            stats["finite"] += int(mask.sum())
            stats["nonfinite"] += int((~mask).sum())
            if mask.any():
                delta = np.abs(actual[mask] - want[mask])
                stats["max_abs"] = max(stats["max_abs"], float(delta.max()))
                stats["max_tolerance_fraction"] = max(
                    stats["max_tolerance_fraction"],
                    float((delta / (1e-12 + 1e-9 * np.abs(want[mask]))).max()),
                )
            try:
                np.testing.assert_allclose(
                    np.asarray(z, float),
                    np.asarray(e, float),
                    atol=1e-12,
                    rtol=1e-9,
                    equal_nan=True,
                )
            except AssertionError as ex:
                errors.append((c["name"], idx % 5, k, str(ex)[:360]))
    print(
        "operations",
        len(lib.operations),
        "cases",
        len(cases),
        "mismatches",
        len(errors),
    )
    for name in sorted(set(r[0] for r in errors)):
        print(next(r for r in errors if r[0] == name))
    if errors:
        raise SystemExit(1)
    for name, values in [("parity", observations), ("examples", examples)]:
        Path(f"library/{name}.json").write_text(
            json.dumps(values, indent=2, allow_nan=False) + "\n"
        )
    inventory = {"python": list(ref.__all__), "typescript": node["exports"]}
    summary = {
        k: {
            name: (
                "matched name"
                if name in (lib.__all__ if k == "python" else set(node["implemented"]))
                else "unmapped"
            )
            for name in sorted(names)
        }
        for k, names in inventory.items()
    }
    summary["operations"] = {c["name"]: c["reference"] for c in cases}
    Path("library/coverage.json").write_text(json.dumps(summary, indent=2) + "\n")


if __name__ == "__main__":
    check()
