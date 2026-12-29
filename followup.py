import json
import sys
import subprocess as sp
from pathlib import Path
from common import save
import tempfile
import shutil

with tempfile.TemporaryDirectory(dir=".work") as tmp:
    root = Path(tmp)
    for p in ["risk", "results", ".work"]:
        (root / p).mkdir()
    for p in [
        "risk/lib.blood",
        "risk/package.blood",
        "worker.py",
        "worker.mjs",
        "glue.mjs",
        "parity.py",
        "fixtures.py",
        "common.py",
    ]:
        shutil.copyfile(p, root / p)
    for p in ["py", "ts", "apple.csv", *[f"{i}.bin" for i in range(5)]]:
        (root / ".work" / p).symlink_to((Path(".work") / p).resolve())
    sp.run(["patch", "-p1"], stdin=open("followup/ruin.patch"), cwd=root, check=True)
    for ext in ["so", "wasm"]:
        sp.run(
            [
                Path(".work/blood").resolve(),
                "build",
                "risk",
                "--release",
                "--emit",
                "cdylib",
                "-o",
                "../.work/risk." + ext,
                *(["--target", "wasm32-unknown-unknown"] if ext == "wasm" else []),
            ],
            cwd=root / "risk",
            check=True,
        )
    sp.run(
        [sys.executable, "parity.py", "--supplement"],
        cwd=root,
        check=True,
        stdout=sp.DEVNULL,
    )
    d = json.load(open(root / "results/parity.json"))
    assert json.load(open(root / "results/inputs.json")) == json.load(
        open("results/inputs.json")
    )
    for k in ["native", "wasm"]:
        assert all(
            not d[k][prefix + "/drawdown"]["failures"] for prefix in ["joint", "single"]
        )
    save("postfix", {k: d[k] for k in ["native", "wasm"]})
