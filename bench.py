import json
import os
import subprocess as sp
from pathlib import Path
from common import cmd, save, spec, targets
from concurrent.futures import ThreadPoolExecutor
import time
import numpy as np

cores = list(
    map(int, os.environ.get("CORES", "2,4,6,8,10,14,15,16,17,18,19").split(","))
)


def pinned(cpu, k, task, *args):
    return ["taskset", "-c", str(cpu), *cmd(k, task, *args)]


def isolated():
    cold = []
    memory = []
    for i in range(30):
        for k in targets[i % 4 :] + targets[: i % 4]:
            for task, idx in [("cold", 0), ("rss", 4)] if i < 3 else [("cold", 0)]:
                command = pinned(cores[0], k, task, spec(idx))
                t = time.perf_counter_ns()
                proc = sp.Popen(command, stdout=sp.PIPE)
                line = proc.stdout.readline()
                ns = time.perf_counter_ns() - t
                assert proc.wait() == 0
                out = json.loads(line)
                if task == "cold":
                    cold.append([k, i, ns])
                else:
                    idle, peak, out = out
                    memory.append([k, i, idle, peak])
                np.testing.assert_allclose(
                    out, np.fromfile(f".work/{idx}.gold"), atol=1e-12, rtol=1e-9
                )
    save("cold", cold)
    save("memory", memory)


def lane(item):
    s, cpu, cells = item
    for cell, order in cells:
        for k in order:
            path = Path(f"results/raw/{s}-{cpu}-{k}-{cell}.txt")
            with path.open("w") as f:
                sp.run(pinned(cpu, k, "warm", cell), stdout=f, check=True)
            assert len(path.read_text().splitlines()) == 60


def warm():
    Path("results/raw").mkdir(exist_ok=True)
    for s in range(3):
        groups = [[] for c in cores]
        jobs = [
            spec(i, m, r)
            for i in reversed(range(5))
            for m in range(6)
            for r in range(2)
        ]
        jobs.insert(12, spec(1, 6))
        for j, cell in enumerate(jobs):
            ks = targets[2:] if cell.endswith(",6,0") else targets
            a = (s + j) % len(ks)
            groups[(j + s) % len(cores)].append((cell, ks[a:] + ks[:a]))
        with ThreadPoolExecutor(len(cores)) as pool:
            list(pool.map(lane, [(s, c, g) for c, g in zip(cores, groups)]))
        print("session done", s, flush=True)


if __name__ == "__main__":
    warm()
    isolated()
