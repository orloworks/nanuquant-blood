"""Check reproducibility metadata against the prepared checkout."""

import hashlib
import os
import json
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[1]
out = root / ("hybrid" if os.getenv("NQ_HYBRID") else "scale24")
manifest = json.loads((out / "environment.json").read_text())
for directory, commit in manifest["commits"].items():
    repo = root / ".work" / directory
    assert (
        subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=repo, text=True
        ).strip()
        == commit
    )
    subprocess.run(["git", "diff", "--quiet", "HEAD"], cwd=repo, check=True)
for name, h in manifest["hashes"].items():
    assert hashlib.sha256((root / name).read_bytes()).hexdigest() == h, name
for name, meta in manifest["inputs"].items():
    f = root / ".work" / "scale24" / (name + ".bin")
    assert f.stat().st_size == 8 * meta["n"]
    assert hashlib.sha256(f.read_bytes()).hexdigest() == meta["sha256"], name
print("Verified pinned checkouts, target binaries and dataset hashes")

if os.getenv("NQ_HYBRID"):
    import sysconfig
    import tarfile
    import zipfile

    installed = Path(sysconfig.get_path("purelib"))
    wheel, archive = sorted(
        [root / name for name in manifest["hashes"] if name.startswith("dist/compat/")]
    )
    with zipfile.ZipFile(wheel) as package:
        for name in package.namelist():
            if name.startswith("nanuquant/") and not name.endswith("/"):
                assert (installed / name).read_bytes() == package.read(name), name
    with tarfile.open(archive) as package:
        entry = "dist/index.mjs"
        bundle = root / ".work/release-check/node_modules/nanuquant-ts" / entry
        assert bundle.read_bytes() == package.extractfile("package/" + entry).read()
    print("Installed Python sources, shared object and ESM bundle match archives")
