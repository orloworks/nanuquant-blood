import os, sys, json, hashlib, platform, subprocess, math, time
from pathlib import Path

os.chdir(Path(__file__).resolve().parents[1])
for k in (
    "POLARS_MAX_THREADS",
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
):
    os.environ[k] = "1"
cpu = min(os.sched_getaffinity(0))
os.sched_setaffinity(0, {cpu})
import numpy as np, polars as pl

out = Path("hybrid" if os.getenv("NQ_HYBRID") else "scale24")
work = Path(".work/scale24")
work.mkdir(exist_ok=True)
metrics = json.loads(Path("scale24/metrics.json").read_text())
targets = ["py", "native", "ts", "wasm"]
labels = ["1000", "5000", "SPY", "10000", "100000", "1000000", "10000000"]


def digest(f):
    return hashlib.sha256(Path(f).read_bytes()).hexdigest()


def shell(*args):
    return subprocess.check_output(args, text=True).strip()


def worker(t, l, m, w, r):
    cmd = (
        [sys.executable, "scale24/worker.py"]
        if t in targets[:2]
        else ["node", "scale24/worker.mjs"]
    )
    return json.loads(shell(*cmd, t, l, m, str(w), str(r)))


def close(x, y):
    if isinstance(x, str) or isinstance(y, str):
        return x == y
    return abs(x - y) <= 1e-12 + 1e-9 * abs(x)


def check(x, ref):
    return [k for k, a, b in zip(metrics, x, ref, strict=True) if not close(a, b)]


if "--time" not in sys.argv:
    meta = dict(
        cpu=cpu,
        model=next(
            s.split(":")[1].strip()
            for s in open("/proc/cpuinfo")
            if s.startswith("model name")
        ),
        os=platform.platform(),
        python=sys.version,
        node=shell("node", "-v"),
        polars=pl.__version__,
        numpy=np.__version__,
        commits={
            d: shell("git", "-C", ".work/" + d, "rev-parse", "HEAD")
            for d in ["py", "ts"]
        },
        hashes={
            f: digest(f)
            for f in [
                "dist/libnanuquant.so",
                "dist/nanuquant.wasm",
                ".work/ts/dist/index.mjs",
            ]
        },
        inputs={},
    )
    if os.getenv("NQ_HYBRID"):
        meta["suite"] = "hybrid"
        for f in [
            "dist/compat/nanuquant-0.17.0+blood.2-py3-none-linux_x86_64.whl",
            "dist/compat/nanuquant-ts-3.2.0-blood.2.tgz",
            ".work/release-check/node_modules/nanuquant-ts/dist/index.mjs",
        ]:
            meta["hashes"][f] = digest(f)
    for l in labels + ["stress"]:
        if l == "SPY":
            a = pl.read_parquet(".work/py/tests/.data_cache/SPY_max.parquet")[
                "returns"
            ].to_numpy()
        else:
            a = np.random.default_rng(42).normal(
                0.0001125 if l == "10000000" else 0.0004,
                0.015,
                10000000 if l == "stress" else int(l),
            )
        f = work / (l + ".bin")
        a.astype("<f8", copy=False).tofile(f)
        meta["inputs"][l] = dict(n=len(a), sha256=digest(f))
        del a
    (out / "environment.json").write_text(json.dumps(meta, indent=2) + "\n")
    parity = {}
    for l in labels + ["stress"]:
        parity[l] = {}
        for m in ["ready", "caller"]:
            if l == "stress" and m == "caller":
                continue
            for t in targets:
                vals = worker(t, l, m, 0, 1)["samples"][0][1]
                parity[l][t + "_" + m] = vals
                print(l, t, m, check(vals, parity[l]["py_ready"]), flush=True)
                (out / "values.json").write_text(json.dumps(parity, indent=1) + "\n")
    for key, vals in parity["stress"].items():
        bad = check(vals, parity["stress"]["py_ready"])
        if bad:
            raise ValueError(("stress", key, bad))
    sys.exit()
parity = json.loads((out / "values.json").read_text())
meta = json.loads((out / "environment.json").read_text())
assert cpu == meta["cpu"]
for f, h in meta["hashes"].items():
    assert digest(f) == h
for l in labels:
    assert digest(work / (l + ".bin")) == meta["inputs"][l]["sha256"]
    ref = parity[l]["py_ready"]
    assert all(isinstance(v, (float, int)) and math.isfinite(v) for v in ref)
    for t in targets:
        for m in ["ready", "caller"]:
            bad = check(parity[l][t + "_" + m], ref)
            if bad:
                raise ValueError((l, t, m, bad))
raw = out / "samples.jsonl"
if "--resume" not in sys.argv:
    raw.write_text("")
done = {
    (d["label"], d["target"], d["mode"])
    for d in map(json.loads, raw.read_text().splitlines())
}
for i, l in enumerate(labels):
    w, r = {"100000": (5, 20), "1000000": (2, 7), "10000000": (1, 3)}.get(l, (20, 50))
    for j, m in enumerate(["ready", "caller"] if i % 2 == 0 else ["caller", "ready"]):
        k = (i + 2 * j) % 4
        for t in targets[k:] + targets[:k]:
            if (l, t, m) in done:
                continue
            result = worker(t, l, m, w, r)
            times = []
            for row, values in result["samples"]:
                bad = check(values, parity[l]["py_ready"])
                if bad:
                    raise ValueError((l, t, m, bad))
                times.append(row)
            record = dict(
                label=l, target=t, mode=m, warmups=w, rss_kib=result["rss"], ns=times
            )
            with raw.open("a") as f:
                print(json.dumps(record, separators=(",", ":")), file=f)
            print(
                time.strftime("%T"),
                l,
                t,
                m,
                round(np.median(times, axis=0)[-1] / 1e6, 4),
                "ms",
                flush=True,
            )
