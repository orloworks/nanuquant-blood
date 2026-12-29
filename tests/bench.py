"""Four-way comparison for the fused metrics export in the expanded build."""

from pathlib import Path
import os, sys, subprocess, tempfile, json, statistics, platform

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from common import cmd, targets, spec, shapes, digest

cpu = min(os.sched_getaffinity(0))


def invoke(k, task, *args):
    return subprocess.check_output(
        ["taskset", "-c", str(cpu), *cmd(k, task, *args)], text=True, cwd=stage
    )


with tempfile.TemporaryDirectory(dir=root / ".work") as temp:
    stage = Path(temp)
    for file in ["worker.py", "worker.mjs", "glue.mjs"]:
        (stage / file).write_bytes((root / file).read_bytes())
    d = stage / ".work"
    d.mkdir()
    (d / "ts").symlink_to(root / ".work/ts")
    for dest, src in [("risk.so", "libnanuquant.so"), ("risk.wasm", "nanuquant.wasm")]:
        (d / dest).write_bytes((root / "dist" / src).read_bytes())
    raw = {
        "cpu": cpu,
        "platform": platform.platform(),
        "model": next(
            s.split(":")[1].strip()
            for s in open("/proc/cpuinfo")
            if s.startswith("model name")
        ),
        "python": sys.version,
        "node": subprocess.check_output(["node", "-v"], text=True).strip(),
        "inputs": {},
        "samples": [],
        "binaries": {
            name: digest(root / "dist" / name)
            for name in ["libnanuquant.so", "nanuquant.wasm"]
        },
    }
    for i in range(len(shapes)):
        path = root / f".work/{i}.bin"
        (d / path.name).symlink_to(path)
        raw["inputs"][i] = digest(path)
    invoke("py", "gold", *[spec(i) for i in range(len(shapes))])
    for i, shape in enumerate(shapes):
        for k in targets[i % 4 :] + targets[: i % 4]:
            lines = invoke(k, "warm", spec(i)).splitlines()
            assert len(lines) == 60
            values = []
            for line in lines:
                cell, j, n, elapsed = line.split()
                raw["samples"].append([k, cell, int(j), int(n), int(elapsed)])
                if int(j) >= 10:
                    values.append(int(elapsed) / int(n))
            print(
                shape, k, round(statistics.median(values) / 1000, 3), "us", flush=True
            )
    (root / "library/timings.json").write_text(json.dumps(raw, indent=1) + "\n")
