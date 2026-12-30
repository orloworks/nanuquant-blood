import sys
import os
import subprocess as sp
from pathlib import Path
from common import digest, save
from reduction import stage_reduction
import tempfile
import time
import shutil

times = {}
for ext in ["so", "wasm"]:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        src = root / "risk"
        shutil.copytree("risk", src, ignore=shutil.ignore_patterns(".blood"))

        stage_reduction(src / "lib.blood", Path(".work/polars-profile.json"))

        def run(label, *args):
            t = time.monotonic()
            sp.run(
                [
                    Path(os.environ.get("BLOOD", ".work/blood")).resolve(),
                    "--db",
                    root / "db",
                    *args,
                ],
                cwd=src,
                env={**os.environ, "XDG_CACHE_HOME": tmp},
                check=True,
            )
            times[ext + "_" + label] = time.monotonic() - t

        artifact = "risk." + ext
        extra = (
            ["--target", "wasm32-unknown-unknown"]
            if ext == "wasm"
            else ["--emit-header", root / "risk.h"]
        )
        run(
            "clean",
            "build",
            "risk",
            "--release",
            "--emit",
            "cdylib",
            "-o",
            root / artifact,
            *extra,
        )
        dest = Path(".work") / artifact
        if "--verify" in sys.argv:
            assert digest(root / artifact) == digest(dest)
        else:
            shutil.copyfile(root / artifact, dest)
        if ext == "so":
            run("initial", "check")
            source = src / "lib.blood"
            source.write_text(source.read_text().replace("width == 0", "width < 1"))
            run("incremental", "check")
            stage_reduction(source, Path(".work/polars-profile.json"))
            run("test", "test", "--release")
save("build", times)
