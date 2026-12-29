import sys
import os
import subprocess as sp
from pathlib import Path
from common import digest, save
import gzip
import platform
import importlib.metadata as meta
from bench import cores


def read(*args):
    return sp.check_output(args, text=True).strip()


def size(files):
    raw = compressed = 0
    for f in files:
        b = f.read_bytes()
        raw += len(b)
        compressed += len(gzip.compress(b, compresslevel=9, mtime=0))
    return [raw, compressed]


files = {
    p: [Path(p)]
    for p in [
        ".work/risk.so",
        ".work/risk.wasm",
        "glue.mjs",
        ".work/ts/dist/index.mjs",
        "/lib/x86_64-linux-gnu/libc.so.6",
    ]
}
files["Node executable"] = [Path(read("node", "-p", "process.execPath"))]
files["CPython executable"] = [Path(sys.executable).resolve()]
for name in ["numpy", "scipy", "polars", "polars-runtime-32"]:
    dist = meta.distribution(name)
    files[name] = [
        Path(dist.locate_file(p))
        for p in dist.files
        if str(p).endswith((".py", ".so")) or ".so." in str(p)
    ]
files["nanuquant"] = list(Path(".work/py/nanuquant").rglob("*.py"))
save(
    "environment",
    dict(
        system=platform.platform(),
        os=Path("/etc/os-release").read_text(),
        cpu=read("lscpu"),
        cores=cores,
        frequency_khz={
            c: Path(f"/sys/devices/system/cpu/cpu{c}/cpufreq/scaling_max_freq")
            .read_text()
            .strip()
            for c in cores
            if Path(f"/sys/devices/system/cpu/cpu{c}/cpufreq/scaling_max_freq").exists()
        },
        flags=[
            "--release --emit cdylib",
            "--target wasm32-unknown-unknown",
            "node --single-threaded",
            "taskset -c CPU",
        ],
        threads={
            k: v
            for k, v in os.environ.items()
            if k
            in [
                "POLARS_MAX_THREADS",
                "OPENBLAS_NUM_THREADS",
                "OMP_NUM_THREADS",
                "MKL_NUM_THREADS",
                "NUMEXPR_NUM_THREADS",
            ]
        },
        python=sys.version,
        versions={
            p: meta.version(p) for p in ["numpy", "scipy", "polars", "nanuquant"]
        },
        tools={
            p: read(p, "--version")
            for p in ["node", "npm", "uv", "clang", "wasm-ld", ".work/blood"]
        },
        refs={
            p: read("git", "-C", ".work/" + p, "rev-parse", "HEAD")
            for p in ["py", "ts", "mr"]
        },
        hashes={
            p: digest(p)
            for p in [
                ".work/blood",
                ".work/risk.so",
                ".work/risk.wasm",
                "glue.mjs",
                ".work/ts/dist/index.mjs",
                "risk/lib.blood",
            ]
        },
        linkage=read("ldd", ".work/risk.so"),
        seed="default_rng(42) in shape order, parity default_rng(0..999)",
    ),
)
save("bytes", {name: size(v) for name, v in files.items()})
